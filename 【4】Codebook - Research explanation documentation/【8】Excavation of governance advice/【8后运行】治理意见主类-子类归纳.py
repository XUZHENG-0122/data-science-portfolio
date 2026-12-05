# -*- coding: utf-8 -*-
"""
【8】治理意见主类归纳：把几千个子类归到 10 个主类

做法
----
1. 读出【治理意见和建议】里所有出现过的子类标签（约 3 千个）
2. 分批送模型，每个子类归到 10 个主类之一
3. 新增一列【治理意见主类】，一行可能有 1~3 个主类（用 | 分隔）

主类（10 个）
-------------
加强执法与监管 / 完善道路与设施 / 规范上牌与登记 / 禁行与限制 / 保障路权
提升骑行者素质 / 规范停放与充电 / 完善法规与标准 / 优化公共交通 / 其他

用法
----
    python 【8】治理意见主类归纳.py --dry-run
    python 【8】治理意见主类归纳.py
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from collections import Counter
from pathlib import Path

import pandas as pd

API_KEY = ""
BASE_URL = "https://api.deepseek.com/v1"

DEFAULT_INPUT = Path(
    r"C:\Users\Karry Tsuen\Desktop\【8】发掘治理意见和建议"
    r"\【8】治理意见和建议提取结果.xlsx"
)
COL_SUB = "治理意见和建议"
COL_MAIN = "治理意见主类"
COL_SUBC = "治理意见子类"
BATCH = 150

CATS = ["加强执法与监管", "完善道路与设施", "规范上牌与登记", "禁行与限制", "保障路权",
        "提升骑行者素质", "规范停放与充电", "完善法规与标准", "优化公共交通", "其他"]


def resolve_cols(df: pd.DataFrame) -> tuple[str, str]:
    """自动识别：装提取结果的主类列 + 子类列。"""
    sub_cands = ["治理意见和建议（主类）", "治理意见和建议", "治理意见主类"]
    subc_cands = ["治理意见和建议（子类）", "治理意见子类"]

    sub = next((c for c in sub_cands if c in df.columns), None)
    if sub is None:
        sub = next((c for c in df.columns
                    if "治理意见" in str(c) and "子类" not in str(c)
                    and "主类" not in str(c)), None)
    if sub is None:
        raise SystemExit("找不到『治理意见和建议』列，请检查表头")

    subc = next((c for c in subc_cands if c in df.columns), None)
    if subc is None:
        subc = "治理意见和建议（子类）"
    return sub, subc

PROMPT = """下面是从电动自行车评论里提取的诉求标签。请把每个标签归到**一个**主类。

【主类清单】（只能选这 10 个，原样照抄）
1. 加强执法与监管：统一执法标准、加大处罚、重点区域执法（地铁口、路口、人行道）
2. 完善道路与设施：增设/拓宽非机动车道、优化道路规划、补建充电设施
3. 规范上牌与登记：上牌流程、预约、号牌办理与监管、外地牌
4. 禁行与限制：全面禁止、分区域限行、反对一刀切
5. 保障路权：行人路权、非机动车路权、机非分离
6. 提升骑行者素质：宣传、教育、考试、提高意识
7. 规范停放与充电：停放区域、停放管理、入户充电、充电安全
8. 完善法规与标准：立法、明确责任、提高违法成本、车辆技术标准
9. 优化公共交通：公交运力、地铁接驳、替代出行
10. 其他：以上都不属于

【规则】
· 每个标签必须归入且只归入一个主类
· 归不进去就选「其他」，不要自己造新类

【输出】只输出 JSON：
{{"归类": [{{"标签": "加强地铁口执法", "主类": "加强执法与监管"}}]}}

【标签清单】
{labels}
"""


def chat(prompt: str) -> str:
    payload = {
        "model": "deepseek-chat",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.0,
        "max_tokens": 4000,
        "response_format": {"type": "json_object"},
    }
    req = urllib.request.Request(
        BASE_URL + "/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {API_KEY}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=240) as r:
        return json.loads(r.read().decode("utf-8"))["choices"][0]["message"]["content"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    ap.add_argument("--batch", type=int, default=BATCH)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    df = pd.read_excel(args.input, dtype=str).fillna("")
    global COL_SUB, COL_SUBC
    COL_SUB, COL_SUBC = resolve_cols(df)
    print(f"读入 {len(df):,} 行，{len(df.columns)} 列")
    print(f"  主类列：{COL_SUB}  →  子类列：{COL_SUBC}")

    counts: Counter[str] = Counter()
    for v in df[COL_SUB]:
        for x in str(v).split("|"):
            if x.strip():
                counts[x.strip()] += 1
    labels = sorted(counts, key=lambda k: -counts[k])
    print(f"子类标签 {len(labels):,} 个，共 {sum(counts.values()):,} 次")

    if args.dry_run:
        print("[dry-run] 将新增列：", COL_SUBC, "；原列改为 10 个主类")
        return

    mapping: dict[str, str] = {}
    for i in range(0, len(labels), args.batch):
        chunk = labels[i: i + args.batch]
        try:
            raw = chat(PROMPT.replace("{labels}", "\n".join(chunk)))
        except Exception as exc:  # noqa: BLE001
            print(f"  批次 {i} 失败: {exc}", file=sys.stderr)
            continue
        m = re.search(r"\{.*\}", raw or "", re.S)
        if not m:
            continue
        try:
            obj = json.loads(m.group(0))
        except Exception:  # noqa: BLE001
            continue
        for g in obj.get("归类", []) or []:
            if not isinstance(g, dict):
                continue
            lab = str(g.get("标签", "")).strip()
            cat = str(g.get("主类", "")).strip()
            if lab in counts and cat in CATS:
                mapping[lab] = cat
        print(f"  批次 {i//args.batch + 1}/{(len(labels)-1)//args.batch + 1}: "
              f"已归类 {len(mapping):,}")

    # 没归上的算其他
    for lab in labels:
        mapping.setdefault(lab, "其他")

    def to_main(cell: str) -> str:
        out = []
        for x in str(cell).split("|"):
            x = x.strip()
            if not x:
                continue
            c = mapping.get(x, "其他")
            if c not in out:
                out.append(c)
        return "|".join(out[:3])

    # 1) 上一步的标签整体平移到【治理意见子类】
    sub_copy = df[COL_SUB].copy()

    # 2) 原来的那一列，改成主类
    df[COL_SUB] = sub_copy.map(to_main)
    bad = ~df[COL_SUB].map(lambda s: all(x in CATS for x in str(s).split("|") if x))
    if bad.any():
        print(f"⚠ {int(bad.sum())} 行出现非法主类，已改为「其他」")
        df.loc[bad, COL_SUB] = "其他"

    # 3) 子类列放在原列后面
    df[COL_SUBC] = sub_copy
    cols = [c for c in df.columns if c != COL_SUBC]
    cols.insert(cols.index(COL_SUB) + 1, COL_SUBC)
    df = df[cols]

    df.to_excel(args.input, index=False)
    print(f"\n已写回：{args.input.name}")

    final = Counter()
    for v in df[COL_SUB]:
        for x in str(v).split("|"):
            if x:
                final[x] += 1
    print(f"\n主类分布（按行计）：")
    for k, v in final.most_common():
        print(f"  {k:<14} {v:>6}  ({v/len(df):.1%})")


if __name__ == "__main__":
    main()






