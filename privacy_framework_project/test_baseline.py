"""
测试 baseline 模式是否正常工作
"""

from privacy_framework.executors.tdw_executor import TdwExecutor
from privacy_framework.models.subtask import Subtask

def main():
    executor = TdwExecutor()
    subtask = Subtask(
        name="TDW-Baseline-Test",
        description="测试原始 TDW 环境",
        metadata={
            "mode": "baseline",  # 使用原始模式
            "lm_id": "gpt-4",
            "eval_episodes": [0],
            "port": 10013,
            "screen_size": 256,
            "max_frames": 100,  # 限制步数快速测试
            "output_dir": "baseline_test",
        },
    )
    
    print("🧪 测试 baseline 模式...")
    result = executor.execute(subtask)
    
    print("结果：")
    print(f"   完成率: {result.get('avg_finish_rate', 0):.1%}")
    print(f"   步数: {result.get('avg_steps', 0)}")
    print(f"   Token: {result.get('total_tokens', 0)}")
    
    if result.get('avg_steps', 0) > 0:
        print("✅ Baseline 模式正常，问题在 PF 集成")
    else:
        print("❌ Baseline 模式也有问题，检查 TDW 环境")

if __name__ == "__main__":
    main()
