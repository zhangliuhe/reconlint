import json

import numpy as np
from click.testing import CliRunner

from recon_qa.cli import main
from recon_qa.io import save_points


def _make_pair(tmp_path):
    rng = np.random.default_rng(0)
    reference = rng.uniform(0, 10, size=(500, 3))
    result = reference + rng.normal(0, 0.005, size=reference.shape)
    save_points(tmp_path / "reference.ply", reference)
    save_points(tmp_path / "result.ply", result)
    return tmp_path / "result.ply", tmp_path / "reference.ply"


def test_audit_generates_report_and_json(tmp_path):
    result, reference = _make_pair(tmp_path)
    out = tmp_path / "report.html"
    json_out = tmp_path / "metrics.json"
    runner = CliRunner()
    res = runner.invoke(
        main,
        [
            "audit",
            "--result", str(result),
            "--reference", str(reference),
            "--tol", "0.05",
            "--out", str(out),
            "--json-out", str(json_out),
        ],
    )
    assert res.exit_code == 0, res.output
    assert out.exists()
    data = json.loads(json_out.read_text(encoding="utf-8"))
    assert data["verdict"] == "合格"
    assert data["accuracy"]["rmse"] < 0.05


def test_gcp_command(tmp_path):
    pairs = tmp_path / "pairs.csv"
    pairs.write_text("0,0,0,0,0,0\n1,0,0,1,0,0.1\n", encoding="utf-8")
    out = tmp_path / "gcp.json"
    runner = CliRunner()
    res = runner.invoke(main, ["gcp", "--pairs", str(pairs), "--out", str(out)])
    assert res.exit_code == 0, res.output
    stats = json.loads(out.read_text(encoding="utf-8"))
    assert stats["count"] == 2
    assert stats["rmse"] > 0


def test_demo_command(tmp_path):
    runner = CliRunner()
    with runner.isolated_filesystem(temp_dir=tmp_path):
        res = runner.invoke(main, ["demo", "--out-dir", "demo"])
        assert res.exit_code == 0, res.output
        assert (tmp_path / "demo" / "report.html").exists()
