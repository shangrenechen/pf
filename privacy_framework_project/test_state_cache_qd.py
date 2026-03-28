#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
测试状态缓存和QD功能
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from privacy_framework.core.state_cache import StateCache, CachedPlanInfo
from privacy_framework.core.qd_planner import MapElites, QDIndividual
from pathlib import Path
import json

def test_state_cache():
    """测试状态缓存功能"""
    print("🧠 测试状态缓存功能...")

    # 创建临时缓存文件
    cache_path = Path("test_cache.json")
    cache = StateCache(cache_path)

    # 测试写入
    plan_info = CachedPlanInfo(
        task_signature="food_transport",
        state_label="identify_target",
        plan_subtask_ids=["f1", "f2", "f3", "f4", "f5"],
        avg_steps=150.0,
        avg_time=8.5,
        avg_tokens=8500.0,
        success_count=1,
        fail_count=0,
    )

    cache.put(plan_info)
    print("✅ 缓存写入成功")

    # 测试读取
    retrieved = cache.get("food_transport", "identify_target")
    if retrieved and retrieved.plan_subtask_ids == ["f1", "f2", "f3", "f4", "f5"]:
        print("✅ 缓存读取成功")
    else:
        print("❌ 缓存读取失败")

    # 清理
    if cache_path.exists():
        cache_path.unlink()

def test_qd_planner():
    """测试QD规划器功能"""
    print("🎯 测试QD规划器功能...")

    # 创建MAP-Elites实例
    map_elites = MapElites(
        behavior_bins=[3, 3, 3],
        behavior_ranges=[(0.5, 2.0), (0.5, 2.0), (0.5, 2.0)],
        rng_seed=42
    )

    # 定义简单评估函数
    def simple_evaluator(plan):
        length = len(plan)
        quality = 1.0 / (length + 1)  # 越短越好
        behavior = (float(length), float(length), float(length))
        info = {"length": length}
        return quality, behavior, info

    # 种子计划
    seed_plans = [["a", "b", "c"], ["a", "c"], ["b", "c"]]

    # 运行搜索
    map_elites.run(seed_plans, simple_evaluator, iterations=10)

    best = map_elites.best()
    if best:
        print(f"✅ QD搜索完成，最佳质量: {best.quality:.3f}")
        print(f"   最佳计划: {best.plan}")
    else:
        print("❌ QD搜索失败")

def main():
    """主测试函数"""
    print("🚀 开始测试状态缓存和QD功能\n")

    try:
        test_state_cache()
        print()
        test_qd_planner()
        print("\n✅ 所有测试完成")

    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
