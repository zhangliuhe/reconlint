"""领域异常：用于把“数据/环境问题”和“业务不合格”区分开。"""

from __future__ import annotations


class ReconLintError(Exception):
    """所有可预期错误的基类。"""


class DataError(ReconLintError, ValueError):
    """输入数据不合法：为空、格式错误、列数不足、含 NaN 等。"""


class DependencyError(ReconLintError):
    """可选依赖缺失。"""
