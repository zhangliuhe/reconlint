"""点云读写：支持 .ply（ascii / binary）、.csv、.txt、.xyz、.npy。

只依赖 numpy，避免为了读一个文件就装 Open3D。
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

# PLY 类型名 -> numpy dtype
_PLY_DTYPES = {
    "char": "i1",
    "uchar": "u1",
    "int8": "i1",
    "uint8": "u1",
    "short": "i2",
    "ushort": "u2",
    "int16": "i2",
    "uint16": "u2",
    "int": "i4",
    "uint": "u4",
    "int32": "i4",
    "uint32": "u4",
    "float": "f4",
    "float32": "f4",
    "double": "f8",
    "float64": "f8",
}

_TEXT_SUFFIXES = {".csv", ".txt", ".xyz", ".pts"}


def load_points(path: str | Path) -> np.ndarray:
    """读取点云，返回 (N, 3) 的 float64 数组。"""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"文件不存在：{p}")

    suffix = p.suffix.lower()
    if suffix == ".npy":
        points = np.load(p)
    elif suffix == ".ply":
        points = _load_ply(p)
    elif suffix in _TEXT_SUFFIXES:
        points = _load_text(p)
    else:
        raise ValueError(f"不支持的点云格式：{suffix}（支持 .ply/.csv/.txt/.xyz/.npy）")

    points = np.asarray(points, dtype=np.float64)
    if points.ndim != 2 or points.shape[1] < 3:
        raise ValueError(f"点云维度不正确：{points.shape}，需要 (N, 3)")
    points = points[:, :3]

    # 去掉 NaN / Inf，避免后续距离计算污染结果
    finite = np.isfinite(points).all(axis=1)
    if not finite.all():
        points = points[finite]
    if points.shape[0] == 0:
        raise ValueError(f"点云为空：{p}")
    return points


def _load_text(p: Path) -> np.ndarray:
    delimiter = "," if p.suffix.lower() == ".csv" else None
    arr = np.genfromtxt(p, delimiter=delimiter, comments="#")
    if arr.ndim == 1:
        arr = arr.reshape(1, -1)
    # 第一行是表头时，genfromtxt 会给出 nan
    if arr.size and np.isnan(arr[0]).any():
        arr = np.genfromtxt(p, delimiter=delimiter, skip_header=1, comments="#")
        if arr.ndim == 1:
            arr = arr.reshape(1, -1)
    return arr


def _load_ply(p: Path) -> np.ndarray:
    with open(p, "rb") as f:
        header_lines: list[bytes] = []
        while True:
            line = f.readline()
            if not line:
                raise ValueError(f"PLY 头部不完整：{p}")
            header_lines.append(line)
            if line.strip() == b"end_header":
                break

        header = b"".join(header_lines).decode("ascii", errors="replace")
        lines = [ln.strip() for ln in header.splitlines() if ln.strip()]
        if not lines or lines[0] != "ply":
            raise ValueError(f"不是合法的 PLY 文件：{p}")

        fmt: str | None = None
        elements: list[dict] = []
        current: dict | None = None

        for ln in lines[1:]:
            parts = ln.split()
            if not parts:
                continue
            if parts[0] == "format":
                fmt = parts[1]
            elif parts[0] == "element":
                current = {"name": parts[1], "count": int(parts[2]), "props": []}
                elements.append(current)
            elif parts[0] == "property":
                if current is None:
                    raise ValueError(f"PLY 头部格式错误：{p}")
                if parts[1] == "list":
                    current["props"].append(("list", parts[2], parts[3], parts[4]))
                else:
                    # 存成 (kind, name, type)，name 在前，便于后面统一取用
                    current["props"].append(("scalar", parts[2], parts[1]))

        vertex = next((e for e in elements if e["name"] == "vertex"), None)
        if vertex is None:
            raise ValueError(f"PLY 中没有 vertex 元素：{p}")
        if any(prop[0] == "list" for prop in vertex["props"]):
            raise ValueError("暂不支持 vertex 元素包含 list 属性的 PLY")

        names = [prop[1] for prop in vertex["props"]]
        for axis in ("x", "y", "z"):
            if axis not in names:
                raise ValueError(f"PLY 顶点缺少 {axis} 属性：{p}")

        count = int(vertex["count"])
        if fmt == "ascii":
            raw = f.read().decode("ascii", errors="replace")
            values = np.fromstring(raw, sep=" ")
            width = len(vertex["props"])
            values = values[: count * width].reshape(count, width)
            idx = [names.index(axis) for axis in ("x", "y", "z")]
            return values[:, idx]

        if fmt in ("binary_little_endian", "binary_big_endian"):
            endian = "<" if "little" in fmt else ">"
            dtype = np.dtype(
                [(prop[1], endian + _PLY_DTYPES[prop[2]]) for prop in vertex["props"]]
            )
            buf = f.read(count * dtype.itemsize)
            if len(buf) != count * dtype.itemsize:
                raise ValueError(f"PLY 顶点数据不完整：{p}")
            arr = np.frombuffer(buf, dtype=dtype, count=count)
            return np.column_stack([arr["x"], arr["y"], arr["z"]])

        raise ValueError(f"不支持的 PLY 格式：{fmt}")


def save_points(path: str | Path, points: np.ndarray) -> None:
    """把点云写成最简单的 ascii PLY，便于测试和交付。"""
    points = np.asarray(points, dtype=np.float64)
    if points.ndim != 2 or points.shape[1] < 3:
        raise ValueError("points 必须是 (N, 3)")
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write("ply\n")
        f.write("format ascii 1.0\n")
        f.write(f"element vertex {len(points)}\n")
        f.write("property float x\nproperty float y\nproperty float z\n")
        f.write("end_header\n")
        f.writelines(
            f"{x:.6f} {y:.6f} {z:.6f}\n" for x, y, z in points[:, :3]
        )
