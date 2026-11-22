"""纹理指标：清晰度（Laplacian 方差）与影像尺寸。可选依赖 pillow。"""

from __future__ import annotations

from pathlib import Path

import numpy as np


def texture_stats(path: str | Path) -> dict:
    try:
        from PIL import Image
    except ImportError:
        return {
            "available": False,
            "reason": "未安装 pillow，执行 pip install 'reconlint[image]' 后可用",
        }

    image = Image.open(path).convert("L")
    arr = np.asarray(image, dtype=np.float64)
    if arr.ndim != 2 or arr.size == 0:
        return {"available": False, "reason": "影像为空或格式不支持"}

    # 4 邻域 Laplacian，方差越大通常越清晰
    laplacian = (
        -4.0 * arr[1:-1, 1:-1]
        + arr[:-2, 1:-1]
        + arr[2:, 1:-1]
        + arr[1:-1, :-2]
        + arr[1:-1, 2:]
    )
    return {
        "available": True,
        "width": int(image.width),
        "height": int(image.height),
        "sharpness": float(np.var(laplacian)),
    }
