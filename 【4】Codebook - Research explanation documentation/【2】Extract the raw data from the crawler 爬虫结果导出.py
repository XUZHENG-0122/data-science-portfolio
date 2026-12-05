import json
import pandas as pd
import os
from pathlib import Path

# 配置路径
base_path = r"C:\Users\Karry Tsuen\Desktop\【2】小红书爬虫结果导出\【新】自动爬虫结果\data电鸡11-13A"
output_path = (r"C:\Users\Karry Tsuen\Desktop\【2】小红书爬虫结果导出\合并数据 data电鸡11-13A.xlsx")

# 存储所有数据：key = 帖子ID，value = {"title": "", "desc": "", "contents": []}
post_data = {}

# ============================================================
# 1. 处理 note_info 文件夹：提取 id, title, desc
# ============================================================
note_info_dirs = Path(base_path).rglob("note_info")
for note_dir in note_info_dirs:
    for json_file in note_dir.glob("*.json"):
        try:
            with open(json_file, 'r', encoding='utf-8') as f:
                data = json.load(f)

            items = data.get('items', [])
            for item in items:
                item_id = item.get('id', '')
                if not item_id:
                    continue

                note_card = item.get('noteCard', {})
                title = note_card.get('title', '')
                desc = note_card.get('desc', '')

                if item_id not in post_data:
                    post_data[item_id] = {"title": "", "desc": "", "contents": []}

                if title:
                    post_data[item_id]["title"] = title
                if desc:
                    post_data[item_id]["desc"] = desc
        except Exception as e:
            print(f"读取 {json_file} 出错: {e}")

# ============================================================
# 2. 处理 search 文件夹：提取 id, displayTitle
# ============================================================
search_dirs = Path(base_path).rglob("search")
for search_dir in search_dirs:
    for json_file in search_dir.glob("*.json"):
        try:
            with open(json_file, 'r', encoding='utf-8') as f:
                data = json.load(f)

            items = data.get('items', [])
            for item in items:
                item_id = item.get('id', '')
                if not item_id:
                    continue

                note_card = item.get('noteCard', {})
                display_title = note_card.get('displayTitle', '')

                if item_id not in post_data:
                    post_data[item_id] = {"title": "", "desc": "", "contents": []}

                if display_title:
                    post_data[item_id]["title"] = display_title
        except Exception as e:
            print(f"读取 {json_file} 出错: {e}")

# ============================================================
# 3. 处理 comments 文件夹：提取 noteId, content
# ============================================================
comments_dirs = Path(base_path).rglob("comments")
for comment_dir in comments_dirs:
    for json_file in comment_dir.glob("*.json"):
        try:
            with open(json_file, 'r', encoding='utf-8') as f:
                data = json.load(f)

            comments = data.get('comments', [])
            for comment in comments:
                note_id = comment.get('noteId', '')
                content = comment.get('content', '')

                if not note_id or not content:
                    continue

                if note_id not in post_data:
                    post_data[note_id] = {"title": "", "desc": "", "contents": []}

                post_data[note_id]["contents"].append(content.strip())
        except Exception as e:
            print(f"读取 {json_file} 出错: {e}")

# ============================================================
# 4. 生成导出数据
# ============================================================
rows = []
seq = 1

for post_id, data in post_data.items():
    if data["title"]:
        rows.append([seq, post_id, data["title"]])
        seq += 1

    if data["desc"]:
        rows.append([seq, post_id, data["desc"]])
        seq += 1

    for content in data["contents"]:
        if content:
            rows.append([seq, post_id, content])
            seq += 1

df = pd.DataFrame(rows, columns=["序号", "_id", "text"])
df.to_excel(output_path, index=False)

print(f"✅ 导出完成！")
print(f"  总行数: {len(df)}")
print(f"  唯一帖子ID数: {len(post_data)}")
print(f"  文件保存至: {output_path}")