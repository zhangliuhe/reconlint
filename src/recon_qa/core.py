"""审计核心流程：输入两个点云，输出结构化结果。"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from .io import load_points
from .metrics.accuracy import cloud_accuracy
from .metrics.completeness import cloud_completeness
from .metrics.distance import nearest_distances
from .metrics.mesh import mesh_stats
from .models import AuditResult


def decide_verdict(rmse: float, completeness: float, tolerance: float) -> str:
    """按“精度 + 完整度”给出三档结论。"""
    accuracy_ok = rmse <= tolerance
    completeness_ok = completeness >= 0.95
    if accuracy_ok and completeness_ok:
        return "合格"
    if rmse > 2 * tolerance or completeness < 0.80:
        return "不合格"
    return "需复核"


def build_notes(
    *,
    rmse: float,
    completeness: float,
    tolerance: float,
    mesh: dict | None,
) -> list[str]:
    notes: list[str] = []
    if rmse > tolerance:
        notes.append(
            f"点云 RMSE（{rmse:.4f} m）超过容差（{tolerance} m），"
            "优先检查空三残差、控制点精度和坐标系是否一致。"
        )
    if completeness < 0.95:
        notes.append(
            f"完整度 {completeness * 100:.1f}% 低于 95%，"
            "重点检查弱纹理区、遮挡区、水面与反光面的影像覆盖和重叠度。"
        )
    if mesh and mesh.get("available"):
        if not mesh.get("watertight"):
            notes.append("网格非封闭，若下游需要体积/打印/仿真，建议先做补洞与流形修复。")
        if mesh.get("components", 1) > 1:
            notes.append(f"网格存在 {mesh['components']} 个连通分量，检查是否有漂浮碎片。")
    if not notes:
        notes.append("本次抽检未发现显著问题；建议保留脚本与参数，作为后续版本的回归基线。")
    return notes


def run_audit(
    *,
    result_path: str | Path,
    reference_path: str | Path,
    tolerance: float,
    mesh_path: str | Path | None = None,
) -> tuple[AuditResult, np.ndarray]:
    if tolerance <= 0:
        raise ValueError("tolerance 必须大于 0")

    result = load_points(result_path)
    reference = load_points(reference_path)

    accuracy = cloud_accuracy(result, reference)
    completeness = cloud_completeness(result, reference, tolerance)
    distances = nearest_distances(result, reference)
    mesh = mesh_stats(mesh_path) if mesh_path else None

    verdict = decide_verdict(accuracy["rmse"], completeness["completeness"], tolerance)
    notes = build_notes(
        rmse=accuracy["rmse"],
        completeness=completeness["completeness"],
        tolerance=tolerance,
        mesh=mesh,
    )

    audit = AuditResult(
        verdict=verdict,
        tolerance=tolerance,
        accuracy=accuracy,
        completeness=completeness,
        mesh=mesh,
        files={
            "重建结果": str(result_path),
            "参考点云": str(reference_path),
            **({"网格": str(mesh_path)} if mesh_path else {}),
        },
        notes=notes,
    )
    return audit, distances
