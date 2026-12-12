"""reconlint：无人机三维重建质量审计工具。

设计原则：
1. 核心依赖轻量（numpy / scipy / click / jinja2），开箱即用。
2. 重依赖（trimesh / open3d / pillow）放在可选 extra 中，按需安装。
3. 所有指标可复现：同样的输入，同样的输出。
"""

__version__ = "0.1.1"

__all__ = ["__version__"]
