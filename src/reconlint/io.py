"""点云读写：支持 .ply（ascii / binary）、.csv、.txt、.xyz、.pts、.npy、.las/.laz。

设计原则：
1. 核心格式只依赖 numpy，不为读一个文件装 Open3D。
2. 所有“脏数据”都要可解释：剔除了多少行、为什么。
3. LAS/LAZ 走可选依赖 laspy，缺失时给出明确安装提示。
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from .errors import DataError, DependencyError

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
_LAS_SUFFIXES = {".las", ".laz"}


def load_points(path: str | Path) -> np.ndarray:
    """读取点云，返回 (N, 3) 的 float64 数组。"""
    points, _ = load_points_with_info(path)
    return points


def load_points_with_info(path: str | Path) -> tuple[np.ndarray, dict]:
    """读取点云，并返回清洗信息（原始行数、剔除行数、格式）。"""
    p = Path(path)
    if not p.exists():
        raise DataError(f"文件不存在：{p}")

    suffix = p.suffix.lower()
    if suffix == ".npy":
        points = np.load(p)
        raw_rows = len(points)
    elif suffix == ".ply":
        points = _load_ply(p)
        raw_rows = len(points)
    elif suffix in _TEXT_SUFFIXES:
        points, raw_rows = _load_text(p)
    elif suffix in _LAS_SUFFIXES:
        points = _load_las(p)
        raw_rows = len(points)
    else:
        raise DataError(
            f"不支持的点云格式：{suffix or '无扩展名'}"
            "（支持 .ply/.csv/.txt/.xyz/.pts/.npy/.las/.laz）"
        )

    points = np.asarray(points, dtype=np.float64)
    if points.ndim != 2 or points.shape[1] < 3:
        raise DataError(f"点云维度不正确：{points.shape}，需要 (N, 3)")
    points = points[:, :3]

    finite = np.isfinite(points).all(axis=1)
    dropped = int((~finite).sum())
    if dropped:
        points = points[finite]
    if points.shape[0] == 0:
        raise DataError(f"点云为空或全部为无效值（NaN/Inf）：{p.name}")

    return points, {
        "format": suffix.lstrip("."),
        "raw_rows": int(raw_rows),
        "dropped_rows": dropped,
    }


def load_gcp_pairs(path: str | Path) -> np.ndarray:
    """读取检查点 CSV，返回 (N, 6)：mx,my,mz,rx,ry,rz。

    支持表头、逗号/分号/空白分隔、注释行。
    任一行列数不足或含 NaN/Inf，都会带行号报错。
    """
    p = Path(path)
    if not p.exists():
        raise DataError(f"检查点文件不存在：{p}")

    text = p.read_text(encoding="utf-8-sig", errors="ignore")
    rows: list[list[float]] = []
    header_skipped = False

    for lineno, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        parts = [part.strip() for part in s.replace(";", ",").split(",")]
        parts = [part for part in parts if part]
        if len(parts) < 6:
            parts = s.split()
        if len(parts) < 6:
            if not rows and not header_skipped:
                header_skipped = True
                continue
            raise DataError(f"检查点第 {lineno} 行不足 6 列（需要 mx,my,mz,rx,ry,rz）")

        try:
            values = [float(part) for part in parts[:6]]
        except ValueError as exc:
            if not rows and not header_skipped:
                header_skipped = True
                continue
            raise DataError(f"检查点第 {lineno} 行含非数值：{exc}") from exc

        if not all(np.isfinite(values)):
            raise DataError(f"检查点第 {lineno} 行含 NaN/Inf，请先清理")

        rows.append(values)

    if not rows:
        raise DataError(f"没有解析到有效检查点：{p.name}")

    return np.asarray(rows, dtype=np.float64)


def _load_text(p: Path) -> tuple[np.ndarray, int]:
    suffix = p.suffix.lower()
    delimiter = "," if suffix == ".csv" else None
    skip = 0

    # Leica PTS 首行是点数
    if suffix == ".pts":
        first = _first_content_line(p, 0)
        if first is not None:
            tokens = first.split()
            if len(tokens) == 1 and tokens[0].isdigit():
                skip = 1

    if _looks_like_header(p, delimiter, skip):
        skip += 1

    try:
        arr = np.genfromtxt(
            p,
            delimiter=delimiter,
            skip_header=skip,
            comments="#",
            dtype=float,
        )
    except Exception as exc:
        raise DataError(f"无法解析文本点云 {p.name}：{exc}") from exc

    if arr.size == 0:
        raise DataError(f"文件为空或没有数据行：{p.name}")
    if arr.ndim == 1:
        arr = arr.reshape(1, -1)
    return arr, int(arr.shape[0])


def _first_content_line(p: Path, skip: int) -> str | None:
    with open(p, encoding="utf-8-sig", errors="ignore") as f:
        for index, line in enumerate(f):
            if index < skip:
                continue
            s = line.strip()
            if s and not s.startswith("#"):
                return s
    return None


def _looks_like_header(p: Path, delimiter: str | None, skip: int) -> bool:
    line = _first_content_line(p, skip)
    if line is None:
        return False
    parts = [part.strip() for part in line.split(delimiter)] if delimiter else line.split()
    parts = [part for part in parts if part]
    if not parts:
        return False
    for part in parts:
        try:
            float(part)
        except ValueError:
            return True
    return False


def _load_las(p: Path) -> np.ndarray:
    try:
        import laspy
    except ImportError as exc:
        raise DependencyError(
            "读取 LAS/LAZ 需要 laspy，请执行：pip install 'reconlint[las]'"
        ) from exc

    try:
        las = laspy.read(str(p))
    except Exception as exc:
        raise DataError(f"无法读取 LAS/LAZ：{p.name}（{exc}）") from exc
    return np.column_stack(
        [np.asarray(las.x), np.asarray(las.y), np.asarray(las.z)]
    )


def _load_ply(p: Path) -> np.ndarray:
    with open(p, "rb") as f:
        header_lines: list[bytes] = []
        while True:
            line = f.readline()
            if not line:
                raise DataError(f"PLY 头部不完整：{p.name}")
            header_lines.append(line)
            if line.strip() == b"end_header":
                break

        header = b"".join(header_lines).decode("ascii", errors="replace")
        lines = [ln.strip() for ln in header.splitlines() if ln.strip()]
        if not lines or lines[0] != "ply":
            raise DataError(f"不是合法的 PLY 文件：{p.name}")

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
                    raise DataError(f"PLY 头部格式错误：{p.name}")
                if parts[1] == "list":
                    current["props"].append(("list", parts[2], parts[3], parts[4]))
                else:
                    # 存成 (kind, name, type)
                    current["props"].append(("scalar", parts[2], parts[1]))

        vertex = next((e for e in elements if e["name"] == "vertex"), None)
        if vertex is None:
            raise DataError(f"PLY 中没有 vertex 元素：{p.name}")
        if any(prop[0] == "list" for prop in vertex["props"]):
            raise DataError("暂不支持 vertex 元素包含 list 属性的 PLY")

        names = [prop[1] for prop in vertex["props"]]
        for axis in ("x", "y", "z"):
            if axis not in names:
                raise DataError(f"PLY 顶点缺少 {axis} 属性：{p.name}")

        count = int(vertex["count"])
        if count <= 0:
            raise DataError(f"PLY 顶点数为 0：{p.name}")

        if fmt == "ascii":
            raw = f.read().decode("ascii", errors="replace")
            values = np.fromstring(raw, sep=" ")
            width = len(vertex["props"])
            if values.size < count * width:
                raise DataError(f"PLY 顶点数据不完整：{p.name}")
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
                raise DataError(f"PLY 顶点数据不完整：{p.name}")
            arr = np.frombuffer(buf, dtype=dtype, count=count)
            return np.column_stack([arr["x"], arr["y"], arr["z"]])

        raise DataError(f"不支持的 PLY 格式：{fmt}")


def save_points(path: str | Path, points: np.ndarray) -> None:
    """把点云写成最简单的 ascii PLY，便于测试和交付。"""
    points = np.asarray(points, dtype=np.float64)
    if points.ndim != 2 or points.shape[1] < 3:
        raise DataError("points 必须是 (N, 3)")
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write("ply\n")
        f.write("format ascii 1.0\n")
        f.write(f"element vertex {len(points)}\n")
        f.write("property float x\nproperty float y\nproperty float z\n")
        f.write("end_header\n")
        f.writelines(f"{x:.6f} {y:.6f} {z:.6f}\n" for x, y, z in points[:, :3])
