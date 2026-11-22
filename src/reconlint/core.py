"""审计核心流程：输入点云（可选 GCP / 网格），输出结构化结果。"""

from __future__ import annotations

import hashlib
import math
import re
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

from . import __version__
from .constants import VERDICT_FAIL, VERDICT_PASS, VERDICT_REVIEW
from .errors import DataError
from .io import load_gcp_pairs, load_points_with_info
from .metrics.accuracy import checkpoint_rmse, cloud_accuracy
from .metrics.c2m import c2m_stats
from .metrics.completeness import cloud_completeness
from .metrics.distance import nearest_distances, nearest_neighbor_spacing
from .metrics.mesh import mesh_stats
from .models import AuditResult
from .partition import partition_stats
from .references import build_evaluation_basis

EPS = 1e-9


def file_fingerprint(role: str, path: str | Path) -> dict:
    """记录文件名、大小、SHA256（不记录绝对路径，避免泄露内部结构）。"""
    p = Path(path)
    digest = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return {
        "role": role,
        "name": p.name,
        "size": p.stat().st_size,
        "sha256": digest.hexdigest(),
    }


def bbox_overlap_ratio(a: np.ndarray, b: np.ndarray) -> float:
    """两个点云包围盒的 IoU，用于发现坐标系/单位错位。

    对平面/线状点云（某一维 extent 为 0）按非退化维度计算，避免误报 0%。
    """
    a_min, a_max = a.min(axis=0), a.max(axis=0)
    b_min, b_max = b.min(axis=0), b.max(axis=0)
    extent_a = np.maximum(a_max - a_min, 0.0)
    extent_b = np.maximum(b_max - b_min, 0.0)
    active = (extent_a > 0) | (extent_b > 0)

    if not active.any():
        return 1.0 if np.allclose(a_min, b_min) and np.allclose(a_max, b_max) else 0.0

    intersection = np.maximum(0.0, np.minimum(a_max, b_max) - np.maximum(a_min, b_min))
    inter_volume = float(np.prod(intersection[active]))
    a_volume = float(np.prod(extent_a[active]))
    b_volume = float(np.prod(extent_b[active]))
    union = a_volume + b_volume - inter_volume
    if union <= 0:
        return 0.0
    return inter_volume / union


def sanitized_command(paths: dict[str, str | None]) -> str:
    """记录可复现命令，但把绝对路径替换成占位符，避免泄露本地目录。"""
    argv = list(sys.argv)
    if argv:
        argv[0] = Path(argv[0]).name or "reconlint"

    for placeholder, path in paths.items():
        if not path:
            continue
        variants = {str(path), str(Path(path).resolve()), Path(path).name}
        argv = [placeholder if token in variants else token for token in argv]

    # 兜底：任何绝对路径都不进报告（macOS/Linux 以 / 开头，Windows 盘符）
    argv = [
        "<path>"
        if token.startswith("/") or re.match(r"^[A-Za-z]:[\\/]", token)
        else token
        for token in argv
    ]
    return " ".join(argv)


def voxel_downsample(points: np.ndarray, voxel_size: float) -> np.ndarray:
    """体素降采样：每个体素保留一个点。"""
    points = np.asarray(points, dtype=np.float64)
    keys = np.floor(points / voxel_size).astype(np.int64)
    _, indices = np.unique(keys, axis=0, return_index=True)
    return points[indices]


def decide_verdict(
    rmse: float, completeness: float, max_rmse: float, min_completeness: float
) -> str:
    """三档结论；比较时带 EPS，避免 0.05 与 0.05 被判不通过。"""
    accuracy_ok = rmse <= max_rmse + EPS
    completeness_ok = completeness >= min_completeness - EPS
    if accuracy_ok and completeness_ok:
        return VERDICT_PASS
    if rmse > 2 * max_rmse + EPS or completeness < 0.8 * min_completeness - EPS:
        return VERDICT_FAIL
    return VERDICT_REVIEW


def build_warnings(
    *,
    rmse: float,
    completeness: float,
    max_rmse: float,
    min_completeness: float,
    tolerance: float,
    density: dict,
    overlap: float,
    result_points: int,
    reference_points: int,
    gcp: dict | None,
    dropped: dict,
    fingerprints: list[dict],
) -> list[str]:
    warnings: list[str] = []

    for role, count in dropped.items():
        if count:
            warnings.append(f"{role}剔除了 {count} 行无效值（NaN/Inf），报告中的点数已扣除。")

    if result_points < 1000 or reference_points < 1000:
        warnings.append(
            f"点数偏少（结果 {result_points} / 参考 {reference_points}），统计意义有限。"
        )

    ref_spacing = density["reference"]["median"]
    res_spacing = density["result"]["median"]
    if ref_spacing > tolerance:
        warnings.append(
            f"参考点云中位间距 {ref_spacing:.4f} m 大于完整度容差 {tolerance} m，"
            "精度与完整度可能被低估，建议先统一密度或更换参考数据。"
        )
    if res_spacing > tolerance:
        warnings.append(
            f"结果点云中位间距 {res_spacing:.4f} m 大于完整度容差 {tolerance} m，"
            "完整度可能天然偏低，建议降采样参考或使用点云到网格（C2M）评估。"
        )

    if overlap < 0.5:
        warnings.append(
            f"结果与参考的包围盒重叠仅 {overlap * 100:.1f}%，"
            "优先检查坐标系（CRS）、单位（m/mm）和是否做了配准。"
        )

    if len(fingerprints) >= 2 and fingerprints[0]["sha256"] == fingerprints[1]["sha256"]:
        warnings.append("结果与参考文件的 SHA256 相同，本次审计没有比较意义。")

    if gcp is not None and gcp.get("count", 0) < 6:
        warnings.append(
            f"检查点仅 {gcp['count']} 个，少于 6 个时 RMSE 的统计代表性较弱。"
        )

    if rmse > max_rmse + EPS and overlap >= 0.5:
        warnings.append("精度超限且包围盒重叠正常，优先检查空三残差与控制点分布。")
    if completeness < min_completeness - EPS:
        warnings.append("完整度低于阈值，重点检查弱纹理、遮挡与航线覆盖。")

    return warnings


def build_notes(
    *, rmse: float, completeness: float, max_rmse: float, tolerance: float, mesh: dict | None
) -> list[str]:
    notes: list[str] = []
    if rmse > max_rmse + EPS:
        notes.append(
            f"点云 RMSE（{rmse:.4f} m）超过阈值（{max_rmse} m），"
            "优先检查空三残差、控制点精度和坐标系是否一致。"
        )
    if completeness < 1.0 - EPS:
        notes.append(
            f"完整度 {completeness * 100:.1f}%，容差 {tolerance} m。"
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
    max_rmse: float | None = None,
    min_completeness: float = 0.95,
    mesh_path: str | Path | None = None,
    gcp_path: str | Path | None = None,
    crs: str = "未指定",
    units: str = "m",
    voxel_size: float | None = None,
    min_points: int = 100,
    grid: int = 4,
    heatmap_axis: str = "xy",
    max_cell_rmse: float | None = None,
    reference_mesh_path: str | Path | None = None,
    c2m_backend: str = "auto",
    standard: str = "未指定",
    contract_basis: str = "未指定",
    threshold_sources: dict | None = None,
    extra_evidence: list[str] | None = None,
    command_override: str | None = None,
) -> tuple[AuditResult, np.ndarray]:
    if not math.isfinite(tolerance) or tolerance <= 0:
        raise DataError("完整度容差必须是大于 0 的有限数")
    if max_rmse is None:
        max_rmse = tolerance
    if not math.isfinite(max_rmse) or max_rmse <= 0:
        raise DataError("RMSE 阈值必须是大于 0 的有限数")
    if not 0 < min_completeness <= 1:
        raise DataError("完整度下限必须在 (0, 1] 之间")
    if voxel_size is not None and (not math.isfinite(voxel_size) or voxel_size <= 0):
        raise DataError("voxel_size 必须是大于 0 的有限数")
    if min_points < 3:
        raise DataError("min_points 不能小于 3")
    if grid < 0:
        raise DataError("grid 不能为负数")
    if grid == 1:
        raise DataError("grid 不能为 1（请用 0 关闭，或 >=2 启用分区）")
    if max_cell_rmse is not None and (
        not math.isfinite(max_cell_rmse) or max_cell_rmse <= 0
    ):
        raise DataError("max_cell_rmse 必须是大于 0 的有限数")
    if max_cell_rmse is not None and grid < 2:
        raise DataError("max_cell_rmse 需要 grid >= 2（先用 --grid 启用分区）")
    if c2m_backend not in {"auto", "open3d", "trimesh", "numpy"}:
        raise DataError(f"不支持的 C2M 后端：{c2m_backend}")

    result_raw, result_info = load_points_with_info(result_path)
    reference_raw, reference_info = load_points_with_info(reference_path)

    if result_raw.shape[0] < min_points:
        raise DataError(
            f"结果点云只有 {result_raw.shape[0]} 个点，低于最小点数 {min_points}"
        )
    if reference_raw.shape[0] < min_points:
        raise DataError(
            f"参考点云只有 {reference_raw.shape[0]} 个点，低于最小点数 {min_points}"
        )

    result = result_raw
    reference = reference_raw
    if voxel_size:
        result = voxel_downsample(result, voxel_size)
        reference = voxel_downsample(reference, voxel_size)
        if result.shape[0] < min_points or reference.shape[0] < min_points:
            raise DataError(
                f"体素降采样后点数低于 min_points={min_points}"
                f"（结果 {result.shape[0]} / 参考 {reference.shape[0]}），"
                "请调小 --voxel-size 或 --min-points"
            )

    accuracy = cloud_accuracy(result, reference)
    gaps_reference = nearest_distances(reference, result)
    completeness = cloud_completeness(
        result, reference, tolerance, gaps=gaps_reference
    )
    distances = nearest_distances(result, reference)
    overlap = bbox_overlap_ratio(result, reference)
    density = {
        "result": nearest_neighbor_spacing(result),
        "reference": nearest_neighbor_spacing(reference),
        "overlap": overlap,
    }

    partitions = None
    if grid >= 2:
        partitions = partition_stats(
            result=result,
            reference=reference,
            distances_result=distances,
            gaps_reference=gaps_reference,
            tolerance=tolerance,
            grid=grid,
            axis=heatmap_axis,
        )

    gcp = None
    if gcp_path:
        pairs = load_gcp_pairs(gcp_path)
        gcp = checkpoint_rmse(pairs[:, :3], pairs[:, 3:6])

    c2m = None
    if reference_mesh_path:
        c2m = c2m_stats(result, reference_mesh_path, c2m_backend)

    mesh = mesh_stats(mesh_path) if mesh_path else None

    fingerprints = [
        file_fingerprint("重建结果", result_path),
        file_fingerprint("参考点云", reference_path),
    ]
    if mesh_path:
        fingerprints.append(file_fingerprint("网格", mesh_path))
    if gcp_path:
        fingerprints.append(file_fingerprint("检查点", gcp_path))
    if reference_mesh_path:
        fingerprints.append(file_fingerprint("参考网格", reference_mesh_path))

    dropped = {
        "结果点云": result_info["dropped_rows"],
        "参考点云": reference_info["dropped_rows"],
    }

    effective_rmse = max(accuracy["rmse"], gcp["rmse"]) if gcp else accuracy["rmse"]
    if c2m:
        effective_rmse = max(effective_rmse, c2m["rmse"])
    if (
        partitions
        and max_cell_rmse is not None
        and partitions["summary"]["max_cell_rmse"] is not None
    ):
        effective_rmse = max(effective_rmse, partitions["summary"]["max_cell_rmse"])
    verdict = decide_verdict(
        effective_rmse, completeness["completeness"], max_rmse, min_completeness
    )

    effective_components = {"point_cloud_rmse": float(accuracy["rmse"])}
    if gcp:
        effective_components["checkpoint_rmse"] = float(gcp["rmse"])
    if c2m:
        effective_components["c2m_rmse"] = float(c2m["rmse"])
    if (
        partitions
        and max_cell_rmse is not None
        and partitions["summary"]["max_cell_rmse"] is not None
    ):
        effective_components["max_cell_rmse"] = float(
            partitions["summary"]["max_cell_rmse"]
        )

    sampling = "全量点云（未抽样）"
    if voxel_size:
        sampling = f"体素降采样 {voxel_size} m"
    if grid >= 2:
        sampling += f"；分区 {grid}×{grid}（{heatmap_axis.upper()}）"

    sources = threshold_sources or {
        "tolerance": "工程默认",
        "max_rmse": "工程默认",
        "min_completeness": "工程默认",
        "max_cell_rmse": "未启用" if max_cell_rmse is None else "工程默认",
    }
    custom_basis = standard != "未指定" or contract_basis != "未指定"
    if custom_basis:
        disclaimer = (
            "本报告按上述标准/合同约定的阈值判定；标准条款的适用性、版本与取值"
            "由委托方确认。指标依赖参考数据的精度与完整性，参考数据本身有误差时"
            "结论应谨慎使用。"
        )
    else:
        disclaimer = (
            "本报告使用工程默认阈值，仅用于内部质量自检，不构成法定测绘成果验收。"
            "正式验收请提供合同或标准条款，并据此设置 RMSE 阈值与完整度下限。"
            "指标依赖参考数据的精度与完整性。"
        )

    basis = {
        "standard": standard,
        "contract": contract_basis,
        "threshold_source": (
            "项目指定"
            if custom_basis or any(value == "项目指定" for value in sources.values())
            else "工程默认"
        ),
        "threshold_sources": sources,
        "rule": (
            "合格：有效 RMSE ≤ RMSE 阈值 且 完整度 ≥ 完整度下限；"
            "不合格：有效 RMSE > 2×RMSE 阈值 或 完整度 < 0.8×完整度下限；"
            "其余：需复核。有效 RMSE 取点云、检查点（如有）、C2M（如有）、"
            "最差格（如启用）中的最大值。"
        ),
        "effective_rmse": float(effective_rmse),
        "effective_components": effective_components,
        "sampling": sampling,
        "disclaimer": disclaimer,
    }

    evaluation_basis = build_evaluation_basis(
        has_gcp=gcp is not None,
        has_c2m=c2m is not None,
        has_mesh=bool(mesh and mesh.get("available")),
        has_partitions=partitions is not None,
        extra=list(extra_evidence or []),
    )
    warnings = build_warnings(
        rmse=accuracy["rmse"],
        completeness=completeness["completeness"],
        max_rmse=max_rmse,
        min_completeness=min_completeness,
        tolerance=tolerance,
        density=density,
        overlap=overlap,
        result_points=int(result.shape[0]),
        reference_points=int(reference.shape[0]),
        gcp=gcp,
        dropped=dropped,
        fingerprints=fingerprints,
    )
    if gcp and gcp["rmse"] > max_rmse + EPS:
        warnings.append(
            f"检查点 RMSE {gcp['rmse']:.4f} m 超过阈值 {max_rmse} m，"
            "这通常是最接近测绘验收口径的指标，需优先处理。"
        )
    if c2m and c2m["rmse"] > max_rmse + EPS:
        warnings.append(
            f"C2M RMSE {c2m['rmse']:.4f} m 超过阈值 {max_rmse} m，"
            "说明结果点偏离参考表面，优先检查配准、尺度与网格质量。"
        )
    if c2m and c2m.get("backend") == "numpy":
        warnings.append(
            "C2M 使用纯 numpy 兜底，仅适合小型网格；生产环境建议安装 open3d 或 trimesh。"
        )
    if mesh and not mesh.get("available"):
        warnings.append(f"已传入网格，但网格指标未启用：{mesh.get('reason', '未知原因')}")
    if partitions:
        worst = partitions["worst_rmse"]
        if worst and worst["rmse"] > 2 * max_rmse + EPS:
            warnings.append(
                f"局部最差格 ({worst['ix']},{worst['iy']}) 的 RMSE "
                f"{worst['rmse']:.4f} m 超过全局阈值 {max_rmse} m 的 2 倍，"
                "全局指标可能掩盖了局部问题。"
            )
        if (
            max_cell_rmse is not None
            and partitions["summary"]["max_cell_rmse"] is not None
            and partitions["summary"]["max_cell_rmse"] > max_cell_rmse + EPS
        ):
            warnings.append(
                f"最差格 RMSE {partitions['summary']['max_cell_rmse']:.4f} m "
                f"超过局部阈值 {max_cell_rmse} m。"
            )

    notes = build_notes(
        rmse=accuracy["rmse"],
        completeness=completeness["completeness"],
        max_rmse=max_rmse,
        tolerance=tolerance,
        mesh=mesh,
    )
    if gcp and gcp["rmse"] > max_rmse + EPS:
        notes.append(
            "检查点超限但点云 RMSE 可能正常，说明误差集中在控制点附近；"
            "优先复核控制点坐标、分布与空三平差。"
        )
    if c2m and c2m["rmse"] > max_rmse + EPS:
        notes.append(
            "C2M 超限说明结果点偏离参考表面；若 C2C 正常而 C2M 超限，"
            "优先检查参考网格与点云是否在同一坐标系、同一尺度。"
        )
    if partitions and partitions["worst_rmse"] and partitions["worst_rmse"]["rmse"] > max_rmse + EPS:
        notes.append(
            "建议查看“分区统计”和“误差热力图”，优先处理最差格；"
            "局部超限通常指向航线断裂、弱纹理区或控制点分布不均。"
        )

    metadata = {
        "tool": "reconlint",
        "version": __version__,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "command": command_override
        or sanitized_command(
            {
                "<result>": str(result_path),
                "<reference>": str(reference_path),
                "<gcp>": str(gcp_path) if gcp_path else None,
                "<mesh>": str(mesh_path) if mesh_path else None,
                "<reference-mesh>": (
                    str(reference_mesh_path) if reference_mesh_path else None
                ),
            }
        ),
        "crs": crs,
        "units": units,
        "voxel_size": voxel_size,
        "min_points": min_points,
        "grid": grid,
        "heatmap_axis": heatmap_axis,
        "max_cell_rmse": max_cell_rmse,
        "c2m_backend": c2m_backend,
    }

    audit = AuditResult(
        verdict=verdict,
        max_rmse=max_rmse,
        min_completeness=min_completeness,
        tolerance=tolerance,
        accuracy=accuracy,
        completeness=completeness,
        density=density,
        gcp=gcp,
        c2m=c2m,
        mesh=mesh,
        partitions=partitions,
        files=fingerprints,
        metadata=metadata,
        point_counts={
            "result": int(result.shape[0]),
            "reference": int(reference.shape[0]),
            "gcp": int(gcp["count"]) if gcp else 0,
        },
        basis=basis,
        evaluation_basis=evaluation_basis,
        warnings=warnings,
        notes=notes,
    )
    return audit, distances
