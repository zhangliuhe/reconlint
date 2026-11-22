"""误差热力图：纯 SVG，无 matplotlib 依赖。"""

from __future__ import annotations

from xml.sax.saxutils import escape


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def _mix(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> str:
    r = round(c1[0] + (c2[0] - c1[0]) * t)
    g = round(c1[1] + (c2[1] - c1[1]) * t)
    b = round(c1[2] + (c2[2] - c1[2]) * t)
    return f"rgb({r},{g},{b})"


def _color(t: float) -> str:
    """0 = 绿，0.5 = 黄，1 = 红。"""
    t = _clamp(t)
    green = (34, 197, 94)
    yellow = (250, 204, 21)
    red = (239, 68, 68)
    if t < 0.5:
        return _mix(green, yellow, t / 0.5)
    return _mix(yellow, red, (t - 0.5) / 0.5)


def _axis_labels(axis: str) -> tuple[str, str]:
    return {"xy": ("X", "Y"), "xz": ("X", "Z"), "yz": ("Y", "Z")}.get(
        axis, ("X", "Y")
    )


def heatmap_svg(
    partitions: dict,
    *,
    metric: str = "rmse",
    threshold: float | None = None,
    cell_size: int = 46,
) -> str:
    """把分区结果画成热力图。

    metric="rmse"：越红越差；
    metric="completeness"：越低越差（颜色已反转）。
    """
    grid = int(partitions.get("grid", 0))
    if grid < 2:
        return ""

    key = "rmse" if metric == "rmse" else "completeness"
    count_key = "result_points" if metric == "rmse" else "reference_points"
    min_points = int(partitions.get("min_cell_points", 10))
    cells = partitions.get("cells", [])

    values = [
        c[key]
        for c in cells
        if c.get(key) is not None and c.get(count_key, 0) >= min_points
    ]
    if not values:
        return ""

    vmax = max(values)
    if threshold is not None:
        vmax = max(vmax, threshold)
    if vmax <= 0:
        vmax = 1.0

    axis = str(partitions.get("axis", "xy"))
    label_x, label_y = _axis_labels(axis)

    margin_left = 46
    margin_top = 18
    legend_height = 46
    width = margin_left + grid * cell_size + 24
    height = margin_top + grid * cell_size + legend_height

    parts = [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
            f'width="100%" height="{height}" role="img" aria-label="误差热力图">'
        ),
        f'<rect x="0" y="0" width="{width}" height="{height}" fill="#ffffff"/>',
    ]

    for cell in cells:
        ix = int(cell["ix"])
        iy = int(cell["iy"])
        x = margin_left + ix * cell_size
        # SVG 的 y 轴向下，翻转让“上”对应更大的 y
        y = margin_top + (grid - 1 - iy) * cell_size
        value = cell.get(key)
        count = int(cell.get(count_key, 0))

        if value is None or count < min_points:
            fill = "#eef2f7"
            title = f"格 ({ix},{iy})：数据不足"
        else:
            if metric == "rmse":
                t = value / vmax
                title = (
                    f"格 ({ix},{iy})：RMSE {value:.4f} m，"
                    f"点数 {count}，P95 {cell.get('p95', 0):.4f} m"
                )
            else:
                t = 1.0 - value
                title = (
                    f"格 ({ix},{iy})：完整度 {value * 100:.1f}%，点数 {count}"
                )
            fill = _color(t)

        parts.append(
            f'<rect x="{x + 1}" y="{y + 1}" width="{cell_size - 2}" '
            f'height="{cell_size - 2}" fill="{fill}" rx="2">'
            f"<title>{escape(title)}</title></rect>"
        )

    # 阈值线（仅 RMSE）
    if metric == "rmse" and threshold is not None and vmax > 0:
        legend_y = margin_top + grid * cell_size + 20
        parts.append(
            f'<text x="{margin_left}" y="{legend_y}" font-size="11" fill="#374151">'
            f'0 m</text>'
            f'<text x="{margin_left + 90}" y="{legend_y}" font-size="11" fill="#374151">'
            f"{vmax:.3f} m</text>"
            f'<text x="{margin_left + 200}" y="{legend_y}" font-size="11" fill="#dc2626">'
            f"阈值 {threshold:g} m</text>"
        )
    else:
        legend_y = margin_top + grid * cell_size + 20
        parts.append(
            f'<text x="{margin_left}" y="{legend_y}" font-size="11" fill="#374151">'
            f"完整度 低 → 高</text>"
        )

    # 轴标签
    parts.append(
        f'<text x="{margin_left + grid * cell_size / 2 - 6}" '
        f'y="{height - 8}" font-size="11" fill="#6b7280">{label_x}</text>'
        f'<text x="12" y="{margin_top + grid * cell_size / 2}" '
        f'font-size="11" fill="#6b7280">{label_y}</text>'
    )

    # 图例色带
    legend_x = margin_left + grid * cell_size + 2
    for k in range(5):
        t = k / 4
        parts.append(
            f'<rect x="{legend_x}" y="{margin_top + k * 16}" width="12" height="14" '
            f'fill="{_color(1 - t)}"/>'
        )

    parts.append("</svg>")
    return "".join(parts)
