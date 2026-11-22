"""精度指标：检查点 RMSE 与点云整体偏差。"""

from __future__ import annotations

import numpy as np

from .distance import nearest_distances


def checkpoint_rmse(measured: np.ndarray, reference: np.ndarray) -> dict:
    """已知一一对应关系的检查点精度。

    参数
    ----
    measured: (N, 3) 重建坐标
    reference: (N, 3) 参考坐标（RTK / 全站仪 / GCP）
    """
    measured = np.asarray(measured, dtype=np.float64)
    reference = np.asarray(reference, dtype=np.float64)
    if measured.shape != reference.shape:
        raise ValueError(f"检查点数量不一致：{measured.shape} vs {reference.shape}")

    errors = np.linalg.norm(measured - reference, axis=1)
    return {
        "count": int(errors.shape[0]),
        "rmse": float(np.sqrt(np.mean(errors**2))),
        "mae": float(np.mean(errors)),
        "p95": float(np.percentile(errors, 95)),
        "max": float(np.max(errors)),
    }


def cloud_accuracy(result: np.ndarray, reference: np.ndarray) -> dict:
    """无对应关系时，用最近邻距离衡量结果点云相对参考点云的偏差。"""
    distances = nearest_distances(result, reference)
    return {
        "count": int(distances.shape[0]),
        "rmse": float(np.sqrt(np.mean(distances**2))),
        "mae": float(np.mean(distances)),
        "p95": float(np.percentile(distances, 95)),
        "max": float(np.max(distances)),
    }
