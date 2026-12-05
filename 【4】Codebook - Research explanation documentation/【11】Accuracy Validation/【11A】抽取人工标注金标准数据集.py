import pandas as pd
import numpy as np

def extract_gold_standard(csv_in: str, target_ratio=0.055, tol=0.01, random_seed=42):
    """
    提取金标准数据集：以帖子ID作为组别，整组抽样
    :param csv_in: 原始csv文件路径
    :param target_ratio: 目标抽样组别占比 5.5% →0.055
    :param tol: 上下浮动幅度 ±1%，实际4.5%~6.5%浮动
    :param random_seed: 随机种子，固定保证抽样结果可复现
    :return: df_gold 金标准数据集DataFrame
    """
    np.random.seed(random_seed)
    df = pd.read_csv(csv_in, dtype=str)

    # 1. 根据帖子ID生成【数据组别】 G1、G2、G3……
    unique_post_ids = df["帖子ID"].unique()
    postid_to_group = {}
    for idx, pid in enumerate(unique_post_ids):
        group_name = f"G{idx + 1}"
        postid_to_group[pid] = group_name
    df["数据组别"] = df["帖子ID"].map(postid_to_group)

    # 2. 统计每个组别行数
    group_stat = df.groupby(["数据组别", "帖子ID"]).size().reset_index(name="该组别行数")
    total_group_num = len(group_stat)
    print(f"总帖子组别数量：{total_group_num}")

    # 在 target‑tol ~ target+tol 之间随机（4.5%‑6.5%，中心5.5%）
    sample_ratio = np.random.uniform(target_ratio - tol, target_ratio + tol)
    n_sample_group = int(np.clip(int(total_group_num * sample_ratio), 1, total_group_num))
    print(f"本次抽样组别占比：{sample_ratio:.2%}，抽样组别数：{n_sample_group}")

    # 3. 随机抽取组别，整组纳入金标准
    sampled_group_list = group_stat["数据组别"].sample(n=n_sample_group, random_state=random_seed).tolist()
    df_gold = df[df["数据组别"].isin(sampled_group_list)].copy()

    # 输出文件（文件名不变）
    df.to_csv("Deepseek第一轮打标结果（含数据组别）.csv", index=False, encoding="utf‑8‑sig")
    group_stat.to_csv("组别统计.csv", index=False, encoding="utf‑8‑sig")
    df_gold.to_csv("金标准数据集.csv", index=False, encoding="utf‑8‑sig")

    print(f"金标准数据集总记录行数：{len(df_gold)}")
    print("输出文件：")
    print("1. Deepseek第一轮打标结果（含数据组别）.csv")
    print("2. 组别统计.csv")
    print("3. 金标准数据集.csv")
    return df_gold


if __name__ == "__main__":
    gold_df = extract_gold_standard(
        csv_in="Deepseek第一轮打标结果.csv",
        target_ratio=0.055,    # 中心改为5.5%
        tol=0.01,              # 上下浮动1% →区间4.5%~6.5%
        random_seed=42
    )
