"""
ALFRED集成测试

测试框架与ALFRED环境的集成
"""

import sys
import os
from pathlib import Path

# 添加项目路径
project_root = Path(__file__).parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from privacy_framework.integration.alfred_task_adapter import ALFREDTaskAdapter
from privacy_framework.integration.alfred_environment_bridge import ALFREDEnvironmentBridge
from privacy_framework.integration.alfred_action_executor import ALFREDActionExecutor
from privacy_framework.integration.alfred_task_manager import ALFREDTaskManager
from privacy_framework.integration.alfred_agent import ALFREDAgent
from privacy_framework.utils.logger import default_logger as logger


def test_task_adapter():
    """测试任务适配器"""
    logger.info("测试 ALFREDTaskAdapter...")
    
    adapter = ALFREDTaskAdapter()
    
    # 创建示例ALFRED任务
    sample_task = {
        "task_id": "test_task_001",
        "task_type": "pick_and_place_simple",
        "pddl_params": {},
        "instructions": [
            {"instruction": "Go to the microwave", "idx": 0},
            {"instruction": "Open the microwave", "idx": 1},
            {"instruction": "Pick up the hot dog", "idx": 2},
        ],
        "turk_annotations": {
            "anns": [
                {
                    "task_desc": "Put the hot dog from the microwave into the refrigerator."
                }
            ]
        },
        "scene": {
            "scene_num": 1,
        },
    }
    
    # 适配任务
    task = adapter.adapt_task(sample_task)
    
    assert task.task_id == "test_task_001"
    assert task.task_type.value == "general"
    assert "Goal:" in task.description
    assert "microwave" in task.description.lower()
    
    logger.info("✅ 任务适配器测试通过")
    return True


def test_environment_bridge():
    """测试环境桥接器"""
    logger.info("测试 ALFREDEnvironmentBridge...")
    
    bridge = ALFREDEnvironmentBridge()
    
    # 测试空观察（环境未初始化时）
    obs = bridge.get_observation()
    assert isinstance(obs, dict)
    assert "rgb" in obs
    assert "scene_state" in obs
    assert "objects" in obs
    assert "agent_state" in obs
    
    logger.info("✅ 环境桥接器测试通过（空环境）")
    return True


def test_action_executor():
    """测试动作执行器"""
    logger.info("测试 ALFREDActionExecutor...")
    
    executor = ALFREDActionExecutor()
    
    # 创建测试子任务
    from privacy_framework.models.subtask import Subtask
    
    nav_subtask = Subtask(
        name="导航测试",
        description="Move forward to the microwave",
        metadata={"action_type": "navigation"},
    )
    
    result = executor.execute(nav_subtask)
    assert "action_sequence" in result
    assert len(result["action_sequence"]) > 0
    assert result["action_sequence"][0]["action"] == "MoveAhead"
    
    logger.info("✅ 动作执行器测试通过")
    return True


def test_task_manager():
    """测试任务管理器"""
    logger.info("测试 ALFREDTaskManager...")
    
    manager = ALFREDTaskManager(
        disable_privacy_evaluation=True,
        decomposer_mode="llm",
        model="gpt-4",
    )
    
    # 测试任务描述
    description = """
    Goal: Put the hot dog from the microwave into the refrigerator.
    
    Step-by-step instructions:
    - Go to the microwave
    - Open the microwave
    - Pick up the hot dog
    - Go to the refrigerator
    - Put the hot dog in the refrigerator
    """
    
    # 注意：实际调用需要LLM API，这里只测试初始化
    assert manager.disable_privacy_evaluation == True
    assert manager.decomposer_mode == "llm"
    
    logger.info("✅ 任务管理器测试通过（初始化）")
    logger.info("⚠️  完整测试需要LLM API和ALFRED环境")
    return True


def test_agent():
    """测试智能体"""
    logger.info("测试 ALFREDAgent...")
    
    # 测试初始化（不需要实际环境）
    config = {
        "model": "gpt-4",
        "decomposer_mode": "llm",
        "disable_privacy_evaluation": True,
    }
    
    try:
        agent = ALFREDAgent(config)
        assert agent.config.model == "gpt-4"
        assert agent.config.decomposer_mode == "llm"
        logger.info("✅ 智能体测试通过（初始化）")
        logger.info("⚠️  完整测试需要ALFRED环境和LLM API")
        return True
    except Exception as e:
        logger.warning(f"智能体初始化失败（可能是环境未安装）: {e}")
        return False


def main():
    """运行所有测试"""
    logger.info("="*60)
    logger.info("ALFRED集成测试")
    logger.info("="*60)
    
    tests = [
        ("任务适配器", test_task_adapter),
        ("环境桥接器", test_environment_bridge),
        ("动作执行器", test_action_executor),
        ("任务管理器", test_task_manager),
        ("智能体", test_agent),
    ]
    
    results = []
    for name, test_func in tests:
        try:
            result = test_func()
            results.append((name, result, None))
        except Exception as e:
            logger.error(f"{name}测试失败: {e}", exc_info=True)
            results.append((name, False, str(e)))
    
    # 输出总结
    logger.info("\n" + "="*60)
    logger.info("测试总结")
    logger.info("="*60)
    
    passed = sum(1 for _, result, _ in results if result)
    total = len(results)
    
    for name, result, error in results:
        status = "✅ 通过" if result else f"❌ 失败 ({error})" if error else "❌ 失败"
        logger.info(f"{name}: {status}")
    
    logger.info(f"\n总计: {passed}/{total} 通过")
    logger.info("="*60)
    
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())

