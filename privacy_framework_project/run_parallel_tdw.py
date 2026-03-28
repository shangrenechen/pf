"""
并行运行多个TDW任务场景（仅PF框架模式）

使用不同端口同时运行多个TDW PF框架模式实验，例如：
- 同时运行不同拆解模式（rule vs llm）
- 同时运行不同episode的实验
- 同时运行不同配置的实验

运行方式：
python run_parallel_tdw.py
"""

import warnings
import os
import multiprocessing
from typing import Dict, Any

# ⚠️ 必须在任何可能间接 import matplotlib.pyplot 的模块之前设置
os.environ.setdefault("MPLBACKEND", "Agg")

# 过滤 Gym 库的兼容性警告
warnings.filterwarnings('ignore', category=DeprecationWarning, module='gym')
warnings.filterwarnings('ignore', category=UserWarning, module='gym')

from privacy_framework.executors.tdw_executor import TdwExecutor
from privacy_framework.models.subtask import Subtask


def run_single_experiment(config: Dict[str, Any], experiment_name: str):
    """
    运行单个实验
    
    Args:
        config: 实验配置（包含port、mode、eval_episodes等）
        experiment_name: 实验名称（用于日志标识）
    """
    print(f"\n{'='*60}")
    print(f"🚀 开始运行实验: {experiment_name}")
    print(f"   端口: {config.get('port')}")
    print(f"   模式: {config.get('mode')}")
    print(f"   Episodes: {config.get('eval_episodes')}")
    print(f"{'='*60}\n")
    
    try:
        # 设置环境变量
        if "lm_id" in config:
            os.environ["OPENAI_MODEL"] = config["lm_id"]
        
        executor = TdwExecutor()
        subtask = Subtask(
            name=f"TDW-{experiment_name}",
            description=f"并行实验: {experiment_name}",
            metadata=config,
        )
        
        result = executor.execute(subtask)
        
        print(f"\n✅ 实验 {experiment_name} 完成")
        print(f"   完成率: {result.get('avg_finish_rate', 0):.1%}")
        print(f"   平均步数: {result.get('avg_steps', 0)}")
        print(f"   总耗时: {result.get('total_time', 0):.1f}s")
        
        return {
            "experiment_name": experiment_name,
            "success": result.get('success', False),
            "result": result
        }
    except Exception as e:
        print(f"\n❌ 实验 {experiment_name} 失败: {e}")
        import traceback
        traceback.print_exc()
        return {
            "experiment_name": experiment_name,
            "success": False,
            "error": str(e)
        }


def main():
    """
    主函数：配置并运行多个并行实验
    """
    print("="*60)
    print("🔀 TDW 并行实验运行器")
    print("="*60)
    
    # 配置多个PF框架模式实验（每个使用不同端口）
    experiments = [
        {
            "name": "PF-Rule-Episode6",
            "config": {
                "mode": "pf",
                "lm_id": "gpt-4",
                "decomposer_mode": "rule",
                "eval_episodes": [6],
                "port": 10011,  # 端口1
                "screen_size": 768,
                "max_frames": 2000,
                "output_dir": "results_pf_rule_parallel_1",
                "data_path": "test_env.json",
                "path_candidates": 3,
                "max_navigation_actions_for_paths": 5,
                "enable_path_visualization": False,
                "disable_graph_visualization": True,
                "progress_stall_threshold": 5,
            }
        },
        {
            "name": "PF-LLM-Episode7",
            "config": {
                "mode": "pf",
                "lm_id": "gpt-4",
                "decomposer_mode": "llm",
                "eval_episodes": [7],
                "port": 10012,  # 端口2（不同端口）
                "screen_size": 768,
                "max_frames": 2000,
                "output_dir": "results_pf_llm_parallel_2",
                "data_path": "test_env.json",
                "path_candidates": 3,
                "max_navigation_actions_for_paths": 5,
                "enable_path_visualization": False,
                "disable_graph_visualization": True,
                "progress_stall_threshold": 5,
            }
        },
        # 可以添加更多PF框架模式实验...
        # {
        #     "name": "PF-Rule-Episode8",
        #     "config": {
        #         "mode": "pf",
        #         "lm_id": "gpt-4",
        #         "decomposer_mode": "rule",
        #         "eval_episodes": [8],
        #         "port": 10013,  # 端口3
        #         "screen_size": 768,
        #         "max_frames": 2000,
        #         "output_dir": "results_pf_rule_parallel_3",
        #         "data_path": "test_env.json",
        #         "path_candidates": 3,
        #         "max_navigation_actions_for_paths": 5,
        #         "enable_path_visualization": False,
        #         "disable_graph_visualization": True,
        #         "progress_stall_threshold": 5,
        #     }
        # },
    ]
    
    # 选择运行模式
    run_mode = "parallel"  # "parallel" 或 "sequential"
    
    if run_mode == "parallel":
        print(f"\n📊 并行运行 {len(experiments)} 个实验")
        print("⚠️  注意：每个实验会启动独立的Unity进程，请确保有足够的系统资源")
        
        # 使用多进程并行运行
        with multiprocessing.Pool(processes=len(experiments)) as pool:
            results = pool.starmap(
                run_single_experiment,
                [(exp["config"], exp["name"]) for exp in experiments]
            )
    else:
        print(f"\n📊 顺序运行 {len(experiments)} 个实验")
        # 顺序运行（用于调试）
        results = []
        for exp in experiments:
            result = run_single_experiment(exp["config"], exp["name"])
            results.append(result)
    
    # 汇总结果
    print("\n" + "="*60)
    print("📊 所有实验完成，结果汇总：")
    print("="*60)
    
    for result in results:
        status = "✅" if result.get("success") else "❌"
        print(f"{status} {result.get('experiment_name')}: ", end="")
        if result.get("success"):
            finish_rate = result.get("result", {}).get("avg_finish_rate", 0)
            print(f"完成率 {finish_rate:.1%}")
        else:
            print(f"失败 - {result.get('error', '未知错误')}")
    
    print("\n" + "="*60)
    print("✨ 所有实验执行完毕")
    print("="*60)


if __name__ == "__main__":
    # Windows上需要这个
    multiprocessing.freeze_support()
    main()

