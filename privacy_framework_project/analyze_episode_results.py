#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""统计所有episode的成功率"""

import json
from pathlib import Path

results_dir = Path("C:/COELA/CoELA-master/CoELA-master/tdw_mat/results_pf_merged_pf")

episodes = []
for d in results_dir.iterdir():
    if d.is_dir() and d.name.isdigit():
        result_file = d / "result_episode.json"
        if result_file.exists():
            try:
                data = json.loads(result_file.read_text())
                episodes.append((int(d.name), data))
            except Exception as e:
                print(f"⚠️ 读取 {d.name} 失败: {e}")

episodes.sort()

print("=" * 60)
print("📊 所有 Episode 成功率统计")
print("=" * 60)
print(f"{'Episode':<10} {'完成率':<10} {'步数':<10} {'Token':<12} {'时间(秒)':<12}")
print("-" * 60)

total_completion = 0
total_episodes = len(episodes)

for ep, data in episodes:
    completion = data.get("completion_rate", 0.0)
    steps = data.get("steps", 0)
    tokens = data.get("tokens", 0)
    time_sec = data.get("episode_time", 0) / 1000.0
    total_completion += completion
    print(f"{ep:<10} {completion:>6.1%}   {steps:<10} {tokens:<12} {time_sec:<12.1f}")

print("-" * 60)
avg_completion = total_completion / total_episodes if total_episodes > 0 else 0
print(f"{'平均':<10} {avg_completion:>6.1%}   {'-':<10} {'-':<12} {'-':<12}")
print("=" * 60)
print(f"\n📈 统计摘要:")
print(f"   总episode数: {total_episodes}")
print(f"   平均完成率: {avg_completion:.1%}")
print(f"   最高完成率: {max([d.get('completion_rate', 0) for _, d in episodes]):.1%}")
print(f"   最低完成率: {min([d.get('completion_rate', 0) for _, d in episodes]):.1%}")

