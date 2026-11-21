"""分区统计：把测区切成网格，找出“全局指标掩盖的局部问题”。"""

from __future__ import annotations

import numpy as np

AXES = {"xy": (0, 1), "xz": (0, 2), "yz": (1, 2)}
MIN_CELL_POINTS = 10


def _axis_indices(axis: str) -> tuple[int, int]:
    if axis not in AXES:
        raise ValueError(f"不支持的投影轴：{axis}（可选 {', '.join(AXES)}）")
    return AXES[axis]


def _cell_ids(
    points: np.ndarray,
    low: np.ndarray,
    span: np.ndarray,
    grid: int,
    i: int,
    j: int,
) -> np.ndarray:
    uv = points[:, [i, j]]
    scaled = (uv - low) / span * grid
    idx = np.floor(scaled).astype(np.int64)
    return np.clip(idx, 0, grid - 1)


def partition_stats(
    *,
    result: np.ndarray,
    reference: np.ndarray,
    distances_result: np.ndarray,
    gaps_reference: np.ndarray,
    tolerance: float,
    grid: int = 4,
    axis: str = "xy",
    min_cell_points: int = MIN_CELL_POINTS,
) -> dict:
    """按投影轴划分 grid×grid 网格，统计每个格子的精度与完整度。

    参数
    ----
    distances_result: 结果点 → 参考点的最近邻距离（与 result 对齐）
    gaps_reference:   参考点 → 结果点的最近邻距离（与 reference 对齐）
    """
    if grid < 2:
        raise ValueError("grid 必须 >= 2")
    i, j = _axis_indices(axis)

    result = np.asarray(result, dtype=np.float64)
    reference = np.asarray(reference, dtype=np.float64)
    if len(result) != len(distances_result) or len(reference) != len(gaps_reference):
        raise ValueError("点云与距离数组长度不一致")

    low = reference[:, [i, j]].min(axis=0)
    high = reference[:, [i, j]].max(axis=0)
    span = np.maximum(high - low, 1e-12)

    result_cells = _cell_ids(result, low, span, grid, i, j)
    reference_cells = _cell_ids(reference, low, span, grid, i, j)

    cells: list[dict] = []
    for iy in range(grid):
        for ix in range(grid):
            in_result = (result_cells[:, 0] == ix) & (result_cells[:, 1] == iy)
            in_reference = (reference_cells[:, 0] == ix) & (reference_cells[:, 1] == iy)

            cell = {
                "ix": ix,
                "iy": iy,
                "result_points": int(in_result.sum()),
                "reference_points": int(in_reference.sum()),
                "rmse": None,
                "mae": None,
                "p95": None,
                "max": None,
                "completeness": None,
                "max_gap": None,
            }

            if cell["result_points"]:
                d = distances_result[in_result]
                cell["rmse"] = float(np.sqrt(np.mean(d**2)))
                cell["mae"] = float(np.mean(d))
                cell["p95"] = float(np.percentile(d, 95))
                cell["max"] = float(np.max(d))

            if cell["reference_points"]:
                g = gaps_reference[in_reference]
                covered = g <= tolerance + 1e-9
                cell["completeness"] = float(covered.mean())
                cell["max_gap"] = float(np.max(g))

            cells.append(cell)

    valid_rmse = [
        c for c in cells if c["rmse"] is not None and c["result_points"] >= min_cell_points
    ]
    valid_completeness = [
        c
        for c in cells
        if c["completeness"] is not None and c["reference_points"] >= min_cell_points
    ]

    worst_rmse = max(valid_rmse, key=lambda c: c["rmse"]) if valid_rmse else None
    worst_completeness = (
        min(valid_completeness, key=lambda c: c["completeness"])
        if valid_completeness
        else None
    )

    return {
        "axis": axis,
        "grid": int(grid),
        "min_cell_points": int(min_cell_points),
        "extent": {"min": low.tolist(), "max": high.tolist()},
        "cells": cells,
        "worst_rmse": worst_rmse,
        "worst_completeness": worst_completeness,
        "summary": {
            "cells": len(cells),
            "cells_with_rmse": len(valid_rmse),
            "max_cell_rmse": float(worst_rmse["rmse"]) if worst_rmse else None,
            "min_cell_completeness": (
                float(worst_completeness["completeness"]) if worst_completeness else None
            ),
        },
    }
