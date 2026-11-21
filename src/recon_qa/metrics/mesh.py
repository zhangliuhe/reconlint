"""网格指标：可选依赖 trimesh，未安装时优雅降级。"""

from __future__ import annotations

from pathlib import Path


def mesh_stats(path: str | Path) -> dict:
    """读取网格并返回拓扑/规模指标。

    未安装 trimesh 时返回 available=False，不抛异常，方便轻量安装。
    """
    try:
        import trimesh
    except ImportError:
        return {
            "available": False,
            "reason": "未安装 trimesh，执行 pip install 'recon-qa[mesh]' 后可用",
        }

    mesh = trimesh.load(str(path), force="mesh")
    components = mesh.split(only_watertight=False)
    return {
        "available": True,
        "vertices": int(len(mesh.vertices)),
        "faces": int(len(mesh.faces)),
        "watertight": bool(mesh.is_watertight),
        "euler_number": int(mesh.euler_number),
        "components": int(len(components)),
        "area": float(mesh.area),
        "volume": float(mesh.volume) if mesh.is_watertight else None,
        "bounds": mesh.bounds.tolist(),
    }
