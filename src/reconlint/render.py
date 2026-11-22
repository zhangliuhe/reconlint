"""渲染质量评估：PSNR / SSIM / 可选 LPIPS。"""

from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
from jinja2 import Environment, FileSystemLoader

from . import __version__
from .constants import SCHEMA_VERSION
from .errors import DataError
from .metrics.rendering import evaluate_pair, image_suffixes, load_image
from .references import build_rendering_basis

_TEMPLATE_DIR = Path(__file__).parent / "templates"


def collect_pairs(
    *,
    rendered_dir: str | Path | None = None,
    reference_dir: str | Path | None = None,
    manifest: str | Path | None = None,
) -> list[dict]:
    """收集渲染图/参考图配对。

    两种方式：
    1. manifest CSV：name,rendered,reference（路径相对 manifest）
    2. 两个目录：按相对路径同名配对
    """
    if manifest:
        return _pairs_from_manifest(Path(manifest))
    if not rendered_dir or not reference_dir:
        raise DataError("需要同时提供 --rendered 和 --reference，或使用 --manifest")

    root = Path(rendered_dir)
    reference_root = Path(reference_dir)
    if not root.is_dir():
        raise DataError(f"渲染图目录不存在：{root}")
    if not reference_root.is_dir():
        raise DataError(f"参考图目录不存在：{reference_root}")

    suffixes = image_suffixes()
    pairs: list[dict] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in suffixes:
            continue
        relative = path.relative_to(root)
        reference = reference_root / relative
        pairs.append(
            {
                "name": relative.with_suffix("").as_posix(),
                "rendered": str(path),
                "reference": str(reference),
            }
        )

    if not pairs:
        raise DataError(f"在 {root} 下没有找到影像（支持 {', '.join(sorted(suffixes))}）")
    return pairs


def _pairs_from_manifest(path: Path) -> list[dict]:
    if not path.exists():
        raise DataError(f"manifest 不存在：{path}")
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        required = {"rendered", "reference"}
        if not required.issubset(set(reader.fieldnames or [])):
            raise DataError("manifest CSV 需要列：name,rendered,reference")

        pairs: list[dict] = []
        for index, row in enumerate(reader, 1):
            rendered = Path(row["rendered"])
            reference = Path(row["reference"])
            if not rendered.is_absolute():
                rendered = (path.parent / rendered).resolve()
            if not reference.is_absolute():
                reference = (path.parent / reference).resolve()
            pairs.append(
                {
                    "name": row.get("name") or f"pair-{index}",
                    "rendered": str(rendered),
                    "reference": str(reference),
                }
            )
    if not pairs:
        raise DataError("manifest 中没有配对")
    return pairs


def evaluate_render(
    pairs: list[dict],
    *,
    min_psnr: float = 30.0,
    min_ssim: float = 0.90,
    max_lpips: float | None = None,
    use_lpips: bool = False,
) -> dict:
    rows: list[dict] = []
    ok_values: list[dict] = []

    for pair in pairs:
        row = {
            "name": pair.get("name", ""),
            "psnr": None,
            "ssim": None,
            "lpips": None,
            "error": None,
        }
        try:
            rendered = load_image(pair["rendered"])
            reference = load_image(pair["reference"])
            metrics = evaluate_pair(rendered, reference, use_lpips=use_lpips)
            row.update(metrics)
            ok_values.append(metrics)
        except Exception as exc:  # noqa: BLE001 - 单张图失败不中断其他图
            row["error"] = str(exc) or exc.__class__.__name__
        rows.append(row)

    if ok_values:
        psnr = np.array([item["psnr"] for item in ok_values], dtype=np.float64)
        ssim = np.array([item["ssim"] for item in ok_values], dtype=np.float64)
        lpips_values = [
            item["lpips"] for item in ok_values if item["lpips"] is not None
        ]
        summary = {
            "total": len(rows),
            "ok": len(ok_values),
            "errors": len(rows) - len(ok_values),
            "mean_psnr": float(np.mean(psnr)),
            "min_psnr": float(np.min(psnr)),
            "max_psnr": float(np.max(psnr)),
            "mean_ssim": float(np.mean(ssim)),
            "min_ssim": float(np.min(ssim)),
            "max_ssim": float(np.max(ssim)),
            "mean_lpips": float(np.mean(lpips_values)) if lpips_values else None,
        }
    else:
        summary = {
            "total": len(rows),
            "ok": 0,
            "errors": len(rows),
            "mean_psnr": None,
            "min_psnr": None,
            "max_psnr": None,
            "mean_ssim": None,
            "min_ssim": None,
            "max_ssim": None,
            "mean_lpips": None,
        }

    psnr_ok = summary["mean_psnr"] is not None and summary["mean_psnr"] >= min_psnr
    ssim_ok = summary["mean_ssim"] is not None and summary["mean_ssim"] >= min_ssim
    lpips_ok = True
    if use_lpips and max_lpips is not None:
        lpips_ok = (
            summary["mean_lpips"] is not None
            and summary["mean_lpips"] <= max_lpips
        )

    if summary["errors"]:
        verdict = "错误"
    elif psnr_ok and ssim_ok and lpips_ok:
        verdict = "合格"
    else:
        verdict = "不合格"

    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "tool": {"name": "reconlint", "version": __version__},
        "profile": "rendering",
        "pairs": rows,
        "summary": summary,
        "thresholds": {
            "min_psnr": float(min_psnr),
            "min_ssim": float(min_ssim),
            "max_lpips": float(max_lpips) if max_lpips is not None else None,
            "lpips_enabled": bool(use_lpips),
        },
        "checks": {
            "psnr": {"value": summary["mean_psnr"], "limit": min_psnr, "passed": psnr_ok},
            "ssim": {"value": summary["mean_ssim"], "limit": min_ssim, "passed": ssim_ok},
            "lpips": {
                "value": summary["mean_lpips"],
                "limit": max_lpips,
                "passed": lpips_ok if use_lpips and max_lpips is not None else None,
            },
        },
        "verdict": verdict,
        "evaluation_basis": build_rendering_basis(),
        "disclaimer": (
            "渲染指标受分辨率、曝光、色调映射和压缩影响。"
            "必须在同一渲染管线、同一分辨率、同一后处理下比较。"
            "PSNR/SSIM/LPIPS 衡量的是图像相似度，不等同于几何精度或法定验收。"
        ),
    }


def write_render_report(summary: dict, out_path: str | Path, title: str) -> Path:
    env = Environment(loader=FileSystemLoader(str(_TEMPLATE_DIR)), autoescape=True)
    template = env.get_template("render_report.html.j2")
    html = template.render(title=title, data=summary)
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return out


def summary_exit_code(summary: dict) -> int:
    if summary["verdict"] == "错误":
        return 4
    if summary["verdict"] == "合格":
        return 0
    return 1


def write_render_json(summary: dict, path: str | Path) -> Path:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False),
        encoding="utf-8",
    )
    return out


def empty_summary() -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "verdict": "错误",
        "pairs": [],
        "summary": {"total": 0, "ok": 0, "errors": 0},
    }
