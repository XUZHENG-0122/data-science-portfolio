import pandas as pd
import re
import os
from datetime import datetime
import unicodedata

# ==================== 配置 ====================
INPUT_PATH = r"C:\Users\Karry Tsuen\Desktop\【2B】经过去噪后的最终数据\Final_datasets（before）.xlsx"
OUTPUT_DIR = r"C:\Users\Karry Tsuen\Desktop\【2B】经过去噪后的最终数据"


# ==================== 步骤1：分组 ====================
def assign_groups(df, id_column='_id'):
    df = df.copy()
    df['group_id'] = None
    df['new_id'] = None

    id_occurrence_count = {}
    group_counter = 0
    current_raw_id = None
    current_indices = []

    for idx, row in df.iterrows():
        uid = row[id_column]
        if pd.isna(uid):
            uid = "NA"

        if current_raw_id is None:
            current_raw_id = uid
            current_indices = [idx]
        elif uid == current_raw_id:
            current_indices.append(idx)
        else:
            group_counter += 1
            group_name = f"G{group_counter}"

            if current_raw_id not in id_occurrence_count:
                id_occurrence_count[current_raw_id] = 1
                new_id = current_raw_id
            else:
                count = id_occurrence_count[current_raw_id]
                id_occurrence_count[current_raw_id] = count + 1
                new_id = f"{current_raw_id}_{count}"

            for gi in current_indices:
                df.at[gi, 'group_id'] = group_name
                df.at[gi, 'new_id'] = new_id

            current_raw_id = uid
            current_indices = [idx]

    if current_indices:
        group_counter += 1
        group_name = f"G{group_counter}"

        if current_raw_id not in id_occurrence_count:
            id_occurrence_count[current_raw_id] = 1
            new_id = current_raw_id
        else:
            count = id_occurrence_count[current_raw_id]
            id_occurrence_count[current_raw_id] = count + 1
            new_id = f"{current_raw_id}_{count}"

        for gi in current_indices:
            df.at[gi, 'group_id'] = group_name
            df.at[gi, 'new_id'] = new_id

    return df, group_counter


# ==================== 行级判断 ====================
def is_pure_emoji(text):
    text = text.strip()
    for char in text:
        try:
            name = unicodedata.name(char)
            if 'EMOJI' in name:
                continue
            cp = ord(char)
            if (0x1F300 <= cp <= 0x1FAFF) or (0x2600 <= cp <= 0x27BF) or (0xFE00 <= cp <= 0xFE0F) or \
                    (0x1F000 <= cp <= 0x1F02F) or (0x1F0A0 <= cp <= 0x1F0FF) or (0x1F100 <= cp <= 0x1F1FF) or \
                    (0x1F200 <= cp <= 0x1F2FF) or (0x1F300 <= cp <= 0x1F5FF) or (0x1F600 <= cp <= 0x1F64F) or \
                    (0x1F680 <= cp <= 0x1F6FF) or (0x1F700 <= cp <= 0x1F77F) or (0x1F780 <= cp <= 0x1F7FF) or \
                    (0x1F800 <= cp <= 0x1F8FF) or (0x1F900 <= cp <= 0x1F9FF) or (0x1FA00 <= cp <= 0x1FA6F) or \
                    (0x1FA70 <= cp <= 0x1FAFF):
                continue
            return False
        except:
            cp = ord(char)
            if (0x4E00 <= cp <= 0x9FFF) or (0x3040 <= cp <= 0x309F) or (0x30A0 <= cp <= 0x30FF) or \
                    (0xAC00 <= cp <= 0xD7AF) or (0x0041 <= cp <= 0x005A) or (0x0061 <= cp <= 0x007A) or \
                    (0x0030 <= cp <= 0x0039):
                return False
            return False
    return True


def check_row_delete(text):
    if pd.isna(text) or str(text).strip() == '':
        return True, '空行'
    text = str(text).strip()
    if len(text) <= 1:
        return True, '长度<=1'
    if re.match(r'^[\s\W]+$', text):
        return True, '纯符号'
    if is_pure_emoji(text):
        return True, '纯表情包'
    if re.match(r'^@\S+\s*$', text):
        return True, '纯@用户'
    system_patterns = ['说点什么...', '说点什么', '关注', '可能含AI生成内容', '全部评论', '热门', '最新', '回复']
    if text in system_patterns:
        return True, '系统提示词'
    if re.match(r'^\d+$', text):
        return True, '纯数字'
    if re.match(r'^\d{1,2}:\d{2}$', text) or re.match(r'^\d{1,2}月\d{1,2}日$', text):
        return True, '纯时间'
    specific_words = ['实况', 'momo', 'MOMO', '作者赞过', '猜你想搜', '作者', '收藏', '点赞', '转发']
    if text in specific_words:
        return True, '特定词组'
    if re.match(r'^#[^#]+#[话题]#\s*$', text) or re.match(r'^#[\u4e00-\u9fa5a-zA-Z0-9]+#\s*$', text):
        return True, '纯Tag内容'
    return False, ''


# ==================== 组级判断 ====================
RELEVANT_KEYWORDS = [
    '电鸡', '电动车', '电瓶车', '电动自行车', '电单车', '小电驴', '电摩', '电动单车',
    '电自', '电轻摩', '电动摩托车', '电池', '充电', '续航', '锂电池', '铅酸电池',
    '电机', '控制器', '刹车', '轮胎', '改装', '限速', '解码', '解速', '电鸡之城',
    '雅迪', '爱玛', '台铃', '九号', '小牛', '深远', '极核', '金箭', '绿源', '本田',
    '五羊', '四季星', '格士铃', '奇迹牛', '小刀',
    '出', '出售', '卖', '转让', '二手', '代取', '回收', '以旧换新', '换车',
    '买', '购入', '入手', '价格', '多少钱', '报价', '低价', '优惠', '便宜',
    '上牌', '过户', '牌照', '发票', '合格证', '3C', '国标',
    '外卖', '骑手', '快递', '送货', '跑腿',
    '整治', '罚款', '拖车', '交警', '违章', '逆行', '闯红灯', '禁行', '限行', '抓拍',
    '人行道', '机动车道', '非机动车道', '事故', '安全', '危险', '路权', '电鸡围城',
    '广州', '羊城', '越秀', '天河', '海珠', '荔湾', '白云', '番禺', '黄埔', '花都', '南沙',
    '地铁口', 'BRT', '头盔', '载人', '超载', '共享单车',
]


def check_group_delete(texts):
    combined = ' '.join([str(t) for t in texts if pd.notna(t)])
    has_relevant = any(kw in combined for kw in RELEVANT_KEYWORDS)
    if not has_relevant:
        return True, '无关键词'
    relevant_count = sum(combined.count(kw) for kw in RELEVANT_KEYWORDS)
    total_len = len(combined)
    if total_len > 0 and relevant_count / total_len < 0.002:
        return True, '相关词密度过低'
    return False, ''


# ==================== 主流程 ====================
def main():
    print("=" * 70)
    print("广州电鸡评论数据 - 三表清洗流程")
    print("=" * 70)
    print(f"开始时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"输入文件: {INPUT_PATH}")
    print()

    # 读取数据
    print("📖 读取原始数据...")
    df = pd.read_excel(INPUT_PATH, sheet_name='Sheet1')
    original_row_count = len(df)
    print(f"   └── 总行数: {original_row_count:,} 行")
    print()

    # ============================================================
    # 文件1：分组表（只分组，不删除任何数据）
    # ============================================================
    print("=" * 70)
    print("📄 文件1：生成分组表（原始数据 + group_id + new_id）")
    print("=" * 70)

    df_grouped, total_groups = assign_groups(df, id_column='_id')

    # 统计
    group_sizes = df_grouped.groupby('group_id').size()
    size_dist = {
        '1条': (group_sizes == 1).sum(),
        '2条': (group_sizes == 2).sum(),
        '3-5条': ((group_sizes >= 3) & (group_sizes <= 5)).sum(),
        '6-10条': ((group_sizes >= 6) & (group_sizes <= 10)).sum(),
        '10条以上': (group_sizes > 10).sum(),
    }

    print(f"   ├── 总组数: {total_groups:,} 组")
    print(f"   ├── 组大小分布:")
    for k, v in size_dist.items():
        print(f"   │   └── {k}: {v:,} 组 ({v / total_groups * 100:.1f}%)")
    print(f"   └── 处理重复ID: 已对不连续重复的 _id 加后缀")

    output_file1 = os.path.join(OUTPUT_DIR, '01_分组表.xlsx')
    df_grouped.to_excel(output_file1, index=False)
    print(f"\n   ✅ 已保存: {output_file1}")
    print()

    # ============================================================
    # 文件2：标注表（行级判断 + 组级判断，标注但保留所有数据）
    # ============================================================
    print("=" * 70)
    print("📄 文件2：生成标注表（标注哪些行/组该删，但保留所有数据）")
    print("=" * 70)

    # 行级判断
    print("   ├── 执行行级判断...")
    row_results = []
    for idx, row in df_grouped.iterrows():
        should_del, reason = check_row_delete(row['text'])
        row_results.append((should_del, reason))

    df_grouped['行级_是否删除'] = [r[0] for r in row_results]
    df_grouped['行级_删除原因'] = [r[1] for r in row_results]

    row_delete_count = df_grouped['行级_是否删除'].sum()
    print(f"   │   └── 行级标注删除: {row_delete_count:,} 条")

    # 组级判断
    print("   ├── 执行组级判断...")
    group_delete_map = {}
    group_reason_map = {}

    for gid, group in df_grouped.groupby('group_id'):
        texts = group['text'].tolist()
        should_del, reason = check_group_delete(texts)
        group_delete_map[gid] = should_del
        group_reason_map[gid] = reason

    df_grouped['组级_是否删除'] = df_grouped['group_id'].map(group_delete_map)
    df_grouped['组级_删除原因'] = df_grouped['group_id'].map(group_reason_map)

    group_delete_count = sum(group_delete_map.values())
    print(f"   │   └── 组级标注删除: {group_delete_count:,} 组")

    # 最终判断：行级或组级任一标记删除，则最终删除
    df_grouped['最终_是否删除'] = df_grouped['行级_是否删除'] | df_grouped['组级_是否删除']
    final_delete_count = df_grouped['最终_是否删除'].sum()
    print(f"   ├── 最终标注删除: {final_delete_count:,} 行")
    print(f"   └── 最终保留: {original_row_count - final_delete_count:,} 行")

    output_file2 = os.path.join(OUTPUT_DIR, '02_标注表.xlsx')
    df_grouped.to_excel(output_file2, index=False)
    print(f"\n   ✅ 已保存: {output_file2}")
    print()

    # ============================================================
    # 文件3：最终表（实际删除后的最终数据集）
    # ============================================================
    print("=" * 70)
    print("📄 文件3：生成最终表（实际删除后的最终数据）")
    print("=" * 70)

    df_final = df_grouped[~df_grouped['最终_是否删除']].copy()
    df_final = df_final.drop(
        columns=['行级_是否删除', '行级_删除原因', '组级_是否删除', '组级_删除原因', '最终_是否删除'])

    print(f"   ├── 保留行数: {len(df_final):,} 行")
    print(f"   ├── 保留组数: {df_final['group_id'].nunique():,} 组")
    print(
        f"   └── 删除行数: {original_row_count - len(df_final):,} 行 ({(original_row_count - len(df_final)) / original_row_count * 100:.1f}%)")

    output_file3 = os.path.join(OUTPUT_DIR, '03_最终数据（已去噪）.xlsx')
    df_final.to_excel(output_file3, index=False)
    print(f"\n   ✅ 已保存: {output_file3}")
    print()

    # ============================================================
    # 完成
    # ============================================================
    print("=" * 70)
    print("✅ 清洗完成！")
    print("=" * 70)
    print()
    print("📌 三个文件说明:")
    print("   1. 01_分组表.xlsx   → 原始数据 + group_id + new_id（只分组，不删除）")
    print("   2. 02_标注表.xlsx   → 分组表 + 行级/组级删除标注（标注但保留所有数据）")
    print("   3. 03_最终数据（已去噪）.xlsx → 实际删除后的最终数据集")
    print()
    print(f"完成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)


if __name__ == "__main__":
    main()