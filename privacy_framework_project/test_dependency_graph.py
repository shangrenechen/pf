#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
测试依赖图生成和保存功能
"""

import sys
from pathlib import Path

# 添加项目路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from privacy_framework.integration import StardojoTaskManager
from privacy_framework.utils.logger import default_logger as logger
from test_stardojo_integration import MockStardojoTask


def test_dependency_graph_generation():
    """测试依赖图生成和保存"""
    logger.info("\n" + "="*80)
    logger.info("测试: 依赖图生成和保存")
    logger.info("="*80 + "\n")
    
    # 创建任务管理器
    manager = StardojoTaskManager(
        enable_parallel=True,
        max_workers=3
    )
    
    # 创建一个测试任务
    task = MockStardojoTask(
        llm_description="清理农场上的10个杂草",
        object_name="Weeds",
        quantity=10,
        tool="Scythe",
        evaluator="clear",
        difficulty="easy"
    )
    
    logger.info(f"📋 任务描述: {task.llm_description}")
    logger.info(f"   目标对象: {task.object}")
    logger.info(f"   数量: {task.quantity}")
    logger.info(f"   工具: {task.tool}")
    logger.info(f"   难度: {task.difficulty}\n")
    
    # 处理任务（这会触发依赖图的生成和保存）
    logger.info("🚀 开始处理任务...\n")
    result = manager.process_stardojo_task(task)
    
    # 显示结果
    logger.info("\n" + "="*80)
    logger.info("📊 任务处理结果")
    logger.info("="*80)
    logger.info(f"   状态: {result.get('status', 'unknown')}")
    logger.info(f"   执行时间: {result.get('execution_time', 0):.2f}秒")
    logger.info(f"   动作计划: {len(result.get('action_plan', []))} 步")
    logger.info(f"   游戏技能: {len(result.get('game_actions', []))} 个")
    
    # 检查依赖图是否已保存
    import os
    graph_dir = os.path.join(project_root, "dependency_graphs")
    if os.path.exists(graph_dir):
        graph_files = [f for f in os.listdir(graph_dir) if f.endswith('.png')]
        if graph_files:
            logger.info(f"\n✅ 依赖图已保存!")
            logger.info(f"   保存位置: {graph_dir}")
            logger.info(f"   文件数量: {len(graph_files)}")
            logger.info(f"   最新文件: {graph_files[-1]}")
        else:
            logger.warning(f"\n⚠️  依赖图文件夹存在，但未找到PNG文件")
            logger.warning(f"   可能原因: matplotlib未安装或保存失败")
    else:
        logger.warning(f"\n⚠️  依赖图文件夹不存在: {graph_dir}")
    
    logger.info("\n" + "="*80)
    return result


if __name__ == "__main__":
    try:
        test_dependency_graph_generation()
        logger.info("\n✅ 测试完成!")
    except Exception as e:
        logger.error(f"\n❌ 测试失败: {str(e)}")
        import traceback
        traceback.print_exc()

