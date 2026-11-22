import numpy as np

from reconlint.io import load_points, save_points


def _write_ascii_ply(path, points):
    header = (
        "ply\nformat ascii 1.0\n"
        f"element vertex {len(points)}\n"
        "property float x\nproperty float y\nproperty float z\n"
        "end_header\n"
    )
    body = "\n".join(f"{x} {y} {z}" for x, y, z in points)
    path.write_text(header + body + "\n", encoding="utf-8")


def _write_binary_ply(path, points):
    header = (
        "ply\nformat binary_little_endian 1.0\n"
        f"element vertex {len(points)}\n"
        "property float x\nproperty float y\nproperty float z\n"
        "end_header\n"
    )
    with open(path, "wb") as f:
        f.write(header.encode("ascii"))
        f.write(np.asarray(points, dtype="<f4").tobytes())


def test_load_ascii_ply(tmp_path):
    pts = np.array([[0.0, 0.0, 0.0], [1.0, 2.0, 3.0]])
    p = tmp_path / "a.ply"
    _write_ascii_ply(p, pts)
    got = load_points(p)
    assert got.shape == (2, 3)
    np.testing.assert_allclose(got, pts, atol=1e-5)


def test_load_binary_ply(tmp_path):
    pts = np.array([[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]])
    p = tmp_path / "b.ply"
    _write_binary_ply(p, pts)
    got = load_points(p)
    np.testing.assert_allclose(got, pts, atol=1e-5)


def test_load_csv_with_header(tmp_path):
    p = tmp_path / "c.csv"
    p.write_text("x,y,z\n0,0,0\n1,1,1\n", encoding="utf-8")
    got = load_points(p)
    assert got.shape == (2, 3)
    np.testing.assert_allclose(got[1], [1, 1, 1])


def test_roundtrip_save(tmp_path):
    pts = np.array([[0.1, 0.2, 0.3], [4.0, 5.0, 6.0]])
    p = tmp_path / "out.ply"
    save_points(p, pts)
    got = load_points(p)
    np.testing.assert_allclose(got, pts, atol=1e-5)


def test_reject_unknown_format(tmp_path):
    p = tmp_path / "x.obj"
    p.write_text("v 0 0 0\n", encoding="utf-8")
    try:
        load_points(p)
    except ValueError as exc:
        assert "不支持" in str(exc)
    else:
        raise AssertionError("应当抛出 ValueError")
