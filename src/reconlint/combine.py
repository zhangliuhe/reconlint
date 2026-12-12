"""合并几何审计与渲染评估，生成项目级总览。"""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from . import __version__
from .constants import (
    EXIT_ERROR,
    EXIT_FAIL,
    EXIT_PASS,
    EXIT_REVIEW,
    SCHEMA_VERSION,
)

_TEMPLATE_DIR = Path(__file__).parent / "templates"


def _get(data: dict | None, *keys, default=None):
    current = data
    for key in keys:
        if not isinstance(current, dict) or key not in current:
            return default
        current = current[key]
    return current


def _load(path: str | Path | None, label: str) -> dict | None:
    if not path:
        return None
    p = Path(path)
    if not p.exists():
        raise ValueError(f"{label} 不存在：{p}")
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"{label} 不是合法 JSON：{exc}") from exc


def _rel(target: str | Path | None, base: Path) -> str | None:
    if not target:
        return None
    path = Path(target)
    try:
        return os.path.relpath(path.resolve(), base.resolve())
    except ValueError:
        return path.name


def combine(
    *,
    geometry_metrics: dict | None = None,
    rendering_metrics: dict | None = None,
    geometry_report: str | Path | None = None,
    render_report: str | Path | None = None,
    out_dir: str | Path = ".",
) -> dict:
    if geometry_metrics is None and rendering_metrics is None:
        raise ValueError("至少需要 geometry 或 rendering 指标之一")

    base = Path(out_dir)
    geometry = None
    if geometry_metrics is not None:
        geometry = {
            "verdict": _get(geometry_metrics, "verdict", default="未知"),
            "rmse": _get(geometry_metrics, "accuracy", "rmse"),
            "completeness": _get(geometry_metrics, "completeness", "completeness"),
            "gcp_rmse": _get(geometry_metrics, "gcp", "rmse"),
            "c2m_rmse": _get(geometry_metrics, "c2m", "rmse"),
            "max_cell_rmse": _get(
                geometry_metrics, "partitions", "summary", "max_cell_rmse"
            ),
            "standard": _get(geometry_metrics, "basis", "standard"),
            "contract": _get(geometry_metrics, "basis", "contract"),
            "report": _rel(geometry_report, base),
            "metrics": _rel(geometry_metrics.get("_path"), base),
        }

    rendering = None
    if rendering_metrics is not None:
        rendering = {
            "verdict": _get(rendering_metrics, "verdict", default="未知"),
            "mean_psnr": _get(rendering_metrics, "summary", "mean_psnr"),
            "mean_ssim": _get(rendering_metrics, "summary", "mean_ssim"),
            "mean_lpips": _get(rendering_metrics, "summary", "mean_lpips"),
            "pairs": _get(rendering_metrics, "summary", "total"),
            "errors": _get(rendering_metrics, "summary", "errors"),
            "report": _rel(render_report, base),
            "metrics": _rel(rendering_metrics.get("_path"), base),
        }

    verdicts = [
        item["verdict"]
        for item in (geometry, rendering)
        if item is not None
    ]
    if "错误" in verdicts:
        overall, code = "错误", EXIT_ERROR
    elif "不合格" in verdicts:
        overall, code = "不合格", EXIT_FAIL
    elif "需复核" in verdicts:
        overall, code = "需复核", EXIT_REVIEW
    else:
        overall, code = "合格", EXIT_PASS

    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "tool": {"name": "reconlint", "version": __version__},
        "profiles": [name for name, item in (("geometry", geometry), ("rendering", rendering)) if item],
        "overall": overall,
        "exit_code": code,
        "geometry": geometry,
        "rendering": rendering,
        "disclaimer": (
            "本总览合并几何审计与渲染评估结果，两类指标不能互相替代。"
            "正式验收仍以合同、技术设计书或标准条款为准。"
        ),
    }


def write_combined_report(data: dict, out_path: str | Path, title: str) -> Path:
    env = Environment(loader=FileSystemLoader(str(_TEMPLATE_DIR)), autoescape=True)
    template = env.get_template("combined_report.html.j2")
    html = template.render(title=title, data=data)
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return out


def write_combined_json(data: dict, path: str | Path) -> Path:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False),
        encoding="utf-8",
    )
    return out


def load_inputs(
    geometry_metrics_path: str | Path | None,
    rendering_metrics_path: str | Path | None,
) -> tuple[dict | None, dict | None]:
    geometry = _load(geometry_metrics_path, "geometry metrics")
    rendering = _load(rendering_metrics_path, "rendering metrics")
    if geometry is not None:
        geometry["_path"] = str(geometry_metrics_path)
    if rendering is not None:
        rendering["_path"] = str(rendering_metrics_path)
    return geometry, rendering
