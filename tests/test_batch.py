import json

import numpy as np
from click.testing import CliRunner

from reconlint.cli import main
from reconlint.io import save_points


def _prepare(tmp_path, shifts):
    rng = np.random.default_rng(3)
    reference = rng.uniform(0, 10, size=(500, 3))
    save_points(tmp_path / "reference.ply", reference)
    names = []
    for index, shift in enumerate(shifts, 1):
        name = f"2026-{index:02d}"
        save_points(tmp_path / f"{name}.ply", reference + np.array([0, 0, shift]))
        names.append(name)
    return reference, names


def _manifest(tmp_path, names):
    payload = {
        "jobs": [
            {
                "name": name,
                "result": f"{name}.ply",
                "reference": "reference.ply",
                "max_rmse": 0.05,
                "min_completeness": 0.95,
            }
            for name in names
        ]
    }
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return path


def test_batch_mixed_results(tmp_path):
    _, names = _prepare(tmp_path, [0.005, 1.0])
    manifest = _manifest(tmp_path, names)
    out = tmp_path / "out"
    res = CliRunner().invoke(
        main, ["batch", "--manifest", str(manifest), "--out", str(out)]
    )
    assert res.exit_code == 1, res.output
    assert (out / "summary.html").exists()
    assert (out / "summary.csv").exists()
    data = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert data["counts"]["total"] == 2
    assert data["counts"]["pass"] == 1
    assert data["counts"]["fail"] == 1
    assert data["overall"] == "不合格"
    assert data["schema_version"] == "1.0"
    assert (out / "jobs" / "01-2026-01" / "report.html").exists()
    html = (out / "summary.html").read_text(encoding="utf-8")
    assert "RMSE 趋势" in html
    assert "任务明细" in html


def test_batch_all_pass(tmp_path):
    _, names = _prepare(tmp_path, [0.001, 0.002])
    manifest = _manifest(tmp_path, names)
    out = tmp_path / "out"
    res = CliRunner().invoke(
        main, ["batch", "--manifest", str(manifest), "--out", str(out)]
    )
    assert res.exit_code == 0, res.output
    data = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert data["counts"]["pass"] == 2


def test_batch_error_does_not_stop_other_jobs(tmp_path):
    _, names = _prepare(tmp_path, [0.001])
    payload = {
        "jobs": [
            {"name": "bad", "result": "missing.ply", "reference": "reference.ply"},
            {"name": names[0], "result": f"{names[0]}.ply", "reference": "reference.ply"},
        ]
    }
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    out = tmp_path / "out"
    res = CliRunner().invoke(
        main, ["batch", "--manifest", str(manifest), "--out", str(out)]
    )
    assert res.exit_code == 4, res.output
    data = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert data["counts"]["error"] == 1
    assert data["counts"]["pass"] == 1


def test_batch_csv_manifest(tmp_path):
    _, names = _prepare(tmp_path, [0.001])
    manifest = tmp_path / "manifest.csv"
    manifest.write_text(
        "name,result,reference,max_rmse,min_completeness\n"
        f"{names[0]},{names[0]}.ply,reference.ply,0.05,0.95\n",
        encoding="utf-8",
    )
    out = tmp_path / "out"
    res = CliRunner().invoke(
        main, ["batch", "--manifest", str(manifest), "--out", str(out)]
    )
    assert res.exit_code == 0, res.output
    data = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert data["counts"]["total"] == 1
