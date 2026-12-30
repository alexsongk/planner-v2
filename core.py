"""app.py 和 eval/run_eval.py 共用的部分：输入格式、请求参数、价格。

两边都从这里取，保证 eval 测的就是 App 实际发出的请求。
"""

from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent
DEFAULT_MODEL = "claude-haiku-5-5"
DEFAULT_PROMPT = ROOT / "prompts" / "v1.txt"
# Haiku 5.5 默认开启思考，思考 token 也算进 max_tokens，所以留足余量；用流式调用避免超时。
MAX_TOKENS = 32000

BUDGETS = [
    "免费",
    "$（两人 <$50）",
    "$$（两人 $50–120）",
    "$$$（两人 $120–250）",
    "$$$$（两人 $250+）",
]
REGIONS = ["旧金山", "半岛", "南湾", "东湾", "北湾", "在家"]
TYPES = ["户外", "美食", "展览", "运动", "演出", "手作", "宅家"]
WEEKDAYS = "一二三四五六日"

# 美元 / 每百万 token（输入, 输出）
PRICES = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-6": (2.00, 10.00),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-opus-5-6": (4.00, 20.00),
    "claude-opus-5-5": (4.00, 20.00),
    "claude-fable-5-2": (8.00, 40.00),
    "claude-haiku-4-5": (1.00, 5.00),
}


def fmt_day(d: date) -> str:
    return f"{d.isoformat()}（周{WEEKDAYS[d.weekday()]}）"


def build_user_message(budget, regions, likes, dislikes, start, end) -> str:
    days = fmt_day(start) if start == end else f"{fmt_day(start)} 到 {fmt_day(end)}"
    return "\n".join(
        [
            f"预算（两人合计）：{budget}",
            f"可以接受的区域：{'、'.join(regions)}",
            f"喜欢的类型：{'、'.join(likes) if likes else '没有特别偏好'}",
            f"不喜欢的类型：{'、'.join(dislikes) if dislikes else '无'}",
            f"本周末日期：{days}",
            "",
            "请给出 3 个约会方案。",
        ]
    )


def request_params(model: str, system_prompt: str, user_message: str) -> dict:
    """传给 client.messages.stream(**params) 的参数。"""
    return {
        "model": model,
        "max_tokens": MAX_TOKENS,
        "system": system_prompt,
        "messages": [{"role": "user", "content": user_message}],
    }


def estimate_cost(model: str, input_tokens: int, output_tokens: int) -> float | None:
    if model not in PRICES:
        return None
    p_in, p_out = PRICES[model]
    return input_tokens * p_in / 1e6 + output_tokens * p_out / 1e6
