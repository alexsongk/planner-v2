"""Planner v2: 用 Claude 生成周末约会方案。

运行：.venv/bin/streamlit run app.py
登录：ant auth login（或设置 ANTHROPIC_API_KEY）
"""

from datetime import date, timedelta
from pathlib import Path

import anthropic
import streamlit as st

MODEL = "claude-haiku-5-5"
# Haiku 5.5 默认开启思考，思考 token 也算进 max_tokens，所以留足余量；用流式调用避免超时。
MAX_TOKENS = 32000
PROMPT_PATH = Path(__file__).parent / "prompts" / "v1.txt"

# Haiku 5.5 价格（美元 / 每百万 token）
PRICE_IN = 0.10
PRICE_OUT = 0.50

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


def upcoming_weekend(today: date) -> tuple[date, date]:
    """即将到来的周六、周日（今天是周日则只返回今天）。"""
    if today.weekday() == 6:
        return today, today
    saturday = today + timedelta(days=(5 - today.weekday()))
    return saturday, saturday + timedelta(days=1)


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


st.set_page_config(page_title="周末约会方案", page_icon="💕", layout="centered")
st.title("💕 周末约会方案")

sat, sun = upcoming_weekend(date.today())

with st.form("prefs"):
    budget = st.radio("预算（两人合计）", BUDGETS, index=2)
    regions = st.multiselect("可以接受的区域", REGIONS, default=["旧金山"])
    likes = st.multiselect("喜欢的类型", TYPES)
    dislikes = st.multiselect("不喜欢的类型", TYPES)
    dates = st.date_input("本周末日期", value=(sat, sun))
    submitted = st.form_submit_button("生成方案", type="primary", use_container_width=True)

if submitted:
    errors = []
    if not regions:
        errors.append("请至少选一个区域。")
    both = set(likes) & set(dislikes)
    if both:
        errors.append(f"「{'、'.join(sorted(both))}」不能既喜欢又不喜欢。")
    if isinstance(dates, (tuple, list)):
        if len(dates) == 0:
            errors.append("请选择日期。")
            start = end = None
        else:
            start, end = dates[0], dates[-1]
    else:
        start = end = dates
    for e in errors:
        st.error(e)

    if not errors:
        system_prompt = PROMPT_PATH.read_text(encoding="utf-8")  # 每次重新读，改完刷新即生效
        user_message = build_user_message(budget, regions, likes, dislikes, start, end)
        client = anthropic.Anthropic()

        try:
            with st.spinner("正在生成…"):
                with client.messages.stream(
                    model=MODEL,
                    max_tokens=MAX_TOKENS,
                    system=system_prompt,
                    messages=[{"role": "user", "content": user_message}],
                ) as stream:
                    st.write_stream(stream.text_stream)
                    message = stream.get_final_message()
        except anthropic.AuthenticationError:
            st.error("登录无效或已过期：在终端运行 `ant auth login` 重新登录后再试。")
            st.stop()
        except anthropic.PermissionDeniedError:
            st.error("当前账号没有调用这个模型的权限。")
            st.stop()
        except anthropic.NotFoundError:
            st.error(f"找不到这个模型：检查模型名 {MODEL} 是否写对。")
            st.stop()
        except anthropic.RateLimitError:
            st.error("请求太频繁，自动重试后仍失败，请稍后再试。")
            st.stop()
        except anthropic.APIStatusError as e:
            st.error(f"API 返回错误（{e.status_code}）：{e.message}")
            st.stop()
        except anthropic.APIConnectionError:
            st.error("连不上 Anthropic 服务器：检查网络连接。")
            st.stop()

        if message.stop_reason == "max_tokens":
            st.warning(f"⚠️ 回答被截断了（达到 max_tokens={MAX_TOKENS}）。")
        elif message.stop_reason == "refusal":
            st.warning("Claude 拒绝回答了这个请求。")

        usage = message.usage
        cost = usage.input_tokens * PRICE_IN / 1e6 + usage.output_tokens * PRICE_OUT / 1e6
        st.divider()
        c1, c2, c3 = st.columns(3)
        c1.metric("输入 tokens", f"{usage.input_tokens:,}")
        c2.metric("输出 tokens", f"{usage.output_tokens:,}", help="包含模型思考用的 token")
        c3.metric("估计费用", f"${cost:.5f}", help="目标：每次低于 $0.01")
        st.caption(f"模型 {message.model} · 提示词 {PROMPT_PATH.name} · 结束原因 {message.stop_reason}")
