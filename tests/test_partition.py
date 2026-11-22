import json

import numpy as np
import pytest
from click.testing import CliRunner

from reconlint.cli import main
from reconlint.heatmap import heatmap_svg
from reconlint.io import save_points
from reconlint.metrics.distance import nearest_distances
from reconlint.partition import partition_stats


def _grid_cloud(spacing=0.25, size=40):
    coords = np.arange(size) * spacing
    return np.array([[x, y, 0.0] for x in coords for y in coords])


def _cell_case():
    reference = _grid_cloud()
    result = reference.copy()
    # 把左下角第一个 4×4 网格整体抬高 0.3 m，制造“整体达标、局部超限”
    corner = (reference[:, 0] < 2.5) & (reference[:, 1] < 2.5)
    result[corner, 2] += 0.3
    return reference, result


def test_partition_identifies_worst_cell():
    reference, result = _cell_case()
    d = nearest_distances(result, reference)
    g = nearest_distances(reference, result)
    stats = partition_stats(
        result=result,
        reference=reference,
        distances_result=d,
        gaps_reference=g,
        tolerance=0.05,
        grid=4,
        axis="xy",
    )
    assert stats["summary"]["max_cell_rmse"] == pytest.approx(0.3, abs=1e-6)
    worst = stats["worst_rmse"]
    assert worst["ix"] <= 1 and worst["iy"] <= 1
    assert stats["worst_completeness"]["completeness"] < 1.0


def test_partition_zero_grid_rejected():
    reference, result = _cell_case()
    with pytest.raises(ValueError):
        partition_stats(
            result=result,
            reference=reference,
            distances_result=np.zeros(len(result)),
            gaps_reference=np.zeros(len(reference)),
            tolerance=0.05,
            grid=1,
        )


def test_heatmap_svg_contains_cells():
    reference, result = _cell_case()
    d = nearest_distances(result, reference)
    g = nearest_distances(reference, result)
    stats = partition_stats(
        result=result,
        reference=reference,
        distances_result=d,
        gaps_reference=g,
        tolerance=0.05,
        grid=4,
        axis="xy",
    )
    svg = heatmap_svg(stats, metric="rmse", threshold=0.05)
    assert "<svg" in svg
    assert "rect" in svg
    assert "阈值" in svg
    comp = heatmap_svg(stats, metric="completeness")
    assert "完整度" in comp


def _write_pair(tmp_path):
    reference, result = _cell_case()
    save_points(tmp_path / "reference.ply", reference)
    save_points(tmp_path / "result.ply", result)
    return tmp_path / "result.ply", tmp_path / "reference.ply"


def test_audit_reports_partitions(tmp_path):
    result, reference = _write_pair(tmp_path)
    out = tmp_path / "report.html"
    res = CliRunner().invoke(
        main,
        [
            "audit",
            "--result", str(result),
            "--reference", str(reference),
            "--grid", "4",
            "--heatmap-axis", "xy",
            "--max-rmse", "0.1",
            "--min-completeness", "0.9",
            "--out", str(out),
        ],
    )
    assert res.exit_code == 0, res.output
    data = json.loads((tmp_path / "metrics.json").read_text(encoding="utf-8"))
    assert data["partitions"]["grid"] == 4
    assert data["partitions"]["summary"]["max_cell_rmse"] > 0.2
    html = out.read_text(encoding="utf-8")
    assert "分区统计" in html
    assert "误差热力图" in html


def test_audit_grid_zero_disables_partitions(tmp_path):
    result, reference = _write_pair(tmp_path)
    res = CliRunner().invoke(
        main,
        [
            "audit",
            "--result", str(result),
            "--reference", str(reference),
            "--grid", "0",
            "--max-rmse", "0.1",
            "--min-completeness", "0.9",
            "--out", str(tmp_path / "report.html"),
        ],
    )
    assert res.exit_code == 0, res.output
    data = json.loads((tmp_path / "metrics.json").read_text(encoding="utf-8"))
    assert data["partitions"] is None


def test_max_cell_rmse_turns_pass_into_fail(tmp_path):
    result, reference = _write_pair(tmp_path)

    # 先不启用局部阈值：整体应合格
    res = CliRunner().invoke(
        main,
        [
            "audit",
            "--result", str(result),
            "--reference", str(reference),
            "--max-rmse", "0.1",
            "--min-completeness", "0.9",
            "--grid", "4",
            "--out", str(tmp_path / "pass.html"),
        ],
    )
    assert res.exit_code == 0, res.output

    # 再加局部阈值：最差格 0.3 m，应判不合格
    res = CliRunner().invoke(
        main,
        [
            "audit",
            "--result", str(result),
            "--reference", str(reference),
            "--max-rmse", "0.1",
            "--min-completeness", "0.9",
            "--grid", "4",
            "--max-cell-rmse", "0.05",
            "--out", str(tmp_path / "fail.html"),
        ],
    )
    assert res.exit_code == 1, res.output
    assert "不合格" in res.output
