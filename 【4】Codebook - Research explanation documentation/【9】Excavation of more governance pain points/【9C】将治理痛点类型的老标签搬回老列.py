# -*- coding: utf-8 -*-
"""
【9C】把新治理痛点列里的「老标签」搬回老列

规则
----
对每一行：
· 新列里的标签分成两类：
    老标签（属于原有 12 类）→ 搬回【治理痛点类型】
    新标签                    → 留在【新治理痛点类型】
· 一行里新旧混着出现 → 只把老标签搬回去，新标签保留
· 搬回去时如果老列已有标签，就去重合并；老列是「无法识别」则直接替换

输出：原地覆盖，覆盖前备份为 .bak3.xlsx

用法
----
    python 【9C】老标签搬回老列.py --dry-run
    python 【9C】老标签搬回老列.py
"""

from __future__ import annotations

import argparse
import shutil
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

DEFAULT_INPUT = Path(
    r"C:\Users\Karry Tsuen\Desktop\【9】增加其他治理痛点和事件类型"
    r"\【9】新增事件类型结果（含新治理痛点和事件类型，最终版）.xlsx"
)

COL_OLD = "治理痛点类型"
COL_NEW = "新治理痛点类型"
UNKNOWN = "无法识别"

# 原有 12 类（「无法识别」不算标签）
OLD_LABELS = {
    "占人行道停车或行驶", "缺乏道路安全培训", "和机动车抢道", "缺乏非机动车基础设施",
    "驾驶改装电动自行车", "电动自行车不按交通信号灯行驶", "机动车占非机动车道停车",
    "驶入禁行区", "逆行", "超速行驶", "遮挡号牌", "不戴头盔",
}


def split_labels(cell: str) -> list[str]:
    out = []
    for x in str(cell).split("|"):
        x = x.strip()
        if x and x not in out:
            out.append(x)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    df = pd.read_excel(args.input, dtype=str).fillna("")
    print(f"读入 {len(df):,} 行，{len(df.columns)} 列")

    moved_rows = 0          # 有老标签被搬回的行数
    moved_labels = 0        # 搬回的标签总数
    mixed_rows = 0          # 新旧混在一起的行数
    emptied_new = 0         # 搬完后新列变空的行数
    filled_old = 0          # 老列原本是「无法识别」、被填上的行数

    for i in range(len(df)):
        new_cell = str(df.at[i, COL_NEW]).strip()
        if not new_cell:
            continue

        labels = split_labels(new_cell)
        old_part = [x for x in labels if x in OLD_LABELS]
        new_part = [x for x in labels if x not in OLD_LABELS]

        if not old_part:            # 全是新标签，不动
            continue

        moved_rows += 1
        moved_labels += len(old_part)
        if new_part:
            mixed_rows += 1
        else:
            emptied_new += 1

        # 老列
        old_cell = str(df.at[i, COL_OLD]).strip()
        if old_cell in ("", UNKNOWN):
            merged = old_part
            filled_old += 1
        else:
            merged = split_labels(old_cell)
            for x in old_part:
                if x not in merged:
                    merged.append(x)

        df.at[i, COL_OLD] = "|".join(merged[:3])
        df.at[i, COL_NEW] = "|".join(new_part)

    print(f"\n涉及行数：{moved_rows:,}")
    print(f"  搬回的老标签：{moved_labels:,} 个")
    print(f"  其中新旧混在一行的：{mixed_rows:,}")
    print(f"  搬完新列变空的：{emptied_new:,}")
    print(f"  老列原本是「无法识别」被填上的：{filled_old:,}")

    # 统计
    old_cnt = Counter()
    for v in df[COL_OLD]:
        for x in split_labels(v):
            if x in OLD_LABELS:
                old_cnt[x] += 1
    new_cnt = Counter()
    for v in df[COL_NEW]:
        for x in split_labels(v):
            new_cnt[x] += 1

    old_ok = (df[COL_OLD] != UNKNOWN).sum()
    print(f"\n老列可识别：{old_ok:,} / {len(df):,} = {old_ok/len(df):.1%}")
    print(f"新列非空：{int((df[COL_NEW].str.len()>0).sum()):,} 行，"
          f"{len(new_cnt)} 个标签")

    if args.dry_run:
        print("\n[dry-run] 未写文件")
        return

    bak = args.input.with_name(args.input.stem + ".bak3.xlsx")
    if not bak.exists():
        shutil.copy2(args.input, bak)
        print(f"\n已备份：{bak.name}")

    df.to_excel(args.input, index=False)
    print(f"已写回：{args.input.name}")


if __name__ == "__main__":
    main()
