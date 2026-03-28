"""
测试任务统计功能（包含步数和难度分类）
"""

from privacy_framework.integration import StardojoTaskManager


class MockStardojoTask:
    """模拟StarDojo任务对象"""
    def __init__(self, task_id: str, description: str, difficulty: str):
        self.task_id = task_id
        self.llm_description = description
        self.difficulty = difficulty
        self.evaluator = None
        self.properties = {}


def test_statistics_with_steps_and_difficulty():
    """测试带步数和难度分类的统计功能"""
    print("=" * 70)
    print("测试任务统计功能（步数 + 难度分类）")
    print("=" * 70 + "\n")
    
    # 创建任务管理器
    manager = StardojoTaskManager(
        enable_parallel=False,
        max_workers=4,
        use_rl_decomposition=False,
        skill_executor=None
    )
    
    # 模拟处理多个不同难度的任务
    test_tasks = [
        # 简单任务
        MockStardojoTask("task_1", "收集5个浆果", "easy"),
        MockStardojoTask("task_2", "种植3颗萝卜种子", "easy"),
        
        # 中等任务
        MockStardojoTask("task_3", "清理10株杂草", "medium"),
        MockStardojoTask("task_4", "砍伐5棵树", "medium"),
        
        # 困难任务
        MockStardojoTask("task_5", "建造一个鸡舍", "hard"),
        MockStardojoTask("task_6", "完成社区中心包裹", "hard"),
    ]
    
    # 模拟步数（简单任务用时少，困难任务用时多）
    mock_steps = [
        15,  # 简单任务 1: 15步
        20,  # 简单任务 2: 20步
        35,  # 中等任务 1: 35步
        42,  # 中等任务 2: 42步
        80,  # 困难任务 1: 80步
        120, # 困难任务 2: 120步
    ]
    
    # 处理每个任务
    for i, (task, steps) in enumerate(zip(test_tasks, mock_steps), 1):
        print(f"\n{'='*70}")
        print(f"处理任务 {i}/{len(test_tasks)}: {task.llm_description} (难度: {task.difficulty})")
        print(f"{'='*70}")
        
        try:
            # 第1步：处理任务（初始步数为0）
            result = manager.process_stardojo_task(
                stardojo_task=task,
                use_custom_decomposition=True,
                step_count=0  # 初始步数为0
            )
            
            print(f"\n✅ 任务处理完成")
            print(f"   状态: {result.get('status', 'unknown')}")
            
            # 第2步：任务完成后，更新实际步数
            manager.update_task_steps(steps)
            print(f"   实际步数: {steps}")
            
        except Exception as e:
            print(f"❌ 任务处理失败: {e}")
            import traceback
            traceback.print_exc()
    
    # 打印完整统计
    print("\n" + "=" * 70)
    print("📊 最终统计报告")
    print("=" * 70)
    manager.print_statistics()
    
    # 获取并分析统计数据
    stats = manager.get_statistics()
    
    print("\n" + "=" * 70)
    print("📈 详细数据分析")
    print("=" * 70)
    
    # 分析每个难度级别
    for difficulty, label in [('easy', '简单'), ('medium', '中等'), ('hard', '困难')]:
        key = f"{difficulty}_tasks"
        diff_stats = stats[key]
        
        if diff_stats['count'] > 0:
            avg_steps = sum(diff_stats['steps']) / len(diff_stats['steps'])
            avg_subtasks = sum(diff_stats['subtasks']) / len(diff_stats['subtasks'])
            
            print(f"\n{label}任务分析:")
            print(f"  总数: {diff_stats['count']}")
            print(f"  完成率: {diff_stats['completed'] / diff_stats['count'] * 100:.1f}%")
            print(f"  平均步数: {avg_steps:.1f}")
            print(f"  平均子任务数: {avg_subtasks:.1f}")
            print(f"  步数范围: {min(diff_stats['steps'])} - {max(diff_stats['steps'])}")
    
    print("\n" + "=" * 70)
    print("✅ 测试完成!")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    test_statistics_with_steps_and_difficulty()

