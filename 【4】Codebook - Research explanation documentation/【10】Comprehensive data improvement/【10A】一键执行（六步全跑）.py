# -*- coding: utf-8 -*-
"""
【10】一键执行：二手交易 → 禁行区 → 行人身份+态度 → 态度合并 → 中立复核 → 收尾

点 Run 就会按顺序把六步跑完，中途不用管。
· 每步都会打印自己的进度
· 某一步失败不会中断后面的步骤（会打印 ❌）
· 支持 --start 从指定步骤开始（断点续跑用）

用法
----
    python 【10】一键执行.py                 # 全跑
    python 【10】一键执行.py --start 3       # 从第 3 步开始
    python 【10】一键执行.py --only 6        # 只跑第 6 步
    python 【10】一键执行.py --dry-run       # 只看会跑哪几步
"""

from __future__ import annotations

import argparse
import runpy
import sys
import time
import traceback
from pathlib import Path

DIR = Path(__file__).resolve().parent

DATA = DIR / "【9】新增事件类型结果（含新治理痛点和事件类型，最终版）.xlsx"
BACKUP = DIR / "【9】新增事件类型结果（原始备份，勿动）.xlsx"
FINAL = DIR / "【10】最终版数据（二次标注完成）.xlsx"

# (序号, 说明, 脚本名, 额外参数)
STEPS = [
    (1, "二手交易帖重标", "step06_二手交易重标.py", []),
    (2, "禁行区 / 双身份修正", "step07_禁行区修正.py", []),
    (3, "行人身份 + 态度立场二次标注", "【10】行人身份与态度立场二次标注.py", []),
    (4, "态度标签合并", "step10_态度合并.py", []),
    (5, "中立复核", "step11_中立复核.py", []),
    (6, "标签收尾", "step14_标签收尾.py", ["--input", str(DATA)]),
]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=int, default=1, help="从第几步开始（1-6）")
    ap.add_argument("--only", type=int, default=None, help="只跑第几步")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    if not DATA.is_file():
        sys.exit(f"找不到数据文件：{DATA}")

    todo = [s for s in STEPS if (s[0] == args.only if args.only else s[0] >= args.start)]

    print(f"数据：{DATA.name}")
    print(f"将执行 {len(todo)} 步：" + "、".join(f"{n}.{name}" for n, name, _, _ in todo))
    if args.dry_run:
        return

    # 先备份原始数据，跑完另存最终版
    import shutil
    if not BACKUP.exists():
        shutil.copy2(DATA, BACKUP)
        print(f"已备份原始数据：{BACKUP.name}")
    else:
        print(f"原始备份已存在：{BACKUP.name}")

    t_all = time.time()
    failed = 0
    for n, name, script, extra in todo:
        path = DIR / script
        print(f"\n{'=' * 60}")
        print(f"[{n}/{len(STEPS)}] {name}    ({script})")
        print("=" * 60, flush=True)

        if not path.is_file():
            print(f"❌ 找不到脚本：{script}")
            failed += 1
            continue

        argv = [str(path)] + extra
        old_argv = sys.argv
        sys.argv = argv
        t0 = time.time()
        try:
            runpy.run_path(str(path), run_name="__main__")
            print(f"✅ 完成（{time.time() - t0:.1f} 秒）")
        except SystemExit as exc:
            code = exc.code if isinstance(exc.code, int) else 0
            if code == 0:
                print(f"✅ 完成（{time.time() - t0:.1f} 秒）")
            else:
                print(f"❌ 退出码 {code}")
                failed += 1
        except Exception:  # noqa: BLE001
            print(f"❌ 出错：\n{traceback.format_exc()}")
            failed += 1
        finally:
            sys.argv = old_argv

    print(f"\n{'=' * 60}")
    print(f"全部结束，总耗时 {(time.time() - t_all) / 60:.1f} 分钟")
    if failed:
        print(f"⚠ 有 {failed} 步失败，未生成最终版文件")
    else:
        shutil.copy2(DATA, FINAL)
        print(f"✅ 已生成最终版：{FINAL.name}")
    print(f"   原始数据保留在：{BACKUP.name}")


if __name__ == "__main__":
    main()


