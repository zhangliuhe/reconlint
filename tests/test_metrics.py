import numpy as np
import pytest

from reconlint.core import bbox_overlap_ratio, decide_verdict, voxel_downsample
from reconlint.metrics.accuracy import checkpoint_rmse, cloud_accuracy
from reconlint.metrics.completeness import cloud_completeness
from reconlint.metrics.distance import nearest_distances, nearest_neighbor_spacing


def test_nearest_distances_known():
    reference = np.array([[0.0, 0.0, 0.0], [10.0, 0.0, 0.0]])
    query = np.array([[3.0, 0.0, 0.0], [9.0, 0.0, 0.0]])
    d = nearest_distances(query, reference)
    np.testing.assert_allclose(d, [3.0, 1.0])


def test_cloud_accuracy_shift():
    reference = np.zeros((10, 3))
    result = reference + np.array([0.0, 0.0, 0.1])
    stats = cloud_accuracy(result, reference)
    assert stats["count"] == 10
    assert stats["rmse"] == pytest.approx(0.1, abs=1e-9)


def test_checkpoint_rmse():
    measured = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0]])
    reference = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.3]])
    stats = checkpoint_rmse(measured, reference)
    assert stats["rmse"] == pytest.approx(np.sqrt((0.0 + 0.09) / 2))


def test_checkpoint_shape_mismatch():
    with pytest.raises(ValueError):
        checkpoint_rmse(np.zeros((2, 3)), np.zeros((3, 3)))


def test_completeness_full_and_partial():
    reference = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [2.0, 0.0, 0.0]])
    result = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0]])
    stats = cloud_completeness(result, reference, tolerance=0.01)
    assert stats["completeness"] == pytest.approx(2 / 3)
    assert stats["covered_points"] == 2


def test_completeness_rejects_bad_tolerance():
    with pytest.raises(ValueError):
        cloud_completeness(np.zeros((1, 3)), np.zeros((1, 3)), tolerance=0)


def test_nearest_neighbor_spacing_on_grid():
    grid = np.array([[i, j, 0.0] for i in range(20) for j in range(20)])
    stats = nearest_neighbor_spacing(grid)
    assert stats["median"] == pytest.approx(1.0, abs=1e-6)


def test_bbox_overlap_identical_is_one():
    points = np.random.default_rng(0).uniform(0, 10, size=(100, 3))
    assert bbox_overlap_ratio(points, points) == pytest.approx(1.0)


def test_bbox_overlap_disjoint_is_zero():
    a = np.array([[0.0, 0.0, 0.0], [1.0, 1.0, 1.0]])
    b = np.array([[10.0, 10.0, 10.0], [11.0, 11.0, 11.0]])
    assert bbox_overlap_ratio(a, b) == pytest.approx(0.0)


def test_bbox_overlap_planar_identical_is_one():
    # 平面点云（z 恒定）不应因为体积为 0 而误报 0%
    points = np.array([[0.0, 0.0, 5.0], [10.0, 0.0, 5.0], [0.0, 8.0, 5.0], [10.0, 8.0, 5.0]])
    assert bbox_overlap_ratio(points, points) == pytest.approx(1.0)


def test_sanitized_command_hides_paths(monkeypatch, tmp_path):
    from reconlint.core import sanitized_command

    result = tmp_path / "result.ply"
    out = tmp_path / "report.html"
    monkeypatch.setattr(
        "sys.argv",
        [
            "/Users/someone/.venv/bin/reconlint",
            "audit",
            "--result",
            str(result),
            "--out",
            str(out),
        ],
    )
    command = sanitized_command({"<result>": str(result), "<reference>": None})
    assert command.startswith("reconlint audit")
    assert "<result>" in command
    assert str(tmp_path) not in command
    assert ".venv/bin" not in command


def test_voxel_downsample_reduces_points():
    points = np.random.default_rng(0).uniform(0, 1, size=(1000, 3))
    reduced = voxel_downsample(points, voxel_size=0.2)
    assert 0 < reduced.shape[0] <= points.shape[0]


def test_verdict_boundaries():
    assert decide_verdict(0.05, 0.95, 0.05, 0.95) == "合格"
    assert decide_verdict(0.05000000000000002, 0.95, 0.05, 0.95) == "合格"
    assert decide_verdict(0.07, 0.99, 0.05, 0.95) == "需复核"
    assert decide_verdict(0.2, 0.5, 0.05, 0.95) == "不合格"
