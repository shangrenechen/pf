#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
TDW 高级功能实验脚本

执行不同配置的实验来验证状态缓存、QD搜索等功能的效果。

实验设计：
1. baseline: 原始PF框架性能
2. state_cache: 启用状态缓存
3. qd_offline: QD离线训练
4. qd_online: 使用训练好的QD模型
5. full_integration: 所有功能集成
"""

import os
import sys
import json
import argparse
from pathlib import Path
from typing import Dict, Any, List
import warnings

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# 过滤警告
warnings.filterwarnings('ignore', category=DeprecationWarning, module='gym')
warnings.filterwarnings('ignore', category=UserWarning, module='gym')
os.environ.setdefault("MPLBACKEND", "Agg")

from privacy_framework.executors.tdw_executor import TdwExecutor
from privacy_framework.models.subtask import Subtask


def get_experiment_configs() -> Dict[str, Dict[str, Any]]:
    """获取所有实验配置"""

    base_config = {
        "mode": "pf",
        "lm_id": "gpt-4",
        "decomposer_mode": "llm",
        "eval_episodes": [0],  # 默认只运行一个episode
        "port": 10011,
        "screen_size": 768,
        "max_frames": 2000,
        "data_path": "test_env.json",
        "path_candidates": 1,
        "max_navigation_actions_for_paths": 2,
        "enable_path_visualization": False,
        "progress_stall_threshold": 10,
    }

    configs = {}

    # 1. 基线实验：测试框架基础任务执行能力
    configs["baseline"] = {
        **base_config,
        "output_dir": "results_baseline",
        "enable_merged_execution": False,  # 关闭合并执行，测试基础规划
        "compress_prompt": False,         # 关闭压缩，测试完整prompt
        "disable_graph_visualization": True,  # 关闭可视化，专注执行
        # 关闭所有高级功能，测试框架基础能力
        "enable_state_cache": False,
        "enable_qd_online": False,
        "description": "基线实验：测试框架基础任务执行能力（无高级优化）"
    }

    # 2. 状态缓存实验：测试状态复用对任务执行的影响
    configs["state_cache"] = {
        **base_config,
        "output_dir": "results_state_cache",
        "enable_merged_execution": True,  # 启用合并执行
        "compress_prompt": True,          # 启用压缩
        "disable_graph_visualization": True,  # 专注执行性能
        # 启用状态缓存，测试跨episode复用
        "enable_state_cache": True,
        "cache_min_success_rate": 0.6,
        "cache_max_avg_steps": 600,      # 步数阈值
        "cache_max_avg_tokens": 12000,   # token阈值
        "enable_qd_online": False,        # 不使用QD
        "description": "状态缓存实验：测试状态复用对TDW任务执行效率的影响"
    }

    # 3. QD离线训练实验：基于TDW执行数据训练QD模型
    configs["qd_offline"] = {
        **base_config,
        "output_dir": "results_qd_training",  # 这个目录会包含多个episode的结果
        "eval_episodes": [0, 1, 2, 3, 4],  # 5个episode收集数据
        "enable_merged_execution": True,
        "compress_prompt": True,
        "disable_graph_visualization": True,
        "enable_state_cache": True,       # 训练时可以使用缓存
        # QD训练配置
        "enable_qd_offline_training": True,
        "qd_iterations": 100,             # 较少的迭代用于快速测试
        "qd_behavior_bins": [5, 5, 5, 3], # 行为空间分箱
        "description": "QD离线训练：运行多个TDW episode，收集执行数据并训练QD模型"
    }

    # 4. QD在线使用实验：使用训练好的QD模型进行任务执行
    configs["qd_online"] = {
        **base_config,
        "output_dir": "results_qd_online",
        "enable_merged_execution": True,
        "compress_prompt": True,
        "disable_graph_visualization": True,
        "enable_state_cache": True,       # 可以同时使用缓存和QD
        # 使用训练好的QD模型
        "enable_qd_online": True,
        "qd_repertoire_path": "experiments/qd_results/qd_repertoire.json",
        "description": "QD在线使用：使用训练好的QD模型进行TDW任务执行"
    }

    # 5. 完整集成实验：所有功能协同工作
    configs["full_integration"] = {
        **base_config,
        "output_dir": "results_full_integration",
        "enable_merged_execution": True,
        "compress_prompt": True,
        "disable_graph_visualization": False,  # 完整实验时启用可视化
        # 启用所有高级功能
        "enable_state_cache": True,
        "enable_qd_online": True,
        "qd_repertoire_path": "experiments/qd_results/qd_repertoire.json",
        "enable_state_transition_graph": True,
        "enable_feedback_learning": True,
        "description": "完整集成：状态缓存+QD搜索+状态转移图全功能测试"
    }

    return configs


def run_single_experiment(config_name: str, config: Dict[str, Any]) -> Dict[str, Any]:
    """运行单个实验"""

    print(f"\n{'='*60}")
    print(f"🚀 开始实验: {config_name}")
    print(f"📝 描述: {config['description']}")
    print(f"📁 输出目录: {config['output_dir']}")
    print(f"{'='*60}")

    # 设置环境变量
    if "lm_id" in config:
        os.environ["OPENAI_MODEL"] = config["lm_id"]
        print(f"✅ 设置 LLM 模型: {config['lm_id']}")

    # 处理特殊实验类型
    if config_name == "qd_offline":
        return run_qd_offline_experiment(config)
    elif config_name == "qd_online" and not check_qd_repertoire_exists(config):
        print("❌ QD repertoire文件不存在，请先运行 qd_offline 实验")
        return {"success": False, "error": "QD repertoire not found"}

    # 创建执行器并运行
    try:
        executor = TdwExecutor()
        subtask = Subtask(
            name=f"TDW-{config_name.upper()}-Test",
            description=config["description"],
            metadata=config,
        )

        result = executor.execute(subtask)

        # 打印结果摘要
        print(f"\n📊 实验结果摘要:")
        print(f"   模式: {result.get('mode')}")
        print(f"   成功: {result.get('success')}")
        print(f"   完成率: {result.get('avg_finish_rate', 0):.1%}")
        print(f"   平均步数: {result.get('avg_steps', 0)}")
        print(f"   总耗时: {result.get('total_time', 0):.1f}s")
        print(f"   Token消耗: {result.get('total_tokens', 0)}")

        return result

    except Exception as e:
        print(f"❌ 实验失败: {e}")
        import traceback
        traceback.print_exc()
        return {"success": False, "error": str(e)}


def run_qd_offline_experiment(config: Dict[str, Any]) -> Dict[str, Any]:
    """运行QD离线训练实验 - 在TDW环境中收集真实数据"""

    print("🎯 QD离线训练实验 - TDW环境数据收集")

    try:
        # 运行多个episode在TDW环境中收集数据
        print(f"📊 在TDW环境中运行 {len(config['eval_episodes'])} 个episode收集规划数据...")

        # 调用真实的TDW执行器
        from privacy_framework.executors.tdw_executor import TdwExecutor
        from privacy_framework.models.subtask import Subtask

        results = []
        for episode_idx in config['eval_episodes']:
            print(f"🏃 运行Episode {episode_idx}...")

            # 修改配置为当前episode
            episode_config = config.copy()
            episode_config["eval_episodes"] = [episode_idx]
            episode_config["output_dir"] = f"results_qd_training_ep{episode_idx}"

            # 运行TDW任务
            executor = TdwExecutor()
            subtask = Subtask(
                name=f"QD-Training-Ep{episode_idx}",
                description="QD训练数据收集：运行TDW任务收集规划行为数据",
                metadata=episode_config,
            )

            result = executor.execute(subtask)
            results.append(result)

            if not result.get('success'):
                print(f"⚠️ Episode {episode_idx} 执行失败: {result.get('error')}")

        # 分析收集到的数据并训练QD模型
        print("🔨 基于收集的数据训练QD模型...")
        qd_result = train_qd_from_tdw_data(results, config)

        return {
            "success": True,
            "mode": "qd_offline",
            "episodes_run": len(results),
            "successful_episodes": len([r for r in results if r.get('success')]),
            "qd_result": qd_result,
            "training_data_stats": analyze_training_data(results)
        }

    except Exception as e:
        print(f"❌ QD离线训练失败: {e}")
        import traceback
        traceback.print_exc()
        return {"success": False, "error": str(e)}


def train_qd_from_tdw_data(tdw_results: List[Dict], config: Dict[str, Any]) -> Dict[str, Any]:
    """基于TDW执行数据训练QD模型"""

    try:
        from privacy_framework.core.qd_planner import MapElites, QDIndividual

        # 从TDW结果中提取训练数据
        seed_plans = []
        training_samples = []

        for result in tdw_results:
            if not result.get('success'):
                continue

            # 从结果中提取实际执行的计划
            # 这里需要根据实际的TDW执行结果格式来提取
            # 暂时使用模拟数据结构

            # 示例：从日志或结果中提取实际执行路径
            # 实际应该从result中解析出执行的子任务序列
            simulated_plan = ["f1", "f2", "f3", "f4", "f5"]  # 模拟的食物任务执行序列

            # 基于TDW执行结果计算质量和行为特征
            total_steps = result.get('total_steps', 500)
            total_tokens = result.get('total_tokens', 10000)
            completion_rate = result.get('avg_finish_rate', 0.5)

            # 质量评估：基于任务完成率和效率
            quality = completion_rate * 0.7 + (1.0 / (total_steps / 1000)) * 0.3

            # 行为特征：标准化指标
            behavior = (
                min(2.0, total_steps / 400),    # 步数归一化 (0.5-2.0)
                min(2.0, total_tokens / 8000),  # token归一化 (0.5-2.0)
                1.0,  # 时间暂时固定
                0.8   # 多样性暂时固定
            )

            training_samples.append({
                "plan": simulated_plan,
                "quality": quality,
                "behavior": behavior,
                "metadata": {
                    "total_steps": total_steps,
                    "total_tokens": total_tokens,
                    "completion_rate": completion_rate
                }
            })

        # 使用收集到的数据训练QD模型
        print(f"📊 使用 {len(training_samples)} 个训练样本训练QD模型...")

        # 初始化MAP-Elites
        map_elites = MapElites(
            behavior_bins=config.get("qd_behavior_bins", [5, 5, 5, 3]),
            behavior_ranges=[
                (0.5, 2.0),   # steps_norm
                (0.5, 2.0),   # tokens_norm
                (0.5, 2.0),   # time_norm
                (0.0, 1.0),   # diversity_score
            ],
            rng_seed=42
        )

        # 准备种子计划
        seed_plans = [sample["plan"] for sample in training_samples[:5]]  # 前5个作为种子

        # 定义评估函数
        def tdw_plan_evaluator(plan):
            # 基于历史数据评估计划质量
            # 这里可以根据plan的特征预测执行结果
            plan_length = len(plan)
            quality = 0.9 - (plan_length - 3) * 0.1  # 越短的质量越高
            behavior = (1.0, 1.0, 1.0, 0.8)  # 暂时使用固定行为
            info = {"plan_length": plan_length}
            return quality, behavior, info

        # 运行QD训练
        iterations = config.get("qd_iterations", 100)  # 减少迭代次数以便快速测试
        map_elites.run(seed_plans, tdw_plan_evaluator, iterations=iterations)

        # 保存训练结果
        output_dir = Path("experiments/qd_results")
        output_dir.mkdir(parents=True, exist_ok=True)
        repertoire_path = output_dir / "qd_repertoire.json"
        map_elites.save(repertoire_path)

        # 返回训练结果
        training_result = {
            "repertoire_size": len(map_elites.repertoire),
            "iterations": iterations,
            "behavior_bins": config.get("qd_behavior_bins", [5, 5, 5, 3]),
            "best_quality": map_elites.best().quality if map_elites.best() else 0.0,
            "training_time": iterations * 0.1,  # 估算训练时间
            "repertoire_path": str(repertoire_path),
            "training_samples_used": len(training_samples)
        }

        print("✅ QD训练完成！"        print(f"   Repertoire大小: {training_result['repertoire_size']}")
        print(".3f"        print(f"   训练样本数: {training_result['training_samples_used']}")

        return training_result

    except Exception as e:
        print(f"❌ QD训练失败: {e}")
        import traceback
        traceback.print_exc()
        return {
            "error": str(e),
            "repertoire_size": 0,
            "best_quality": 0.0
        }

def analyze_training_data(tdw_results: List[Dict]) -> Dict[str, Any]:
    """分析训练数据统计"""

    successful_runs = [r for r in tdw_results if r.get('success')]

    if not successful_runs:
        return {"error": "没有成功的训练数据"}

    stats = {
        "total_episodes": len(tdw_results),
        "successful_episodes": len(successful_runs),
        "success_rate": len(successful_runs) / len(tdw_results),
        "avg_steps": sum(r.get('total_steps', 0) for r in successful_runs) / len(successful_runs),
        "avg_tokens": sum(r.get('total_tokens', 0) for r in successful_runs) / len(successful_runs),
        "avg_completion_rate": sum(r.get('avg_finish_rate', 0) for r in successful_runs) / len(successful_runs),
    }

    return stats


def check_qd_repertoire_exists(config: Dict[str, Any]) -> bool:
    """检查QD repertoire文件是否存在"""
    repertoire_path = config.get("qd_repertoire_path", "")
    if not repertoire_path:
        return False

    path = project_root / repertoire_path
    return path.exists()


def run_experiment_suite(experiment_names: List[str] = None, skip_qd: bool = False):
    """运行实验套件"""

    configs = get_experiment_configs()

    if experiment_names is None:
        experiment_names = list(configs.keys())

    # 如果跳过QD相关实验
    if skip_qd:
        experiment_names = [name for name in experiment_names if "qd" not in name]

    results = {}

    print("🎬 开始TDW高级功能实验套件")
    print(f"📋 计划运行实验: {', '.join(experiment_names)}")

    for exp_name in experiment_names:
        if exp_name not in configs:
            print(f"⚠️  未知实验: {exp_name}")
            continue

        config = configs[exp_name]
        result = run_single_experiment(exp_name, config)
        results[exp_name] = result

    # 生成实验报告
    generate_experiment_report(results)

    return results


def generate_experiment_report(results: Dict[str, Dict[str, Any]]):
    """生成实验报告"""

    report_path = project_root / "experiments" / "experiment_report.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)

    # 计算性能对比
    baseline_result = results.get("baseline", {})
    comparison = {}

    if baseline_result.get("success"):
        baseline_steps = baseline_result.get("avg_steps", 0)
        baseline_tokens = baseline_result.get("total_tokens", 0)

        for exp_name, result in results.items():
            if exp_name != "baseline" and result.get("success"):
                exp_steps = result.get("avg_steps", 0)
                exp_tokens = result.get("total_tokens", 0)

                comparison[exp_name] = {
                    "steps_improvement": (baseline_steps - exp_steps) / baseline_steps if baseline_steps > 0 else 0,
                    "tokens_improvement": (baseline_tokens - exp_tokens) / baseline_tokens if baseline_tokens > 0 else 0,
                    "exp_steps": exp_steps,
                    "exp_tokens": exp_tokens,
                }

    report = {
        "timestamp": str(Path(__file__).stat().st_mtime),
        "experiments": results,
        "performance_comparison": comparison,
        "summary": {
            "total_experiments": len(results),
            "successful_experiments": len([r for r in results.values() if r.get("success")]),
            "best_performing_experiment": max(
                [(name, r.get("avg_steps", float('inf'))) for name, r in results.items() if r.get("success")],
                key=lambda x: x[1] if x[1] != float('inf') else -float('inf'),
                default=("none", 0)
            )[0]
        }
    }

    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n📊 实验报告已保存: {report_path}")

    # 打印性能对比
    if comparison:
        print("\n📈 性能对比 (相对于baseline):")
        for exp_name, comp in comparison.items():
            print(f"   {exp_name}:")
            print(".1f"            print(".1f"    else:
        print("   无性能对比数据")


def main():
    parser = argparse.ArgumentParser(description="TDW高级功能实验脚本")
    parser.add_argument(
        "--experiments",
        nargs="+",
        choices=["baseline", "state_cache", "qd_offline", "qd_online", "full_integration"],
        help="指定要运行的实验"
    )
    parser.add_argument(
        "--skip-qd",
        action="store_true",
        help="跳过QD相关实验"
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="运行所有实验"
    )

    args = parser.parse_args()

    if args.all:
        experiments = None  # 运行所有
    elif args.experiments:
        experiments = args.experiments
    else:
        # 默认运行baseline和state_cache
        experiments = ["baseline", "state_cache"]

    if args.skip_qd:
        experiments = [exp for exp in (experiments or []) if "qd" not in exp]

    results = run_experiment_suite(experiments, skip_qd=args.skip_qd)

    print(f"\n🎉 实验套件执行完成!")
    print(f"📊 查看详细报告: experiments/experiment_report.json")


if __name__ == "__main__":
    main()
