# -*- coding: utf-8 -*-
"""
广州电动自行车文本语义解构 - 5次调用版
规则文件版本：v4（删除原文概括列）
模型：DeepSeek
输出：
  1. 文本属性层_打标结果.csv
  2. 主题建模层_打标结果.csv
  3. 地点建模层_打标结果.csv
"""

import os
import re
import time
import json
import pandas as pd
from openai import OpenAI

# ==================== 配置区 ====================
API_KEY = ""
BASE_URL = "https://api.deepseek.com/v1"

MODEL_PRIMARY = "deepseek-flash"
MODEL_FALLBACK = "deepseek-chat"

INPUT_FILE = "G20044-22128.xlsx"
OUTPUT_DIR = "."

RESUME = True
CHECKPOINT_FILE = "checkpoint.json"
TEST_LIMIT = None          # ← 只改了这一行，原来是 20

# ==================== 白名单 ====================
SPEAKER_LABELS = {
    "电动自行车车主", "机动车车主", "潜在骑行群体",
    "有关部门", "新闻媒体", "行人"
}

ATTITUDE_LABELS = {
    "支持电动自行车", "支持有关部门执法管控", "提醒有关部门执法管控",
    "不清楚执法规则", "不满有关部门治理", "反对电动自行车",
    "中立", "无法识别"
}

PAIN_LABELS = {
    "缺乏道路安全培训", "占人行道停车或行驶", "和机动车抢道",
    "机动车占非机动车道停车", "逆行", "驶入禁行区", "超速行驶",
    "驾驶改装电动自行车", "电动自行车不按交通信号灯行驶",
    "缺乏非机动车基础设施", "遮挡号牌", "不戴头盔", "无法识别"
}

EVENT_LABELS = {
    "被有关部门扣车或处罚", "发生交通事故", "火灾",
    "当事人驾车逃逸", "当事人在事故中受伤",
    "当事人在事故中死亡", "无法识别"
}

# ==================== 关键词硬兜底映射表 ====================
PAIN_KEYWORD_MAP = {
    "闯红灯": "电动自行车不按交通信号灯行驶",
    "不看信号灯": "电动自行车不按交通信号灯行驶",
    "不遵守信号灯": "电动自行车不按交通信号灯行驶",
    "违反信号灯": "电动自行车不按交通信号灯行驶",
    "红灯": "电动自行车不按交通信号灯行驶",

    "上内环": "驶入禁行区",
    "内环路": "驶入禁行区",
    "内环": "驶入禁行区",
    "上环城": "驶入禁行区",
    "环城高速": "驶入禁行区",
    "高架桥": "驶入禁行区",
    "隧道": "驶入禁行区",
    "上高速": "驶入禁行区",
    "高速": "驶入禁行区",
    "快速路": "驶入禁行区",
    "广园快速": "驶入禁行区",

    "不戴头盔": "不戴头盔",
    "没戴头盔": "不戴头盔",
    "未戴头盔": "不戴头盔",
    "遮挡号牌": "遮挡号牌",
    "遮号牌": "遮挡号牌",
    "带口罩": "遮挡号牌",

    "改装": "驾驶改装电动自行车",
    "逆行": "逆行",

    "超速": "超速行驶",
    "飞速": "超速行驶",
    "飞过": "超速行驶",
    "飞起来": "超速行驶",
    "飞快": "超速行驶",

    "占人行道": "占人行道停车或行驶",
    "开上人行道": "占人行道停车或行驶",
    "人行道上": "占人行道停车或行驶",
    "停满人行道": "占人行道停车或行驶",

    "抢道": "和机动车抢道",
    "混行": "和机动车抢道",
    "突然变道": "和机动车抢道",
    "突然断电": "和机动车抢道",
    "突然出现": "和机动车抢道",
    "突然刹车": "和机动车抢道",
    "机动车道": "和机动车抢道",
    "马路当自家": "和机动车抢道",

    "非机动车道消失": "缺乏非机动车基础设施",
    "非机动车道过窄": "缺乏非机动车基础设施",
    "没有非机动车道": "缺乏非机动车基础设施",
    "无非机动车道": "缺乏非机动车基础设施",
    "非机动车道": "缺乏非机动车基础设施",

    "违停": "机动车占非机动车道停车",
    "临停": "机动车占非机动车道停车",
    "占非机动车道": "机动车占非机动车道停车",
    "被临停霸占": "机动车占非机动车道停车",

    "危险驾驶": "缺乏道路安全培训",
    "无证驾驶": "缺乏道路安全培训",
    "超载": "缺乏道路安全培训",
    "载人": "缺乏道路安全培训",
    "载物": "缺乏道路安全培训",
}

EVENT_KEYWORD_MAP = {
    "被扣": "被有关部门扣车或处罚",
    "被罚款": "被有关部门扣车或处罚",
    "罚款": "被有关部门扣车或处罚",
    "被拖走": "被有关部门扣车或处罚",
    "车没了": "被有关部门扣车或处罚",
    "马不见了": "被有关部门扣车或处罚",
    "拿回我的电动自行车": "被有关部门扣车或处罚",

    "碰一下": "发生交通事故",
    "碰到": "发生交通事故",
    "撞到": "发生交通事故",
    "撞上": "发生交通事故",
    "碰撞": "发生交通事故",
    "撞了": "发生交通事故",
    "事故": "发生交通事故",
    "碰到人": "发生交通事故",

    "起火": "火灾",
    "着火": "火灾",
    "自燃": "火灾",
    "火灾": "火灾",

    "逃逸": "当事人驾车逃逸",
    "跑了": "当事人驾车逃逸",

    "受伤": "当事人在事故中受伤",
    "不省人事": "当事人在事故中受伤",
    "躺在地上": "当事人在事故中受伤",
    "躺在路面": "当事人在事故中受伤",

    "死亡": "当事人在事故中死亡",
    "死了": "当事人在事故中死亡",
    "身亡": "当事人在事故中死亡",
}

# ==================== 提示词 ====================
PROMPT_SPEAKER = """你是一个文本语义分析专家。请根据以下判定规则，判断这段文本的“发言者类型”，只能选 1 个。

【可选标签】
电动自行车车主、机动车车主、潜在骑行群体、有关部门、新闻媒体、行人

【判定规则】
根据研究预设和模型自主语义判断能力，区分出以下发言者类型：
✔电动自行车车主：文本中出现：出售二手电动车、我的电鸡、我骑电动车、我的电鸡被拖走等；关心非机动车道是否存在、是否被占、是否被临停霸占，或者询问骑行路线怎么选的，也归入此类。
✔机动车车主：有第一人称驾车表述等；提到电鸡驶入高快速路、高架桥、隧道、和电鸡在机动车道上的不良行为。只有当文本有第一人称驾车表述（如“我开车”“我驾驶”“我的车”等），或者明确以机动车车主身份发言时，
才归入此类。如果只是引用“汽车占路”这种说法，不算机动车车主。
✔潜在骑行群体：提到想买电动车、求推荐电动车、购车需求的文本。
✔有关部门：以严肃客观的公文的形式呈现的文本：交警、交警拖车、公安局、交通局、市政府、执法部门、人大等，其中涉及非常官方的政策，但发言主体不是报刊媒体的；
✔新闻媒体：出现明确的媒体名称、记者署名，以“时间+地点+事件”的客观报道格式出现的文本；注意要和有关部门进行区分。
✔行人：其余所有选项。

要求：只能选择1个作为最终答案。如果出现“我之前也是骑电鸡的，但是我现在改为走路了”，那他就是行人；或者“我原本开车的，看见电鸡太方便了就改骑电鸡了”，他就是电动自行车车主。

【文本】
{text}

【输出要求】
只输出一个标签，不要解释。"""

PROMPT_ATTITUDE = """你是一个文本语义分析专家。请根据以下判定规则，判断这段文本的“所持态度立场”，只能选 1 个。

【可选标签】
支持电动自行车、支持有关部门执法管控、提醒有关部门执法管控、不清楚执法规则、不满有关部门治理、反对电动自行车、中立、无法识别

【判定规则】
✔支持电动自行车：想买电动车（因为是潜在骑行群体）、出售电动车（因为是电动自行车车主）；说电动车方便、好用、便捷；“加入电鸡大军”的；
✔支持有关部门执法管控：赞扬交警、政府等有关部门治理电鸡的；说广州交通在恢复秩序、管得好的；明确建议加强管控的；
✔提醒有关部门执法管控：直接声明“电动自行车失去治理，期望有关部门介入治理”、促请有关部门执法管控的；提醒有关部门将要或正在开展执法行动的；指出电动自行车驶入禁行区、闯红灯等违法行为，
并带反问语气的，也归入此类。
✔不清楚执法规则：不清楚如何被扣的电动自行车、交警何时查车执法、法律法规等；
✔不满有关部门治理：抱怨执法严厉、过于频繁、不灵活、规则不透明、不公平；电动自行车车主抱怨缺乏非机动车道，或自己的路被机动车霸占；
✔反对电动自行车：包含以下任意一种情形：要求一刀切、禁止上路；强烈批评电鸡乱象；包含强烈负面词汇（如“蟑螂”“毒瘤”“无法无天”“城灾”等）；拿广州和其他地方做对比，
凸显广州交通和市容市貌越来越差的（例如“比东南亚还差”“像农村”“城中村”等）；表达对广州现状的强烈失望、厌恶、嘲讽（例如“没救了”“没希望”“想逃”等）；
对电鸡的负面评论（包括讽刺、调侃、反讽），反映电动自行车违法行为的，机动车车主吐槽电鸡在机动车道上的危险行为（如突然断电、突然变道、突然出现等）并带有讽刺、调侃、反讽语气的。
✔中立：认为机动车和电动自行车的管控要两手抓等；用中立的语气，陈述有关部门执法事件等；
✔无法识别：其余选项。
不可以留空白。单选，只能选1个作为最终答案。

【文本】
{text}

【输出要求】
只输出一个标签，不要解释。"""

PROMPT_PAIN = """你是一个文本语义分析专家。请根据以下判定规则，判断这段文本的“反映治理痛点类型”，可多选。

治理痛点类型是关键词驱动。只要原文出现对应关键词，无论句式是陈述、反问、讽刺、调侃，都必须抓取。不允许因为句式是反问句就漏抓。如果一条文本同时出现多个痛点关键词，必须全部抓取，用 | 分隔。

【可选标签】
缺乏道路安全培训、占人行道停车或行驶、和机动车抢道、机动车占非机动车道停车、逆行、驶入禁行区、超速行驶、驾驶改装电动自行车、电动自行车不按交通信号灯行驶、缺乏非机动车基础设施、遮挡号牌、
不戴头盔、无法识别

【判定规则】
概括原文大意，感知并提取包含以下信息的关键词：
✔缺乏道路安全培训。指出现电动自行车危险驾驶行为的；包括但不限于不戴头盔、遮挡号牌、超载、载人、载物、无证驾驶等。
✔占人行道停车或行驶：电动自行车停满、开上人行道，行人无路可走的；行人要躲闪在人行道上的电动自行车的；
✔和机动车抢道：指电动自行车和机动车混行，或突然变道、抢行，从机动车一侧突然出现的危险情况；“电鸡把马路当成自家”也属于此类。
电鸡在机动车道上突然断电、突然变道、突然出现、突然刹车、突然停车等，造成机动车驾驶员危险的情况，也归入此类。
✔机动车占非机动车道停车：专门指电动自行车车主吐槽机动车违停、临停占据了行驶或停放空间；
✔逆行：当出现“逆行”字样或意群的时候，选择此类；
✔驶入禁行区：电动自行车驶入内环路、高架桥、隧道、高速和快速路等法规明文规定的禁行区；
✔超速行驶：识别出超速、飞速行驶、电动自行车飞过、飞起来等字样；
✔驾驶改装电动自行车：当出现“改装”字样或意群时；
✔电动自行车不按交通信号灯行驶：闯红灯、不看信号灯、不遵守信号灯等字样，归于此类；
✔缺乏非机动车基础设施：指非机动车道消失、过窄、停放空间不足等问题。
✔遮挡号牌
✔不戴头盔
✔无法识别：只有完全无法区分如何归类的文段，才归于此类。

治理痛点类型可多选，一条文本可以同时属于多个痛点类型。不允许留空。

【文本】
{text}

【输出要求】
只输出标签，多个用 | 分隔，不要解释。"""

PROMPT_EVENT = """你是一个文本语义分析专家。请根据以下判定规则，判断这段文本的“反映事件类型和后果”，可多选。

【可选标签】
被有关部门扣车或处罚、发生交通事故、火灾、当事人驾车逃逸、当事人在事故中受伤、当事人在事故中死亡、无法识别

【判定规则】
✔被有关部门扣车或处罚：当出现“我的马不见了”、“下班了电动自行车没了”、“要去或怎么拿回我的电动自行车”、“被罚款了50元”等字样时归于此类；
✔发生交通事故：电动自行车与机动车或行人发生任何碰撞。不一定要出现“碰撞”两个字。只要文本描述了电动自行车与行人、机动车发生接触、碰擦、撞到、碰到、撞上等情形，都归入此类。
✔火灾：电动自行车发生火灾；
✔当事人驾车逃逸：发生事故后电动自行车车主逃逸；
✔当事人在事故中受伤：发生行人或电动自行车车主在事故中受伤的、不省人事的、直接躺在路面上的。
✔当事人在事故中死亡：死亡、死等字眼；
无法识别：只有实在完全无法区分如何归类的文段，才归于此类。

事件类型可多选，一条文本可以同时属于多个事件类型。

【文本】
{text}

【输出要求】
只输出标签，多个用 | 分隔，不要解释。"""

PROMPT_LOCATION = """你是一个文本语义分析专家。请从原文中提取城市及行政区和具体地点。

【可选标签 - 城市及行政区】
广州市下辖行政区：天河、越秀、海珠、荔湾、白云、黄埔、南沙、花都、增城、从化区；
其他同样具有电动自行车治理事件的城市。

【可选标签 - 具体地点】
珠江新城、中大布匹市场、车陂、大沙地、番禺广场、地铁口、批发市场、鹤龙街道、棠东、环城高速、广园快速路、内环路、高架桥、隧道、白云大道北、金沙洲大桥、
东晓南路、天河路商圈、北京路、珠江大桥、环城高速、批发市场等等广州内部的地名

【重要补充】
1. 上述地点可以多选，但没识别到具体地点切勿随意填充。
2. 没有提及具体的地点则留空。

【文本】
{text}

【输出要求】
严格按以下格式输出：
城市：xxx
地点：xxx|xxx
没有对应标签写“无”。"""

# ==================== 客户端 ====================
client = OpenAI(api_key=API_KEY, base_url=BASE_URL)
_ACTIVE_MODEL = None


def get_active_model():
    global _ACTIVE_MODEL
    if _ACTIVE_MODEL:
        return _ACTIVE_MODEL
    for m in [MODEL_PRIMARY, MODEL_FALLBACK]:
        try:
            client.chat.completions.create(
                model=m,
                messages=[{"role": "user", "content": "hi"}],
                max_tokens=5
            )
            print(f"[模型可用] {m}")
            _ACTIVE_MODEL = m
            return m
        except Exception as e:
            print(f"[模型不可用] {m} -> {e}")
    raise RuntimeError("没有可用模型")


def call_llm(prompt, retries=3, sleep=2):
    model = get_active_model()
    for i in range(retries):
        try:
            resp = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3,
                max_tokens=2000
            )
            u = resp.usage
            hit = getattr(u, "prompt_cache_hit_tokens", "N/A")
            miss = getattr(u, "prompt_cache_miss_tokens", "N/A")
            print(f"  [usage] hit={hit} miss={miss} out={u.completion_tokens}")
            return resp.choices[0].message.content.strip()
        except Exception as e:
            print(f"  调用失败 {i+1}/{retries}: {e}")
            time.sleep(sleep * (i + 1))
    return ""


# ==================== 解析与兜底 ====================
def safe_single(raw, allowed, default):
    raw = (raw or "").strip()
    return raw if raw in allowed else default


def parse_multi(raw, allowed, default="无法识别"):
    raw = (raw or "").strip()
    if not raw:
        return default
    parts = re.split(r"[|｜、,，;；\n]+", raw)
    parts = [p.strip() for p in parts if p.strip()]
    valid = [p for p in parts if p in allowed]
    return "|".join(valid) if valid else default


def keyword_hard_fallback(text, keyword_map):
    hits = []
    seen = set()
    for kw in sorted(keyword_map.keys(), key=len, reverse=True):
        if kw in text:
            label = keyword_map[kw]
            if label not in seen:
                seen.add(label)
                hits.append(label)
    return "|".join(hits) if hits else None


def merge_multi(model_result, keyword_result, default="无法识别"):
    parts = []
    for src in [model_result, keyword_result]:
        if not src or src == default:
            continue
        for p in re.split(r"[|｜、,，;；\n]+", src):
            p = p.strip()
            if p and p not in parts:
                parts.append(p)
    return "|".join(parts) if parts else default


def parse_location(raw):
    """只解析城市和地点，不再解析概括"""
    city, place = "无", "无"
    m2 = re.search(r"城市[：:]\s*(.+)", raw)
    if m2:
        city = m2.group(1).strip() or "无"
    m3 = re.search(r"地点[：:]\s*(.+)", raw)
    if m3:
        place = m3.group(1).strip() or "无"
    return city, place


# ==================== 断点 ====================
def load_checkpoint():
    if RESUME and os.path.exists(CHECKPOINT_FILE):
        with open(CHECKPOINT_FILE, "r", encoding="utf-8") as f:
            return set(json.load(f))
    return set()


def save_checkpoint(done):
    with open(CHECKPOINT_FILE, "w", encoding="utf-8") as f:
        json.dump(list(done), f, ensure_ascii=False)


def append_csv(path, row_dict):
    df = pd.DataFrame([row_dict])
    header = not os.path.exists(path)
    df.to_csv(path, index=False, encoding="utf-8-sig",
              mode="a", header=header)


# ==================== 主流程 ====================
def main():
    print("=" * 50)
    print("广州电动自行车文本语义解构 - 5次调用版")
    print("=" * 50)

    df = pd.read_excel(INPUT_FILE)
    print(f"共 {len(df)} 条数据")

    get_active_model()

    done = load_checkpoint()
    print(f"已完成 {len(done)} 条")

    path1 = os.path.join(OUTPUT_DIR, "文本属性层_打标结果.csv")
    path2 = os.path.join(OUTPUT_DIR, "主题建模层_打标结果.csv")
    path3 = os.path.join(OUTPUT_DIR, "地点建模层_打标结果.csv")

    count = 0
    for idx, row in df.iterrows():
        if TEST_LIMIT is not None and count >= TEST_LIMIT:
            break

        seq = str(row["序号"])
        if seq in done:
            continue

        text = str(row["text"]) if pd.notna(row["text"]) else ""
        if not text.strip():
            continue

        count += 1
        print(f"\n处理 {count} | 序号 {seq}")

        # ---------- 表1 ----------
        try:
            speaker_final = safe_single(
                call_llm(PROMPT_SPEAKER.format(text=text)),
                SPEAKER_LABELS,
                default="行人"
            )
            attitude_final = safe_single(
                call_llm(PROMPT_ATTITUDE.format(text=text)),
                ATTITUDE_LABELS,
                default="中立"
            )
        except Exception as e:
            print(f"  表1失败：{e}")
            speaker_final = "行人"
            attitude_final = "中立"

        # ---------- 表2（带关键词硬兜底） ----------
        try:
            raw_pain = call_llm(PROMPT_PAIN.format(text=text))
            print(f"  [PAIN 原始返回] {raw_pain[:200]}")
            pain_model = parse_multi(raw_pain, PAIN_LABELS, default="无法识别")
            pain_kw = keyword_hard_fallback(text, PAIN_KEYWORD_MAP)
            pain_final = merge_multi(pain_model, pain_kw, default="无法识别")
        except Exception as e:
            print(f"  PAIN 失败：{e}")
            pain_final = keyword_hard_fallback(text, PAIN_KEYWORD_MAP) or "无法识别"

        try:
            raw_event = call_llm(PROMPT_EVENT.format(text=text))
            print(f"  [EVENT 原始返回] {raw_event[:200]}")
            event_model = parse_multi(raw_event, EVENT_LABELS, default="无法识别")
            event_kw = keyword_hard_fallback(text, EVENT_KEYWORD_MAP)
            event_final = merge_multi(event_model, event_kw, default="无法识别")
        except Exception as e:
            print(f"  EVENT 失败：{e}")
            event_final = keyword_hard_fallback(text, EVENT_KEYWORD_MAP) or "无法识别"

        # ---------- 表3（无概括） ----------
        try:
            loc_raw = call_llm(PROMPT_LOCATION.format(text=text))
            city_final, place_final = parse_location(loc_raw)
        except Exception as e:
            print(f"  表3失败：{e}")
            city_final, place_final = "无", "无"

        # 表1（无概括列）
        append_csv(path1, {
            "序号": row["序号"], "帖子ID": row["_id"], "原文": text,
            "分组ID": row["group_id"], "新ID": row["new_id"],
            "发言者类型": speaker_final,
            "所持态度立场": attitude_final,
            "备注": ""
        })

        # 表2（无概括列）
        append_csv(path2, {
            "序号": row["序号"], "帖子ID": row["_id"], "原文": text,
            "分组ID": row["group_id"], "新ID": row["new_id"],
            "治理痛点类型": pain_final,
            "事件类型和后果": event_final,
            "备注": ""
        })

        # 表3（无概括列）
        append_csv(path3, {
            "序号": row["序号"], "帖子ID": row["_id"], "原文": text,
            "分组ID": row["group_id"], "新ID": row["new_id"],
            "城市及行政区": city_final,
            "具体地点": place_final,
            "备注": ""
        })

        done.add(seq)
        save_checkpoint(done)
        time.sleep(0.3)

    print("\n三张表已全部生成。")
    print("输出目录：", os.path.abspath(OUTPUT_DIR))


if __name__ == "__main__":
    main()