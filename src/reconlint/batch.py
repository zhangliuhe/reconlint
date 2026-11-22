"""批量审计：把一个 manifest 里的多个数据集跑成一套报告 + 趋势。"""

from __future__ import annotations

import csv
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from jinja2 import Environment, FileSystemLoader

from . import __version__
from .constants import EXIT_ERROR, EXIT_FAIL, EXIT_PASS, EXIT_REVIEW, SCHEMA_VERSION
from .core import run_audit
from .report import histogram_svg, render_report

_TEMPLATE_DIR = Path(__file__).parent / "templates"


def _slug(name: str, index: int) -> str:
    cleaned = re.sub(r"[^\w\-]+", "-", name, flags=re.UNICODE).strip("-")
    return f"{index:02d}-{cleaned}" if cleaned else f"{index:02d}-job"


def _resolve(base: Path, value: str | None) -> str | None:
    if not value:
        return None
    path = Path(value)
    if not path.is_absolute():
        path = (base / path).resolve()
    return str(path)


def load_manifest(path: str | Path) -> list[dict[str, Any]]:
    """读取 JSON 或 CSV manifest，路径相对 manifest 所在目录解析。"""
    p = Path(path)
    if not p.exists():
        raise ValueError(f"manifest 不存在：{p}")

    suffix = p.suffix.lower()
    if suffix == ".json":
        data = json.loads(p.read_text(encoding="utf-8"))
        jobs = data.get("jobs") if isinstance(data, dict) else data
        if not isinstance(jobs, list):
            raise ValueError("JSON manifest 需要 {\"jobs\": [...]} 或数组")
    elif suffix == ".csv":
        with open(p, encoding="utf-8-sig", newline="") as f:
            jobs = list(csv.DictReader(f))
    else:
        raise ValueError("manifest 只支持 .json 或 .csv")

    if not jobs:
        raise ValueError("manifest 中没有任务")

    base = p.parent
    for job in jobs:
        for key in ("result", "reference", "gcp", "mesh"):
            if job.get(key):
                job[key] = _resolve(base, str(job[key]))
        for key in ("tol", "max_rmse", "min_completeness"):
            if key in job and job[key] not in (None, ""):
                job[key] = float(job[key])
    return jobs


def _line_chart(
    entries: list[dict],
    key: str,
    *,
    title: str,
    threshold: float | None = None,
    unit: str = "m",
    percent: bool = False,
) -> str:
    points = [
        (str(entry.get("name", "")), float(entry[key]))
        for entry in entries
        if isinstance(entry.get(key), (int, float))
    ]
    if len(points) < 2:
        return ""

    width, height = 560, 190
    left, right, top, bottom = 52, 16, 26, 42
    plot_w = width - left - right
    plot_h = height - top - bottom

    values = [value for _, value in points]
    vmax = max(values + ([threshold] if threshold else [])) or 1.0
    vmax *= 1.12

    def x_at(index: int) -> float:
        return left + (plot_w * index / (len(points) - 1))

    def y_at(value: float) -> float:
        return top + plot_h - (value / vmax) * plot_h

    parts = [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
            f'width="100%" height="{height}" role="img" aria-label="{escape(title)}">'
        ),
        f'<rect x="0" y="0" width="{width}" height="{height}" fill="#fafafa"/>',
        f'<text x="{left}" y="16" font-size="12" fill="#374151">{escape(title)}</text>',
    ]

    if threshold:
        ty = y_at(threshold)
        parts.append(
            f'<line x1="{left}" y1="{ty:.1f}" x2="{width - right}" y2="{ty:.1f}" '
            f'stroke="#dc2626" stroke-width="1" stroke-dasharray="4 3"/>'
            f'<text x="{width - right - 80}" y="{ty - 4:.1f}" font-size="10" fill="#dc2626">'
            f"阈值 {threshold:g}</text>"
        )

    coords = " ".join(f"{x_at(i):.1f},{y_at(v):.1f}" for i, (_, v) in enumerate(points))
    parts.append(
        f'<polyline points="{coords}" fill="none" stroke="#2563eb" stroke-width="2"/>'
    )
    for i, (_, value) in enumerate(points):
        label = f"{value * 100:.1f}%" if percent else f"{value:.4f} {unit}"
        parts.append(
            f'<circle cx="{x_at(i):.1f}" cy="{y_at(value):.1f}" r="3" fill="#2563eb"/>'
            f'<title>{escape(points[i][0])}：{label}</title>'
        )

    step = max(1, len(points) // 6)
    for i, (name, _) in enumerate(points):
        if i % step and i != len(points) - 1:
            continue
        text = name if len(name) <= 10 else name[:9] + "…"
        parts.append(
            f'<text x="{x_at(i):.1f}" y="{height - 24}" font-size="9" '
            f'fill="#6b7280" text-anchor="middle">{escape(text)}</text>'
        )

    parts.append(
        f'<text x="{left - 6}" y="{top + 4}" font-size="9" fill="#6b7280" text-anchor="end">'
        f"{vmax:.3f}</text>"
        f'<text x="{left - 6}" y="{top + plot_h}" font-size="9" fill="#6b7280" text-anchor="end">0</text>'
    )
    parts.append("</svg>")
    return "".join(parts)


def _overall(jobs: list[dict], strict: bool) -> tuple[str, int]:
    if any(job.get("verdict") == "错误" for job in jobs):
        return "错误", EXIT_ERROR
    if any(job.get("verdict") == "不合格" for job in jobs):
        return "不合格", EXIT_FAIL
    if any(job.get("verdict") == "需复核" for job in jobs):
        return "需复核", (EXIT_FAIL if strict else EXIT_REVIEW)
    return "合格", EXIT_PASS


def run_batch(
    *,
    manifest_path: str | Path,
    out_dir: str | Path,
    defaults: dict[str, Any],
    strict: bool = False,
) -> tuple[dict, int]:
    jobs = load_manifest(manifest_path)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    entries: list[dict] = []
    for index, job in enumerate(jobs, 1):
        name = str(job.get("name") or f"job-{index}")
        slug = _slug(name, index)
        job_dir = out / "jobs" / slug
        job_dir.mkdir(parents=True, exist_ok=True)

        try:
            tolerance = float(job.get("tol", defaults["tol"]))
            max_rmse_value = job.get("max_rmse", defaults["max_rmse"])
            max_rmse = float(max_rmse_value) if max_rmse_value not in (None, "") else None
            min_completeness = float(
                job.get("min_completeness", defaults["min_completeness"])
            )
            if not job.get("result") or not job.get("reference"):
                raise ValueError("缺少 result 或 reference")

            audit, distances = run_audit(
                result_path=job["result"],
                reference_path=job["reference"],
                tolerance=tolerance,
                max_rmse=max_rmse,
                min_completeness=min_completeness,
                gcp_path=job.get("gcp") or None,
                mesh_path=job.get("mesh") or None,
                grid=int(defaults["grid"]),
                heatmap_axis=str(defaults["heatmap_axis"]),
                min_points=int(defaults["min_points"]),
                command_override=(
                    f"reconlint batch --manifest <manifest> --job '{name}'"
                ),
            )
            render_report(
                audit=audit,
                out_path=job_dir / "report.html",
                title=f"{name} · 三维重建质量审计",
                histogram=histogram_svg(distances, tolerance=tolerance),
            )
            (job_dir / "metrics.json").write_text(
                json.dumps(
                    audit.to_dict(), ensure_ascii=False, indent=2, allow_nan=False
                ),
                encoding="utf-8",
            )

            entries.append(
                {
                    "name": name,
                    "verdict": audit.verdict,
                    "rmse": audit.accuracy["rmse"],
                    "completeness": audit.completeness["completeness"],
                    "gcp_rmse": audit.gcp["rmse"] if audit.gcp else None,
                    "max_cell_rmse": (
                        audit.partitions["summary"]["max_cell_rmse"]
                        if audit.partitions
                        else None
                    ),
                    "warnings": len(audit.warnings),
                    "report": f"jobs/{slug}/report.html",
                    "metrics": f"jobs/{slug}/metrics.json",
                    "error": None,
                }
            )
        except Exception as exc:  # noqa: BLE001 - 批量任务不能因单点失败中断
            entries.append(
                {
                    "name": name,
                    "verdict": "错误",
                    "rmse": None,
                    "completeness": None,
                    "gcp_rmse": None,
                    "max_cell_rmse": None,
                    "warnings": 0,
                    "report": None,
                    "metrics": None,
                    "error": str(exc) or exc.__class__.__name__,
                }
            )

    overall_verdict, exit_code = _overall(entries, strict)
    summary = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "tool": {"name": "reconlint", "version": __version__},
        "overall": overall_verdict,
        "exit_code": exit_code,
        "counts": {
            "total": len(entries),
            "pass": sum(1 for e in entries if e["verdict"] == "合格"),
            "review": sum(1 for e in entries if e["verdict"] == "需复核"),
            "fail": sum(1 for e in entries if e["verdict"] == "不合格"),
            "error": sum(1 for e in entries if e["verdict"] == "错误"),
        },
        "jobs": entries,
    }

    (out / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    with open(out / "summary.csv", "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "name",
                "verdict",
                "rmse",
                "completeness",
                "gcp_rmse",
                "max_cell_rmse",
                "warnings",
                "report",
                "error",
            ]
        )
        for entry in entries:
            writer.writerow(
                [
                    entry["name"],
                    entry["verdict"],
                    entry["rmse"],
                    entry["completeness"],
                    entry["gcp_rmse"],
                    entry["max_cell_rmse"],
                    entry["warnings"],
                    entry["report"],
                    entry["error"] or "",
                ]
            )

    env = Environment(loader=FileSystemLoader(str(_TEMPLATE_DIR)), autoescape=True)
    template = env.get_template("batch_summary.html.j2")
    html = template.render(
        summary=summary,
        rmse_chart=_line_chart(
            entries,
            "rmse",
            title="RMSE 趋势",
            threshold=float(defaults["max_rmse"] or defaults["tol"]),
        ),
        completeness_chart=_line_chart(
            entries,
            "completeness",
            title="完整度趋势",
            threshold=float(defaults["min_completeness"]),
            percent=True,
        ),
    )
    (out / "summary.html").write_text(html, encoding="utf-8")
    return summary, exit_code
