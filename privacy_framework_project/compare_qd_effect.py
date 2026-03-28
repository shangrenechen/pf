#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
QD优化效果对比脚本

对比有QD优化和无QD优化的实验结果
"""

import json
from pathlib import Path
import sys

def load_metrics(results_dir: str) -> dict:
    """加载实验结果"""
    metrics_file = Path(results_dir) / "metrics.json"
    if not metrics_file.exists():
        print(f"❌ 找不到结果文件: {metrics_file}")
        return None

    try:
        with open(metrics_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        print(f"❌ 读取结果文件失败: {e}")
        return None

def compare_experiments(baseline_dir: str = "results_baseline",
                       qd_dir: str = "results_pf_merged"):
    """对比两个实验的结果"""

    print("🔬 QD优化效果对比分析")
    print("=" * 50)

    # 加载结果
    baseline = load_metrics(baseline_dir)
    qd = load_metrics(qd_dir)

    if not baseline or not qd:
        print("❌ 无法加载实验结果")
        return

    print("📊 实验结果对比")
    print("-" * 50)

    # 核心指标对比
    metrics = [
        ("任务成功率", "avg_finish_rate", "%", 100),
        ("平均步数", "avg_steps", "", 1),
        ("总Token消耗", "total_tokens", "", 1),
        ("执行时间", "total_time", "s", 1),
        ("Episode数量", "episodes_count", "", 1)
    ]

    print("<20")
    print("-" * 50)

    for name, key, unit, multiplier in metrics:
        baseline_val = baseline.get(key, 0) * multiplier
        qd_val = qd.get(key, 0) * multiplier

        if baseline_val > 0:
            change = ((qd_val - baseline_val) / baseline_val) * 100
            change_symbol = "+" if change >= 0 else ""
            change_color = "📈" if change > 0 else "📉"
        else:
            change = 0
            change_symbol = ""
            change_color = "⚪"

        print("<20"
    print("-" * 50)

    # QD优化总结
    success_rate_improvement = (qd.get('avg_finish_rate', 0) - baseline.get('avg_finish_rate', 0)) * 100
    steps_reduction = (baseline.get('avg_steps', 0) - qd.get('avg_steps', 0)) / baseline.get('avg_steps', 0) * 100 if baseline.get('avg_steps', 0) > 0 else 0
    token_savings = (baseline.get('total_tokens', 0) - qd.get('total_tokens', 0)) / baseline.get('total_tokens', 0) * 100 if baseline.get('total_tokens', 0) > 0 else 0

    print("\n🎯 QD优化效果总结")
    print("=" * 50)

    if success_rate_improvement > 10:
        print("✅ QD优化显著提升任务执行效能！")
        print(".1f"        print(".1f"        print(".1f"
    elif success_rate_improvement > 0:
        print("📈 QD优化有一定效果")
        print(".1f"    else:
        print("⚠️ QD优化效果不明显，可能需要调整参数或更多训练数据")

    print("\n💡 关键洞察：")
    print("• QD算法的价值在于提升最终任务执行结果")
    print("• 不仅仅是规划质量的改善，更是执行效能的提升")
    print("• 多条优质路径的选择带来了更稳定的任务完成")

def main():
    """主函数"""
    if len(sys.argv) > 2:
        baseline_dir = sys.argv[1]
        qd_dir = sys.argv[2]
    else:
        baseline_dir = "results_baseline"
        qd_dir = "results_pf_merged"

    compare_experiments(baseline_dir, qd_dir)

if __name__ == "__main__":
    main()
