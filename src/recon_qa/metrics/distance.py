"""最近邻距离计算。优先 scipy 的 KDTree，缺失时退化为分块暴力计算。"""

from __future__ import annotations

import numpy as np


def nearest_distances(query: np.ndarray, reference: np.ndarray) -> np.ndarray:
    """返回 query 中每个点到 reference 的最近距离。"""
    query = np.asarray(query, dtype=np.float64)
    reference = np.asarray(reference, dtype=np.float64)
    if query.ndim != 2 or reference.ndim != 2:
        raise ValueError("query / reference 必须是二维数组")
    if query.shape[0] == 0 or reference.shape[0] == 0:
        raise ValueError("点云不能为空")

    try:
        from scipy.spatial import cKDTree

        tree = cKDTree(reference)
        distances, _ = tree.query(query, k=1)
        return np.asarray(distances, dtype=np.float64)
    except ImportError:
        return _brute_force(query, reference)


def _brute_force(query: np.ndarray, reference: np.ndarray, chunk: int = 2048) -> np.ndarray:
    """没有 scipy 时的兜底实现，适合小数据集。"""
    out = np.empty(query.shape[0], dtype=np.float64)
    for start in range(0, query.shape[0], chunk):
        block = query[start : start + chunk]
        diff = block[:, None, :] - reference[None, :, :]
        sq = np.einsum("ijk,ijk->ij", diff, diff)
        out[start : start + chunk] = np.sqrt(sq.min(axis=1))
    return out
