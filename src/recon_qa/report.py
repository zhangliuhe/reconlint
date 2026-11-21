"""报告渲染：HTML + 距离直方图（纯 SVG，不依赖 matplotlib）。"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import numpy as np
from jinja2 import Environment, FileSystemLoader, select_autoescape

_TEMPLATE_DIR = Path(__file__).parent / "templates"


def histogram_svg(values: np.ndarray, bins: int = 20, width: int = 560, height: int = 160) -> str:
    """把距离分布画成内联 SVG，报告可以单文件带走。"""
    values = np.asarray(values, dtype=np.float64)
    if values.size == 0:
        return ""
    counts, edges = np.histogram(values, bins=bins)
    max_count = max(int(counts.max()), 1)
    bar_width = width / bins
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="100%" height="{height}" role="img" aria-label="距离分布直方图">',
        f'<rect x="0" y="0" width="{width}" height="{height}" fill="#fafafa"/>',
    ]
    for i, count in enumerate(counts):
        bar_h = (count / max_count) * (height - 30)
        x = i * bar_width
        y = height - 20 - bar_h
        parts.append(
            f'<rect x="{x + 1:.1f}" y="{y:.1f}" width="{max(bar_width - 2, 1):.1f}" '
            f'height="{bar_h:.1f}" fill="#3b82f6"/>'
        )
    parts.append(
        f'<text x="4" y="{height - 6}" font-size="10" fill="#555">'
        f"0 m</text>"
        f'<text x="{width - 60}" y="{height - 6}" font-size="10" fill="#555">'
        f"{edges[-1]:.3f} m</text>"
    )
    parts.append("</svg>")
    return "".join(parts)


def render_report(
    *,
    out_path: str | Path,
    title: str,
    verdict: str,
    tolerance: float,
    accuracy: dict,
    completeness: dict,
    metrics: list,
    files: dict[str, str],
    mesh: dict | None = None,
    notes: list[str] | None = None,
    histogram: str = "",
) -> Path:
    env = Environment(
        loader=FileSystemLoader(str(_TEMPLATE_DIR)),
        autoescape=select_autoescape(["html", "xml"]),
    )
    template = env.get_template("report.html.j2")
    html = template.render(
        title=title,
        verdict=verdict,
        tolerance=tolerance,
        accuracy=accuracy,
        completeness=completeness,
        metrics=metrics,
        files=files,
        mesh=mesh,
        notes=notes or [],
        histogram=histogram,
        generated_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    )
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return out
