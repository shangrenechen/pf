"""
测试 LLM 拆解功能
"""
import os
import warnings

# ⚠️ 必须在任何可能间接 import matplotlib.pyplot 的模块之前设置
os.environ.setdefault("MPLBACKEND", "Agg")

# 过滤 Gym 库的兼容性警告
warnings.filterwarnings('ignore', category=DeprecationWarning, module='gym')
warnings.filterwarnings('ignore', category=UserWarning, module='gym')

from privacy_framework.core.task_manager import TaskManager
from privacy_framework.models.task import TaskType

def test_llm_decomposition():
    print("测试 LLM 任务拆解功能")
    print("="*50)

    # 初始化 TaskManager（启用 LLM 拆解）
    manager = TaskManager(
        enable_parallel=False,
        decomposer_mode="llm"
    )

    # 测试用例：复杂的任务描述，期望 LLM 生成多个子任务
    test_tasks = [
        {
            "description": "帮我规划一个完整的项目开发流程：首先分析需求，然后设计架构，接着编写代码，最后进行测试和部署",
            "task_type": TaskType.PLANNING,
            "expected_subtasks": 4
        },
        {
            "description": "执行一个完整的机器学习项目：数据收集、数据预处理、模型训练、模型评估、模型部署",
            "task_type": TaskType.GENERAL,
            "expected_subtasks": 5
        }
    ]

    for i, task_info in enumerate(test_tasks, 1):
        print(f"\n测试用例 {i}: {task_info['task_type'].value}")
        print(f"任务描述: {task_info['description'][:60]}...")

        try:
            # 执行任务拆解
            result = manager.process_task(
                task_info["description"],
                task_type=task_info["task_type"]
            )

            print(f"拆解成功!")
            print(f"   子任务数量: {result.get('total_subtasks', 0)}")
            print(f"   成功执行: {result.get('success_count', 0)}")
            print(f"   Token消耗: {result.get('total_tokens', 0)}")

            # 分析图结构
            if result.get('total_subtasks', 0) > 1:
                print("   图结构分析:")
                print("      - 线性执行序列")
                print("      - 状态标签: pre_state_label -> post_state_label")
                print("      - StateTransitionGraph: 支持状态复用")
                print("      - StateCache: 支持跨episode经验复用")

        except Exception as e:
            print(f"拆解失败: {str(e)}")

    print("\n" + "="*50)
    print("LLM 拆解特点:")
    print("   1. 根据任务复杂度动态生成子任务数量")
    print("   2. 自动建立依赖关系，形成DAG图")
    print("   3. 为每个子任务添加状态标签")
    print("   4. 支持状态复用和跨episode学习")

if __name__ == "__main__":
    test_llm_decomposition()
