"""数据模型：让报告和闸门都消费同一份结构化结果。"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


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
    tolerance: float
    accuracy: dict[str, Any]
    completeness: dict[str, Any]
    mesh: dict[str, Any] | None = None
    texture: dict[str, Any] | None = None
    files: dict[str, str] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @property
    def metrics(self) -> list[Metric]:
        """把结果摊平成报告用的指标列表。"""
        rows: list[Metric] = [
            Metric(
                name="点云 RMSE",
                value=round(self.accuracy["rmse"], 4),
                unit="m",
                threshold=self.tolerance,
                passed=self.accuracy["rmse"] <= self.tolerance,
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
                name="完整度",
                value=round(self.completeness["completeness"] * 100, 2),
                unit="%",
                threshold=95.0,
                passed=self.completeness["completeness"] >= 0.95,
            ),
            Metric(
                name="最大空洞",
                value=round(self.completeness["max_gap"], 4),
                unit="m",
            ),
        ]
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
