"""导出辅助：分区统计 CSV 等。"""

from __future__ import annotations

import csv
from pathlib import Path

from .errors import DataError

PARTITION_FIELDS = [
    "ix",
    "iy",
    "result_points",
    "reference_points",
    "rmse",
    "mae",
    "p95",
    "max",
    "completeness",
    "max_gap",
]


def write_partitions_csv(partitions: dict, path: str | Path) -> Path:
    if not partitions or not partitions.get("cells"):
        raise DataError("没有分区结果，无法导出 CSV（请使用 --grid >= 2）")

    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=PARTITION_FIELDS, extrasaction="ignore")
        writer.writeheader()
        for cell in partitions["cells"]:
            writer.writerow(cell)
    return out
