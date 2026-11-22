import json

import numpy as np
import pytest
from click.testing import CliRunner

from reconlint.cli import main
from reconlint.errors import DependencyError
from reconlint.io import save_points
from reconlint.metrics.c2m import c2m_distances, c2m_stats, load_obj_triangles


def _write_obj(path):
    path.write_text(
        "v 0 0 0\n"
        "v 1 0 0\n"
        "v 1 1 0\n"
        "v 0 1 0\n"
        "f 1 2 3\n"
        "f 1 3 4\n",
        encoding="utf-8",
    )


def test_obj_triangles():
    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "square.obj"
        _write_obj(path)
        triangles = load_obj_triangles(path)
        assert triangles.shape == (2, 3, 3)


def test_c2m_numpy_backend_flat_square(tmp_path):
    mesh = tmp_path / "square.obj"
    _write_obj(mesh)
    points = np.array([[0.25, 0.25, 0.5], [0.75, 0.75, 0.5]])
    distances, backend = c2m_distances(points, mesh, backend="numpy")
    assert backend == "numpy"
    np.testing.assert_allclose(distances, [0.5, 0.5], atol=1e-6)

    stats = c2m_stats(points, mesh, backend="numpy")
    assert stats["backend"] == "numpy"
    assert stats["rmse"] == pytest.approx(0.5)
    assert stats["max"] == pytest.approx(0.5)


def test_c2m_outside_square_hits_edge(tmp_path):
    mesh = tmp_path / "square.obj"
    _write_obj(mesh)
    points = np.array([[2.0, 0.5, 0.0]])
    distances, _ = c2m_distances(points, mesh, backend="numpy")
    assert distances[0] == pytest.approx(1.0)


def test_c2m_naive_backend_rejects_ply(tmp_path):
    mesh = tmp_path / "mesh.ply"
    mesh.write_text("ply\nformat ascii 1.0\nend_header\n", encoding="utf-8")
    points = np.array([[0.0, 0.0, 0.0]])
    with pytest.raises(DependencyError):
        c2m_distances(points, mesh, backend="numpy")


def test_audit_with_reference_mesh(tmp_path):
    rng = np.random.default_rng(0)
    xy = rng.uniform(0.1, 0.9, size=(300, 2))
    reference = np.column_stack([xy, rng.normal(0, 0.005, size=300)])
    result = np.column_stack([xy, np.full(300, 0.02)])
    save_points(tmp_path / "reference.ply", reference)
    save_points(tmp_path / "result.ply", result)
    mesh = tmp_path / "square.obj"
    _write_obj(mesh)

    res = CliRunner().invoke(
        main,
        [
            "audit",
            "--result", str(tmp_path / "result.ply"),
            "--reference", str(tmp_path / "reference.ply"),
            "--reference-mesh", str(mesh),
            "--c2m-backend", "numpy",
            "--out", str(tmp_path / "report.html"),
        ],
    )
    assert res.exit_code == 0, res.output
    data = json.loads((tmp_path / "metrics.json").read_text(encoding="utf-8"))
    assert data["c2m"]["backend"] == "numpy"
    assert data["c2m"]["rmse"] > 0
    assert "c2m_rmse" in data["basis"]["effective_components"]
    html = (tmp_path / "report.html").read_text(encoding="utf-8")
    assert "C2M 精度" in html


def test_c2m_backend_without_mesh_is_usage_error(tmp_path):
    reference = np.zeros((200, 3))
    save_points(tmp_path / "reference.ply", reference)
    save_points(tmp_path / "result.ply", reference)
    res = CliRunner().invoke(
        main,
        [
            "audit",
            "--result", str(tmp_path / "result.ply"),
            "--reference", str(tmp_path / "reference.ply"),
            "--c2m-backend", "open3d",
            "--out", str(tmp_path / "report.html"),
        ],
    )
    assert res.exit_code == 2, res.output
    assert "reference-mesh" in res.output
