"""命令行入口。"""

from __future__ import annotations

import json
from pathlib import Path

import click
import numpy as np

from . import __version__
from .core import run_audit
from .io import save_points
from .metrics.accuracy import checkpoint_rmse
from .report import histogram_svg, render_report


@click.group()
@click.version_option(__version__, prog_name="recon-qa")
def main() -> None:
    """无人机三维重建质量审计：精度、完整度、网格、报告。"""


@main.command()
@click.option("--result", "result_path", required=True, type=click.Path(exists=True), help="重建结果点云")
@click.option("--reference", "reference_path", required=True, type=click.Path(exists=True), help="参考点云")
@click.option("--tol", default=0.05, show_default=True, type=float, help="完整度容差（米）")
@click.option("--mesh", "mesh_path", default=None, type=click.Path(exists=True), help="可选网格文件")
@click.option("--out", default="report.html", show_default=True, help="HTML 报告路径")
@click.option("--json-out", default=None, help="指标 JSON 路径，默认与报告同目录")
@click.option("--title", default="三维重建质量审计", show_default=True)
def audit(
    result_path: str,
    reference_path: str,
    tol: float,
    mesh_path: str | None,
    out: str,
    json_out: str | None,
    title: str,
) -> None:
    """跑一次完整审计，输出 HTML 报告和 JSON 指标。"""
    audit_result, distances = run_audit(
        result_path=result_path,
        reference_path=reference_path,
        tolerance=tol,
        mesh_path=mesh_path,
    )

    out_path = Path(out)
    json_path = Path(json_out) if json_out else out_path.with_name("metrics.json")

    render_report(
        out_path=out_path,
        title=title,
        verdict=audit_result.verdict,
        tolerance=audit_result.tolerance,
        accuracy=audit_result.accuracy,
        completeness=audit_result.completeness,
        metrics=audit_result.metrics,
        files=audit_result.files,
        mesh=audit_result.mesh,
        notes=audit_result.notes,
        histogram=histogram_svg(distances),
    )

    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(
        json.dumps(audit_result.to_dict(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    click.echo(f"结论：{audit_result.verdict}")
    click.echo(f"RMSE：{audit_result.accuracy['rmse']:.4f} m（容差 {tol} m）")
    click.echo(f"完整度：{audit_result.completeness['completeness'] * 100:.2f}%")
    click.echo(f"报告：{out_path}")
    click.echo(f"指标：{json_path}")

    if audit_result.verdict == "不合格":
        raise SystemExit(1)


@main.command()
@click.option("--pairs", required=True, type=click.Path(exists=True), help="检查点 CSV：mx,my,mz,rx,ry,rz")
@click.option("--out", default="gcp_report.json", show_default=True)
def gcp(pairs: str, out: str) -> None:
    """用已知对应关系的检查点计算 RMSE。"""
    arr = np.genfromtxt(pairs, delimiter=",", comments="#")
    if arr.ndim == 1:
        arr = arr.reshape(1, -1)
    if arr.shape[1] < 6:
        raise click.ClickException("CSV 至少需要 6 列：mx,my,mz,rx,ry,rz")
    stats = checkpoint_rmse(arr[:, :3], arr[:, 3:6])
    Path(out).write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    click.echo(f"检查点数量：{stats['count']}")
    click.echo(f"RMSE：{stats['rmse']:.4f} m")
    click.echo(f"P95：{stats['p95']:.4f} m")
    click.echo(f"结果：{out}")


@main.command()
@click.option("--out-dir", default="demo_out", show_default=True)
def demo(out_dir: str) -> None:
    """生成一对合成点云并跑通审计，用于自检和演示。"""
    rng = np.random.default_rng(42)
    reference = rng.uniform(0, 20, size=(4000, 3))
    result = reference + rng.normal(0, 0.01, size=reference.shape)
    # 删掉一部分点，模拟弱纹理/遮挡导致的空洞
    keep = rng.random(len(result)) > 0.02
    result = result[keep]

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    save_points(out / "reference.ply", reference)
    save_points(out / "result.ply", result)

    audit_result, distances = run_audit(
        result_path=out / "result.ply",
        reference_path=out / "reference.ply",
        tolerance=0.05,
    )
    render_report(
        out_path=out / "report.html",
        title="合成数据演示",
        verdict=audit_result.verdict,
        tolerance=audit_result.tolerance,
        accuracy=audit_result.accuracy,
        completeness=audit_result.completeness,
        metrics=audit_result.metrics,
        files=audit_result.files,
        mesh=None,
        notes=audit_result.notes,
        histogram=histogram_svg(distances),
    )
    (out / "metrics.json").write_text(
        json.dumps(audit_result.to_dict(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    click.echo(f"演示完成：{out / 'report.html'}")


if __name__ == "__main__":
    main()
