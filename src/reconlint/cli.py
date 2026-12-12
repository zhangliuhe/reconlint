"""命令行入口。

退出码：
    0 合格 / 1 不合格 / 2 参数错误 / 3 需复核 / 4 执行错误
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import click
import numpy as np
from click.core import ParameterSource

from . import __version__
from .batch import run_batch
from .batch_render import run_batch_render
from .combine import combine as combine_metrics
from .combine import load_inputs, write_combined_json, write_combined_report
from .constants import (
    EXIT_ERROR,
    EXIT_USAGE,
    VERDICT_REVIEW,
    VERDICT_TO_EXIT,
)
from .core import run_audit
from .errors import ReconLintError
from .export import write_partitions_csv
from .io import load_gcp_pairs, save_points
from .metrics.accuracy import checkpoint_rmse
from .metrics.texture import texture_stats
from .render import (
    collect_pairs,
    evaluate_render,
    summary_exit_code,
    write_render_json,
    write_render_report,
)
from .report import histogram_svg, render_pdf, render_report


def _die(message: str, code: int = EXIT_ERROR) -> None:
    click.echo(f"错误：{message}", err=True)
    raise SystemExit(code)


def _run_guarded(func) -> None:
    """把可预期异常转成中文错误 + 独立退出码，避免 traceback。"""
    try:
        func()
    except ReconLintError as exc:
        _die(str(exc))
    except (ValueError, OSError) as exc:
        _die(str(exc) or exc.__class__.__name__)


@click.group()
@click.version_option(__version__, prog_name="reconlint")
def main() -> None:
    """无人机三维重建质量审计：精度、完整度、检查点、网格、报告。"""


@main.command()
@click.option("--result", "result_path", required=True, type=click.Path(exists=True), help="重建结果点云")
@click.option("--reference", "reference_path", required=True, type=click.Path(exists=True), help="参考点云")
@click.option("--tol", default=0.05, show_default=True, type=float, help="完整度容差（米）")
@click.option("--max-rmse", default=None, type=float, help="RMSE 阈值（米），默认等于 --tol")
@click.option("--min-completeness", default=0.95, show_default=True, type=click.FloatRange(0, 1), help="完整度下限（0-1）")
@click.option("--gcp", "gcp_path", default=None, type=click.Path(exists=True), help="可选检查点 CSV：mx,my,mz,rx,ry,rz")
@click.option("--mesh", "mesh_path", default=None, type=click.Path(exists=True), help="结果网格文件（拓扑指标）")
@click.option("--reference-mesh", "reference_mesh", default=None, type=click.Path(exists=True), help="参考网格，用于 C2M 精度")
@click.option("--c2m-backend", default="auto", show_default=True, type=click.Choice(["auto", "open3d", "trimesh", "numpy"]), help="C2M 计算后端")
@click.option("--crs", default="未指定", show_default=True, help="坐标系，例如 EPSG:32650")
@click.option("--units", default="m", show_default=True, help="单位（m / cm / mm）")
@click.option("--voxel-size", default=None, type=float, help="体素降采样边长（米），用于统一密度")
@click.option("--min-points", default=100, show_default=True, type=int, help="最小点数，低于则拒绝")
@click.option("--grid", default=4, show_default=True, type=int, help="分区网格数（0 关闭，>=2 启用）")
@click.option("--heatmap-axis", default="xy", show_default=True, type=click.Choice(["xy", "xz", "yz"]), help="热力图投影轴")
@click.option("--max-cell-rmse", default=None, type=float, help="最差格 RMSE 阈值（米），用于发现局部超限")
@click.option("--standard", default="未指定", show_default=True, help="引用的标准/规范，例如 CH/Z 3003-2010")
@click.option("--basis", "contract_basis", default="未指定", show_default=True, help="合同/项目依据，例如 合同第 5.2 条")
@click.option("--evidence", multiple=True, help="补充评价依据，可重复，例如 'DJI Terra 用户手册 v4.0 (2024)'")
@click.option("--strict", is_flag=True, help="严格模式：需复核也返回失败")
@click.option("--out", default="report.html", show_default=True, help="HTML 报告路径")
@click.option("--pdf", default=None, help="可选 PDF 输出路径（需要 [pdf] 依赖）")
@click.option("--partitions-csv", default=None, help="可选分区统计 CSV 输出路径")
@click.option("--json-out", default=None, help="指标 JSON 路径，默认与报告同目录")
@click.option("--title", default="三维重建质量审计", show_default=True)
@click.pass_context
def audit(
    ctx: click.Context,
    result_path: str,
    reference_path: str,
    tol: float,
    max_rmse: float | None,
    min_completeness: float,
    gcp_path: str | None,
    mesh_path: str | None,
    reference_mesh: str | None,
    c2m_backend: str,
    crs: str,
    units: str,
    voxel_size: float | None,
    min_points: int,
    grid: int,
    heatmap_axis: str,
    max_cell_rmse: float | None,
    standard: str,
    contract_basis: str,
    evidence: tuple[str, ...],
    strict: bool,
    out: str,
    pdf: str | None,
    partitions_csv: str | None,
    json_out: str | None,
    title: str,
) -> None:
    """跑一次完整审计，输出 HTML 报告和 JSON 指标。"""

    def _work() -> None:
        if not math.isfinite(tol) or tol <= 0:
            _die("--tol 必须是大于 0 的有限数", EXIT_USAGE)
        if max_rmse is not None and (not math.isfinite(max_rmse) or max_rmse <= 0):
            _die("--max-rmse 必须是大于 0 的有限数", EXIT_USAGE)
        if voxel_size is not None and (not math.isfinite(voxel_size) or voxel_size <= 0):
            _die("--voxel-size 必须是大于 0 的有限数", EXIT_USAGE)
        if grid < 0 or grid == 1:
            _die("--grid 必须为 0（关闭）或 >=2", EXIT_USAGE)
        if max_cell_rmse is not None and grid < 2:
            _die("--max-cell-rmse 需要 --grid >= 2", EXIT_USAGE)
        if partitions_csv is not None and grid < 2:
            _die("--partitions-csv 需要 --grid >= 2", EXIT_USAGE)
        if max_cell_rmse is not None and (
            not math.isfinite(max_cell_rmse) or max_cell_rmse <= 0
        ):
            _die("--max-cell-rmse 必须是大于 0 的有限数", EXIT_USAGE)
        if c2m_backend != "auto" and reference_mesh is None:
            _die("--c2m-backend 需要配合 --reference-mesh 使用", EXIT_USAGE)

        out_path = Path(out)
        json_path = Path(json_out) if json_out else out_path.with_name("metrics.json")
        if out_path.resolve() == json_path.resolve():
            _die("--out 与 --json-out 不能是同一个文件", EXIT_USAGE)

        def _source(name: str) -> str:
            src = ctx.get_parameter_source(name)
            if src == ParameterSource.COMMANDLINE:
                return "项目指定"
            if src == ParameterSource.ENVIRONMENT:
                return "环境变量"
            return "工程默认"

        threshold_sources = {
            "tolerance": _source("tol"),
            "max_rmse": _source("max_rmse") if max_rmse is not None else _source("tol"),
            "min_completeness": _source("min_completeness"),
            "max_cell_rmse": (
                _source("max_cell_rmse") if max_cell_rmse is not None else "未启用"
            ),
        }

        audit_result, distances = run_audit(
            result_path=result_path,
            reference_path=reference_path,
            tolerance=tol,
            max_rmse=max_rmse,
            min_completeness=min_completeness,
            mesh_path=mesh_path,
            gcp_path=gcp_path,
            reference_mesh_path=reference_mesh,
            c2m_backend=c2m_backend,
            crs=crs,
            units=units,
            voxel_size=voxel_size,
            min_points=min_points,
            grid=grid,
            heatmap_axis=heatmap_axis,
            max_cell_rmse=max_cell_rmse,
            standard=standard,
            contract_basis=contract_basis,
            threshold_sources=threshold_sources,
            extra_evidence=list(evidence),
        )

        render_report(
            audit=audit_result,
            out_path=out_path,
            title=title,
            histogram=histogram_svg(distances, tolerance=tol),
        )

        if pdf:
            pdf_path = render_pdf(out_path, pdf)
            click.echo(f"PDF：{pdf_path}")

        json_path.parent.mkdir(parents=True, exist_ok=True)
        json_path.write_text(
            json.dumps(audit_result.to_dict(), ensure_ascii=False, indent=2, allow_nan=False),
            encoding="utf-8",
        )

        if partitions_csv and audit_result.partitions:
            csv_path = write_partitions_csv(audit_result.partitions, partitions_csv)
            click.echo(f"分区 CSV：{csv_path}")

        click.echo(f"结论：{audit_result.verdict}")
        click.echo(
            f"依据：{audit_result.basis['threshold_source']}"
            f"（标准：{audit_result.basis['standard']}；"
            f"合同：{audit_result.basis['contract']}）"
        )
        click.echo(
            f"点云 RMSE：{audit_result.accuracy['rmse']:.4f} m"
            f"（阈值 {audit_result.max_rmse} m）"
        )
        click.echo(
            f"完整度：{audit_result.completeness['completeness'] * 100:.2f}%"
            f"（下限 {audit_result.min_completeness * 100:.1f}%）"
        )
        if audit_result.gcp:
            click.echo(f"检查点 RMSE：{audit_result.gcp['rmse']:.4f} m")
        if audit_result.c2m:
            click.echo(
                f"C2M RMSE：{audit_result.c2m['rmse']:.4f} m"
                f"（后端 {audit_result.c2m['backend']}）"
            )
        if audit_result.partitions:
            summary = audit_result.partitions["summary"]
            if summary.get("max_cell_rmse") is not None:
                click.echo(f"最差格 RMSE：{summary['max_cell_rmse']:.4f} m")
            if summary.get("min_cell_completeness") is not None:
                click.echo(
                    f"最差格完整度：{summary['min_cell_completeness'] * 100:.2f}%"
                )
        if audit_result.warnings:
            click.echo(f"警告：{len(audit_result.warnings)} 条（见报告）")
        click.echo(f"报告：{out_path}")
        click.echo(f"指标：{json_path}")

        code = VERDICT_TO_EXIT[audit_result.verdict]
        if strict and audit_result.verdict == VERDICT_REVIEW:
            code = 1
        raise SystemExit(code)

    _run_guarded(_work)


@main.command()
@click.option("--pairs", required=True, type=click.Path(exists=True), help="检查点 CSV：mx,my,mz,rx,ry,rz")
@click.option("--out", default="gcp_report.json", show_default=True)
def gcp(pairs: str, out: str) -> None:
    """用已知对应关系的检查点计算 RMSE。"""

    def _work() -> None:
        arr = load_gcp_pairs(pairs)
        stats = checkpoint_rmse(arr[:, :3], arr[:, 3:6])
        out_path = Path(out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps(stats, ensure_ascii=False, indent=2, allow_nan=False),
            encoding="utf-8",
        )
        click.echo(f"检查点数量：{stats['count']}")
        click.echo(f"RMSE：{stats['rmse']:.4f} m")
        click.echo(f"P95：{stats['p95']:.4f} m")
        click.echo(f"结果：{out_path}")

    _run_guarded(_work)


@main.command()
@click.option("--json-output", is_flag=True, help="输出 JSON")
def doctor(json_output: bool) -> None:
    """检查环境与可选依赖，告诉客户能跑哪些 profile。"""
    from .doctor import check_environment, format_text

    report = check_environment()
    if json_output:
        click.echo(json.dumps(report, ensure_ascii=False, indent=2))
        return
    click.echo(format_text(report))


@main.command()
@click.option("--json-output", is_flag=True, help="输出 JSON")
def references(json_output: bool) -> None:
    """列出内置评价依据（论文 / 标准 / 软件 / 厂商文档）。"""
    from .references import REFERENCES

    if json_output:
        click.echo(json.dumps(REFERENCES, ensure_ascii=False, indent=2))
        return

    click.echo(f"{'ID':<22}{'类型':<10}引用")
    click.echo("-" * 100)
    for item in REFERENCES:
        click.echo(f"{item['id']:<22}{item['type']:<10}{item['citation']}")


@main.command()
@click.option("--image", required=True, type=click.Path(exists=True), help="纹理影像路径")
@click.option("--out", default=None, help="可选 JSON 输出路径")
def texture(image: str, out: str | None) -> None:
    """计算纹理清晰度（Laplacian 方差）。"""

    def _work() -> None:
        stats = texture_stats(image)
        if not stats.get("available"):
            _die(stats.get("reason", "纹理指标不可用"))
        text = json.dumps(stats, ensure_ascii=False, indent=2)
        if out:
            out_path = Path(out)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(text, encoding="utf-8")
            click.echo(f"结果：{out_path}")
        else:
            click.echo(text)

    _run_guarded(_work)


@main.command()
@click.option("--out-dir", default="demo_out", show_default=True)
def demo(out_dir: str) -> None:
    """生成一对合成点云并跑通审计，用于自检和演示。"""

    def _work() -> None:
        rng = np.random.default_rng(42)
        reference = rng.uniform(0, 20, size=(6000, 3))
        result = reference + rng.normal(0, 0.01, size=reference.shape)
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
            min_points=3,
            command_override="reconlint demo --out-dir <out-dir>",
        )
        render_report(
            audit=audit_result,
            out_path=out / "report.html",
            title="合成数据演示",
            histogram=histogram_svg(distances, tolerance=0.05),
        )
        (out / "metrics.json").write_text(
            json.dumps(audit_result.to_dict(), ensure_ascii=False, indent=2, allow_nan=False),
            encoding="utf-8",
        )
        click.echo(f"演示完成：{out / 'report.html'}")
        click.echo(f"结论：{audit_result.verdict}")

    _run_guarded(_work)


@main.command()
@click.option("--manifest", required=True, type=click.Path(exists=True), help="JSON 或 CSV 任务清单")
@click.option("--out", default="batch_out", show_default=True, help="汇总输出目录")
@click.option("--tol", default=0.05, show_default=True, type=float, help="默认完整度容差（米）")
@click.option("--max-rmse", default=None, type=float, help="默认 RMSE 阈值（米），不填等于 --tol")
@click.option("--min-completeness", default=0.95, show_default=True, type=click.FloatRange(0, 1), help="默认完整度下限")
@click.option("--grid", default=4, show_default=True, type=int, help="分区网格数（0 关闭）")
@click.option("--heatmap-axis", default="xy", show_default=True, type=click.Choice(["xy", "xz", "yz"]), help="热力图投影轴")
@click.option("--min-points", default=100, show_default=True, type=int, help="每个任务的最小点数")
@click.option("--strict", is_flag=True, help="严格模式：需复核也返回失败")
def batch(
    manifest: str,
    out: str,
    tol: float,
    max_rmse: float | None,
    min_completeness: float,
    grid: int,
    heatmap_axis: str,
    min_points: int,
    strict: bool,
) -> None:
    """批量审计多个数据集，输出汇总报告、CSV 与趋势图。"""

    def _work() -> None:
        summary, code = run_batch(
            manifest_path=manifest,
            out_dir=out,
            defaults={
                "tol": tol,
                "max_rmse": max_rmse,
                "min_completeness": min_completeness,
                "grid": grid,
                "heatmap_axis": heatmap_axis,
                "min_points": min_points,
            },
            strict=strict,
        )
        counts = summary["counts"]
        click.echo(f"总体结论：{summary['overall']}")
        click.echo(
            f"任务：{counts['total']}（合格 {counts['pass']} / "
            f"需复核 {counts['review']} / 不合格 {counts['fail']} / 错误 {counts['error']}）"
        )
        click.echo(f"汇总：{Path(out) / 'summary.html'}")
        raise SystemExit(code)

    _run_guarded(_work)


@main.command()
@click.option("--rendered", default=None, type=click.Path(exists=True, file_okay=False), help="渲染图目录")
@click.option("--reference", "reference_dir", default=None, type=click.Path(exists=True, file_okay=False), help="参考图目录")
@click.option("--manifest", default=None, type=click.Path(exists=True), help="CSV：name,rendered,reference")
@click.option("--min-psnr", default=30.0, show_default=True, type=float, help="平均 PSNR 下限（dB）")
@click.option("--min-ssim", default=0.90, show_default=True, type=click.FloatRange(0, 1), help="平均 SSIM 下限")
@click.option("--max-lpips", default=None, type=float, help="平均 LPIPS 上限（需 --lpips）")
@click.option("--lpips", is_flag=True, help="计算 LPIPS（需要 torch + lpips）")
@click.option("--out", default="render_report.html", show_default=True, help="HTML 报告路径")
@click.option("--json-out", default=None, help="JSON 路径，默认 render_metrics.json")
@click.option("--pdf", default=None, help="可选 PDF 输出路径")
@click.option("--title", default="渲染质量评估", show_default=True)
def render(
    rendered: str | None,
    reference_dir: str | None,
    manifest: str | None,
    min_psnr: float,
    min_ssim: float,
    max_lpips: float | None,
    lpips: bool,
    out: str,
    json_out: str | None,
    pdf: str | None,
    title: str,
) -> None:
    """评估 3DGS / NeRF 渲染图：PSNR、SSIM、可选 LPIPS。"""

    def _work() -> None:
        if not math.isfinite(min_psnr) or min_psnr <= 0:
            _die("--min-psnr 必须是大于 0 的有限数", EXIT_USAGE)
        if not 0 <= min_ssim <= 1:
            _die("--min-ssim 必须在 [0, 1]", EXIT_USAGE)
        if max_lpips is not None and (not math.isfinite(max_lpips) or max_lpips <= 0):
            _die("--max-lpips 必须是大于 0 的有限数", EXIT_USAGE)
        if not manifest and not (rendered and reference_dir):
            _die("需要 --manifest，或同时提供 --rendered 与 --reference", EXIT_USAGE)

        use_lpips = lpips or max_lpips is not None
        pairs = collect_pairs(
            rendered_dir=rendered,
            reference_dir=reference_dir,
            manifest=manifest,
        )
        summary = evaluate_render(
            pairs,
            min_psnr=min_psnr,
            min_ssim=min_ssim,
            max_lpips=max_lpips,
            use_lpips=use_lpips,
        )

        out_path = write_render_report(summary, out, title)
        json_path = Path(json_out) if json_out else out_path.with_name("render_metrics.json")
        write_render_json(summary, json_path)

        if pdf:
            pdf_path = render_pdf(out_path, pdf)
            click.echo(f"PDF：{pdf_path}")

        stats = summary["summary"]
        click.echo(f"结论：{summary['verdict']}")
        click.echo(f"图像对：{stats['total']}（成功 {stats['ok']} / 错误 {stats['errors']}）")
        if stats["mean_psnr"] is not None:
            click.echo(f"平均 PSNR：{stats['mean_psnr']:.2f} dB")
            click.echo(f"平均 SSIM：{stats['mean_ssim']:.4f}")
        if stats["mean_lpips"] is not None:
            click.echo(f"平均 LPIPS：{stats['mean_lpips']:.4f}")
        click.echo(f"报告：{out_path}")
        click.echo(f"指标：{json_path}")

        raise SystemExit(summary_exit_code(summary))

    _run_guarded(_work)


@main.command()
@click.option("--geometry-metrics", default=None, type=click.Path(exists=True), help="几何审计 metrics.json")
@click.option("--render-metrics", default=None, type=click.Path(exists=True), help="渲染评估 render_metrics.json")
@click.option("--geometry-report", default=None, type=click.Path(exists=True), help="几何报告 HTML")
@click.option("--render-report", default=None, type=click.Path(exists=True), help="渲染报告 HTML")
@click.option("--out", default="combined_report.html", show_default=True, help="总览 HTML 路径")
@click.option("--json-out", default=None, help="总览 JSON 路径，默认 combined_metrics.json")
@click.option("--title", default="项目质量评估", show_default=True)
def combine(
    geometry_metrics: str | None,
    render_metrics: str | None,
    geometry_report: str | None,
    render_report: str | None,
    out: str,
    json_out: str | None,
    title: str,
) -> None:
    """合并几何审计与渲染评估，生成项目级总览。"""

    def _work() -> None:
        if not geometry_metrics and not render_metrics:
            _die("至少提供 --geometry-metrics 或 --render-metrics", EXIT_USAGE)

        geometry, rendering = load_inputs(geometry_metrics, render_metrics)
        out_path = Path(out)
        data = combine_metrics(
            geometry_metrics=geometry,
            rendering_metrics=rendering,
            geometry_report=geometry_report,
            render_report=render_report,
            out_dir=out_path.parent,
        )
        write_combined_report(data, out_path, title)
        json_path = Path(json_out) if json_out else out_path.with_name("combined_metrics.json")
        write_combined_json(data, json_path)

        click.echo(f"总体结论：{data['overall']}")
        if data["geometry"]:
            click.echo(f"几何：{data['geometry']['verdict']}")
        if data["rendering"]:
            click.echo(f"渲染：{data['rendering']['verdict']}")
        click.echo(f"总览：{out_path}")
        click.echo(f"指标：{json_path}")
        raise SystemExit(data["exit_code"])

    _run_guarded(_work)


@main.command(name="batch-render")
@click.option("--manifest", required=True, type=click.Path(exists=True), help="JSON 或 CSV 渲染任务清单")
@click.option("--out", default="batch_render_out", show_default=True, help="汇总输出目录")
@click.option("--min-psnr", default=30.0, show_default=True, type=float, help="默认 PSNR 下限（dB）")
@click.option("--min-ssim", default=0.90, show_default=True, type=click.FloatRange(0, 1), help="默认 SSIM 下限")
@click.option("--max-lpips", default=None, type=float, help="默认 LPIPS 上限")
@click.option("--lpips", is_flag=True, help="计算 LPIPS（需要 torch + lpips）")
def batch_render(
    manifest: str,
    out: str,
    min_psnr: float,
    min_ssim: float,
    max_lpips: float | None,
    lpips: bool,
) -> None:
    """批量渲染回归，输出汇总与 PSNR/SSIM 趋势。"""

    def _work() -> None:
        summary, code = run_batch_render(
            manifest_path=manifest,
            out_dir=out,
            defaults={
                "min_psnr": min_psnr,
                "min_ssim": min_ssim,
                "max_lpips": max_lpips,
                "lpips": lpips,
            },
        )
        counts = summary["counts"]
        click.echo(f"总体结论：{summary['overall']}")
        click.echo(
            f"任务：{counts['total']}（合格 {counts['pass']} / "
            f"不合格 {counts['fail']} / 错误 {counts['error']}）"
        )
        click.echo(f"汇总：{Path(out) / 'summary.html'}")
        raise SystemExit(code)

    _run_guarded(_work)


if __name__ == "__main__":
    main()
