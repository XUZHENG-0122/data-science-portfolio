# -*- coding: utf-8 -*-
"""
【6】深度噪音去除（纯 tag + 与电动自行车无关）

作用
----
1. 纯 tag 行：去掉 #...# 和 [话题] 后一个字不剩的，**标黄**
2. 与电动自行车无关的帖子：**整组标黄**

一行都不删，全部留给你自己看、自己删。

判定方式
--------
按帖子（帖子ID）取「主帖 + 最多 10 条评论」作为上下文，让模型判断：
    相关 / 无关 / 存疑
只有「无关」的组标黄；「存疑」不标黄，但会在结果里标出来。

口径
----
· 电动车的买卖、二手交易、上牌、租赁  → 算【相关】
· 摩托车、共享单车与电鸡作比较          → 算【相关】
· 汽车选购、无轨电车、美食、旅游、课程广告 → 算【无关】
· 帖子里只要有一段在实质讨论电鸡，整帖算【相关】（宁可漏判，不可错杀）

输出（输入文件所在文件夹，只生成这一个文件）
----------------------------------------------
【6】已经标黄+去除纯tag.xlsx  —— 结构与输入完全一致（11 列），
                                 黄色行 = 无关帖子 / 纯 tag / 存疑

用法
----
    python 【6】深度噪音去除（纯tag和与电动自行车无关）.py --dry-run
    python 【6】深度噪音去除（纯tag和与电动自行车无关）.py --limit-groups 50
    python 【6】深度噪音去除（纯tag和与电动自行车无关）.py
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pandas as pd

# ==================== 配置 ====================
API_KEY = ""
BASE_URL = "https://api.deepseek.com/v1"
MODEL_PRIMARY = "deepseek-chat"
MODEL_FALLBACK = "deepseek-flash"

DEFAULT_INPUT = Path(
    r"C:\Users\Karry Tsuen\Desktop\【6】深度噪音去除（确保测试结果稳定）"
    r"\【5】所有结果合并（20044开始）（上一步最终结果）.xlsx"
)
OUT_STEM = "【6】已经标黄+去除纯tag"

COL_TEXT = "原文"
COL_POST = "帖子ID"
MARK_COL = "噪音判定"

SAMPLE_COMMENTS = 10
MAX_CHARS = 2500
MAX_TOKENS = 300

PROMPT = """下面是一个社交媒体帖子的内容（主帖 + 部分评论）。

请判断：**这个帖子整体是不是在讨论电动自行车**（也叫电动车、电鸡、电瓶车、小电驴）？

【算相关】使用、治理、政策、执法、事故、火灾、充电、上牌、买卖二手交易、租赁、停放、道路设施。
  · 买卖 / 求购 / 转让电动车的帖子，算相关
  · 提到摩托车、共享单车，并且是和电鸡做比较的，算相关
  · 帖子里只要有一段在实质讨论电鸡，整帖就算相关

【算无关】
  · 与电动自行车无关的话题：美食、探店、旅游、摄影、明星、课程广告、租房
  · 其他交通工具且与电鸡无关：汽车选购、无轨电车、地铁票价
  · 纯表情、纯语气词、完全没有实质内容的闲聊

【存疑】
  · 只有一句话、信息太少、无法判断的

【帖子内容】
{text}

【输出】只输出一行 JSON，不要解释：
{{"判定": "相关|无关|存疑", "理由": "一句话，不超过20字"}}
"""

# ==================== 工具 ====================
_CJK = re.compile(r"[\u4e00-\u9fff]")


def strip_tags(s: str) -> str:
    s = re.sub(r"#[^#]*#", "", s)
    s = re.sub(r"\[[^\]]*\]", "", s)
    return re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]", "", s)


def is_pure_tag(text: str) -> bool:
    t = str(text).strip()
    if len(t) < 2:
        return False
    if not t.startswith("#"):
        return False
    return strip_tags(t) == ""


# ==================== 模型 ====================
class LLM:
    def __init__(self) -> None:
        self.sdk = None
        try:
            from openai import OpenAI  # noqa: PLC0415

            self.sdk = OpenAI(api_key=API_KEY, base_url=BASE_URL, timeout=120)
            self.backend = "openai-sdk"
        except Exception:  # noqa: BLE001
            self.backend = "http"

    def _http(self, model: str, prompt: str, max_tokens: int) -> str:
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.0,
            "max_tokens": max_tokens,
            "stream": False,
            "response_format": {"type": "json_object"},
        }
        req = urllib.request.Request(
            BASE_URL.rstrip("/") + "/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {API_KEY}"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["choices"][0]["message"]["content"]

    def chat(self, model: str, prompt: str, max_tokens: int = MAX_TOKENS) -> str:
        if self.sdk is not None:
            resp = self.sdk.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.0,
                max_tokens=max_tokens,
                response_format={"type": "json_object"},
            )
            return resp.choices[0].message.content or ""
        return self._http(model, prompt, max_tokens)


_llm = LLM()
_active: str | None = None
_lock = threading.Lock()


def get_model() -> str:
    global _active
    if _active:
        return _active
    with _lock:
        if _active:
            return _active
        for m in (MODEL_PRIMARY, MODEL_FALLBACK):
            try:
                _llm.chat(m, "只回答 json：{\"ok\": true}", max_tokens=20)
                print(f"[模型可用] {m}（{_llm.backend}）")
                _active = m
                return m
            except Exception as exc:  # noqa: BLE001
                print(f"[模型不可用] {m} -> {exc}")
    raise RuntimeError("没有可用模型")


def call_llm(prompt: str, retries: int = 4) -> str:
    model = get_model()
    for i in range(retries):
        try:
            out = _llm.chat(model, prompt).strip()
            if out:
                return out
        except Exception as exc:  # noqa: BLE001
            print(f"  调用失败 {i+1}/{retries}: {exc}", file=sys.stderr, flush=True)
            time.sleep(min(2 ** i, 15))
    return ""


# ==================== 单组判定 ====================
def build_context(sub: pd.DataFrame) -> str:
    texts = [str(t).strip() for t in sub[COL_TEXT].tolist() if str(t).strip()]
    if not texts:
        return ""
    main = f"【主帖】{texts[0]}"
    rest = texts[1:]
    if len(rest) > SAMPLE_COMMENTS:
        step = len(rest) / SAMPLE_COMMENTS
        rest = [rest[int(i * step)] for i in range(SAMPLE_COMMENTS)]
    body = "\n".join(f"【评论{i+1}】{t}" for i, t in enumerate(rest))
    ctx = main + ("\n" + body if body else "")
    return ctx[:MAX_CHARS]


def judge(group_id: str, sub: pd.DataFrame) -> dict:
    raw = call_llm(PROMPT.format(text=build_context(sub)))
    verdict, reason = "存疑", ""
    if raw:
        m = re.search(r"\{.*\}", raw, re.S)
        if m:
            try:
                obj = json.loads(m.group(0))
                verdict = str(obj.get("判定", "存疑")).strip()
                reason = str(obj.get("理由", "")).strip()[:40]
            except json.JSONDecodeError:
                pass
    if verdict not in ("相关", "无关", "存疑"):
        verdict = "存疑"
    return {
        "组": group_id,
        "行数": len(sub),
        "判定": verdict,
        "理由": reason,
        "主帖摘要": str(sub[COL_TEXT].iloc[0])[:60] if len(sub) else "",
        "调用失败": not raw,
    }


# ==================== 断点 ====================
class Store:
    def __init__(self, path: Path):
        self.path = path
        self.lock = threading.Lock()
        self.done: set[str] = set()
        if path.exists():
            with path.open("r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        try:
                            self.done.add(str(json.loads(line)["组"]))
                        except Exception:  # noqa: BLE001
                            continue

    def append(self, rec: dict) -> None:
        with self.lock:
            with self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            self.done.add(str(rec["组"]))

    def read_all(self) -> list[dict]:
        out = []
        if self.path.exists():
            with self.path.open("r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        try:
                            out.append(json.loads(line))
                        except Exception:  # noqa: BLE001
                            continue
        return out


# ==================== 主流程 ====================
def main() -> None:
    ap = argparse.ArgumentParser(description="深度噪音去除：纯 tag 直接删 + 无关帖子标黄")
    ap.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    ap.add_argument("--out-dir", type=Path, default=None, help="默认：输入文件所在目录")
    ap.add_argument("--limit-groups", type=int, default=None)
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--fresh", action="store_true")
    args = ap.parse_args()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    input_path: Path = args.input
    if not input_path.is_file():
        sys.exit(f"找不到输入文件：{input_path}")

    out_dir: Path = args.out_dir or input_path.parent
    out_xlsx = out_dir / f"{OUT_STEM}.xlsx"

    print("=" * 64)
    print("深度噪音去除：纯 tag + 与电动自行车无关")
    print("=" * 64)

    df = pd.read_excel(input_path, dtype=str).fillna("")
    print(f"读入 {len(df):,} 行，{len(df.columns)} 列")

    # ---- 1. 纯 tag 行：只标黄，不删 ----
    pure = df[COL_TEXT].map(is_pure_tag)
    print(f"纯 tag 行（去掉 tag 后无内容）：{int(pure.sum()):,} → 标黄")


    # ---- 2. 分组（按帖子ID；空的按 10 条一批） ----
    df["_gid"] = df[COL_POST].astype(str).str.strip()
    empty = df["_gid"] == ""
    if empty.any():
        chunk = 10
        idx = 0
        for i in df.index[empty]:
            df.at[i, "_gid"] = f"_无ID_{idx // chunk}"
            idx += 1

    groups = df.groupby("_gid", sort=False)
    total_groups = groups.ngroups
    print(f"待判定 {total_groups:,} 个帖子（含无ID行合并成的 {idx // chunk + 1 if idx else 0} 批）")

    if args.dry_run:
        print(f"\n[dry-run] 将输出：{out_xlsx.name}")
        return

    todo = [(g, sub) for g, sub in groups]
    if args.limit_groups:
        todo = todo[: args.limit_groups]
    print(f"本次处理 {len(todo):,} 个帖子，并发 {args.workers}\n")

    records: dict[str, dict] = {}
    rec_lock = threading.Lock()

    if todo:
        get_model()
        t0 = time.time()
        done = 0
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futs = {pool.submit(judge, g, sub): g for g, sub in todo}
            for fut in as_completed(futs):
                try:
                    rec = fut.result()
                except Exception as exc:  # noqa: BLE001
                    rec = {"组": futs[fut], "行数": 0, "判定": "存疑",
                           "理由": f"异常:{exc}"[:40], "主帖摘要": "", "调用失败": True}
                with rec_lock:
                    records[str(rec["组"])] = rec
                done += 1
                if done % 200 == 0 or done == len(todo):
                    el = time.time() - t0
                    rate = done / el if el else 0
                    print(f"  进度 {done:,}/{len(todo):,}  {rate:.1f} 组/秒  "
                          f"剩余约 {(len(todo) - done) / rate / 60 if rate else 0:.1f} 分钟")

    # ---- 3. 计算判定（不写进表，只用来涂色） ----
    marks = df["_gid"].astype(str).map(lambda g: records.get(g, {}).get("判定", "存疑"))
    marks = marks.mask(pure, "纯tag")
    df = df.drop(columns=["_gid"])

    vc = marks.value_counts().to_dict()
    print(f"\n判定分布（按行）：{vc}")

    # ---- 4. 写 xlsx 并标黄 ----
    print("正在写 Excel（标黄）……")
    from openpyxl import load_workbook  # noqa: PLC0415
    from openpyxl.styles import PatternFill  # noqa: PLC0415

    df.to_excel(out_xlsx, index=False)
    wb = load_workbook(out_xlsx)
    ws = wb.active
    yellow = PatternFill(start_color="FFFF00", end_color="FFFF00", fill_type="solid")
    painted = 0
    for row, mark in zip(ws.iter_rows(min_row=2, max_row=ws.max_row), marks.tolist()):
        if mark in ("无关", "纯tag", "存疑"):
            for cell in row:
                cell.fill = yellow
            painted += 1
    wb.save(out_xlsx)

    print(f"已写出：{out_xlsx.name}")
    print(f"  标黄 {painted:,} 行（无关 + 纯tag + 存疑）")
    print(f"  总行数 {len(df):,}，{len(df.columns)} 列，一行都没删")
    print("\n打开 xlsx，黄色就是要删的，你自己一条条看。")


if __name__ == "__main__":
    main()



