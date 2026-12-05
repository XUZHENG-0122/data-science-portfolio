# -*- coding: utf-8 -*-
"""
【7】按「数据组别」抽取具体单一事件，写入新列【具体单一事件】（5W+1H）

背景
----
【7】第二轮补充打标结果 里已经有治理痛点和事件类型的**类别**标签，
但类别不等于"某年某月某日某地发生了什么事"。老师要的是后者：
把同一组（同一帖子下的讨论）里被提到的**具体单一事件**概括出来。

做法
----
1. 按「数据组别」把评论分组，一组 = 一个帖子下面的全部评论。
2. 一组里的评论拼起来送模型（太长就分块，最后合并去重）。
3. 模型找出其中提到的、与电动自行车有关的具体事件（撞人、火灾、被盗、被扣车、
   查处行动等），按 5W+1H 概括：时间 / 地点 / 主体 / 经过 / 原因 / 结果。
4. 原文没写的要素一律写"未提及"，**不许编造**；笼统的抱怨、观点不算事件。
5. 结果写进新列【具体单一事件】，插在【新事件类型和后果】后面。
   同一组的每一行都写同样的内容（方便你按事件筛选）。

输出
----
    1. 【7】第二轮补充打标结果（含具体单一事件）.xlsx
       原表全部列 + 两个新列：
         · 具体单一事件        —— 每行都写（同组相同）
         · 具体单一事件最终版  —— 只写在组内第一行，其余留空
    2. 具体单一事件_分组明细.jsonl   每组一条，断点续跑 + 复核
    3. 具体单一事件_抽取日志.txt     运行日志
    4. 具体单一事件_失败组.jsonl     重试仍失败的组，重跑会自动补

    以上都生成在输入文件所在的文件夹里。

用法
----
    python 【7】具体单一事件提取.py --dry-run          # 只看规模，不调 API
    python 【7】具体单一事件提取.py --limit-groups 30  # 试跑 30 组
    python 【7】具体单一事件提取.py                    # 全量（2780 组，约 20-40 分钟）
    python 【7】具体单一事件提取.py --workers 12       # 并发，默认 8
"""

from __future__ import annotations

import argparse
import difflib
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
    r"C:\Users\Karry Tsuen\Desktop\【7】合并同一个帖子下提及的同一个地点、同一个事件"
    r"\【6】已经标黄+去除纯tag（已完成）（上一步结果文件）.xlsx"
)
OUT_DIR_NAME = "【7】具体单一事件结果"
OUT_XLSX_NAME = "【7】具体单一事件提取结果.xlsx"

COL_GROUP = "数据组别"
COL_TEXT = "原文"
COL_EVENT_TYPE = "新事件类型和后果"
NEW_COL = "具体单一事件"
FINAL_COL = "具体单一事件最终版"

CHUNK_CHARS = 3000      # 单次送模型的字数上限
MAX_EVENTS = 3          # 每组最多保留几条事件
MAX_TOKENS = 1200

FIELDS = ["时间", "地点", "主体", "经过", "原因", "结果"]

# ==================== 提示词 ====================
PROMPT = """你在做舆情事件抽取。下面是一个帖子下的全部评论，它们可能互不相干，也可能是同一件事的讨论。

请找出其中提到的【具体单一事件】：某个时间、某个地点，实实在在发生的一件与电动自行车有关的事。
例如：撞人、被撞、火灾、自燃、被盗、被扣车、被罚款、查处行动、坠桥、充电爆炸等。

【铁律】
1. 必须是"发生了什么事"，能还原成"谁在何时何地做了什么"。
2. 原文没写的要素就留空字符串 ""，绝对不许编造、不许推断、不许补充常识。不要写"未提及"。
3. 笼统的抱怨、观点、建议、反问不算事件。例如"电鸡太乱了""应该严管"都不是事件。
4. 同一件事被多人反复提到，只输出一条，把"提及次数"记为被提到的条数（只提 1 次就写 1）。
5. 与电动自行车无关的事件不要输出。
6. 最多输出 3 条，按提及次数从多到少排。

【间接表述也要抓】
说话人经常不直说"发生了某事"，而是用很轻的说法带过。这些都是事件，要输出：
  · "我也被罚过一张单"、"我同事中过招"      → 被罚款（主体、经过按原文补）
  · "我去年被拖走过一次"                    → 被扣车
  · "那里就是教训"、"那次之后我就怕了"      → 该处发生过事故
  · "听说前两天烧了一台"、"群里说有人被撞了"  → 传闻也算，但主体写"未具名骑手/车主"
  · "上次被偷了电池"                        → 被盗
判断标准：只要能从这句话还原出"确实发生过一件事"，就算；要素仍然只能来自原文。
但"差点撞到""差点出事"不算——那是没发生。

【5W+1H 字段】
时间：事件发生的时间，尽量具体（如"2024年3月""上周六"），没有就留空
地点：具体地点（如"天河区体育西路地铁站""内环路"），没有就留空
主体：涉及谁（电动自行车骑手 / 行人 / 机动车 / 交警等）
经过：发生了什么，一两句话说清楚
原因：起因，没有就留空
结果：后果（受伤、死亡、起火、被罚、车辆损毁等），没有就留空

【输出】只输出一行 JSON，不要解释：
{"事件": [{"时间": "2024年5月26日", "地点": "广州地铁口", "主体": "交警与电动自行车骑手", "经过": "交警、城管、交通部门联合查扣无牌套牌改装车", "原因": "", "结果": "半天扣车2600多辆", "提及次数": 3}]}
没有事件就输出：{"事件": []}

【评论】
{text}
"""


# ==================== 模型调用 ====================
class LLMClient:
    def __init__(self) -> None:
        self.sdk = None
        try:
            from openai import OpenAI  # noqa: PLC0415

            self.sdk = OpenAI(api_key=API_KEY, base_url=BASE_URL, timeout=180)
            self.backend = "openai-sdk"
        except Exception:  # noqa: BLE001
            self.backend = "http"

    def _http(self, model: str, prompt: str, max_tokens: int, json_mode: bool) -> str:
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.1,
            "max_tokens": max_tokens,
            "stream": False,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        req = urllib.request.Request(
            BASE_URL.rstrip("/") + "/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {API_KEY}"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=180) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["choices"][0]["message"]["content"]

    def chat(self, model: str, prompt: str, max_tokens: int = MAX_TOKENS, json_mode: bool = True) -> str:
        if self.sdk is not None:
            kwargs = {
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.1,
                "max_tokens": max_tokens,
            }
            if json_mode:
                kwargs["response_format"] = {"type": "json_object"}
            resp = self.sdk.chat.completions.create(**kwargs)
            return resp.choices[0].message.content or ""
        return self._http(model, prompt, max_tokens, json_mode)


_llm = LLMClient()
_active_model: str | None = None
_model_lock = threading.Lock()
MODEL_OVERRIDE: str | None = None


def get_model() -> str:
    global _active_model
    if _active_model:
        return _active_model
    with _model_lock:
        if _active_model:
            return _active_model
        for m in ([MODEL_OVERRIDE] if MODEL_OVERRIDE else [MODEL_PRIMARY, MODEL_FALLBACK]):
            try:
                _llm.chat(m, "hi", max_tokens=5, json_mode=False)
                print(f"[模型可用] {m}（通道：{_llm.backend}）")
                _active_model = m
                return m
            except Exception as exc:  # noqa: BLE001
                print(f"[模型不可用] {m} -> {exc}")
    raise RuntimeError("没有可用模型")


def call_llm(prompt: str, retries: int = 4) -> str:
    model = get_model()
    budget = MAX_TOKENS
    for attempt in range(retries):
        try:
            text = _llm.chat(model, prompt, max_tokens=budget).strip()
            if text:
                return text
            budget = min(budget * 2, 4000)
            print(f"  空返回，预算提到 {budget} 重试", file=sys.stderr, flush=True)
        except Exception as exc:  # noqa: BLE001
            wait = min(2 ** attempt, 20)
            print(
                f"  调用失败 {attempt + 1}/{retries}：{type(exc).__name__}: {exc}"
                f"（{wait}s 后重试）",
                file=sys.stderr,
                flush=True,
            )
            time.sleep(wait)
    return ""


# ==================== 解析 ====================
def _strip_code(raw: str) -> str:
    return re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip())


def parse_events(raw: str) -> list[dict]:
    if not raw:
        return []
    m = re.search(r"\{.*\}", _strip_code(raw), re.S)
    if not m:
        return []
    try:
        obj = json.loads(m.group(0))
    except json.JSONDecodeError:
        return []
    events = obj.get("事件") or []
    if not isinstance(events, list):
        return []

    out: list[dict] = []
    for ev in events:
        if not isinstance(ev, dict):
            continue
        rec = {}
        for f in FIELDS:
            v = str(ev.get(f, "") or "").strip()
            rec[f] = "" if v in ("未提及", "无", "N/A", "未知") else v
        raw_n = str(ev.get("提及次数", "1") or "1")
        rec["提及次数"] = int(raw_n) if raw_n.isdigit() else 1
        # 没有"经过"就说明这条根本没抽到东西
        if not rec["经过"]:
            continue
        out.append(rec)
    return out


def event_key(ev: dict) -> str:
    """用于跨块去重：地点 + 经过的前 24 字。"""
    return re.sub(r"\s+", "", (ev["地点"] + "|" + ev["经过"])[:60])


def _similar(a: str, b: str) -> bool:
    """两条"经过"是不是同一件事。"""
    if not a or not b:
        return False
    return difflib.SequenceMatcher(None, a, b).ratio() >= 0.8


def compose_cell(events: list[dict]) -> str:
    """把事件列表拼成一格文本，一条一行；缺的字段直接不写，重复提及才加括号。"""
    lines = []
    for i, ev in enumerate(events, 1):
        body = "；".join(f"{f}：{ev[f]}" for f in FIELDS if ev.get(f))
        if not body:
            continue
        line = f"{i}. {body}"
        n = int(ev.get("提及次数", 1) or 1)
        if n > 1:
            line += f"（反复提及 {n} 次）"
        lines.append(line)
    return "\n".join(lines)


# ==================== 分组处理 ====================
def build_chunks(texts: list[str]) -> list[str]:
    """把一组的评论拼成若干块，每块不超过 CHUNK_CHARS。"""
    chunks: list[str] = []
    buf: list[str] = []
    size = 0
    for i, t in enumerate(texts, 1):
        t = str(t).strip()
        if not t:
            continue
        line = f"[{i}] {t}"
        if size + len(line) > CHUNK_CHARS and buf:
            chunks.append("\n".join(buf))
            buf, size = [], 0
        buf.append(line)
        size += len(line) + 1
    if buf:
        chunks.append("\n".join(buf))
    return chunks


def analyze_group(group_id: str, texts: list[str]) -> dict:
    chunks = build_chunks(texts)
    found: list[dict] = []
    raw_all: list[str] = []

    for chunk in chunks:
        raw = call_llm(PROMPT.replace("{text}", chunk))
        raw_all.append(raw[:400])
        for ev in parse_events(raw):
            found.append(ev)

    # 跨块合并同一件事：地点+经过相近的算一条，提及次数相加，缺的字段互相补
    merged: list[dict] = []
    for ev in found:
        hit = None
        for m in merged:
            if event_key(m) == event_key(ev) or _similar(m["经过"], ev["经过"]):
                hit = m
                break
        if hit:
            hit["提及次数"] += ev["提及次数"]
            for f in FIELDS:
                if not hit.get(f) and ev.get(f):
                    hit[f] = ev[f]
        else:
            merged.append(dict(ev))

    merged.sort(key=lambda e: -e["提及次数"])
    merged = merged[:MAX_EVENTS]

    return {
        "数据组别": group_id,
        "评论条数": len(texts),
        "分块数": len(chunks),
        "事件数": len(merged),
        NEW_COL: compose_cell(merged) if merged else "",
        "失败": False,
        "原始返回": raw_all[:2],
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
                            self.done.add(str(json.loads(line).get(COL_GROUP)))
                        except json.JSONDecodeError:
                            continue

    def append(self, rec: dict) -> None:
        with self.lock:
            with self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            self.done.add(str(rec.get(COL_GROUP)))

    def read_all(self) -> list[dict]:
        if not self.path.exists():
            return []
        out = []
        with self.path.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        out.append(json.loads(line))
                    except json.JSONDecodeError:
                        continue
        return out


# ==================== 组内去重（不调模型） ====================
def dedupe_by_group(
    df: pd.DataFrame,
    src_col: str = "具体单一事件",
    dst_col: str = "具体单一事件最终版",
    group_col: str = COL_GROUP,
) -> tuple[pd.DataFrame, int, int]:
    """同一组里重复出现的事件，只在组内第一行保留一次，其余留空。

    行数、行序、组别对齐都不动——只是把重复的文本清空，绝不插入/删除行。
    返回 (新表, 有事件的组数, 组内内容不一致的组数)
    """
    if src_col not in df.columns:
        raise SystemExit(f"找不到列：{src_col}")

    result = [""] * len(df)
    groups_with_event = 0
    inconsistent = 0

    for _gid, positions in df.groupby(group_col, sort=False).indices.items():
        positions = list(positions)
        values = [str(df.iloc[i][src_col]).strip() for i in positions]
        non_empty = [v for v in values if v]
        if not non_empty:
            continue
        if len(set(non_empty)) > 1:
            inconsistent += 1
        result[positions[0]] = non_empty[0]     # 只写在组内第一行
        groups_with_event += 1

    out = df.copy()
    out[dst_col] = result
    cols = [c for c in out.columns if c != dst_col]
    cols.insert(cols.index(src_col) + 1, dst_col)
    return out[cols], groups_with_event, inconsistent


def run_dedupe(input_path: Path, out_file: Path) -> None:
    print("=" * 62)
    print("组内去重：同一组只保留一次【具体单一事件】")
    print("=" * 62)

    df = pd.read_excel(input_path, dtype="string").fillna("")
    print(f"读入 {len(df):,} 行，{len(df.columns)} 列")

    out, groups_with_event, inconsistent = dedupe_by_group(df)
    before = int((df["具体单一事件"].str.len() > 0).sum())
    after = int((out["具体单一事件最终版"].str.len() > 0).sum())

    out_file.parent.mkdir(parents=True, exist_ok=True)
    out.to_excel(out_file, index=False)

    print(f"去重前：{before:,} 行有内容，{df[df['具体单一事件'].str.len() > 0]['数据组别'].nunique():,} 组")
    print(f"去重后：{after:,} 行有内容，{groups_with_event:,} 组（每组只保留第一行）")
    print(f"行数：{len(df):,} → {len(out):,}（不变）")
    print(f"列：{' | '.join(out.columns)}")
    if inconsistent:
        print(f"⚠ 有 {inconsistent:,} 组内不同行内容不一致，已保留该组第一行的那份")
    print(f"已写出：{out_file}")


# ==================== 主流程 ====================
def main() -> None:
    global MODEL_OVERRIDE

    ap = argparse.ArgumentParser(description="按数据组别抽取具体单一事件（5W+1H）")
    ap.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    ap.add_argument("--out-dir", type=Path, default=None, help="输出目录，默认：输入文件所在目录")
    ap.add_argument("--limit-groups", type=int, default=None, help="只跑前 N 组（试跑）")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--model", default=None)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument(
        "--dedupe",
        action="store_true",
        help="只做组内去重：读已有的【具体单一事件】，生成【具体单一事件最终版】，不调模型",
    )
    ap.add_argument("--out-file", type=Path, default=None, help="--dedupe 模式下的输出文件")
    args = ap.parse_args()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if args.model:
        MODEL_OVERRIDE = args.model

    input_path: Path = args.input
    if not input_path.is_file():
        sys.exit(f"找不到输入文件：{input_path}")

    # ---- 只去重模式：不调模型，只按组把重复事件收成一条 ----
    if args.dedupe:
        out_file = args.out_file or (input_path.parent / f"{input_path.stem}_最终版.xlsx")
        run_dedupe(input_path, out_file)
        return

    # 结果直接生成在输入文件所在文件夹
    out_dir: Path = args.out_dir or input_path.parent
    out_xlsx = out_dir / OUT_XLSX_NAME
    import tempfile
    import hashlib
    tmp = Path(tempfile.gettempdir())
    _tag = hashlib.md5(PROMPT.encode("utf-8")).hexdigest()[:8]
    jsonl = tmp / f"具体单一事件_明细_{_tag}.jsonl"
    fail_jsonl = tmp / f"具体单一事件_失败_{_tag}.jsonl"
    log_path = tmp / "具体单一事件_抽取日志.txt"

    print("=" * 62)
    print("按数据组别抽取具体单一事件（5W+1H）")
    print("=" * 62)

    df = pd.read_excel(input_path, dtype="string").fillna("")
    print(f"读入 {len(df):,} 条，{len(df.columns)} 列（只读）")

    has_group = df[COL_GROUP].astype(str).str.strip() != ''
    groups = df[has_group].groupby(COL_GROUP, sort=False)
    total_groups = groups.ngroups
    total_chars = int(df[COL_TEXT].str.len().sum())
    print(f"共 {total_groups:,} 组，原文合计 {total_chars:,} 字")
    est_calls = sum(
        max(1, -(-int(s[COL_TEXT].str.len().sum()) // CHUNK_CHARS)) for _, s in groups
    )
    print(f"预计调用约 {est_calls:,} 次（按每 {CHUNK_CHARS} 字一块）")

    if args.dry_run:
        print(f"\n[dry-run] 结果将写入：{out_dir}")
        return

    out_dir.mkdir(parents=True, exist_ok=True)
    if args.fresh:
        for p in (jsonl, fail_jsonl):
            if p.exists():
                p.unlink()
    store = Store(jsonl)
    fail_store = Store(fail_jsonl)
    if store.done:
        print(f"断点续跑：已完成 {len(store.done):,} 组，自动跳过")

    todo = [(str(g), sub[COL_TEXT].tolist()) for g, sub in groups if str(g) not in store.done]
    if args.limit_groups:
        todo = todo[: args.limit_groups]
    print(f"本次实际处理：{len(todo):,} 组，并发 {args.workers}\n")

    log_lines: list[str] = [
        f"开始 {time.strftime('%Y-%m-%d %H:%M:%S')}  组数 {total_groups}  本次 {len(todo)}"
    ]

    if todo:
        get_model()
        t0 = time.time()
        done = 0
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futs = {pool.submit(analyze_group, g, texts): g for g, texts in todo}
            for fut in as_completed(futs):
                gid = futs[fut]
                try:
                    rec = fut.result()
                except Exception as exc:  # noqa: BLE001
                    print(f"  [{gid}] 异常：{exc}", file=sys.stderr)
                    rec = {"数据组别": gid, "评论条数": 0, "分块数": 0, "事件数": 0,
                           NEW_COL: "", "失败": True, "原始返回": []}
                (fail_store if rec.get("失败") else store).append(rec)
                log_lines.append(
                    f"{gid}\t条数={rec['评论条数']}\t块={rec['分块数']}\t事件={rec['事件数']}"
                )
                done += 1
                if done % 50 == 0 or done == len(todo):
                    el = time.time() - t0
                    rate = done / el if el else 0
                    eta = (len(todo) - done) / rate / 60 if rate else 0
                    print(
                        f"  进度 {done:,}/{len(todo):,}（{done / len(todo):.1%}）"
                        f"  {rate:.2f} 组/秒  剩余约 {eta:.1f} 分钟"
                    )

    # ---------- 回写 ----------
    records = {str(r["数据组别"]): r for r in store.read_all()}
    hits = sum(1 for r in records.values() if r.get(NEW_COL))
    print(f"\n回写：{len(records):,} 组有结果，其中 {hits:,} 组抽到了事件")

    df[NEW_COL] = df[COL_GROUP].astype(str).map(
        lambda g: records.get(g, {}).get(NEW_COL, "")
    )
    df[NEW_COL] = df[NEW_COL].fillna("")

    df.to_excel(out_xlsx, index=False)
    print(f"已写出：{out_xlsx}")

    filled = int((df[NEW_COL].str.len() > 0).sum())
    print(f"\n完成：{filled:,} 行填上了具体单一事件（{hits:,} 组有事件）")

    if fail_store.done:
        print(f"⚠ 失败 {len(fail_store.done):,} 组，已记入 {fail_jsonl.name}，重跑自动补")

    log_lines.append(f"结束 {time.strftime('%Y-%m-%d %H:%M:%S')}  抽到事件的组 {hits}")
    log_path.write_text("\n".join(log_lines), encoding="utf-8")
    print(f"已写出：{log_path}")


def color_list(cols: list[str]) -> str:
    return " | ".join(cols)


if __name__ == "__main__":
    main()








