"""环境自检：告诉客户当前装了什么、能跑哪些 profile。"""

from __future__ import annotations

import importlib.metadata
import importlib.util
import platform
import sys

_PACKAGES = [
    ("numpy", "numpy", "核心：数值计算", "pip install numpy"),
    ("scipy", "scipy", "核心：KDTree / 滤波", "pip install scipy"),
    ("click", "click", "核心：CLI", "pip install click"),
    ("jinja2", "jinja2", "核心：报告模板", "pip install jinja2"),
    ("trimesh", "trimesh", "网格拓扑 / C2M 备选", "pip install 'reconlint[mesh]'"),
    ("open3d", "open3d", "C2M 推荐后端", "pip install 'reconlint[c2m]'"),
    ("PIL", "pillow", "渲染评估 / 纹理", "pip install 'reconlint[render]'"),
    ("laspy", "laspy", "LAS/LAZ 输入", "pip install 'reconlint[las]'"),
    ("weasyprint", "weasyprint", "PDF 导出", "pip install 'reconlint[pdf]'"),
    ("torch", "torch", "LPIPS 依赖", "pip install 'reconlint[lpips]'"),
    ("lpips", "lpips", "LPIPS 感知指标", "pip install 'reconlint[lpips]'"),
]


def _installed(import_name: str) -> tuple[bool, str | None]:
    try:
        if importlib.util.find_spec(import_name) is None:
            return False, None
    except (ImportError, ValueError):
        return False, None
    return True, None


def _version(dist_name: str) -> str | None:
    try:
        return importlib.metadata.version(dist_name)
    except importlib.metadata.PackageNotFoundError:
        return None


def check_environment() -> dict:
    packages = []
    for import_name, dist_name, purpose, install in _PACKAGES:
        installed, _ = _installed(import_name)
        packages.append(
            {
                "import": import_name,
                "package": dist_name,
                "installed": installed,
                "version": _version(dist_name) if installed else None,
                "purpose": purpose,
                "install": install,
            }
        )

    by_import = {item["import"]: item for item in packages}

    def ok(name: str) -> bool:
        return bool(by_import[name]["installed"])

    profiles = {
        "geometry": ok("numpy") and ok("scipy"),
        "mesh": ok("trimesh"),
        "c2m": ok("open3d") or ok("trimesh") or (ok("numpy") and ok("scipy")),
        "render": ok("PIL"),
        "lpips": ok("torch") and ok("lpips"),
        "las": ok("laspy"),
        "pdf": ok("weasyprint"),
    }
    c2m_backend = (
        "open3d" if ok("open3d") else "trimesh" if ok("trimesh") else "numpy"
    )

    return {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "packages": packages,
        "profiles": profiles,
        "c2m_backend": c2m_backend,
        "notes": [
            "C2M 即使没有 open3d/trimesh，也可以用小型 OBJ + numpy 兜底。",
            "渲染 PSNR/SSIM 只需要 pillow；LPIPS 额外需要 torch + lpips。",
            "PDF 需要 weasyprint；不装也可以用浏览器打印。",
        ],
    }


def format_text(report: dict) -> str:
    lines = [
        f"Python {report['python']}",
        report["platform"],
        "",
        "依赖：",
    ]
    for item in report["packages"]:
        if item["installed"]:
            lines.append(f"  ✅ {item['package']:<12} {item['version'] or 'unknown':<12} {item['purpose']}")
        else:
            lines.append(f"  ❌ {item['package']:<12} {'-':<12} {item['purpose']}  → {item['install']}")

    lines.extend(["", "可用能力："])
    labels = {
        "geometry": "几何审计（C2C/GCP/完整度/分区）",
        "mesh": "网格拓扑",
        "c2m": "C2M 点云到网格",
        "render": "渲染评估（PSNR/SSIM）",
        "lpips": "LPIPS 感知指标",
        "las": "LAS/LAZ 输入",
        "pdf": "PDF 导出",
    }
    for key, label in labels.items():
        if key == "c2m" and report.get("c2m_backend") == "numpy":
            lines.append("  ⚠️ C2M 点云到网格（numpy 兜底，仅小型 OBJ）")
            continue
        mark = "✅" if report["profiles"][key] else "❌"
        lines.append(f"  {mark} {label}")

    lines.extend(["", "说明："])
    for note in report["notes"]:
        lines.append(f"  - {note}")
    return "\n".join(lines)
