# -*- coding: utf-8 -*-
"""
【8】治理意见和建议：提取 + 合并（两步合一）

步骤
----
1. 提取：逐条读原文，抽出说话人**自己提出的具体治理措施**（不是表态、不是抱怨）
2. 合并：把上千种说法交给模型聚类，同义归并成标准标签
3. 输出：一个 xlsx，写到输入文件所在文件夹

用词要求（提取阶段）
--------------------
    ✅ 增设非机动车道、上牌流程简化、加强地铁口执法、外卖骑手纳入管理
    ❌ 应该严管、太乱了、提高素质、政府不行

输出
----
    【8】治理意见和建议提取结果.xlsx
        原表全部列 + 治理意见和建议（合并后的标准标签）

用法
----
    python 【8】治理意见和建议（提取+合并）.py --dry-run
    python 【8】治理意见和建议（提取+合并）.py --limit 50
    python 【8】治理意见和建议（提取+合并）.py
    python 【8】治理意见和建议（提取+合并）.py --skip-merge     # 只提取不合并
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
from pathlib import Path

import pandas as pd

API_KEY = ""
BASE_URL = "https://api.deepseek.com/v1"

DEFAULT_INPUT = Path(
    r"C:\Users\Karry Tsuen\Desktop\【8】发掘治理意见和建议"
    r"\【7】具体单一事件提取结果（上一步最终结果）.xlsx"
)
OUT_NAME = "【8】治理意见和建议提取结果.xlsx"

COL_SEQ = "序号"
COL_TEXT = "原文"
NEW_COL = "治理意见和建议"

MAX_TOKENS = 80
MAX_LABELS = 3
BATCH = 120

EXTRACT_PROMPT = """从这条评论里，提取说话人的【治理诉求】——他对电动自行车管理提出的任何主张。

【两种都要】
A. 具体措施（能落地执行的）：
   增设非机动车道、上牌流程简化、加强地铁口执法、外卖骑手纳入管理、
   充电设施补建、明确禁行区标识、推行电子号牌、全面禁止上路、分区域限行
B. 泛泛的表态、呼吁、口号（也要收，但要归纳成诉求短语）：
   "应该严管"      → 加强执法力度
   "太乱了"        → 加强整治
   "没人管"        → 落实监管责任
   "提高素质"      → 提高骑行者素质
   "政府不行"      → 强化政府责任
   "加强宣传"      → 加强宣传教育
   "一刀切"        → 反对一刀切

【怎么提炼】
· 每条 4~10 个汉字的名词短语，不要写成句子
· 情绪化的抱怨，转成对应的诉求（见上面的对照）
· 最多 3 条

【不要】
· 二手交易、问路、纯闲聊、与电动自行车无关的内容
· 纯感叹、纯表情（"哈哈哈""笑死""绝了"）
· 转述别人的观点或新闻

【评论】
{text}

只输出 JSON：{{"建议": ["加强执法力度"]}}
"""

MERGE_PROMPT = """下面是我们在电动自行车评论里提取出的诉求/建议标签，共 {n} 个。
请把「说的是同一个诉求」的不同说法合并成一组，并给一个标准名。

【要求】
1. 同一诉求的不同措辞必须合并，例如：
   全面禁止上路 / 禁止电动车上路 / 禁电鸡 / 全面禁止电鸡 / 禁止上路 → 全面禁止电动自行车
   增设非机动车道 / 拓宽非机动车道 / 增加非机动车道 / 修非机动车道 → 增设非机动车道
2. 标准名 4~12 个汉字，名词短语，风格统一。
3. 不要合并不同的诉求（例如"增设非机动车道"和"加强执法"是两件事）。
4. 没有同义说法的标签，不要出现在结果里。

【输出】只输出 JSON：
{{"合并": [{{"标准名": "增设非机动车道", "包含": ["拓宽非机动车道", "增加非机动车道"]}}]}}

【标签清单】
{labels}
"""


def call_llm(prompt: str, max_tokens: int = MAX_TOKENS, retries: int = 3) -> str:
    payload = {
        "model": "deepseek-chat",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.0,
        "max_tokens": max_tokens,
        "response_format": {"type": "json_object"},
    }
    for i in range(retries):
        try:
            req = urllib.request.Request(
                BASE_URL.rstrip("/") + "/chat/completions",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json",
                         "Authorization": f"Bearer {API_KEY}"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=120) as resp:
                return json.loads(resp.read().decode("utf-8"))["choices"][0]["message"]["content"]
        except Exception as exc:  # noqa: BLE001
            print(f"  失败 {i+1}/{retries}: {exc}", file=sys.stderr, flush=True)
            time.sleep(min(2 ** i, 10))
    return ""


def clean(x: str) -> str:
    s = str(x or "").strip()
    s = re.sub(r"^[\d一二三四五六七八九十]+[.、)）]\s*", "", s)
    s = s.strip(" \t\r\n\"'“”‘’【】《》()（）:：;；,，。.!！?？|｜/\\-—_、·")
    return re.sub(r"\s+", "", s)


def extract(seq: str, text: str) -> dict:
    raw = call_llm(EXTRACT_PROMPT.format(text=str(text)[:500]))
    labels: list[str] = []
    m = re.search(r"\{.*\}", raw or "", re.S)
    if m:
        try:
            val = json.loads(m.group(0)).get("建议") or []
            if isinstance(val, str):
                val = [val]
            for v in val:
                s = clean(v)
                if 2 <= len(s) <= 12 and s not in labels:
                    labels.append(s)
        except Exception:  # noqa: BLE001
            labels = []
    return {"序号": seq, "建议": "|".join(labels[:MAX_LABELS])}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument("--skip-merge", action="store_true")
    args = ap.parse_args()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    df = pd.read_excel(args.input, dtype=str).fillna("")
    print(f"读入 {len(df):,} 行，{len(df.columns)} 列")

    if NEW_COL in df.columns:
        todo_df = df[df[NEW_COL].str.strip() == ""]
    else:
        todo_df = df
    print(f"待提取：{len(todo_df):,} 行")

    if args.dry_run:
        print("[dry-run] 输出：", args.input.parent / OUT_NAME)
        return

    # ---------- 1. 提取 ----------
    tag = hashlib.md5(EXTRACT_PROMPT.encode("utf-8")).hexdigest()[:8]
    ckpt = Path(tempfile.gettempdir()) / f"治理意见_{tag}.jsonl"
    done: dict[str, str] = {}
    if ckpt.exists() and not args.fresh:
        for line in ckpt.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    r = json.loads(line)
                    done[str(r["序号"])] = r["建议"]
                except Exception:  # noqa: BLE001
                    pass
    print(f"断点：已完成 {len(done):,}")

    todo = [(str(r[COL_SEQ]), str(r[COL_TEXT])) for _, r in todo_df.iterrows()
            if str(r[COL_SEQ]) not in done]
    if args.limit:
        todo = todo[: args.limit]
    print(f"本次处理 {len(todo):,} 条，并发 {args.workers}\n")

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
                    done[str(rec["序号"])] = rec["建议"]
                n += 1
                if n % 500 == 0 or n == len(todo):
                    el = time.time() - t0
                    rate = n / el if el else 0
                    print(f"  进度 {n:,}/{len(todo):,}  {rate:.1f} 条/秒  "
                          f"剩余约 {(len(todo) - n) / rate / 60 if rate else 0:.1f} 分钟")

    df[NEW_COL] = df[COL_SEQ].astype(str).map(lambda s: done.get(s, ""))
    df[NEW_COL] = df[NEW_COL].fillna("")

    counts: Counter[str] = Counter()
    for v in df[NEW_COL]:
        for x in str(v).split("|"):
            if x:
                counts[x] += 1
    filled = int((df[NEW_COL].str.len() > 0).sum())
    print(f"\n提取完成：{filled:,} 行有建议（{filled/len(df):.1%}），"
          f"共 {len(counts)} 种说法")

    # ---------- 2. 合并 ----------
    if not args.skip_merge and counts:
        labels = sorted(counts, key=lambda k: -counts[k])
        mapping: dict[str, str] = {}
        for i in range(0, len(labels), BATCH):
            chunk = labels[i: i + BATCH]
            prompt = MERGE_PROMPT.replace("{n}", str(len(chunk))).replace(
                "{labels}", "\n".join(chunk))
            raw = call_llm(prompt, max_tokens=3000)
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
                canon = str(g.get("标准名", "")).strip()
                if not canon:
                    continue
                for v in g.get("包含", []) or []:
                    v = str(v).strip()
                    if v and v != canon:
                        mapping[v] = canon
            print(f"  合并批次 {i//BATCH + 1}: 已归并 {len(mapping)} 个说法")

        def apply(cell: str) -> str:
            out = []
            for x in str(cell).split("|"):
                x = x.strip()
                if not x:
                    continue
                x = mapping.get(x, x)
                if x not in out:
                    out.append(x)
            return "|".join(out[:3])

        df[NEW_COL] = df[NEW_COL].map(apply)
        print(f"合并完成：{len(mapping)} 个变体归并")

    # ---------- 3. 输出 ----------
    out_path = args.input.parent / OUT_NAME
    df.to_excel(out_path, index=False)
    print(f"\n已写出：{out_path.name}")

    final: Counter[str] = Counter()
    for v in df[NEW_COL]:
        for x in str(v).split("|"):
            if x:
                final[x] += 1
    print(f"\n最终 {len(final)} 个标准标签，{int((df[NEW_COL].str.len()>0).sum()):,} 行有诉求")
    print("\n前 25：")
    for k, v in final.most_common(25):
        print(f"  {k:<18} {v:>5}")


if __name__ == "__main__":
    main()

