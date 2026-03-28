#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
快速开始实验脚本

一键运行基础实验，验证框架功能。
"""

import os
import sys
import subprocess
from pathlib import Path

def run_command(cmd, description):
    """运行命令并显示状态"""
    print(f"\n🚀 {description}")
    print(f"📝 命令: {cmd}")
    print("-" * 50)

    try:
        result = subprocess.run(cmd, shell=True, check=True, capture_output=True, text=True)
        print("✅ 执行成功")
        if result.stdout.strip():
            print(f"📄 输出:\n{result.stdout}")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ 执行失败: {e}")
        if e.stderr:
            print(f"📄 错误信息:\n{e.stderr}")
        return False

def main():
    """主函数"""

    print("🎬 TDW高级功能框架 - 快速开始实验")
    print("=" * 60)

    # 检查环境
    print("🔍 检查实验环境...")

    # 检查Python环境
    if sys.version_info < (3, 8):
        print("❌ 需要Python 3.8+")
        return

    print(f"✅ Python版本: {sys.version.split()[0]}")

    # 检查项目结构
    required_dirs = [
        "privacy_framework/core",
        "privacy_framework/integration",
        "experiments"
    ]

    for dir_path in required_dirs:
        if not Path(dir_path).exists():
            print(f"❌ 缺少目录: {dir_path}")
            return

    print("✅ 项目结构完整")

    # 检查关键文件
    required_files = [
        "privacy_framework/core/state_cache.py",
        "privacy_framework/core/qd_planner.py",
        "privacy_framework/core/state_transition_graph.py",
        "experiments/run_experiments.py",
        "run_pf.py"
    ]

    for file_path in required_files:
        if not Path(file_path).exists():
            print(f"❌ 缺少文件: {file_path}")
            return

    print("✅ 关键文件存在")

    # 激活环境（如果需要）
    conda_env = os.environ.get("CONDA_DEFAULT_ENV", "")
    if "tdw_mat" in conda_env:
        print(f"✅ 已激活环境: {conda_env}")
    else:
        print("⚠️  请确保激活了 tdw_mat 环境: conda activate tdw_mat")

    print("\n" + "=" * 60)
    print("📋 实验执行计划")
    print("=" * 60)

    experiments = [
        {
            "name": "baseline",
            "description": "基线实验：原始PF框架性能",
            "cmd": "python experiments/run_experiments.py --experiments baseline"
        },
        {
            "name": "state_cache",
            "description": "状态缓存实验：验证跨episode状态复用",
            "cmd": "python experiments/run_experiments.py --experiments state_cache"
        },
        {
            "name": "analysis",
            "description": "结果分析：生成性能对比报告",
            "cmd": "python experiments/analyze_results.py"
        }
    ]

    print("计划运行以下实验:")
    for i, exp in enumerate(experiments, 1):
        print(f"{i}. {exp['name']}: {exp['description']}")

    print(f"\n预计总时间: 10-20分钟")
    print("生成文件:")
    print("  - results_baseline/          # 基线实验结果")
    print("  - results_state_cache/       # 状态缓存实验结果")
    print("  - experiments/experiment_report.json     # 实验报告")
    print("  - experiments/analysis_results/          # 分析结果")

    # 询问用户是否继续
    response = input("\n❓ 是否开始运行实验? (y/N): ").strip().lower()
    if response not in ['y', 'yes']:
        print("👋 实验取消")
        return

    print("\n" + "=" * 60)
    print("🚀 开始执行实验")
    print("=" * 60)

    # 执行实验
    results = {}
    for exp in experiments:
        success = run_command(exp["cmd"], exp["description"])
        results[exp["name"]] = success

        if not success:
            print(f"\n⚠️  实验 '{exp['name']}' 失败，继续下一个实验...")

    # 显示结果摘要
    print("\n" + "=" * 60)
    print("📊 实验执行摘要")
    print("=" * 60)

    successful = sum(1 for r in results.values() if r)
    total = len(results)

    print(f"实验完成: {successful}/{total}")

    for exp_name, success in results.items():
        status = "✅" if success else "❌"
        print(f"  {status} {exp_name}")

    if successful == total:
        print("\n🎉 所有实验成功完成！")

        # 显示关键结果
        report_path = Path("experiments/experiment_report.json")
        if report_path.exists():
            print("
📈 性能提升预览:"            try:
                import json
                with open(report_path, 'r', encoding='utf-8') as f:
                    report = json.load(f)

                comparison = report.get('performance_comparison', {})
                if comparison and 'state_cache' in comparison:
                    comp = comparison['state_cache']
                    steps_imp = comp.get('steps_improvement', 0) * 100
                    tokens_imp = comp.get('tokens_improvement', 0) * 100
                    print(".1f"                    print(".1f"            except Exception as e:
                print(f"⚠️  无法读取报告: {e}")

        print("
📋 下一步:"        print("  1. 查看详细报告: experiments/analysis_results/analysis_report.md"        print("  2. 查看可视化图表: experiments/analysis_results/performance_comparison.png"        print("  3. 尝试高级实验: python experiments/run_experiments.py --all"        print("  4. 阅读完整指南: EXPERIMENT_GUIDE.md"
    else:
        print(f"\n⚠️  {total - successful} 个实验失败")
        print("建议检查:")
        print("  1. TDW环境配置是否正确")
        print("  2. OpenAI API密钥是否有效")
        print("  3. 网络连接是否正常")
        print("  4. 查看错误日志获取详细信息")

    print("\n👋 实验执行完毕！")


if __name__ == "__main__":
    main()
