#!/usr/bin/env python3
"""生成一对合成点云，方便没有真实数据时跑通流程。

用法：
    python examples/make_demo_data.py --out examples/demo
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

from reconlint.io import save_points


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="examples/demo")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    rng = np.random.default_rng(args.seed)
    reference = rng.uniform(0, 30, size=(8000, 3))
    result = reference + rng.normal(0, 0.01, size=reference.shape)
    result = result[rng.random(len(result)) > 0.02]

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    save_points(out / "reference.ply", reference)
    save_points(out / "result.ply", result)
    print(f"已生成：{out / 'reference.ply'}")
    print(f"已生成：{out / 'result.ply'}")


if __name__ == "__main__":
    main()
