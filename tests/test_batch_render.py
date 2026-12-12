import json

import numpy as np
from click.testing import CliRunner

from reconlint.cli import main


def _write_ppm(path, array):
    array = np.asarray(array, dtype=np.float64)
    height, width, _ = array.shape
    data = (np.clip(array, 0, 1) * 255).astype(np.uint8).tobytes()
    path.write_bytes(f"P6\n{width} {height}\n255\n".encode("ascii") + data)


def _make_job(root, name, offset=0.0):
    rendered = root / name / "rendered"
    reference = root / name / "reference"
    rendered.mkdir(parents=True)
    reference.mkdir(parents=True)
    rng = np.random.default_rng(hash(name) % 1000)
    image = rng.uniform(0.1, 0.9, size=(16, 16, 3))
    _write_ppm(reference / "view01.ppm", image)
    _write_ppm(rendered / "view01.ppm", np.clip(image + offset, 0, 1))
    return {
        "name": name,
        "rendered": f"{name}/rendered",
        "reference": f"{name}/reference",
        "min_psnr": 20,
        "min_ssim": 0.5,
    }


def test_batch_render_all_pass(tmp_path):
    jobs = [_make_job(tmp_path, "v1", 0.0), _make_job(tmp_path, "v2", 0.001)]
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"jobs": jobs}), encoding="utf-8")
    out = tmp_path / "out"

    res = CliRunner().invoke(
        main,
        ["batch-render", "--manifest", str(manifest), "--out", str(out)],
    )
    assert res.exit_code == 0, res.output
    assert (out / "summary.html").exists()
    data = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert data["counts"]["total"] == 2
    assert data["counts"]["pass"] == 2
    html = (out / "summary.html").read_text(encoding="utf-8")
    assert "PSNR 趋势" in html
    assert (out / "jobs" / "01-v1" / "render_report.html").exists()


def test_batch_render_fail(tmp_path):
    jobs = [_make_job(tmp_path, "v1", 0.0), _make_job(tmp_path, "v2", 0.3)]
    jobs[1]["min_psnr"] = 100
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"jobs": jobs}), encoding="utf-8")
    out = tmp_path / "out"

    res = CliRunner().invoke(
        main,
        ["batch-render", "--manifest", str(manifest), "--out", str(out)],
    )
    assert res.exit_code == 1, res.output
    data = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert data["counts"]["fail"] == 1
