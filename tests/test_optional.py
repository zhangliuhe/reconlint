import sys

from reconlint.metrics.mesh import mesh_stats
from reconlint.metrics.texture import texture_stats


def test_mesh_missing_dependency_is_graceful(monkeypatch, tmp_path):
    monkeypatch.setitem(sys.modules, "trimesh", None)
    path = tmp_path / "mesh.obj"
    path.write_text("v 0 0 0\n", encoding="utf-8")
    stats = mesh_stats(path)
    assert stats["available"] is False
    assert "trimesh" in stats["reason"]


def test_texture_missing_dependency_is_graceful(monkeypatch, tmp_path):
    monkeypatch.setitem(sys.modules, "PIL", None)
    path = tmp_path / "texture.png"
    path.write_bytes(b"not an image")
    stats = texture_stats(path)
    assert stats["available"] is False
    assert "pillow" in stats["reason"]
