"""报告渲染：HTML + 距离直方图（纯 SVG，不依赖 matplotlib）。"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from jinja2 import Environment, FileSystemLoader

from .errors import DependencyError
from .heatmap import heatmap_svg
from .models import AuditResult

_TEMPLATE_DIR = Path(__file__).parent / "templates"


def histogram_svg(
    values: np.ndarray,
    tolerance: float | None = None,
    bins: int = 20,
    width: int = 560,
    height: int = 170,
) -> str:
    """把距离分布画成内联 SVG，并标出容差线。"""
    values = np.asarray(values, dtype=np.float64)
    if values.size == 0:
        return ""

    x_max = float(values.max())
    if tolerance:
        x_max = max(x_max, tolerance)
    x_max = max(x_max * 1.05, 1e-9)

    counts, _ = np.histogram(values, bins=bins, range=(0.0, x_max))
    max_count = max(int(counts.max()), 1)
    bar_width = width / bins
    plot_height = height - 34

    parts = [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
            f'width="100%" height="{height}" role="img" aria-label="距离分布直方图">'
        ),
        f'<rect x="0" y="0" width="{width}" height="{height}" fill="#fafafa"/>',
    ]

    for i, count in enumerate(counts):
        bar_h = (count / max_count) * plot_height
        x = i * bar_width
        y = height - 24 - bar_h
        parts.append(
            f'<rect x="{x + 1:.1f}" y="{y:.1f}" width="{max(bar_width - 2, 1):.1f}" '
            f'height="{bar_h:.1f}" fill="#3b82f6"/>'
        )

    if tolerance:
        tx = min(tolerance / x_max, 1.0) * width
        parts.append(
            f'<line x1="{tx:.1f}" y1="6" x2="{tx:.1f}" y2="{height - 24}" '
            f'stroke="#dc2626" stroke-width="1.5" stroke-dasharray="4 3"/>'
        )
        label_x = min(max(tx + 5, 5), width - 90)
        parts.append(
            f'<text x="{label_x:.1f}" y="16" font-size="10" fill="#dc2626">'
            f"容差 {tolerance:g} m</text>"
        )

    parts.append(
        f'<text x="4" y="{height - 6}" font-size="10" fill="#555">0 m</text>'
        f'<text x="{width - 62}" y="{height - 6}" font-size="10" fill="#555">'
        f"{x_max:.3f} m</text>"
    )
    parts.append("</svg>")
    return "".join(parts)


def _top_cells(partitions: dict, metric: str, n: int = 5) -> list[dict]:
    count_key = "result_points" if metric == "rmse" else "reference_points"
    min_points = int(partitions.get("min_cell_points", 10))
    cells = [
        c
        for c in partitions.get("cells", [])
        if c.get(metric) is not None and c.get(count_key, 0) >= min_points
    ]
    # rmse 越大越差；completeness 越小越差
    reverse = metric == "rmse"
    return sorted(cells, key=lambda c: c[metric], reverse=reverse)[:n]


def render_report(
    *,
    audit: AuditResult,
    out_path: str | Path,
    title: str,
    histogram: str,
) -> Path:
    env = Environment(loader=FileSystemLoader(str(_TEMPLATE_DIR)), autoescape=True)
    template = env.get_template("report.html.j2")

    heatmaps: dict[str, str] = {}
    top_rmse: list[dict] = []
    top_completeness: list[dict] = []
    if audit.partitions:
        heatmaps["rmse"] = heatmap_svg(
            audit.partitions, metric="rmse", threshold=audit.max_rmse
        )
        heatmaps["completeness"] = heatmap_svg(
            audit.partitions, metric="completeness"
        )
        top_rmse = _top_cells(audit.partitions, "rmse")
        top_completeness = _top_cells(audit.partitions, "completeness")

    html = template.render(
        title=title,
        audit=audit,
        metrics=audit.metrics,
        histogram=histogram,
        heatmaps=heatmaps,
        top_rmse=top_rmse,
        top_completeness=top_completeness,
    )
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return out


def render_pdf(html_path: str | Path, pdf_path: str | Path) -> Path:
    """把 HTML 报告导出为 PDF。需要可选依赖 weasyprint。"""
    try:
        from weasyprint import HTML
    except ImportError as exc:
        raise DependencyError(
            "导出 PDF 需要 weasyprint，请执行：pip install 'reconlint[pdf]'"
        ) from exc

    out = Path(pdf_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    HTML(filename=str(html_path)).write_pdf(str(out))
    return out
