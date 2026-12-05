# -*- coding: utf-8 -*-
"""
【9A】新增治理痛点类型：具体标签 + 与原有 13 类去重

规则（按作者要求）
------------------
只处理【治理痛点类型 = 无法识别】的行，三种结果：
    1. 不是痛点（闲聊、纯情绪、咨询、与电动车无关）→ 留空
    2. 是痛点，且属于原有 13 类之一 → 写**原来的标签名**（不造新词）
    3. 是痛点，但原有 13 类装不下 → 写一个**具体**的短语（4~10 字，
       风格和原标签一致：遮挡号牌、驶入禁行区、占人行道停车或行驶）

不做抽象归并。只在最后把几乎一模一样的写法（相似度 ≥0.9）收一下。

输出
----
    【9A】新增治理痛点结果.xlsx    原表 + 【新治理痛点类型】

用法
----
    python 【9A】新增治理痛点类型.py --dry-run
    python 【9A】新增治理痛点类型.py --limit 50
    python 【9A】新增治理痛点类型.py --fresh      # 忽略断点，全部重跑
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import tempfile
import threading
import time
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from difflib import SequenceMatcher
from pathlib import Path

import pandas as pd

API_KEY = ""
BASE_URL = "https://api.deepseek.com/v1"

DEFAULT_INPUT = Path(
    r"C:\Users\Karry Tsuen\Desktop\【9】增加其他治理痛点和事件类型"
    r"\【9】新增事件类型结果（含新治理痛点和事件类型，最终版）.xlsx"
)
OUT_NAME = "【9】新增事件类型结果（含新治理痛点和事件类型，最终版）.xlsx"

COL_SEQ = "序号"
COL_TEXT = "原文"
COL_PAIN = "治理痛点类型"
NEW_COL = "新治理痛点类型"
UNKNOWN = "无法识别"

EXISTING = [
    "占人行道停车或行驶", "缺乏道路安全培训", "和机动车抢道", "缺乏非机动车基础设施",
    "驾驶改装电动自行车", "电动自行车不按交通信号灯行驶", "机动车占非机动车道停车",
    "驶入禁行区", "逆行", "超速行驶", "遮挡号牌", "不戴头盔",
]

PROMPT = """这条评论有没有反映一个**电动自行车治理问题**？

【可选的已有类别】（如果属于其中之一，原样抄这个类别名）
{existing}

【判断规则】
1. 不是治理问题 → 返回空数组。
   什么算不是：纯情绪（"太乱了""哈哈哈"）、闲聊、问路、问答咨询
   （"怎么上牌""要预约吗"）、与电动车无关。
2. 属于上面 12 类之一 → 原样返回那个类别名，一个字都不改。
3. 属于治理问题，但上面 12 类都装不下 → 自己想一个**具体**的标签。
   写成和上面那些一样的风格：4~10 个字的名词短语，说的是具体的事，
   不要写成大而空的类别。
   ✅ 好的例子：上牌流程繁琐、上牌预约难、执法标准不一、以罚代管、
      处罚力度不足、外地牌限行、代办黄牛、入户充电隐患、僵尸车占位、
      假牌泛滥、套牌逃避处罚、禁行区标识不清、扣车后取车难
   ❌ 坏的例子：监管缺位、政策问题、管理混乱（太大太虚）
4. 最多 2 个，按重要性排。

【评论】
{text}

只输出 JSON：{{"痛点": ["上牌流程繁琐"]}}
"""


def call_llm(prompt: str, retries: int = 3) -> str:
    payload = {
        "model": "deepseek-chat",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.0,
        "max_tokens": 80,
        "response_format": {"type": "json_object"},
    }
    for i in range(retries):
        try:
            req = urllib.request.Request(
                BASE_URL + "/chat/completions",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json",
                         "Authorization": f"Bearer {API_KEY}"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=90) as resp:
                return json.loads(resp.read().decode("utf-8"))["choices"][0]["message"]["content"]
        except Exception as exc:  # noqa: BLE001
            print(f"  失败 {i+1}/{retries}: {exc}", file=sys.stderr, flush=True)
            time.sleep(min(2 ** i, 8))
    return ""


def clean(x: str) -> str:
    s = re.sub(r"^[\d一二三四五六七八九十]+[.、)）]\s*", "", str(x or ""))
    s = s.strip(" \t\r\n\"'“”‘’【】《》()（）:：;；,，。.!！?？|｜/\\-—_、·")
    return re.sub(r"\s+", "", s)


def extract(seq: str, text: str) -> dict:
    existing = "\n".join(f"· {x}" for x in EXISTING)
    raw = call_llm(PROMPT.replace("{existing}", existing).replace("{text}", str(text)[:500]))
    labels: list[str] = []
    m = re.search(r"\{.*\}", raw or "", re.S)
    if m:
        try:
            obj = json.loads(m.group(0))
            for v in obj.get("痛点") or []:
                s = clean(v)
                if 2 <= len(s) <= 14 and s not in labels:
                    labels.append(s)
        except Exception:  # noqa: BLE001
            pass
    return {"序号": seq, "痛点": "|".join(labels[:2])}


def fuzzy_merge(labels: list[str], counts: Counter, thr: float = 0.9) -> dict[str, str]:
    """只把几乎相同的写法并掉（上牌难 / 上牌困难），阈值很高，不动语义。"""
    ordered = sorted(labels, key=lambda k: -counts[k])
    canon: list[str] = []
    mapping: dict[str, str] = {}
    for lab in ordered:
        hit = None
        for c in canon:
            if lab == c:
                hit = c
                break
            if SequenceMatcher(None, lab, c).ratio() >= thr:
                hit = c
                break
        if hit:
            mapping[lab] = hit
        else:
            canon.append(lab)
    return mapping


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--fresh", action="store_true")
    args = ap.parse_args()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    df = pd.read_excel(args.input, dtype=str).fillna("")
    target = df[df[COL_PAIN] == UNKNOWN]
    print(f"读入 {len(df):,} 行；治理痛点=无法识别 {len(target):,} 条")

    if args.dry_run:
        print("[dry-run] 原地覆盖：", args.input)
        return

    tag = hashlib.md5(PROMPT.encode("utf-8")).hexdigest()[:8]
    ckpt = Path(tempfile.gettempdir()) / f"新痛点_{tag}.jsonl"
    done: dict[str, dict] = {}
    if ckpt.exists() and not args.fresh:
        for line in ckpt.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    r = json.loads(line)
                    done[str(r["序号"])] = r
                except Exception:  # noqa: BLE001
                    pass
    print(f"断点：已完成 {len(done):,}")

    todo = [(str(r[COL_SEQ]), str(r[COL_TEXT])) for _, r in target.iterrows()
            if str(r[COL_SEQ]) not in done]
    if args.limit:
        todo = todo[: args.limit]
    print(f"本次提取 {len(todo):,} 条，并发 {args.workers}\n")

    if todo:
        n = 0
        t0 = time.time()
        lock = threading.Lock()
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futs = {pool.submit(extract, s, x): s for s, x in todo}
            for fut in as_completed(futs):
                try:
                    rec = fut.result()
                except Exception as exc:  # noqa: BLE001
                    print(f"  异常 {exc}", file=sys.stderr)
                    continue
                with lock:
                    with ckpt.open("a", encoding="utf-8") as f:
                        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    done[str(rec["序号"])] = rec
                n += 1
                if n % 500 == 0 or n == len(todo):
                    el = time.time() - t0
                    rate = n / el if el else 0
                    print(f"  进度 {n:,}/{len(todo):,}  {rate:.1f} 条/秒  "
                          f"剩余 {(len(todo)-n)/rate/60 if rate else 0:.0f} 分钟")

    counts: Counter[str] = Counter()
    for r in done.values():
        for x in str(r.get("痛点", "")).split("|"):
            if x:
                counts[x] += 1
    print(f"\n原始标签 {len(counts):,} 种，共 {sum(counts.values()):,} 次")

    labels = sorted(counts, key=lambda k: -counts[k])
    mapping = fuzzy_merge(labels, counts)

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

    seq_map = {str(r["序号"]): str(r.get("痛点", "")) for r in done.values()}
    df[NEW_COL] = df[COL_SEQ].astype(str).map(lambda s: apply(seq_map.get(s, "")))

    final = Counter()
    for v in df[NEW_COL]:
        for x in str(v).split("|"):
            if x:
                final[x] += 1

    import shutil
    bak = args.input.with_suffix(".bak.xlsx")
    if not bak.exists():
        shutil.copy2(args.input, bak)
        print(f"已备份：{bak.name}")
    out_path = args.input
    df.to_excel(out_path, index=False)
    print(f"\n合并近似写法 {len(mapping)} 个")
    print(f"已写出：{out_path}")
    print(f"  {NEW_COL} 非空 {int((df[NEW_COL].str.len()>0).sum()):,} 行，"
          f"{len(final)} 个标签")
    print("\n前 40：")
    for k, v in final.most_common(40):
        print(f"  {k:<20} {v:>5}")


if __name__ == "__main__":
    main()

