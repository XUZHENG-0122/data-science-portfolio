import pandas as pd
import os
from pathlib import Path
from datetime import datetime
import time

# ===== 配置区域 =====
input_folder = r"C:\Users\Karry Tsuen\Desktop\【2A】经过去重和去噪处理后的最终数据"

# ===== 计时开始 =====
start_time = time.time()

print("=" * 70)
print("🔍 小红书数据去重工具（严格模式）")
print("=" * 70)

# ===== 第一步：获取所有Excel文件 =====
folder_path = Path(input_folder)
excel_files = list(folder_path.glob("*.xlsx"))

# 过滤掉临时文件
excel_files = [
    f for f in excel_files
    if not f.name.startswith('~$')
       and not f.name.startswith('.')
]

print(f"\n📂 搜索路径: {input_folder}")
print(f"📄 找到 {len(excel_files)} 个Excel文件：")
for f in excel_files:
    size_kb = f.stat().st_size / 1024
    print(f"    - {f.name} ({size_kb:.1f} KB)")

if not excel_files:
    print("\n❌ 文件夹中没有找到任何Excel文件！")
    exit()

# ===== 第二步：按修改时间排序 =====
excel_files.sort(key=lambda f: f.stat().st_mtime)

# ===== 第三步：先处理所有文件（按时间顺序，从旧到新） =====
print("\n" + "=" * 70)
print("📊 开始处理每个文件（严格去重 + 更新序号）")
print("=" * 70)

# 存储所有已经出现过的 text，用于跨文件去重
all_seen_texts = set()
file_stats = []  # 存储每个文件的统计信息

for i, file_path in enumerate(excel_files, 1):
    print(f"\n【{i}/{len(excel_files)}】处理文件: {file_path.name}")

    # 读取文件
    df = pd.read_excel(file_path)
    original_count = len(df)
    print(f"  原始行数: {original_count}")

    # 检查是否有 text 列
    if 'text' not in df.columns:
        print(f"  ⚠️ 文件没有 text 列，跳过")
        continue

    # 检查是否有 _id 列，如果没有则创建
    if '_id' not in df.columns:
        print(f"  ⚠️ 文件没有 _id 列，将自动创建")
        df['_id'] = range(1, len(df) + 1)

    # ===== 去重步骤 =====

    # 步骤1：文件内部去重（text 重复只保留第一个）
    before_internal = len(df)
    df = df.drop_duplicates(subset=['text'], keep='first')
    internal_removed = before_internal - len(df)

    # 步骤2：跨文件去重（text 已经在前面文件中出现过）
    df['_is_duplicate'] = df['text'].astype(str).isin(all_seen_texts)
    df_filtered = df[~df['_is_duplicate']].copy()
    cross_removed = len(df) - len(df_filtered) - internal_removed

    # 步骤3：更新已出现的 text 集合
    new_texts = df_filtered['text'].astype(str).tolist()
    all_seen_texts.update(new_texts)

    # 步骤4：删除临时列
    if '_is_duplicate' in df_filtered.columns:
        df_filtered = df_filtered.drop(columns=['_is_duplicate'])

    # 步骤5：更新序号列（从1开始）
    df_filtered['序号'] = range(1, len(df_filtered) + 1)

    # 步骤6：调整列顺序（序号放在第一列）
    cols = ['序号'] + [col for col in df_filtered.columns if col != '序号']
    df_filtered = df_filtered[cols]

    # 步骤7：保存文件
    df_filtered.to_excel(file_path, index=False)

    # 记录统计信息
    final_count = len(df_filtered)
    file_stats.append({
        '文件名': file_path.name,
        '原始行数': original_count,
        '内部去重': internal_removed,
        '跨文件去重': cross_removed,
        '最终行数': final_count
    })

    print(f"  📌 内部去重: {internal_removed} 条")
    print(f"  📌 跨文件去重: {cross_removed} 条")
    print(f"  ✅ 最终保留: {final_count} 行")
    print(f"  ✅ 已更新文件: {file_path.name}")

# ===== 第四步：汇总统计 =====
print("\n" + "=" * 70)
print("📊 汇总统计")
print("=" * 70)

total_original = sum(s['原始行数'] for s in file_stats)
total_internal = sum(s['内部去重'] for s in file_stats)
total_cross = sum(s['跨文件去重'] for s in file_stats)
total_final = sum(s['最终行数'] for s in file_stats)

print(f"\n📋 所有文件汇总：")
print(f"   原始总行数：{total_original}")
print(f"   内部去重总数：{total_internal}")
print(f"   跨文件去重总数：{total_cross}")
print(f"   最终总行数：{total_final}")
if total_original > 0:
    print(f"   总去重比例：{(total_original - total_final) / total_original * 100:.1f}%")

print("\n📋 各文件详情：")
print("-" * 70)
print(f"  {'文件名':<30} {'原始':>6} {'内部去重':>8} {'跨文件去重':>10} {'最终':>6}")
print("-" * 70)
for s in file_stats:
    print(f"  {s['文件名']:<30} {s['原始行数']:>6} {s['内部去重']:>8} {s['跨文件去重']:>10} {s['最终行数']:>6}")
print("-" * 70)

# ===== 第五步：总耗时 =====
elapsed_time = time.time() - start_time
print(f"\n⏱️ 总耗时: {elapsed_time:.2f} 秒")
print("=" * 70)
print("✅ 全部处理完成！")