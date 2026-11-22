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


def nearest_neighbor_spacing(
    points: np.ndarray, sample: int = 50000, seed: int = 0
) -> dict:
    """估计点云自身的中位最近邻间距，用于判断密度是否足够。"""
    points = np.asarray(points, dtype=np.float64)
    if points.ndim != 2 or points.shape[0] < 2:
        return {"median": 0.0, "p95": 0.0, "sample": int(points.shape[0])}

    if points.shape[0] > sample:
        rng = np.random.default_rng(seed)
        idx = rng.choice(points.shape[0], size=sample, replace=False)
        query = points[idx]
    else:
        query = points

    try:
        from scipy.spatial import cKDTree

        tree = cKDTree(points)
        distances, _ = tree.query(query, k=2)
        d = np.asarray(distances[:, 1], dtype=np.float64)
    except ImportError:
        d = _brute_force_excluding_self(query, points)

    return {
        "median": float(np.median(d)),
        "p95": float(np.percentile(d, 95)),
        "sample": int(query.shape[0]),
    }


def _brute_force(query: np.ndarray, reference: np.ndarray, chunk: int = 2048) -> np.ndarray:
    out = np.empty(query.shape[0], dtype=np.float64)
    for start in range(0, query.shape[0], chunk):
        block = query[start : start + chunk]
        diff = block[:, None, :] - reference[None, :, :]
        sq = np.einsum("ijk,ijk->ij", diff, diff)
        out[start : start + chunk] = np.sqrt(sq.min(axis=1))
    return out


def _brute_force_excluding_self(
    query: np.ndarray, reference: np.ndarray, chunk: int = 512
) -> np.ndarray:
    """无 scipy 时的兜底：排除自身（距离为 0）后的最近邻。"""
    out = np.empty(query.shape[0], dtype=np.float64)
    for start in range(0, query.shape[0], chunk):
        block = query[start : start + chunk]
        diff = block[:, None, :] - reference[None, :, :]
        sq = np.einsum("ijk,ijk->ij", diff, diff)
        sq[sq < 1e-18] = np.inf
        out[start : start + chunk] = np.sqrt(sq.min(axis=1))
    return out
