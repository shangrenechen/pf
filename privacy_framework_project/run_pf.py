"""
临时脚本：使用任务混合拆解反馈框架运行 TDW 环境（PF 模式）

运行方式：
1. 打开 Anaconda Prompt
2. 激活环境：conda activate tdw_mat
3. cd C:\\cursor测试\\privacy_framework_project
4. python run_pf.py

实验步骤（提示词模板 + QD 在线，结果写入新目录）：
1. （可选）离线 QD：python experiments/qd_offline_eval.py ... --split-by-flavor
   确保存在 experiments/qd_results/food|stuff/qd_repertoire.json
2. 本脚本 metadata 中 output_dir 指向新实验名；TDW 实际落盘目录为：
   <tdw_mat>/{{output_dir}}_pf  （例如 output_dir=results_pf_prompt_evolution_v1
   -> C:\\COELA\\...\\tdw_mat\\results_pf_prompt_evolution_v1_pf）
3. 跑完后在该目录下查看 eval_result.json、各 episode 的 result_episode.json 等
"""

import warnings
import os

# ⚠️ 必须在任何可能间接 import matplotlib.pyplot 的模块之前设置
os.environ.setdefault("MPLBACKEND", "Agg")  # 双保险：避免 Tk GUI / mainloop 相关崩溃

# 过滤 Gym 库的兼容性警告（不影响功能）
warnings.filterwarnings('ignore', category=DeprecationWarning, module='gym')
warnings.filterwarnings('ignore', category=UserWarning, module='gym')

# 也可以过滤所有警告（可选）
# warnings.filterwarnings('ignore')

from privacy_framework.executors.tdw_executor import TdwExecutor
from privacy_framework.models.subtask import Subtask


def main():
    # ------------------------------------------------------------
    # Self-check: print which code modules are actually imported.
    # This helps confirm logs/logic fixes are running the intended code.
    # ------------------------------------------------------------
    try:
        import privacy_framework.integration.tdw_pf_agent as tdw_pf_agent_mod
        import privacy_framework.core.task_manager as task_manager_mod
        print(f"🧪 tdw_pf_agent imported from: {tdw_pf_agent_mod.__file__}")
        print(f"🧪 task_manager imported from: {task_manager_mod.__file__}")
    except Exception as e:
        print(f"🧪 module import self-check failed(ignored): {e}")

    # 🆕 从配置中读取模型ID，并设置环境变量（确保 CloudExecutor 使用正确的模型）
    metadata = {
    "mode": "pf",
    "lm_id": "gpt-4",
    "decomposer_mode": "llm",           # ✅ 使用 LLM 拆解
    "eval_episodes": [2],
    "port": 10013,
    "screen_size": 768,
    "max_frames": 2000,
    # ⚠️ TDW 侧最终目录 = output_dir + "_pf"（工作目录在 tdw_mat 下）
    # 本轮：No-QD 数据重采集，供后续离线 QD 训练
    "output_dir": "results_pf_no_qd_recollect_v1",
    "data_path": "test_env.json",
    # 🚀 TDW配置（恢复标准模式，保持完整信息）
    # ⚠️ 任务拆解是框架核心功能（提高成功率），必须保留
    "path_candidates": 1,                # ✅ 只保留1条候选路径（减少计算）
    "max_navigation_actions_for_paths": 2,  # ✅ 只为前2个导航动作生成路径
    "enable_path_visualization": False,  # 关闭路径可视化以避免额外开销
    "disable_graph_visualization": False, # 启用依赖图/AOE图/语义拓扑PNG等可视化
    "progress_stall_threshold": 10,      # ✅ 放宽进度停滞反馈阈值（减少重新规划）
    # 🆕 Token优化配置
    "enable_merged_execution": True,    # ✅ 启用合并执行模式（4个子任务合并为1次LLM调用）
    "compress_prompt": True,            # ✅ 启用prompt压缩（状态描述压缩、裁剪历史）
    # 🆕 高级功能配置 - 可通过命令行参数控制
    "enable_state_cache": True,         # ✅ 启用状态缓存（跨episode复用）
    "cache_min_success_rate": 0.6,      # 缓存命中最小成功率
    "cache_max_avg_steps": None,        # 缓存命中最大平均步数
    "cache_max_avg_tokens": None,       # 缓存命中最大平均token数
    "enable_qd_online": False,          # ✅ No-QD采集：关闭QD在线
    # QD 在线：根据基准环境 `test_env.json` 的 task(food/stuff) 自动选择
    # - food -> experiments/qd_results_prompt_text/food/qd_repertoire.json
    # - stuff -> experiments/qd_results_prompt_text/stuff/qd_repertoire.json
    "qd_repertoire_path": r"C:\cursor测试\privacy_framework_project\experiments\qd_results_prompt_text_de_v6\food\qd_repertoire.json",
    "qd_repertoire_path_stuff": r"C:\cursor测试\privacy_framework_project\experiments\qd_results_prompt_text_de_v6\stuff\qd_repertoire.json",
    "enable_state_transition_graph": True,  # ✅ 启用状态转移图
    }
    
    # 🆕 设置环境变量，确保 CloudExecutor 使用指定的模型
    if "lm_id" in metadata:
        os.environ["OPENAI_MODEL"] = metadata["lm_id"]
        print(f"✅ 设置 LLM 模型: {metadata['lm_id']}")
    
    executor = TdwExecutor()
    subtask = Subtask(
        name="TDW-PF-Test",
        description="使用任务混合拆解反馈框架运行 TDW 任务",
        metadata=metadata,
    )

    result = executor.execute(subtask)
    print("执行结果：")
    print(result)
    
    # 详细分析结果
    if result.get('success'):
        print(f"\n📊 详细分析:")
        print(f"   模式: {result.get('mode')}")
        print(f"   完成率: {result.get('avg_finish_rate', 0):.1%}")
        print(f"   平均步数: {result.get('avg_steps', 0)}")
        print(f"   总耗时: {result.get('total_time', 0):.1f}s")
        print(f"   Token消耗: {result.get('total_tokens', 0)}")
        
        if result.get('avg_steps', 0) == 0:
            print(f"\n⚠️  警告: 智能体没有执行任何步骤！")
            print(f"   可能原因:")
            print(f"   1. 环境初始化失败")
            print(f"   2. 智能体决策异常")
            print(f"   3. LLM API 调用失败")
            print(f"   建议检查 results_pf_debug/ 目录下的日志文件")
    else:
        print(f"\n❌ 执行失败: {result.get('error')}")


if __name__ == "__main__":
    main()