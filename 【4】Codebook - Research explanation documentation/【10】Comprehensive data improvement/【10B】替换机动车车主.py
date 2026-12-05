# -*- coding: utf-8 -*-
"""
把【发言者类型】列里的「机动车车主」统一替换成「机动车司乘人员」

只改这一列、只改这一个值，其它列和其它标签不动。
运行前如果文件在 Excel 里开着，请先关掉。
"""

import shutil
import sys
from pathlib import Path

import pandas as pd

FILE = Path(__file__).with_name("【10】最终版数据（二次标注完成）.xlsx")
COL = "发言者类型"
OLD, NEW = "机动车车主", "机动车司乘人员"


def main() -> None:
    if not FILE.exists():
        sys.exit(f"找不到文件：{FILE}")

    df = pd.read_excel(FILE, dtype=str).fillna("")
    hits = int((df[COL] == OLD).sum())
    print(f"读入 {len(df):,} 行，{COL} 里「{OLD}」有 {hits} 行")

    if hits == 0:
        print("没有需要替换的行，文件未改动")
        return

    backup = FILE.with_name(FILE.stem + ".bak.xlsx")
    if not backup.exists():
        shutil.copy2(FILE, backup)
        print(f"已备份：{backup.name}")

    df[COL] = df[COL].apply(lambda v: NEW if v == OLD else v)
    df.to_excel(FILE, index=False)

    print(f"已替换 {hits} 行：{OLD} → {NEW}")
    print("\n替换后的分布：")
    for k, v in df[COL].value_counts().items():
        print(f"  {k:<22} {v:>6,}  {v / len(df):6.2%}")


if __name__ == "__main__":
    main()
