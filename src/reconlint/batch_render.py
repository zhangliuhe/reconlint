"""渲染批量回归：多个渲染任务 → 汇总 + 趋势。"""

from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader

from . import __version__
from .constants import EXIT_ERROR, EXIT_FAIL, EXIT_PASS, SCHEMA_VERSION
from .render import (
    collect_pairs,
    evaluate_render,
    write_render_json,
    write_render_report,
)

_TEMPLATE_DIR = Path(__file__).parent / "templates"


def _resolve(base: Path, value: str | None) -> str | None:
    if not value:
        return None
    path = Path(value)
    if not path.is_absolute():
        path = (base / path).resolve()
    return str(path)


def load_render_manifest(path: str | Path) -> list[dict[str, Any]]:
    p = Path(path)
    if not p.exists():
        raise ValueError(f"manifest 不存在：{p}")

    if p.suffix.lower() == ".json":
        data = json.loads(p.read_text(encoding="utf-8"))
        jobs = data.get("jobs") if isinstance(data, dict) else data
        if not isinstance(jobs, list):
            raise ValueError("JSON manifest 需要 {\"jobs\": [...]} 或数组")
    elif p.suffix.lower() == ".csv":
        with open(p, encoding="utf-8-sig", newline="") as f:
            jobs = list(csv.DictReader(f))
    else:
        raise ValueError("manifest 只支持 .json 或 .csv")

    if not jobs:
        raise ValueError("manifest 中没有任务")

    base = p.parent
    for job in jobs:
        for key in ("rendered", "reference"):
            if job.get(key):
                job[key] = _resolve(base, str(job[key]))
        for key in ("min_psnr", "min_ssim", "max_lpips"):
            if key in job and job[key] not in (None, ""):
                job[key] = float(job[key])
        if "lpips" in job and isinstance(job["lpips"], str):
            job["lpips"] = job["lpips"].lower() in {"1", "true", "yes", "y"}
    return jobs


def _line_chart(
    entries: list[dict],
    key: str,
    *,
    title: str,
    threshold: float,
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
    vmax = max(values + [threshold]) * 1.12 or 1.0

    def x_at(index: int) -> float:
        return left + plot_w * index / (len(points) - 1)

    def y_at(value: float) -> float:
        return top + plot_h - (value / vmax) * plot_h

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="100%" height="{height}" role="img">',
        f'<rect x="0" y="0" width="{width}" height="{height}" fill="#fafafa"/>',
        f'<text x="{left}" y="16" font-size="12" fill="#374151">{title}</text>',
    ]
    ty = y_at(threshold)
    parts.append(
        f'<line x1="{left}" y1="{ty:.1f}" x2="{width - right}" y2="{ty:.1f}" '
        f'stroke="#dc2626" stroke-width="1" stroke-dasharray="4 3"/>'
    )
    coords = " ".join(f"{x_at(i):.1f},{y_at(v):.1f}" for i, (_, v) in enumerate(points))
    parts.append(f'<polyline points="{coords}" fill="none" stroke="#2563eb" stroke-width="2"/>')
    for i, (_, value) in enumerate(points):
        label = f"{value * 100:.1f}%" if percent else f"{value:.2f}"
        parts.append(
            f'<circle cx="{x_at(i):.1f}" cy="{y_at(value):.1f}" r="3" fill="#2563eb"/>'
            f"<title>{points[i][0]}：{label}</title>"
        )
    step = max(1, len(points) // 6)
    for i, (name, _) in enumerate(points):
        if i % step and i != len(points) - 1:
            continue
        text = name if len(name) <= 10 else name[:9] + "…"
        parts.append(
            f'<text x="{x_at(i):.1f}" y="{height - 24}" font-size="9" fill="#6b7280" '
            f'text-anchor="middle">{text}</text>'
        )
    parts.append("</svg>")
    return "".join(parts)


def run_batch_render(
    *,
    manifest_path: str | Path,
    out_dir: str | Path,
    defaults: dict[str, Any],
) -> tuple[dict, int]:
    jobs = load_render_manifest(manifest_path)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    entries: list[dict] = []
    for index, job in enumerate(jobs, 1):
        name = str(job.get("name") or f"job-{index}")
        slug = f"{index:02d}-" + "".join(
            ch if ch.isalnum() or ch in "-_" else "-" for ch in name
        ).strip("-")
        job_dir = out / "jobs" / (slug or f"{index:02d}-job")
        job_dir.mkdir(parents=True, exist_ok=True)

        try:
            if not job.get("rendered") or not job.get("reference"):
                raise ValueError("缺少 rendered 或 reference 目录")
            pairs = collect_pairs(
                rendered_dir=job["rendered"],
                reference_dir=job["reference"],
            )
            min_psnr = float(job.get("min_psnr", defaults["min_psnr"]))
            min_ssim = float(job.get("min_ssim", defaults["min_ssim"]))
            max_lpips = job.get("max_lpips", defaults["max_lpips"])
            max_lpips = float(max_lpips) if max_lpips not in (None, "") else None
            use_lpips = bool(job.get("lpips", defaults["lpips"])) or max_lpips is not None

            summary = evaluate_render(
                pairs,
                min_psnr=min_psnr,
                min_ssim=min_ssim,
                max_lpips=max_lpips,
                use_lpips=use_lpips,
            )
            write_render_report(summary, job_dir / "render_report.html", f"{name} · 渲染质量评估")
            write_render_json(summary, job_dir / "render_metrics.json")

            entries.append(
                {
                    "name": name,
                    "verdict": summary["verdict"],
                    "psnr": summary["summary"]["mean_psnr"],
                    "ssim": summary["summary"]["mean_ssim"],
                    "lpips": summary["summary"]["mean_lpips"],
                    "pairs": summary["summary"]["total"],
                    "errors": summary["summary"]["errors"],
                    "report": f"jobs/{job_dir.name}/render_report.html",
                    "metrics": f"jobs/{job_dir.name}/render_metrics.json",
                    "error": None,
                }
            )
        except Exception as exc:  # noqa: BLE001
            entries.append(
                {
                    "name": name,
                    "verdict": "错误",
                    "psnr": None,
                    "ssim": None,
                    "lpips": None,
                    "pairs": 0,
                    "errors": 0,
                    "report": None,
                    "metrics": None,
                    "error": str(exc) or exc.__class__.__name__,
                }
            )

    if any(entry["verdict"] == "错误" for entry in entries):
        overall, code = "错误", EXIT_ERROR
    elif any(entry["verdict"] == "不合格" for entry in entries):
        overall, code = "不合格", EXIT_FAIL
    else:
        overall, code = "合格", EXIT_PASS

    summary = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "tool": {"name": "reconlint", "version": __version__},
        "profile": "rendering",
        "overall": overall,
        "exit_code": code,
        "counts": {
            "total": len(entries),
            "pass": sum(1 for e in entries if e["verdict"] == "合格"),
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
        writer.writerow(["name", "verdict", "psnr", "ssim", "lpips", "pairs", "errors", "report", "error"])
        for entry in entries:
            writer.writerow(
                [
                    entry["name"],
                    entry["verdict"],
                    entry["psnr"],
                    entry["ssim"],
                    entry["lpips"],
                    entry["pairs"],
                    entry["errors"],
                    entry["report"],
                    entry["error"] or "",
                ]
            )

    env = Environment(loader=FileSystemLoader(str(_TEMPLATE_DIR)), autoescape=True)
    template = env.get_template("batch_render_summary.html.j2")
    html = template.render(
        summary=summary,
        psnr_chart=_line_chart(
            entries, "psnr", title="PSNR 趋势（dB）", threshold=float(defaults["min_psnr"])
        ),
        ssim_chart=_line_chart(
            entries, "ssim", title="SSIM 趋势", threshold=float(defaults["min_ssim"]), percent=True
        ),
    )
    (out / "summary.html").write_text(html, encoding="utf-8")
    return summary, code
