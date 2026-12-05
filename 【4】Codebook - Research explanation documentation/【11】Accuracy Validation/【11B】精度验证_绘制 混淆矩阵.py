# -*- coding: utf-8 -*-
"""
【10】精度验证：人工金标准 vs 模型输出，出混淆矩阵与分类指标

输入
----
· 三份人工标注（各带 序号/数据组别/原文 + 6 列标签）
· 【10】最终版数据（二次标注完成）.xlsx —— 模型结果

匹配方式
--------
人工表的「序号」是按另一版数据编的，和最终版对不上，所以**按原文文本匹配**。
匹配不上的多半是噪声清洗时被删掉的行，脚本会列出来。

输出
----
【10】精度验证_混淆矩阵.xlsx，含：
  说明 / 发言者_混淆矩阵 / 态度_混淆矩阵 / 痛点_标签指标 / 事件_标签指标 / 未匹配明细
"""

import re
import sys
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
ANN_DIR = BASE_DIR
ANN_FILES = [
    "人工标注数据集01（已完成）.xlsx",
    "人工标注数据集02_DONE.xlsx",
    "人工标注数据集03(1).xlsx",
]
MODEL_FILE = BASE_DIR / "【10】最终版数据（二次标注完成）.xlsx"
OUT_FILE = BASE_DIR / "【11B】精度验证_混淆矩阵.xlsx"

SINGLE_COLS = ["发言者类型", "所持态度立场"]
MULTI_COLS = ["治理痛点类型", "事件类型和后果"]
OTHER_COLS = ["城市及行政区", "具体地点"]
SEP = re.compile(r"[|｜、,，;；]")


def split_labels(v: str) -> set[str]:
    parts = [p.strip() for p in SEP.split(str(v))]
    return {p for p in parts if p}


def kappa(a: list[str], b: list[str]) -> float:
    labels = set(a) | set(b)
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    pe = sum((a.count(l) / n) * (b.count(l) / n) for l in labels)
    return (po - pe) / (1 - pe) if pe < 1 else 0.0


def load() -> pd.DataFrame:
    ann = pd.concat(
        [pd.read_excel(ANN_DIR / f, dtype=str).fillna("") for f in ANN_FILES],
        ignore_index=True,
    )
    model = pd.read_excel(MODEL_FILE, dtype=str).fillna("")
    ann["_t"] = ann["原文"].str.strip()
    model["_t"] = model["原文"].str.strip()
    model = model.drop_duplicates("_t")
    m = ann.merge(model[["_t"] + SINGLE_COLS + MULTI_COLS + OTHER_COLS],
                  on="_t", how="left", suffixes=("_人", "_机"))
    return ann, m


def single_report(m: pd.DataFrame, col: str) -> tuple[pd.DataFrame, dict]:
    h = m[col + "_人"].str.strip()
    g = m[col + "_机"].str.strip()
    labels = sorted(set(h) | set(g))
    ct = pd.crosstab(
        pd.Categorical(h, categories=labels),
        pd.Categorical(g, categories=labels),
        dropna=False,
    )
    ct.index.name = "人工 \\ 模型"

    rows = []
    for l in labels:
        tp = int(ct.loc[l, l]) if l in ct.index and l in ct.columns else 0
        support = int((h == l).sum())
        pred = int((g == l).sum())
        p = tp / pred if pred else 0.0
        r = tp / support if support else 0.0
        f = 2 * p * r / (p + r) if p + r else 0.0
        rows.append({"标签": l, "人工数": support, "机判数": pred,
                     "命中": tp, "精确率P": round(p, 3),
                     "召回率R": round(r, 3), "F1": round(f, 3)})
    metrics = pd.DataFrame(rows)
    summary = {
        "样本数": len(m),
        "一致率": round(float((h == g).mean()), 4),
        "kappa": round(kappa(h.tolist(), g.tolist()), 4),
        "标签数": len(labels),
    }
    return metrics, summary


def multi_report(m: pd.DataFrame, col: str) -> tuple[pd.DataFrame, dict]:
    A = [split_labels(x) for x in m[col + "_人"]]
    B = [split_labels(x) for x in m[col + "_机"]]
    labels = sorted(set().union(*A) | set().union(*B))
    rows = []
    for l in labels:
        tp = sum(1 for a, b in zip(A, B) if l in a and l in b)
        fp = sum(1 for a, b in zip(A, B) if l not in a and l in b)
        fn = sum(1 for a, b in zip(A, B) if l in a and l not in b)
        if tp + fp + fn == 0:
            continue
        p = tp / (tp + fp) if tp + fp else 0.0
        r = tp / (tp + fn) if tp + fn else 0.0
        f = 2 * p * r / (p + r) if p + r else 0.0
        rows.append({"标签": l, "人工数": tp + fn, "机判数": tp + fp,
                     "TP": tp, "FP": fp, "FN": fn,
                     "精确率P": round(p, 3), "召回率R": round(r, 3), "F1": round(f, 3)})
    df = pd.DataFrame(rows).sort_values("人工数", ascending=False).reset_index(drop=True)

    TP, FP, FN = int(df["TP"].sum()), int(df["FP"].sum()), int(df["FN"].sum())
    micro_p = TP / (TP + FP) if TP + FP else 0
    micro_r = TP / (TP + FN) if TP + FN else 0
    micro_f = 2 * micro_p * micro_r / (micro_p + micro_r) if micro_p + micro_r else 0
    summary = {
        "微平均P": round(micro_p, 3), "微平均R": round(micro_r, 3),
        "微平均F1": round(micro_f, 3), "宏平均F1": round(float(df["F1"].mean()), 3),
    }
    return df, summary


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    ann, m = load()
    matched = m["发言者类型_机"].notna()
    print(f"人工样本 {len(ann):,} 条，匹配上模型 {int(matched.sum()):,} 条")
    mm = m[matched].copy()

    info_log: list[dict] = [
        {"项目": "人工样本", "值": len(ann)},
        {"项目": "匹配成功", "值": int(matched.sum())},
        {"项目": "未匹配（多为噪声清洗时删除）", "值": int((~matched).sum())},
        {"项目": "匹配方式", "值": "按原文精确匹配"},
        {"项目": "模型文件", "值": MODEL_FILE.name},
    ]

    with pd.ExcelWriter(OUT_FILE, engine="openpyxl") as w:
        for col in SINGLE_COLS:
            metrics, summary = single_report(mm, col)
            h = mm[col + "_人"].str.strip()
            g = mm[col + "_机"].str.strip()
            labels = sorted(set(h) | set(g))
            ct = pd.crosstab(pd.Categorical(h, categories=labels),
                             pd.Categorical(g, categories=labels), dropna=False)
            ct.index.name = "人工 \\ 模型"
            ct.to_excel(w, sheet_name=f"{col}_混淆矩阵")
            metrics.to_excel(w, sheet_name=f"{col}_指标", index=False)
            for k, v in summary.items():
                info_log.append({"项目": f"{col} · {k}", "值": v})
            print(f"\n【{col}】n={summary['样本数']}  一致率 {summary['一致率']:.1%}  kappa {summary['kappa']:.3f}")

        for col in MULTI_COLS:
            df, summary = multi_report(mm, col)
            df.to_excel(w, sheet_name=f"{col}_指标", index=False)
            for k, v in summary.items():
                info_log.append({"项目": f"{col} · {k}", "值": v})
            print(f"\n【{col}】{summary}")
            print(df.head(6).to_string(index=False))

        miss = m[~matched][["序号", "数据组别", "原文"]].copy()
        miss.columns = ["序号(人工)", "数据组别", "原文"]
        miss.to_excel(w, sheet_name="未匹配明细", index=False)

        pd.DataFrame(info_log).to_excel(w, sheet_name="说明", index=False)

    print(f"\n已写出：{OUT_FILE}")


if __name__ == "__main__":
    main()
