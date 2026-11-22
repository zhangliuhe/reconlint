"""退出码与结论常量。

退出码契约（重要，qc_gate 依赖它）：
    0 = 合格
    1 = 不合格
    2 = 参数/用法错误（Click 默认）
    3 = 需复核
    4 = 执行错误（数据、IO、依赖、配置）
"""

from __future__ import annotations

EXIT_PASS = 0
EXIT_FAIL = 1
EXIT_USAGE = 2
EXIT_REVIEW = 3
EXIT_ERROR = 4

VERDICT_PASS = "合格"
VERDICT_FAIL = "不合格"
VERDICT_REVIEW = "需复核"

VERDICT_TO_EXIT = {
    VERDICT_PASS: EXIT_PASS,
    VERDICT_FAIL: EXIT_FAIL,
    VERDICT_REVIEW: EXIT_REVIEW,
}

SCHEMA_VERSION = "1.0"
