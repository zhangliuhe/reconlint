import json
import sys

import numpy as np
import pytest
from click.testing import CliRunner

from reconlint.cli import main
from reconlint.errors import DependencyError
from reconlint.metrics.rendering import (
    compute_psnr,
    compute_ssim,
    load_image,
    lpips_distance,
)
from reconlint.render import collect_pairs, evaluate_render


def _write_ppm(path, array):
    array = np.asarray(array, dtype=np.float64)
    height, width, _ = array.shape
    data = (np.clip(array, 0, 1) * 255).astype(np.uint8).tobytes()
    path.write_bytes(f"P6\n{width} {height}\n255\n".encode("ascii") + data)


def test_psnr_identical_caps_at_100():
    image = np.zeros((8, 8, 3))
    assert compute_psnr(image, image) == 100.0


def test_psnr_known_mse():
    a = np.zeros((8, 8, 3))
    b = np.full((8, 8, 3), 0.1)
    assert compute_psnr(a, b) == pytest.approx(20.0, abs=1e-6)


def test_ssim_identical_and_different():
    a = np.random.default_rng(0).uniform(0, 1, size=(32, 32, 3))
    assert compute_ssim(a, a) == pytest.approx(1.0, abs=1e-6)
    b = np.clip(a + 0.2, 0, 1)
    assert compute_ssim(a, b) < 0.95


def test_load_ppm(tmp_path):
    image = np.zeros((4, 5, 3))
    image[:, :, 0] = 1.0
    path = tmp_path / "a.ppm"
    _write_ppm(path, image)
    loaded = load_image(path)
    assert loaded.shape == (4, 5, 3)
    assert loaded[:, :, 0].mean() == pytest.approx(1.0, abs=1e-2)


def test_collect_pairs_by_directory(tmp_path):
    rendered = tmp_path / "rendered"
    reference = tmp_path / "reference"
    rendered.mkdir()
    reference.mkdir()
    _write_ppm(rendered / "view01.ppm", np.zeros((4, 4, 3)))
    _write_ppm(reference / "view01.ppm", np.zeros((4, 4, 3)))
    pairs = collect_pairs(rendered_dir=rendered, reference_dir=reference)
    assert len(pairs) == 1
    assert pairs[0]["name"] == "view01"


def test_evaluate_render_pass_and_fail(tmp_path):
    rendered = tmp_path / "rendered"
    reference = tmp_path / "reference"
    rendered.mkdir()
    reference.mkdir()
    image = np.random.default_rng(1).uniform(0, 1, size=(16, 16, 3))
    _write_ppm(rendered / "a.ppm", image)
    _write_ppm(reference / "a.ppm", image)

    pairs = collect_pairs(rendered_dir=rendered, reference_dir=reference)
    passed = evaluate_render(pairs, min_psnr=30, min_ssim=0.9)
    assert passed["verdict"] == "合格"
    assert passed["summary"]["mean_psnr"] == pytest.approx(100.0)

    failed = evaluate_render(pairs, min_psnr=101, min_ssim=0.9)
    assert failed["verdict"] == "不合格"


def test_render_cli_end_to_end(tmp_path):
    rendered = tmp_path / "rendered"
    reference = tmp_path / "reference"
    rendered.mkdir()
    reference.mkdir()
    image = np.random.default_rng(2).uniform(0, 1, size=(16, 16, 3))
    _write_ppm(rendered / "a.ppm", image)
    _write_ppm(reference / "a.ppm", image)

    out = tmp_path / "render_report.html"
    res = CliRunner().invoke(
        main,
        [
            "render",
            "--rendered", str(rendered),
            "--reference", str(reference),
            "--out", str(out),
            "--min-psnr", "30",
            "--min-ssim", "0.9",
        ],
    )
    assert res.exit_code == 0, res.output
    assert out.exists()
    data = json.loads((tmp_path / "render_metrics.json").read_text(encoding="utf-8"))
    assert data["profile"] == "rendering"
    assert data["summary"]["ok"] == 1
    assert str(tmp_path) not in (tmp_path / "render_metrics.json").read_text(encoding="utf-8")
    html = out.read_text(encoding="utf-8")
    assert "渲染质量评估" in html
    assert "PSNR" in html


def test_render_cli_fail(tmp_path):
    rendered = tmp_path / "rendered"
    reference = tmp_path / "reference"
    rendered.mkdir()
    reference.mkdir()
    image = np.random.default_rng(3).uniform(0, 1, size=(16, 16, 3))
    _write_ppm(rendered / "a.ppm", image)
    _write_ppm(reference / "a.ppm", np.clip(image + 0.3, 0, 1))

    res = CliRunner().invoke(
        main,
        [
            "render",
            "--rendered", str(rendered),
            "--reference", str(reference),
            "--out", str(tmp_path / "r.html"),
            "--min-psnr", "50",
        ],
    )
    assert res.exit_code == 1, res.output


def test_lpips_missing_dependency(monkeypatch):
    monkeypatch.setitem(sys.modules, "lpips", None)
    image = np.zeros((8, 8, 3))
    with pytest.raises(DependencyError):
        lpips_distance(image, image)
