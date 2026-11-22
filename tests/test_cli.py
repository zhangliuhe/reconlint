import json
import sys

import numpy as np
from click.testing import CliRunner

from reconlint.cli import main
from reconlint.io import load_points_with_info, save_points


def _make_pair(tmp_path, count=500, shift=0.005):
    rng = np.random.default_rng(0)
    reference = rng.uniform(0, 10, size=(count, 3))
    # 只沿 z 轴偏移，保证最近邻距离恰好等于 shift
    result = reference + np.array([0.0, 0.0, shift])
    save_points(tmp_path / "reference.ply", reference)
    save_points(tmp_path / "result.ply", result)
    return tmp_path / "result.ply", tmp_path / "reference.ply"


def _invoke(args):
    return CliRunner().invoke(main, args)


def test_audit_generates_report_and_json(tmp_path):
    result, reference = _make_pair(tmp_path)
    out = tmp_path / "report.html"
    json_out = tmp_path / "metrics.json"
    res = _invoke(
        [
            "audit",
            "--result", str(result),
            "--reference", str(reference),
            "--tol", "0.05",
            "--out", str(out),
            "--json-out", str(json_out),
        ]
    )
    assert res.exit_code == 0, res.output
    assert out.exists()
    data = json.loads(json_out.read_text(encoding="utf-8"))
    assert data["verdict"] == "合格"
    assert data["accuracy"]["rmse"] < 0.05
    assert data["metadata"]["version"]
    assert data["files"][0]["sha256"]
    assert data["schema_version"] == "1.0"


def test_audit_fail_exit_code(tmp_path):
    result, reference = _make_pair(tmp_path, shift=1.0)
    res = _invoke(
        [
            "audit",
            "--result", str(result),
            "--reference", str(reference),
            "--tol", "0.05",
            "--out", str(tmp_path / "r.html"),
        ]
    )
    assert res.exit_code == 1, res.output
    assert "不合格" in res.output


def test_audit_review_exit_code(tmp_path):
    result, reference = _make_pair(tmp_path, shift=0.07)
    res = _invoke(
        [
            "audit",
            "--result", str(result),
            "--reference", str(reference),
            "--tol", "0.5",
            "--max-rmse", "0.05",
            "--out", str(tmp_path / "r.html"),
        ]
    )
    assert res.exit_code == 3, res.output
    assert "需复核" in res.output


def test_audit_strict_turns_review_into_fail(tmp_path):
    result, reference = _make_pair(tmp_path, shift=0.07)
    res = _invoke(
        [
            "audit",
            "--result", str(result),
            "--reference", str(reference),
            "--tol", "0.5",
            "--max-rmse", "0.05",
            "--strict",
            "--out", str(tmp_path / "r.html"),
        ]
    )
    assert res.exit_code == 1, res.output


def test_boundary_equal_is_pass(tmp_path):
    result, reference = _make_pair(tmp_path, shift=0.05)
    res = _invoke(
        [
            "audit",
            "--result", str(result),
            "--reference", str(reference),
            "--tol", "0.05",
            "--out", str(tmp_path / "r.html"),
        ]
    )
    assert res.exit_code == 0, res.output
    data = json.loads((tmp_path / "metrics.json").read_text(encoding="utf-8"))
    assert data["verdict"] == "合格"


def test_empty_cloud_is_execution_error(tmp_path):
    empty = tmp_path / "empty.ply"
    empty.write_text(
        "ply\nformat ascii 1.0\nelement vertex 0\n"
        "property float x\nproperty float y\nproperty float z\nend_header\n",
        encoding="utf-8",
    )
    res = _invoke(
        [
            "audit",
            "--result", str(empty),
            "--reference", str(empty),
            "--out", str(tmp_path / "r.html"),
        ]
    )
    assert res.exit_code == 4, res.output
    assert "错误" in res.output


def test_min_points_rejected(tmp_path):
    result, reference = _make_pair(tmp_path, count=5)
    res = _invoke(
        [
            "audit",
            "--result", str(result),
            "--reference", str(reference),
            "--min-points", "100",
            "--out", str(tmp_path / "r.html"),
        ]
    )
    assert res.exit_code == 4, res.output
    assert "最小点数" in res.output


def test_nan_rows_are_dropped_and_reported(tmp_path):
    points = np.random.default_rng(0).uniform(0, 10, size=(200, 3))
    points[0] = np.nan
    p = tmp_path / "nan.ply"
    save_points(p, points)
    loaded, info = load_points_with_info(p)
    assert loaded.shape[0] == 199
    assert info["dropped_rows"] == 1


def test_gcp_with_header(tmp_path):
    pairs = tmp_path / "pairs.csv"
    pairs.write_text(
        "mx,my,mz,rx,ry,rz\n0,0,0,0,0,0\n1,0,0,1,0,0.1\n",
        encoding="utf-8",
    )
    out = tmp_path / "gcp.json"
    res = _invoke(["gcp", "--pairs", str(pairs), "--out", str(out)])
    assert res.exit_code == 0, res.output
    stats = json.loads(out.read_text(encoding="utf-8"))
    assert stats["count"] == 2
    assert stats["rmse"] > 0


def test_gcp_nan_is_rejected(tmp_path):
    pairs = tmp_path / "pairs.csv"
    pairs.write_text("0,0,0,0,0,0\n1,0,0,1,0,nan\n", encoding="utf-8")
    res = _invoke(["gcp", "--pairs", str(pairs), "--out", str(tmp_path / "gcp.json")])
    assert res.exit_code == 4, res.output
    assert "NaN" in res.output


def test_gcp_creates_output_directory(tmp_path):
    pairs = tmp_path / "pairs.csv"
    pairs.write_text("0,0,0,0,0,0\n1,0,0,1,0,0.1\n", encoding="utf-8")
    out = tmp_path / "nested" / "dir" / "gcp.json"
    res = _invoke(["gcp", "--pairs", str(pairs), "--out", str(out)])
    assert res.exit_code == 0, res.output
    assert out.exists()


def test_demo_command(tmp_path):
    out = tmp_path / "demo"
    res = _invoke(["demo", "--out-dir", str(out)])
    assert res.exit_code == 0, res.output
    assert (out / "report.html").exists()
    assert (out / "metrics.json").exists()
    data = json.loads((out / "metrics.json").read_text(encoding="utf-8"))
    assert data["verdict"] in {"合格", "需复核", "不合格"}


def test_out_and_json_out_same_path_is_usage_error(tmp_path):
    result, reference = _make_pair(tmp_path)
    same = tmp_path / "same"
    res = _invoke(
        [
            "audit",
            "--result", str(result),
            "--reference", str(reference),
            "--out", str(same),
            "--json-out", str(same),
        ]
    )
    assert res.exit_code == 2, res.output


def test_max_cell_rmse_requires_grid(tmp_path):
    result, reference = _make_pair(tmp_path)
    res = _invoke(
        [
            "audit",
            "--result", str(result),
            "--reference", str(reference),
            "--grid", "0",
            "--max-cell-rmse", "0.05",
            "--out", str(tmp_path / "r.html"),
        ]
    )
    assert res.exit_code == 2, res.output
    assert "grid" in res.output


def test_pdf_missing_dependency_is_execution_error(monkeypatch, tmp_path):
    monkeypatch.setitem(sys.modules, "weasyprint", None)
    result, reference = _make_pair(tmp_path)
    res = _invoke(
        [
            "audit",
            "--result", str(result),
            "--reference", str(reference),
            "--pdf", str(tmp_path / "report.pdf"),
            "--out", str(tmp_path / "report.html"),
        ]
    )
    assert res.exit_code == 4, res.output
    assert "weasyprint" in res.output


def test_report_declares_default_basis(tmp_path):
    result, reference = _make_pair(tmp_path)
    out = tmp_path / "report.html"
    res = _invoke(
        [
            "audit",
            "--result", str(result),
            "--reference", str(reference),
            "--out", str(out),
        ]
    )
    assert res.exit_code == 0, res.output
    data = json.loads((tmp_path / "metrics.json").read_text(encoding="utf-8"))
    basis = data["basis"]
    assert basis["threshold_source"] == "工程默认"
    assert basis["standard"] == "未指定"
    assert basis["contract"] == "未指定"
    assert basis["threshold_sources"]["max_rmse"] == "工程默认"
    assert "工程默认" in basis["disclaimer"]

    html = out.read_text(encoding="utf-8")
    assert "判定依据" in html
    assert "阈值与来源" in html
    assert "工程默认" in html


def test_report_declares_custom_basis(tmp_path):
    result, reference = _make_pair(tmp_path)
    out = tmp_path / "report.html"
    res = _invoke(
        [
            "audit",
            "--result", str(result),
            "--reference", str(reference),
            "--max-rmse", "0.05",
            "--standard", "CH/Z 3003-2010",
            "--basis", "合同第 5.2 条",
            "--out", str(out),
        ]
    )
    assert res.exit_code == 0, res.output
    data = json.loads((tmp_path / "metrics.json").read_text(encoding="utf-8"))
    basis = data["basis"]
    assert basis["threshold_source"] == "项目指定"
    assert basis["standard"] == "CH/Z 3003-2010"
    assert basis["contract"] == "合同第 5.2 条"
    assert basis["threshold_sources"]["max_rmse"] == "项目指定"
    assert "不构成法定测绘成果验收" not in basis["disclaimer"]

    html = out.read_text(encoding="utf-8")
    assert "CH/Z 3003-2010" in html
    assert "合同第 5.2 条" in html


def test_references_command_lists_builtin_sources():
    res = _invoke(["references"])
    assert res.exit_code == 0, res.output
    assert "ISO19157" in res.output
    assert "3DGS2023" in res.output
    assert "论文" in res.output


def test_references_json_output():
    res = _invoke(["references", "--json-output"])
    assert res.exit_code == 0, res.output
    data = json.loads(res.output)
    assert any(item["id"] == "ASPRS2014" for item in data)


def test_report_contains_evaluation_basis(tmp_path):
    result, reference = _make_pair(tmp_path)
    out = tmp_path / "report.html"
    res = _invoke(
        [
            "audit",
            "--result", str(result),
            "--reference", str(reference),
            "--out", str(out),
        ]
    )
    assert res.exit_code == 0, res.output
    data = json.loads((tmp_path / "metrics.json").read_text(encoding="utf-8"))
    evaluation = data["evaluation_basis"]
    assert evaluation["references"]
    ids = {item["id"] for item in evaluation["references"]}
    assert {"ISO19157", "ASPRS2014", "DTU2016", "Tanks2017"} <= ids
    assert any(row["metric"] == "点云 RMSE（C2C）" for row in evaluation["metric_refs"])

    html = out.read_text(encoding="utf-8")
    assert "评价依据" in html
    assert "参考文献" in html
    assert "ISO19157" in html
    assert "Tanks and Temples" in html


def test_extra_evidence_appears_in_report(tmp_path):
    result, reference = _make_pair(tmp_path)
    out = tmp_path / "report.html"
    res = _invoke(
        [
            "audit",
            "--result", str(result),
            "--reference", str(reference),
            "--evidence", "DJI Terra 用户手册 v4.0 (2024)，精度章节",
            "--evidence", "项目技术设计书 3.2 节",
            "--out", str(out),
        ]
    )
    assert res.exit_code == 0, res.output
    data = json.loads((tmp_path / "metrics.json").read_text(encoding="utf-8"))
    assert data["evaluation_basis"]["extra"] == [
        "DJI Terra 用户手册 v4.0 (2024)，精度章节",
        "项目技术设计书 3.2 节",
    ]
    html = out.read_text(encoding="utf-8")
    assert "DJI Terra 用户手册 v4.0 (2024)" in html
    assert "项目技术设计书 3.2 节" in html
