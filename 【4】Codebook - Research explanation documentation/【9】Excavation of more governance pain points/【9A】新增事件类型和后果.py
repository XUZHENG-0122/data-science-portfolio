# -*- coding: utf-8 -*-
"""
【9】新增事件类型和后果：自由提取 → 聚类合并 → 写回表格

和「新增治理痛点」同一套思路，但针对事件：
    只收「已经发生的具体事情」，压力测试下宁可漏，不可硬造。

三步
----
1. 提取：只处理【事件类型和后果 = 无法识别】的行
     属于原有 7 类 → 返回空
     只是观点/抱怨/咨询/反问 → 返回空
     确实发生了别的什么事 → 4~8 字概括
2. 合并：把提取到的说法聚成若干类
3. 写回：新增【新事件类型和后果】列

输出
----
    【9】新增事件类型结果.xlsx（放在输入文件所在文件夹）

用法
----
    python 【9】新增事件类型和后果.py --dry-run
    python 【9】新增事件类型和后果.py --limit 100
    python 【9】新增事件类型和后果.py
    python 【9】新增事件类型和后果.py --skip-extract   # 只重新聚类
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
    r"C:\Users\Karry Tsuen\Desktop\【9】增加其他治理痛点和事件类型"
    r"\【9A】新增治理痛点结果（差事件类型）.xlsx"
)
OUT_NAME = "【9B】新增事件类型结果.xlsx"

COL_SEQ = "序号"
COL_TEXT = "原文"
COL_EVENT = "事件类型和后果"
NEW_COL = "新事件类型和后果"
UNKNOWN = "无法识别"

CLUSTER_BATCH = 60

EXISTING = [
    "被有关部门扣车或处罚", "发生交通事故", "火灾",
    "当事人驾车逃逸", "当事人在事故中受伤", "当事人在事故中死亡",
]

EXTRACT_PROMPT = """这条评论里，有没有提到**已经发生的一件具体的事**（与电动自行车有关）？

【先判断：是否已被下面的现有类别覆盖】
{existing}

如果属于上面任何一类 → 返回空数组，不要重复标。

【再判断：是不是真的发生了事】
· 只是观点、抱怨、建议、反问、咨询（"应该管管""太乱了""怎么上牌"）→ 返回空数组
· 只是传闻/听说/假设 → 返回空数组
· "差点撞到""差点出事" → 返回空数组（没发生）

【如果确实发生了别的事】
用 4~8 个汉字概括，例如：
车辆被盗、电池被偷、头盔被盗、车辆损坏、被人恶意破坏、
赔偿纠纷、理赔困难、维修纠纷、保险拒赔、维修点欺诈、车辆自燃、
电池爆炸、刹车失灵、车架断裂、充电起火、被扣车后物品丢失。
· 最多 2 个，按重要性排
· 只写事情本身，不要写地名、时间、金额

【评论】
{text}

只输出 JSON：{{"新事件": ["车辆被盗"]}}
"""

CLUSTER_PROMPT = """下面是从评论里提取的「事件类型」短语。请按语义合并成大类别。

【已确定的类别】（能归入就用这些，不要另起新名）
{canon}

【本批短语】（数字是出现次数）
{labels}

【规则】
1. 同一类事件合并，例：
   车辆被盗 / 电池被偷 / 头盔被盗 → 车辆与配件被盗
   赔偿纠纷 / 理赔困难 / 保险拒赔 → 事故赔偿纠纷
2. 类别名 4~10 个汉字，名词短语。
3. 不同事件不要合并。
4. 每个短语都必须出现在某个"包含"里。

只输出 JSON：
{{"合并": [{{"类别": "车辆与配件被盗", "包含": ["车辆被盗", "电池被偷"]}}]}}
"""


def call_llm(prompt: str, max_tokens: int = 80, retries: int = 3) -> str:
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
                BASE_URL + "/chat/completions",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json",
                         "Authorization": f"Bearer {API_KEY}"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=180) as resp:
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
    raw = call_llm(
        EXTRACT_PROMPT.replace("{existing}", existing).replace("{text}", str(text)[:500]))
    labels: list[str] = []
    m = re.search(r"\{.*\}", raw or "", re.S)
    if m:
        try:
            obj = json.loads(m.group(0))
            for v in obj.get("新事件") or []:
                s = clean(v)
                if 2 <= len(s) <= 12 and s not in labels:
                    labels.append(s)
        except Exception:  # noqa: BLE001
            pass
    return {"序号": seq, "新事件": "|".join(labels[:2])}


def cluster(labels: list[str], counts: Counter) -> dict[str, str]:
    mapping: dict[str, str] = {}
    canon: list[str] = []
    for i in range(0, len(labels), CLUSTER_BATCH):
        chunk = labels[i: i + CLUSTER_BATCH]
        prompt = (CLUSTER_PROMPT
                  .replace("{canon}", "\n".join(canon[-60:]) or "（暂无）")
                  .replace("{labels}", "\n".join(f"{x}（{counts[x]}）" for x in chunk)))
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
            name = str(g.get("类别", "")).strip()
            if not name:
                continue
            if name not in canon:
                canon.append(name)
            for v in g.get("包含", []) or []:
                v = str(v).strip()
                if v and v != name:
                    mapping[v] = name
        print(f"  聚类批次 {i//CLUSTER_BATCH + 1}: 已归并 {len(mapping)}，类别 {len(canon)}")

    for lab in labels:
        mapping.setdefault(lab, "其他")
    return mapping


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument("--skip-extract", action="store_true")
    args = ap.parse_args()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    df = pd.read_excel(args.input, dtype=str).fillna("")
    target = df[df[COL_EVENT] == UNKNOWN]
    print(f"读入 {len(df):,} 行；事件=无法识别 {len(target):,} 条")

    if args.dry_run:
        print("[dry-run] 输出：", args.input.parent / OUT_NAME)
        return

    tag = hashlib.md5(EXTRACT_PROMPT.encode("utf-8")).hexdigest()[:8]
    ckpt = Path(tempfile.gettempdir()) / f"新事件_{tag}.jsonl"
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

    if not args.skip_extract:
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
        for x in str(r.get("新事件", "")).split("|"):
            if x:
                counts[x] += 1
    print(f"\n提取到 {sum(counts.values()):,} 个短语，{len(counts):,} 种说法")

    labels = sorted(counts, key=lambda k: -counts[k])
    mapping = cluster(labels, counts) if labels else {}
    merged: Counter[str] = Counter()
    for k, v in counts.items():
        merged[mapping.get(k, "其他")] += v

    print(f"\n合并成 {len(merged)} 类：")
    for k, v in merged.most_common():
        print(f"  {k:<18} {v:>5}")

    def to_new(cell: str) -> str:
        out = []
        for x in str(cell).split("|"):
            x = x.strip()
            if not x:
                continue
            c = mapping.get(x, "其他")
            if c not in out:
                out.append(c)
        return "|".join(out[:2])

    seq_map = {str(r["序号"]): str(r.get("新事件", "")) for r in done.values()}
    df[NEW_COL] = df[COL_SEQ].astype(str).map(lambda s: to_new(seq_map.get(s, "")))

    out_path = args.input.parent / OUT_NAME
    df.to_excel(out_path, index=False)
    print(f"\n已写出：{out_path}")
    print(f"  {NEW_COL} 非空 {int((df[NEW_COL].str.len()>0).sum()):,} 行")


if __name__ == "__main__":
    main()

