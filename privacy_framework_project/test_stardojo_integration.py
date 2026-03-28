"""
StarDojo集成测试 - 测试智能任务处理框架与星露谷游戏的集成

这个测试展示了如何使用框架来处理星露谷的游戏任务
"""

import sys
from pathlib import Path

# 添加项目路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from privacy_framework.integration import (
    StardojoTaskAdapter,
    GameActionExecutor,
    StardojoTaskManager,
    EvaluationBridge,
)
from privacy_framework.utils.logger import default_logger as logger


class MockStardojoTask:
    """模拟StarDojo任务对象"""
    
    def __init__(self, llm_description: str, object_name: str, quantity: int, 
                 tool: str, evaluator: str, difficulty: str, save: str = "save_new"):
        self.llm_description = llm_description
        self.object = object_name
        self.quantity = quantity
        self.tool = tool
        self.evaluator = evaluator
        self.difficulty = difficulty
        self.save = save
        self.init_commands = []
        
        # 模拟评估状态
        self.current_quantity = 0
        self.last_obs = None
    
    def evaluate(self, obs, proxy):
        """模拟评估方法"""
        # 简单的模拟：假设每次评估都有进展
        self.current_quantity += 1
        completed = self.current_quantity >= self.quantity
        
        return {
            "completed": completed,
            "quantity": self.current_quantity,
        }


class MockTaskProxy:
    """模拟任务代理"""
    pass


def test_task_adapter():
    """测试任务适配器"""
    logger.info("\n" + "=" * 80)
    logger.info("测试1: 任务适配器")
    logger.info("=" * 80 + "\n")
    
    # 创建适配器
    adapter = StardojoTaskAdapter()
    
    # 创建一个模拟的StarDojo任务
    stardojo_task = MockStardojoTask(
        llm_description="清理10个杂草",
        object_name="Weeds",
        quantity=10,
        tool="Scythe",
        evaluator="clear",
        difficulty="easy"
    )
    
    # 适配任务
    task = adapter.adapt_task(stardojo_task)
    logger.info(f"✅ 任务适配成功")
    logger.info(f"   原始描述: {stardojo_task.llm_description}")
    logger.info(f"   框架任务: {task.description}")
    logger.info(f"   任务类型: {task.task_type}")
    
    # 拆解任务
    subtasks = adapter.decompose_to_subtasks(stardojo_task, task)
    logger.info(f"\n✅ 任务拆解成功，共 {len(subtasks)} 个子任务:")
    for i, subtask in enumerate(subtasks, 1):
        logger.info(f"   {i}. {subtask.name}")
        logger.info(f"      - 描述: {subtask.description}")
        logger.info(f"      - 依赖: {subtask.dependencies if subtask.dependencies else '无'}")
    
    return task, subtasks


def test_game_executor():
    """测试游戏执行器"""
    logger.info("\n" + "=" * 80)
    logger.info("测试2: 游戏动作执行器")
    logger.info("=" * 80 + "\n")
    
    # 创建执行器
    executor = GameActionExecutor()
    
    # 创建一个模拟任务并拆解
    adapter = StardojoTaskAdapter()
    stardojo_task = MockStardojoTask(
        llm_description="耕作5块土地",
        object_name="Tile",
        quantity=5,
        tool="Hoe",
        evaluator="till",
        difficulty="easy"
    )
    
    task = adapter.adapt_task(stardojo_task)
    subtasks = adapter.decompose_to_subtasks(stardojo_task, task)
    
    # 执行每个子任务
    logger.info("开始执行子任务:")
    for i, subtask in enumerate(subtasks, 1):
        logger.info(f"\n执行子任务 {i}/{len(subtasks)}: {subtask.name}")
        result = executor.execute(subtask)
        
        if result.get("status") == "success":
            logger.info(f"✅ 执行成功")
            
            # 显示生成的动作序列
            action_seq = result.get("action_sequence", [])
            if action_seq:
                logger.info(f"   生成的动作序列 ({len(action_seq)} 个动作):")
                for action in action_seq:
                    logger.info(f"     • {action['description']}")
        else:
            logger.error(f"❌ 执行失败: {result.get('error', '未知错误')}")
    
    # 获取动作历史
    history = executor.get_action_history()
    logger.info(f"\n✅ 执行历史记录: {len(history)} 条")
    
    return executor


def test_task_manager():
    """测试StarDojo任务管理器"""
    logger.info("\n" + "=" * 80)
    logger.info("测试3: StarDojo任务管理器（核心集成）")
    logger.info("=" * 80 + "\n")
    
    # 创建任务管理器
    manager = StardojoTaskManager(
        enable_parallel=True,
        max_workers=3,
        use_rl_decomposition=False
    )
    
    # 创建测试任务集
    test_tasks = [
        MockStardojoTask(
            llm_description="清理10个杂草",
            object_name="Weeds",
            quantity=10,
            tool="Scythe",
            evaluator="clear",
            difficulty="easy"
        ),
        MockStardojoTask(
            llm_description="播种5个花椰菜种子",
            object_name="Dirt",
            quantity=5,
            tool="Cauliflower Seeds",
            evaluator="sow",
            difficulty="easy"
        ),
        MockStardojoTask(
            llm_description="浇水5个作物",
            object_name="Crop",
            quantity=5,
            tool="Watering Can",
            evaluator="water",
            difficulty="easy"
        ),
    ]
    
    # 处理每个任务
    logger.info(f"开始处理 {len(test_tasks)} 个任务...\n")
    results = []
    
    for i, task in enumerate(test_tasks, 1):
        logger.info(f"\n{'#' * 80}")
        logger.info(f"处理任务 {i}/{len(test_tasks)}: {task.llm_description}")
        logger.info(f"{'#' * 80}\n")
        
        result = manager.process_stardojo_task(task, use_custom_decomposition=True)
        results.append(result)
        
        # 显示任务结果摘要
        if result.get("status") == "completed":
            logger.info("\n📊 任务结果摘要:")
            logger.info(f"   状态: ✅ {result['status']}")
            logger.info(f"   执行时间: {result.get('execution_time', 0):.2f}秒")
            
            action_plan = result.get("action_plan", [])
            logger.info(f"   动作计划: {len(action_plan)} 个步骤")
            
            game_actions = result.get("game_actions", [])
            logger.info(f"   游戏技能: {len(game_actions)} 个技能调用")
    
    # 打印统计信息
    logger.info("\n" + "=" * 80)
    manager.print_statistics()
    
    return manager, results


def test_evaluation_bridge():
    """测试评估系统桥接"""
    logger.info("\n" + "=" * 80)
    logger.info("测试4: 评估系统桥接")
    logger.info("=" * 80 + "\n")
    
    # 创建评估桥接器
    bridge = EvaluationBridge()
    
    # 创建模拟任务
    stardojo_task = MockStardojoTask(
        llm_description="收获5个防风草",
        object_name="Parsnip",
        quantity=5,
        tool="",
        evaluator="harvest",
        difficulty="easy"
    )
    
    # 模拟观察状态
    mock_obs = {
        "inventory": [],
        "surroundingsdata": [],
        "player": {"skills": {"farming": 0}}
    }
    
    mock_proxy = MockTaskProxy()
    
    # 模拟子任务
    from privacy_framework.models.subtask import Subtask, PrivacyLevel, ExecutionMode
    mock_subtasks = [
        Subtask(
            name="寻找成熟作物",
            description="寻找5个成熟的Parsnip",
            privacy_level=PrivacyLevel.LOW,
            execution_mode=ExecutionMode.LOCAL,
            dependencies=[],
            metadata={"action_type": "perception"}
        ),
        Subtask(
            name="执行收获",
            description="收获5个Parsnip",
            privacy_level=PrivacyLevel.LOW,
            execution_mode=ExecutionMode.LOCAL,
            dependencies=["寻找成熟作物"],
            metadata={"action_type": "action"}
        ),
    ]
    
    # 模拟执行结果
    for subtask in mock_subtasks:
        subtask.result = {
            "status": "success",
            "action_sequence": [
                {"skill": "test", "description": "测试动作", "params": {}}
            ]
        }
    
    # 执行评估
    evaluation = bridge.evaluate_with_stardojo(
        stardojo_task, mock_obs, mock_proxy, mock_subtasks
    )
    
    logger.info("\n✅ 评估完成:")
    logger.info(f"   状态: {evaluation.get('status')}")
    logger.info(f"   完成: {evaluation.get('completed')}")
    logger.info(f"   进度: {evaluation.get('current_quantity')}/{evaluation.get('target_quantity')}")
    
    # 创建综合摘要
    mock_task_result = {"status": "completed"}
    mock_contributions = [
        {
            "subtask_name": subtask.name,
            "success": True,
            "has_impact": True,
            "changes": []
        }
        for subtask in mock_subtasks
    ]
    
    summary = bridge.create_evaluation_summary(
        mock_task_result, evaluation, mock_contributions
    )
    
    logger.info("\n📋 综合评估摘要:")
    logger.info(f"   整体状态: {summary['overall_status']}")
    logger.info(f"   完成率: {summary['completion_rate']:.1f}%")
    logger.info(f"   子任务成功率: {summary['execution_statistics']['success_rate']:.1f}%")
    
    return bridge


def test_complete_workflow():
    """测试完整工作流"""
    logger.info("\n" + "=" * 80)
    logger.info("测试5: 完整工作流集成")
    logger.info("=" * 80 + "\n")
    
    # 创建所有组件
    manager = StardojoTaskManager(enable_parallel=True, max_workers=2)
    bridge = EvaluationBridge()
    
    # 创建一个复杂任务
    complex_task = MockStardojoTask(
        llm_description="培养并收获1个大蒜",
        object_name="Garlic",
        quantity=1,
        tool="",
        evaluator="harvest",
        difficulty="hard"
    )
    
    logger.info(f"任务: {complex_task.llm_description}")
    logger.info(f"难度: {complex_task.difficulty}")
    logger.info(f"目标: 收获 {complex_task.quantity} 个 {complex_task.object}\n")
    
    # 处理任务
    result = manager.process_stardojo_task(complex_task, use_custom_decomposition=True)
    
    # 评估任务
    mock_obs = {"inventory": [], "surroundingsdata": [], "player": {"skills": {}}}
    mock_proxy = MockTaskProxy()
    
    evaluation = bridge.evaluate_with_stardojo(
        complex_task, mock_obs, mock_proxy, []
    )
    
    # 显示完整结果
    logger.info("\n" + "=" * 80)
    logger.info("📊 完整工作流结果")
    logger.info("=" * 80)
    logger.info(f"框架处理状态: {result.get('status')}")
    logger.info(f"游戏评估状态: {evaluation.get('status')}")
    logger.info(f"任务完成: {evaluation.get('completed')}")
    logger.info(f"执行时间: {result.get('execution_time', 0):.2f}秒")
    
    action_plan = result.get("action_plan", [])
    logger.info(f"生成动作数: {len(action_plan)}")
    
    game_actions = result.get("game_actions", [])
    logger.info(f"游戏技能数: {len(game_actions)}")
    
    logger.info("=" * 80 + "\n")
    
    return result, evaluation


def main():
    """运行所有测试"""
    logger.info("\n" + "🌾" * 40)
    logger.info("StarDojo集成测试套件")
    logger.info("智能任务处理框架 × 星露谷游戏")
    logger.info("🌾" * 40 + "\n")
    
    try:
        # 测试1: 任务适配器
        test_task_adapter()
        
        # 测试2: 游戏执行器
        test_game_executor()
        
        # 测试3: 任务管理器
        test_task_manager()
        
        # 测试4: 评估桥接
        test_evaluation_bridge()
        
        # 测试5: 完整工作流
        test_complete_workflow()
        
        logger.info("\n" + "=" * 80)
        logger.info("🎉 所有测试完成!")
        logger.info("=" * 80 + "\n")
        
    except Exception as e:
        logger.error(f"\n❌ 测试失败: {str(e)}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()

