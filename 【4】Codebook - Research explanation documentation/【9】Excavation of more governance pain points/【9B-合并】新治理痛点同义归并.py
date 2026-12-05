# -*- coding: utf-8 -*-
"""
【9A-合并】把新治理痛点里同义的说法收成一个，保住"具体"这条线

规则
----
· 只合并"说的是同一件事"的不同写法：
    上牌难 / 上牌困难 / 上牌不易        → 上牌流程繁琐
    无牌上路 / 无牌电动自行车上路       → 无牌上路
· 禁止把具体问题合并成大类：
    上牌流程繁琐 + 执法标准不一 ≠ 管理问题   ❌
· 目标：把几百种说法收到 100~150 个之间，仍然具体

输出：原地覆盖【新治理痛点类型】列，覆盖前备份为 .bak2.xlsx

用法
----
    python 【9A-合并】新痛点同义归并.py --dry-run
    python 【9A-合并】新痛点同义归并.py
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import urllib.request
from collections import Counter
from pathlib import Path

import pandas as pd

API_KEY = ""
BASE_URL = "https://api.deepseek.com/v1"

DEFAULT_INPUT = Path(
    r"C:\Users\Karry Tsuen\Desktop\【9】增加其他治理痛点和事件类型"
    r"\【9】新增事件类型结果（含新治理痛点和事件类型，最终版）.xlsx"
)
COL = "新治理痛点类型"
BATCH = 80

PROMPT = """下面是电动自行车评论里的治理问题标签。请把**说的是同一件事**的不同写法合并。

【已确定的标准名】（能归入就用这些，不要另起新名）
{canon}

【本批标签】（数字是出现次数，次数多的优先作为标准名）
{labels}

【规则】
1. 只合并同义写法，例如：
   上牌难 / 上牌困难 / 上牌不易 / 上牌麻烦 → 上牌流程繁琐
   无牌上路 / 无牌电动自行车上路 / 无牌车行驶 → 无牌上路
   执法标准不一 / 执法不统一 / 执法尺度不一 → 执法标准不一
1b. **如果某个说法其实就是下面这些原有标签的另一种写法，一律归到原有标签名**：
   {originals}
   例如：不按交通信号灯行驶 → 电动自行车不按交通信号灯行驶
        人行道行驶 / 开上人行道 → 占人行道停车或行驶
        非机动车道被占用 → 机动车占非机动车道停车
        乱闯红灯 → 电动自行车不按交通信号灯行驶
2. **禁止把不同问题合并成一个笼统的大类**。
   ❌ 错误示范：把"上牌流程繁琐""执法标准不一"合并成"管理问题"
   ❌ 错误示范：把"扣车后取车难""无牌上路"合并成"执法问题"
3. 标准名保持具体，4~12 字，名词短语，风格与输入一致。
4. 每个标签都必须出现在某个"包含"里；确实没有同义说法的，让它自己成组。

只输出 JSON：
{{"合并": [{{"标准名": "上牌流程繁琐", "包含": ["上牌难", "上牌困难"]}}]}}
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
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    df = pd.read_excel(args.input, dtype=str).fillna("")
    counts: Counter[str] = Counter()
    for v in df[COL]:
        for x in str(v).split("|"):
            if x.strip():
                counts[x.strip()] += 1
    labels = sorted(counts, key=lambda k: -counts[k])
    print(f"当前 {len(labels)} 个标签，{sum(counts.values()):,} 次")
    if args.dry_run:
        return

    ORIGINALS = [
        "占人行道停车或行驶", "缺乏道路安全培训", "和机动车抢道", "缺乏非机动车基础设施",
        "驾驶改装电动自行车", "电动自行车不按交通信号灯行驶", "机动车占非机动车道停车",
        "驶入禁行区", "逆行", "超速行驶", "遮挡号牌", "不戴头盔",
    ]
    mapping: dict[str, str] = {}
    canon: list[str] = list(ORIGINALS)
    for i in range(0, len(labels), BATCH):
        chunk = labels[i: i + BATCH]
        prompt = (PROMPT.replace("{canon}", "\n".join(canon[-100:]))
                        .replace("{labels}", "\n".join(f"{x}（{counts[x]}）" for x in chunk))
                        .replace("{originals}", "、".join(ORIGINALS)))
        try:
            raw = chat(prompt)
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
        for g in obj.get("合并", []) or []:
            if not isinstance(g, dict):
                continue
            name = str(g.get("标准名", "")).strip()
            if not name:
                continue
            if name not in canon:
                canon.append(name)
            for v in g.get("包含", []) or []:
                v = str(v).strip()
                if v and v != name:
                    mapping[v] = name
        print(f"  批次 {i//BATCH + 1}: 累计归并 {len(mapping)}，标准名 {len(canon)}")

    def apply(cell: str) -> str:
        out = []
        for x in str(cell).split("|"):
            x = x.strip()
            if not x:
                continue
            x = mapping.get(x, x)
            if x not in out:
                out.append(x)
        return "|".join(out[:2])

    df[COL] = df[COL].map(apply)

    bak = args.input.with_name(args.input.stem + ".bak2.xlsx")
    if not bak.exists():
        shutil.copy2(args.input, bak)
        print(f"已备份：{bak.name}")

    df.to_excel(args.input, index=False)

    final: Counter[str] = Counter()
    for v in df[COL]:
        for x in str(v).split("|"):
            if x.strip():
                final[x.strip()] += 1
    print(f"\n合并后：{len(final)} 个标签，{sum(final.values()):,} 次")
    print("\n前 40：")
    for k, v in final.most_common(40):
        print(f"  {k:<22} {v:>4}")


if __name__ == "__main__":
    main()

