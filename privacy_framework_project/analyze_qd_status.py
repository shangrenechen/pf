#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
分析QD功能状态
"""

import os
import json
from pathlib import Path

def check_qd_repertoire():
    """检查QD repertoire是否存在"""
    repertoire_path = Path("experiments/qd_results/qd_repertoire.json")

    print("🔍 检查QD repertoire状态:")
    print(f"   路径: {repertoire_path.absolute()}")

    if repertoire_path.exists():
        try:
            with open(repertoire_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            individual_count = len(data.get('individuals', []))
            print(f"   ✅ 存在: {individual_count} 个个体")

            if individual_count > 0:
                # 检查个体质量
                qualities = [ind.get('quality', 0) for ind in data.get('individuals', [])]
                avg_quality = sum(qualities) / len(qualities)
                max_quality = max(qualities)
                print(f"   📊 平均质量: {avg_quality:.3f}")
                print(f"   🏆 最高质量: {max_quality:.3f}")
                return True
            else:
                print("   ⚠️ repertoire为空")
                return False

        except Exception as e:
            print(f"   ❌ 读取失败: {e}")
            return False
    else:
        print("   ❌ 不存在")
        return False

def check_qd_logs():
    """检查实验日志中的QD相关信息"""

    log_files = [
        "C:/COELA/CoELA-master/CoELA-master/tdw_mat/results_pf_merged_pf/0/action_log.log",
        "C:/COELA/CoELA-master/CoELA-master/tdw_mat/results_pf_debug_pf/0/action_log.log"
    ]

    print("\n🔍 检查实验日志中的QD活动:")

    qd_found = False
    for log_file in log_files:
        log_path = Path(log_file)
        if log_path.exists():
            try:
                with open(log_path, 'r', encoding='utf-8') as f:
                    content = f.read()

                qd_keywords = ['QD', 'repertoire', 'quality-diversity', 'MapElites']
                found_keywords = [kw for kw in qd_keywords if kw.lower() in content.lower()]

                if found_keywords:
                    print(f"   ✅ {log_path.name}: 发现QD关键词 {found_keywords}")
                    qd_found = True
                else:
                    print(f"   ❌ {log_path.name}: 未发现QD活动")

            except Exception as e:
                print(f"   ⚠️ {log_path.name}: 读取失败 {e}")
        else:
            print(f"   ⚠️ {log_path.name}: 日志文件不存在")

    return qd_found

def check_config_status():
    """检查当前配置状态"""

    print("\n🔍 检查当前实验配置:")

    config_file = Path("run_pf.py")
    if not config_file.exists():
        print("   ❌ 找不到配置文件")
        return

    with open(config_file, 'r', encoding='utf-8') as f:
        content = f.read()

    # 检查QD相关配置
    configs = {
        "enable_qd_online": "QD在线优化",
        "enable_state_cache": "状态缓存",
        "enable_state_transition_graph": "状态转移图",
        "enable_merged_execution": "合并执行",
        "compress_prompt": "Prompt压缩"
    }

    for key, desc in configs.items():
        if f'"{key}": True' in content:
            status = "✅ 启用"
        elif f'"{key}": False' in content:
            status = "❌ 禁用"
        else:
            status = "⚪ 未设置"

        print(f"   {desc}: {status}")

def check_experiment_results():
    """检查实验结果"""

    print("\n🔍 检查实验结果:")

    results_dir = Path("C:/COELA/CoELA-master/CoELA-master/tdw_mat/results_pf_merged_pf")

    if not results_dir.exists():
        print("   ❌ 实验结果目录不存在")
        return

    # 统计episode数量
    episodes = [d for d in results_dir.iterdir() if d.is_dir() and d.name.isdigit()]
    print(f"   📊 实验episode数量: {len(episodes)}")

    if len(episodes) > 0:
        # 检查最新的结果
        latest_episode = max(episodes, key=lambda x: int(x.name))
        result_file = latest_episode / "result_episode.json"

        if result_file.exists():
            with open(result_file, 'r', encoding='utf-8') as f:
                data = json.load(f)

            completion_rate = data.get("completion_rate", 0)
            steps = data.get("steps", 0)
            tokens = data.get("tokens", 0)

            print(f"   ✅ 完成率: {completion_rate:.1%}")
            print(f"   🏃 执行步数: {steps}")
            print(f"   🎫 Token消耗: {tokens}")

def analyze_qd_effectiveness():
    """分析QD是否有效"""

    print("\n🎯 QD算法效果分析:")

    repertoire_exists = check_qd_repertoire()
    logs_show_qd = check_qd_logs()

    if repertoire_exists and logs_show_qd:
        print("   ✅ QD算法正在工作")
        print("   📈 应该能看到效能提升")
    elif repertoire_exists and not logs_show_qd:
        print("   ⚠️ QD repertoire存在但未在实验中使用")
        print("   💡 可能是配置问题或缓存未命中")
    elif not repertoire_exists and logs_show_qd:
        print("   ❓ 实验中有QD活动但repertoire不存在")
        print("   💡 可能是repertoire在实验后生成")
    else:
        print("   ❌ QD算法未激活")
        print("   💡 需要先训练QD repertoire")

    print("\n🔧 建议行动:")
    if not repertoire_exists:
        print("   1. 先运行数据转换: convert_qd_data.bat")
        print("   2. 然后训练QD模型: python experiments/qd_offline_eval.py")
        print("   3. 最后运行带QD的实验")

    if repertoire_exists and not logs_show_qd:
        print("   1. 检查实验配置是否正确启用QD")
        print("   2. 确认repertoire路径配置正确")
        print("   3. 查看详细日志了解未使用原因")

def main():
    """主函数"""

    print("=" * 60)
    print("🔬 QD算法状态分析")
    print("=" * 60)

    check_config_status()
    check_experiment_results()
    analyze_qd_effectiveness()

    print("\n" + "=" * 60)
    print("📋 总结")
    print("=" * 60)

    repertoire_exists = Path("experiments/qd_results/qd_repertoire.json").exists()

    if repertoire_exists:
        print("✅ QD基础条件满足")
        print("💡 如果实验结果没有明显提升，可能是:")
        print("   • 需要更多训练数据")
        print("   • QD参数需要调整")
        print("   • 任务复杂度不足以体现优势")
    else:
        print("❌ QD算法还未准备就绪")
        print("💡 需要先完成以下步骤:")
        print("   1. 运行数据转换")
        print("   2. 执行QD离线训练")
        print("   3. 重新运行带QD的实验")

if __name__ == "__main__":
    main()
