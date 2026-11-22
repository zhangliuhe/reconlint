"""数据模型：让报告、JSON 和闸门消费同一份结构化结果。"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from .constants import SCHEMA_VERSION

EPS = 1e-9


@dataclass
class Metric:
    """单个质量指标。"""

    name: str
    value: float | int | bool | None
    unit: str = ""
    threshold: float | None = None
    passed: bool | None = None
    detail: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AuditResult:
    """一次审计的完整结果。"""

    verdict: str
    max_rmse: float
    min_completeness: float
    tolerance: float
    accuracy: dict[str, Any]
    completeness: dict[str, Any]
    density: dict[str, Any]
    gcp: dict[str, Any] | None = None
    c2m: dict[str, Any] | None = None
    mesh: dict[str, Any] | None = None
    texture: dict[str, Any] | None = None
    partitions: dict[str, Any] | None = None
    files: list[dict[str, Any]] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    point_counts: dict[str, Any] = field(default_factory=dict)
    basis: dict[str, Any] = field(default_factory=dict)
    evaluation_basis: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {"schema_version": SCHEMA_VERSION, **asdict(self)}

    @property
    def metrics(self) -> list[Metric]:
        """把结果摊平成报告用的指标列表。"""
        rows: list[Metric] = [
            Metric(
                name="点云 RMSE",
                value=round(self.accuracy["rmse"], 4),
                unit="m",
                threshold=self.max_rmse,
                passed=self.accuracy["rmse"] <= self.max_rmse + EPS,
            ),
            Metric(
                name="点云 MAE",
                value=round(self.accuracy["mae"], 4),
                unit="m",
            ),
            Metric(
                name="距离 P95",
                value=round(self.accuracy["p95"], 4),
                unit="m",
            ),
            Metric(
                name="最大偏差",
                value=round(self.accuracy["max"], 4),
                unit="m",
            ),
            Metric(
                name="完整度",
                value=round(self.completeness["completeness"] * 100, 2),
                unit="%",
                threshold=round(self.min_completeness * 100, 2),
                passed=self.completeness["completeness"] >= self.min_completeness - EPS,
            ),
            Metric(
                name="最大未覆盖距离",
                value=round(self.completeness["max_gap"], 4),
                unit="m",
            ),
        ]
        if self.gcp:
            rows.append(
                Metric(
                    name="检查点 RMSE",
                    value=round(self.gcp["rmse"], 4),
                    unit="m",
                    threshold=self.max_rmse,
                    passed=self.gcp["rmse"] <= self.max_rmse + EPS,
                )
            )
        if self.c2m:
            rows.extend(
                [
                    Metric(
                        name="C2M RMSE",
                        value=round(self.c2m["rmse"], 4),
                        unit="m",
                        threshold=self.max_rmse,
                        passed=self.c2m["rmse"] <= self.max_rmse + EPS,
                    ),
                    Metric(
                        name="C2M P95",
                        value=round(self.c2m["p95"], 4),
                        unit="m",
                    ),
                ]
            )
        if self.mesh and self.mesh.get("available"):
            rows.extend(
                [
                    Metric(name="三角面数", value=self.mesh["faces"], unit="个"),
                    Metric(name="顶点数", value=self.mesh["vertices"], unit="个"),
                    Metric(
                        name="封闭性",
                        value=self.mesh["watertight"],
                        passed=self.mesh["watertight"],
                    ),
                    Metric(name="连通分量", value=self.mesh["components"], unit="个"),
                ]
            )
        return rows
