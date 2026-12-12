import json

import numpy as np
from click.testing import CliRunner

from reconlint.cli import main
from reconlint.io import save_points


def _pair(tmp_path):
    rng = np.random.default_rng(0)
    reference = rng.uniform(0, 10, size=(500, 3))
    result = reference + np.array([0, 0, 0.005])
    save_points(tmp_path / "reference.ply", reference)
    save_points(tmp_path / "result.ply", result)
    return tmp_path / "result.ply", tmp_path / "reference.ply"


def test_partitions_csv_export(tmp_path):
    result, reference = _pair(tmp_path)
    csv_path = tmp_path / "partitions.csv"
    res = CliRunner().invoke(
        main,
        [
            "audit",
            "--result", str(result),
            "--reference", str(reference),
            "--grid", "2",
            "--partitions-csv", str(csv_path),
            "--out", str(tmp_path / "report.html"),
        ],
    )
    assert res.exit_code == 0, res.output
    assert csv_path.exists()
    text = csv_path.read_text(encoding="utf-8-sig")
    header = text.splitlines()[0]
    assert "ix" in header and "rmse" in header and "completeness" in header
    assert len(text.splitlines()) == 5  # 表头 + 2x2


def test_partitions_csv_requires_grid(tmp_path):
    result, reference = _pair(tmp_path)
    res = CliRunner().invoke(
        main,
        [
            "audit",
            "--result", str(result),
            "--reference", str(reference),
            "--grid", "0",
            "--partitions-csv", str(tmp_path / "p.csv"),
            "--out", str(tmp_path / "report.html"),
        ],
    )
    assert res.exit_code == 2, res.output
    assert "grid" in res.output


def test_combined_geometry_and_rendering(tmp_path):
    geometry = {
        "verdict": "合格",
        "accuracy": {"rmse": 0.02},
        "completeness": {"completeness": 0.98},
        "gcp": None,
        "c2m": None,
        "partitions": {"summary": {"max_cell_rmse": 0.03}},
        "basis": {"standard": "CH/Z 3003-2010", "contract": "合同第 5.2 条"},
    }
    rendering = {
        "verdict": "不合格",
        "summary": {
            "mean_psnr": 25.0,
            "mean_ssim": 0.80,
            "mean_lpips": None,
            "total": 3,
            "errors": 0,
        },
    }
    g_path = tmp_path / "metrics.json"
    r_path = tmp_path / "render_metrics.json"
    g_path.write_text(json.dumps(geometry), encoding="utf-8")
    r_path.write_text(json.dumps(rendering), encoding="utf-8")

    out = tmp_path / "combined.html"
    res = CliRunner().invoke(
        main,
        [
            "combine",
            "--geometry-metrics", str(g_path),
            "--render-metrics", str(r_path),
            "--out", str(out),
        ],
    )
    assert res.exit_code == 1, res.output
    html = out.read_text(encoding="utf-8")
    assert "总体结论：不合格" in html
    assert "CH/Z 3003-2010" in html
    data = json.loads((tmp_path / "combined_metrics.json").read_text(encoding="utf-8"))
    assert data["overall"] == "不合格"
    assert data["geometry"]["rmse"] == 0.02
    assert data["rendering"]["mean_psnr"] == 25.0


def test_combined_geometry_only(tmp_path):
    geometry = {
        "verdict": "合格",
        "accuracy": {"rmse": 0.01},
        "completeness": {"completeness": 0.99},
        "gcp": None,
        "c2m": None,
        "partitions": {"summary": {"max_cell_rmse": 0.02}},
        "basis": {"standard": "未指定", "contract": "未指定"},
    }
    g_path = tmp_path / "metrics.json"
    g_path.write_text(json.dumps(geometry), encoding="utf-8")
    res = CliRunner().invoke(
        main,
        ["combine", "--geometry-metrics", str(g_path), "--out", str(tmp_path / "c.html")],
    )
    assert res.exit_code == 0, res.output
    data = json.loads((tmp_path / "combined_metrics.json").read_text(encoding="utf-8"))
    assert data["overall"] == "合格"
    assert data["rendering"] is None
