"""把 eval/cases.md 里的用例全跑一遍，结果存成 CSV，打分列留空手动填。

用法（在项目根目录）：
  .venv/bin/python eval/run_eval.py                                   # 默认 prompts/v1.txt + claude-haiku-5-5
  .venv/bin/python eval/run_eval.py --prompt prompts/v2.txt           # 换提示词
  .venv/bin/python eval/run_eval.py --model claude-sonnet-5-6         # 换模型
  .venv/bin/python eval/run_eval.py --only 1,4                        # 只跑部分用例
输出文件默认是 eval/results_<提示词名>_<模型名>.csv，例如 eval/results_v1_haiku.csv。
"""

import argparse
import csv
import re
import sys
import time
from datetime import date
from pathlib import Path

import anthropic

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import (  # noqa: E402
    BUDGETS,
    DEFAULT_MODEL,
    DEFAULT_PROMPT,
    ROOT,
    build_user_message,
    estimate_cost,
    request_params,
)

CASES_PATH = ROOT / "eval" / "cases.md"
PRD_PATH = ROOT / "PRD.md"


def split_list(cell: str) -> list[str]:
    cell = cell.strip()
    if cell in ("", "—", "-", "无"):
        return []
    return [x.strip() for x in re.split(r"[、,，]", cell) if x.strip()]


def parse_budget(cell: str) -> str:
    cell = cell.strip()
    for label in BUDGETS:
        if label == cell or label.startswith(cell + "（"):
            return label
    raise ValueError(f"认不出预算档位：{cell!r}（可选：{' / '.join(BUDGETS)}）")


def parse_dates(cell: str) -> tuple[date, date]:
    """'2027-01-09 – 01-10' 或 '2027-01-09' -> (开始, 结束)"""
    parts = [p.strip() for p in re.split(r"\s*[–~—]\s*|\s+-\s+", cell.strip()) if p.strip()]
    start = date.fromisoformat(parts[0])
    if len(parts) == 1:
        return start, start
    end_s = parts[1]
    if len(end_s) == 5:  # 'MM-DD'，沿用开始日期的年份
        end_s = f"{start.year}-{end_s}"
    return start, date.fromisoformat(end_s)


def load_cases(path: Path) -> list[dict]:
    rows = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip().startswith("|")]
    header = [c.strip() for c in rows[0].strip().strip("|").split("|")]
    cases = []
    for line in rows[2:]:  # 跳过表头和分隔行
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        row = dict(zip(header, cells))
        start, end = parse_dates(row["日期"])
        cases.append(
            {
                "id": row["#"],
                "goal": row.get("想测什么", ""),
                "budget": parse_budget(row["预算"]),
                "regions": split_list(row["区域"]),
                "likes": split_list(row["喜欢"]),
                "dislikes": split_list(row["不喜欢"]),
                "start": start,
                "end": end,
            }
        )
    return cases


def load_criteria(path: Path) -> list[str]:
    """读 PRD「好输出的标准」一节里的编号条目，作为打分列名。"""
    text = path.read_text(encoding="utf-8")
    m = re.search(r"^## 5\..*?$(.*?)^## ", text, flags=re.S | re.M)
    if not m:
        raise ValueError("PRD.md 里找不到「## 5. 好输出的标准」一节")
    items = re.findall(r"^\s*(\d+)\.\s*(.+?)\s*$", m.group(1), flags=re.M)
    return [f"标准{n}：{t}" for n, t in items]


def default_out(prompt: Path, model: str) -> Path:
    short = model.split("-")[1] if model.startswith("claude-") else model
    return ROOT / "eval" / f"results_{prompt.stem}_{short}.csv"


def run_case(client, model, system_prompt, user_message) -> dict:
    t0 = time.perf_counter()
    try:
        with client.messages.stream(**request_params(model, system_prompt, user_message)) as stream:
            message = stream.get_final_message()
    except anthropic.APIError as e:
        return {"output": f"[调用失败] {type(e).__name__}: {e}", "stop_reason": "error",
                "seconds": time.perf_counter() - t0, "in": "", "out": "", "cost": ""}
    seconds = time.perf_counter() - t0
    text = "".join(b.text for b in message.content if b.type == "text")
    u = message.usage
    cost = estimate_cost(model, u.input_tokens, u.output_tokens)
    return {"output": text, "stop_reason": message.stop_reason, "seconds": seconds,
            "in": u.input_tokens, "out": u.output_tokens,
            "cost": "" if cost is None else f"{cost:.6f}"}


def main():
    ap = argparse.ArgumentParser(description="跑 eval 用例并导出 CSV")
    ap.add_argument("--prompt", type=Path, default=DEFAULT_PROMPT, help="system 提示词文件（默认 prompts/v1.txt）")
    ap.add_argument("--model", default=DEFAULT_MODEL, help=f"模型（默认 {DEFAULT_MODEL}）")
    ap.add_argument("--out", type=Path, help="输出 CSV（默认 eval/results_<提示词>_<模型>.csv）")
    ap.add_argument("--only", help="只跑这些编号，逗号分隔，例如 1,4")
    ap.add_argument("--force", action="store_true", help="允许覆盖已存在的结果文件")
    args = ap.parse_args()

    prompt_path = args.prompt if args.prompt.is_absolute() else (Path.cwd() / args.prompt)
    system_prompt = prompt_path.read_text(encoding="utf-8")
    out = args.out or default_out(prompt_path, args.model)
    if out.exists() and not args.force:
        sys.exit(f"{out} 已存在（里面可能有你填的分数）。换个 --out，或加 --force 覆盖。")

    cases = load_cases(CASES_PATH)
    if args.only:
        keep = {x.strip() for x in args.only.split(",")}
        cases = [c for c in cases if c["id"] in keep]
    criteria = load_criteria(PRD_PATH)

    header = ["编号", "想测什么", "预算", "区域", "喜欢", "不喜欢", "日期",
              "模型", "提示词", "输入（发给 Claude 的内容）", "Claude 完整输出", "结束原因",
              "输入 tokens", "输出 tokens", "耗时（秒）", "成本（美元）",
              *criteria, "扣分原因"]

    client = anthropic.Anthropic()
    out.parent.mkdir(parents=True, exist_ok=True)
    total_cost = 0.0
    # utf-8-sig：用 Excel / Numbers 打开时中文不乱码
    with out.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(header)
        for i, c in enumerate(cases, 1):
            user_message = build_user_message(c["budget"], c["regions"], c["likes"], c["dislikes"], c["start"], c["end"])
            print(f"[{i}/{len(cases)}] 用例 {c['id']} 运行中…", end=" ", flush=True)
            r = run_case(client, args.model, system_prompt, user_message)
            print(f"{r['stop_reason']}，{r['seconds']:.1f}s，{r['in']}+{r['out']} tokens，${r['cost'] or '?'}")
            if r["cost"]:
                total_cost += float(r["cost"])
            w.writerow([c["id"], c["goal"], c["budget"], "、".join(c["regions"]), "、".join(c["likes"]),
                        "、".join(c["dislikes"]), f"{c['start']} – {c['end']}",
                        args.model, prompt_path.name, user_message, r["output"], r["stop_reason"],
                        r["in"], r["out"], f"{r['seconds']:.1f}", r["cost"],
                        *[""] * len(criteria), ""])
            f.flush()  # 每跑完一组就写盘，中途出错也不丢

    print(f"\n完成 {len(cases)} 组，总成本约 ${total_cost:.4f}。结果：{out}")


if __name__ == "__main__":
    main()
