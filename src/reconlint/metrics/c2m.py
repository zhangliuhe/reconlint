"""C2M（点云到网格）精度：衡量结果点云到参考表面的距离。

后端优先级：
1. open3d（推荐，快）
2. trimesh（如已安装 [mesh]）
3. 纯 numpy + OBJ 解析（小网格兜底，便于零依赖测试）

客户按需安装：
    pip install -e ".[c2m]"     # open3d
    pip install -e ".[mesh]"    # trimesh
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from ..errors import DataError, DependencyError

_MAX_NAIVE_PAIRS = 5_000_000


def c2m_stats(
    points: np.ndarray,
    mesh_path: str | Path,
    backend: str = "auto",
) -> dict:
    """计算 C2M 距离，返回 RMSE / MAE / P95 / Max。"""
    distances, used_backend = c2m_distances(points, mesh_path, backend)
    return {
        "backend": used_backend,
        "count": int(distances.shape[0]),
        "rmse": float(np.sqrt(np.mean(distances**2))),
        "mae": float(np.mean(distances)),
        "p95": float(np.percentile(distances, 95)),
        "max": float(np.max(distances)),
    }


def c2m_distances(
    points: np.ndarray,
    mesh_path: str | Path,
    backend: str = "auto",
) -> tuple[np.ndarray, str]:
    points = np.asarray(points, dtype=np.float64)
    if points.ndim != 2 or points.shape[1] < 3:
        raise DataError("C2M 输入点云必须是 (N, 3)")
    points = points[:, :3]
    if backend not in {"auto", "open3d", "trimesh", "numpy"}:
        raise DataError(f"不支持的 C2M 后端：{backend}")

    if backend in {"auto", "open3d"}:
        try:
            return _distances_open3d(points, mesh_path), "open3d"
        except ImportError as exc:
            if backend == "open3d":
                raise DependencyError(
                    "C2M 需要 open3d，请执行：pip install 'reconlint[c2m]'"
                ) from exc
        except Exception as exc:
            if backend == "open3d":
                raise DataError(f"Open3D C2M 失败：{exc}") from exc

    if backend in {"auto", "trimesh"}:
        try:
            return _distances_trimesh(points, mesh_path), "trimesh"
        except ImportError as exc:
            if backend == "trimesh":
                raise DependencyError(
                    "C2M 需要 trimesh，请执行：pip install 'reconlint[mesh]'"
                ) from exc
        except Exception as exc:
            if backend == "trimesh":
                raise DataError(f"trimesh C2M 失败：{exc}") from exc

    # 零依赖兜底：只支持 OBJ，且限制规模
    try:
        triangles = load_obj_triangles(mesh_path)
    except Exception as exc:
        raise DependencyError(
            "C2M 需要 open3d 或 trimesh（pip install 'reconlint[c2m]'）；"
            "零依赖兜底只支持小型 OBJ 网格"
        ) from exc

    if points.shape[0] * triangles.shape[0] > _MAX_NAIVE_PAIRS:
        raise DependencyError(
            "点或三角形太多，纯 numpy 兜底太慢；请安装 open3d 或 trimesh"
        )
    return _point_triangle_distances(points, triangles), "numpy"


def _distances_open3d(points: np.ndarray, mesh_path: str | Path) -> np.ndarray:
    import open3d as o3d

    mesh = o3d.io.read_triangle_mesh(str(mesh_path))
    if mesh.is_empty():
        raise DataError(f"网格为空或无法读取：{mesh_path}")

    scene = o3d.t.geometry.RaycastingScene()
    scene.add_triangles(o3d.t.geometry.TriangleMesh.from_legacy(mesh))
    query = o3d.core.Tensor(points.astype(np.float32))
    distances = scene.compute_distance(query).numpy()
    return np.asarray(distances, dtype=np.float64)


def _distances_trimesh(points: np.ndarray, mesh_path: str | Path) -> np.ndarray:
    import trimesh

    mesh = trimesh.load(str(mesh_path), force="mesh")
    if getattr(mesh, "is_empty", False) or len(mesh.faces) == 0:
        raise DataError(f"网格为空或无法读取：{mesh_path}")
    _, distances, _ = trimesh.proximity.closest_point(mesh, points)
    return np.asarray(distances, dtype=np.float64)


def load_obj_triangles(path: str | Path) -> np.ndarray:
    """解析 OBJ 的顶点与三角面，返回 (T, 3, 3)。"""
    p = Path(path)
    if p.suffix.lower() != ".obj":
        raise DataError("零依赖 C2M 兜底只支持 .obj")
    if not p.exists():
        raise DataError(f"网格不存在：{p}")

    vertices: list[list[float]] = []
    faces: list[list[int]] = []
    for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if parts[0] == "v" and len(parts) >= 4:
            vertices.append([float(parts[1]), float(parts[2]), float(parts[3])])
        elif parts[0] == "f" and len(parts) >= 4:
            indices: list[int] = []
            for token in parts[1:]:
                index = int(token.split("/")[0])
                indices.append(index - 1 if index > 0 else len(vertices) + index)
            for k in range(1, len(indices) - 1):
                faces.append([indices[0], indices[k], indices[k + 1]])

    if not vertices or not faces:
        raise DataError(f"OBJ 中没有有效顶点或面：{p}")
    vertex_array = np.asarray(vertices, dtype=np.float64)
    face_array = np.asarray(faces, dtype=np.int64)
    if face_array.max() >= len(vertex_array):
        raise DataError(f"OBJ 面索引越界：{p}")
    return vertex_array[face_array]


def _closest_on_triangles(
    point: np.ndarray, a: np.ndarray, b: np.ndarray, c: np.ndarray
) -> np.ndarray:
    """单点到一组三角形的最近点（向量化 across triangles）。

    算法来自 Ericson, Real-Time Collision Detection 的点-三角形最近点。
    """
    ab = b - a
    ac = c - a
    ap = point - a

    d1 = np.einsum("ij,ij->i", ab, ap)
    d2 = np.einsum("ij,ij->i", ac, ap)

    bp = point - b
    d3 = np.einsum("ij,ij->i", ab, bp)
    d4 = np.einsum("ij,ij->i", ac, bp)

    cp = point - c
    d5 = np.einsum("ij,ij->i", ab, cp)
    d6 = np.einsum("ij,ij->i", ac, cp)

    vc = d1 * d4 - d3 * d2
    vb = d5 * d2 - d1 * d6
    va = d3 * d6 - d5 * d4

    denom = va + vb + vc
    denom = np.where(np.abs(denom) < 1e-20, 1e-20, denom)
    v = vb / denom
    w = vc / denom
    closest = a + ab * v[:, None] + ac * w[:, None]

    # 顶点 A
    mask = (d1 <= 0) & (d2 <= 0)
    closest[mask] = a[mask]

    # 顶点 B
    mask = (d3 >= 0) & (d4 <= d3)
    closest[mask] = b[mask]

    # 边 AB
    mask = (vc <= 0) & (d1 >= 0) & (d3 <= 0)
    denom_ab = np.where((d1 - d3) == 0, 1e-20, d1 - d3)
    t_ab = np.where(mask, d1 / denom_ab, 0.0)
    closest[mask] = (a + ab * t_ab[:, None])[mask]

    # 顶点 C
    mask = (d6 >= 0) & (d5 <= d6)
    closest[mask] = c[mask]

    # 边 AC
    mask = (vb <= 0) & (d2 >= 0) & (d6 <= 0)
    denom_ac = np.where((d2 - d6) == 0, 1e-20, d2 - d6)
    t_ac = np.where(mask, d2 / denom_ac, 0.0)
    closest[mask] = (a + ac * t_ac[:, None])[mask]

    # 边 BC
    mask = (va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0)
    denom_bc = np.where(((d4 - d3) + (d5 - d6)) == 0, 1e-20, (d4 - d3) + (d5 - d6))
    t_bc = np.where(mask, (d4 - d3) / denom_bc, 0.0)
    closest[mask] = (b + (c - b) * t_bc[:, None])[mask]

    return closest


def _point_triangle_distances(points: np.ndarray, triangles: np.ndarray) -> np.ndarray:
    out = np.empty(points.shape[0], dtype=np.float64)
    a, b, c = triangles[:, 0], triangles[:, 1], triangles[:, 2]
    for index, point in enumerate(points):
        closest = _closest_on_triangles(point, a, b, c)
        out[index] = float(np.linalg.norm(closest - point, axis=1).min())
    return out
