import json

from click.testing import CliRunner

from reconlint.cli import main


def test_doctor_text():
    res = CliRunner().invoke(main, ["doctor"])
    assert res.exit_code == 0, res.output
    assert "可用能力" in res.output
    assert "几何审计" in res.output
    assert "渲染评估" in res.output


def test_doctor_json():
    res = CliRunner().invoke(main, ["doctor", "--json-output"])
    assert res.exit_code == 0, res.output
    data = json.loads(res.output)
    assert "profiles" in data
    assert "packages" in data
    assert data["profiles"]["geometry"] is True
