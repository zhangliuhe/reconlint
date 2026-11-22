"""渲染质量指标：PSNR、SSIM、可选 LPIPS。

PSNR / SSIM 只依赖 numpy + scipy；LPIPS 需要 torch + lpips（重依赖，可选）。
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from ..errors import DataError, DependencyError

_LPIPS_MODEL = None
_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp", ".ppm"}


def image_suffixes() -> set[str]:
    return set(_IMAGE_SUFFIXES)


def load_image(path: str | Path) -> np.ndarray:
    """读取影像为 HxWx3 的 float64，范围 [0, 1]。"""
    p = Path(path)
    if not p.exists():
        raise DataError(f"影像不存在：{p}")

    if p.suffix.lower() == ".ppm":
        return _load_ppm(p)

    try:
        from PIL import Image
    except ImportError as exc:
        raise DependencyError(
            "读取 PNG/JPG/TIF 需要 pillow，请执行：pip install 'reconlint[image]'"
        ) from exc

    image = Image.open(p).convert("RGB")
    return np.asarray(image, dtype=np.float64) / 255.0


def _load_ppm(path: Path) -> np.ndarray:
    """最小 P6 PPM 读取器，便于零依赖测试。"""
    raw = path.read_bytes()
    tokens: list[bytes] = []
    index = 0
    while len(tokens) < 4:
        while index < len(raw) and raw[index : index + 1].isspace():
            index += 1
        if index >= len(raw):
            break
        if raw[index : index + 1] == b"#":
            while index < len(raw) and raw[index : index + 1] not in b"\r\n":
                index += 1
            continue
        start = index
        while index < len(raw) and not raw[index : index + 1].isspace():
            index += 1
        tokens.append(raw[start:index])

    if len(tokens) < 4 or tokens[0] != b"P6":
        raise DataError(f"只支持 P6 PPM：{path}")
    width, height = int(tokens[1]), int(tokens[2])
    index += 1  # 跳过 maxval 后的单个空白
    expected = width * height * 3
    data = raw[index : index + expected]
    if len(data) != expected:
        raise DataError(f"PPM 数据不完整：{path}")
    array = np.frombuffer(data, dtype=np.uint8).reshape(height, width, 3)
    return array.astype(np.float64) / 255.0


def to_gray(image: np.ndarray) -> np.ndarray:
    image = np.asarray(image, dtype=np.float64)
    if image.ndim == 2:
        return image
    if image.ndim != 3 or image.shape[2] < 3:
        raise DataError(f"影像维度不支持：{image.shape}")
    return image[:, :, :3].mean(axis=2)


def compute_psnr(rendered: np.ndarray, reference: np.ndarray, data_range: float = 1.0) -> float:
    """PSNR（dB）。完全相同时封顶 100 dB，避免 inf 进入 JSON。"""
    a = np.asarray(rendered, dtype=np.float64)
    b = np.asarray(reference, dtype=np.float64)
    _check_same_shape(a, b)
    mse = float(np.mean((a - b) ** 2))
    if mse <= 1e-15:
        return 100.0
    return float(10.0 * math.log10((data_range**2) / mse))


def compute_ssim(rendered: np.ndarray, reference: np.ndarray, data_range: float = 1.0) -> float:
    """灰度 SSIM，使用 Gaussian 窗口（sigma=1.5）。"""
    from scipy.ndimage import gaussian_filter

    a = to_gray(rendered)
    b = to_gray(reference)
    _check_same_shape(a, b)

    sigma = 1.5
    truncate = 3.5
    mu_a = gaussian_filter(a, sigma=sigma, truncate=truncate)
    mu_b = gaussian_filter(b, sigma=sigma, truncate=truncate)
    sigma_a2 = gaussian_filter(a * a, sigma=sigma, truncate=truncate) - mu_a * mu_a
    sigma_b2 = gaussian_filter(b * b, sigma=sigma, truncate=truncate) - mu_b * mu_b
    sigma_ab = gaussian_filter(a * b, sigma=sigma, truncate=truncate) - mu_a * mu_b

    c1 = (0.01 * data_range) ** 2
    c2 = (0.03 * data_range) ** 2
    numerator = (2 * mu_a * mu_b + c1) * (2 * sigma_ab + c2)
    denominator = (mu_a**2 + mu_b**2 + c1) * (sigma_a2 + sigma_b2 + c2)
    ssim_map = numerator / np.maximum(denominator, 1e-12)
    return float(np.mean(ssim_map))


def lpips_distance(rendered: np.ndarray, reference: np.ndarray) -> float:
    """LPIPS（越低越好）。需要 torch + lpips。"""
    global _LPIPS_MODEL

    a = to_gray(rendered)
    b = to_gray(reference)
    _check_same_shape(a, b)

    try:
        import lpips
        import torch
    except ImportError as exc:
        raise DependencyError(
            "LPIPS 需要 torch 和 lpips，请执行：pip install 'reconlint[lpips]'"
        ) from exc

    if _LPIPS_MODEL is None:
        _LPIPS_MODEL = lpips.LPIPS(net="alex", verbose=False).eval()

    def to_tensor(image: np.ndarray):
        tensor = torch.from_numpy(image).float().unsqueeze(0).unsqueeze(0)
        tensor = tensor.repeat(1, 3, 1, 1)
        return tensor * 2.0 - 1.0

    with torch.no_grad():
        value = _LPIPS_MODEL(to_tensor(a), to_tensor(b))
    return float(value.item())


def evaluate_pair(
    rendered: np.ndarray, reference: np.ndarray, *, use_lpips: bool = False
) -> dict:
    result = {
        "psnr": compute_psnr(rendered, reference),
        "ssim": compute_ssim(rendered, reference),
        "lpips": None,
    }
    if use_lpips:
        result["lpips"] = lpips_distance(rendered, reference)
    return result


def _check_same_shape(a: np.ndarray, b: np.ndarray) -> None:
    if a.shape != b.shape:
        raise DataError(f"影像尺寸不一致：{a.shape} vs {b.shape}")
