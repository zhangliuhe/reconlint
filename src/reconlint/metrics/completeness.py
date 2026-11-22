"""完整度指标：参考点云里有多少被结果覆盖。"""

from __future__ import annotations

import numpy as np

from .distance import nearest_distances


def cloud_completeness(
    result: np.ndarray,
    reference: np.ndarray,
    tolerance: float,
    gaps: np.ndarray | None = None,
) -> dict:
    """统计参考点云中，在容差内能被结果点云覆盖的比例。

    参数
    ----
    result: 重建结果点云
    reference: 参考点云（通常是更完整的真值或高精度成果）
    tolerance: 覆盖容差（米），例如 0.05 表示 5 cm
    gaps: 可选的预计算距离（参考→结果），用于避免重复 KDTree 查询
    """
    if tolerance <= 0:
        raise ValueError("tolerance 必须大于 0")

    # 注意方向：对每个参考点，找结果中最近的点
    if gaps is None:
        gaps = nearest_distances(reference, result)
    # 加 EPS，避免 0.05 与 0.05000000000000002 被误判为未覆盖
    covered = gaps <= tolerance + 1e-9
    return {
        "reference_points": int(gaps.shape[0]),
        "covered_points": int(covered.sum()),
        "completeness": float(covered.mean()),
        "tolerance": float(tolerance),
        "p95_gap": float(np.percentile(gaps, 95)),
        "max_gap": float(np.max(gaps)),
    }
