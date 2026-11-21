import numpy as np
import pytest

from recon_qa.metrics.accuracy import checkpoint_rmse, cloud_accuracy
from recon_qa.metrics.completeness import cloud_completeness
from recon_qa.metrics.distance import nearest_distances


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
