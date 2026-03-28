#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
增强框架测试示例
"""
from privacy_framework.core.enhanced_task_manager import EnhancedTaskManager
from privacy_framework.models.task import TaskType
from privacy_framework.executors.spacy_executor import SpacyExecutor


def test_agent_search():
    """测试智能体搜索功能"""
    print("\n" + "#"*70)
    print("# 测试: 智能体自动发现")
    print("#"*70)
    
    # 创建增强任务管理器
    manager = EnhancedTaskManager()
    
    # 替换为真实的本地模型
    spacy_executor = SpacyExecutor(model_name="zh_core_web_sm")
    manager.local_executor = spacy_executor
    
    # 测试1: 对话任务
    print("\n\n" + "="*70)
    print("测试 1: 对话系统任务")
    print("="*70)
    
    result1 = manager.process_task_with_agent_search(
        description="我需要一个智能对话机器人来回答用户问题",
        task_type=TaskType.DIALOGUE,
        search_agents=True,
        max_agents=3
    )
    
    print(f"\n✅ 任务处理完成")
    print(f"📊 找到 {result1['agent_count']} 个相关智能体")
    
    # 显示推荐
    manager.display_agent_recommendations(result1['recommended_agents'])
    
    # 测试2: 数据分析任务
    print("\n\n" + "="*70)
    print("测试 2: 数据分析任务")
    print("="*70)
    
    result2 = manager.process_task_with_agent_search(
        description="我需要分析大量的用户数据并生成可视化报告",
        task_type=TaskType.GENERAL,
        search_agents=True,
        max_agents=3
    )
    
    print(f"\n✅ 任务处理完成")
    manager.display_agent_recommendations(result2['recommended_agents'])


def test_with_local_model():
    """测试本地模型集成"""
    print("\n\n" + "#"*70)
    print("# 测试: 本地模型 + 智能体推荐")
    print("#"*70)
    
    manager = EnhancedTaskManager()
    
    # 使用真实的 spaCy 模型
    spacy_executor = SpacyExecutor(model_name="zh_core_web_sm")
    manager.local_executor = spacy_executor
    
    result = manager.process_task_with_agent_search(
        description="分析这段文本并提取关键信息: 苹果公司CEO蒂姆·库克在加州发表演讲",
        task_type=TaskType.GENERAL,
        search_agents=True,
        max_agents=2
    )
    
    print("\n📊 任务结果:")
    print(f"   成功: {result['task_result']['success_count']}/{result['task_result']['total_subtasks']}")
    
    print("\n🤖 推荐智能体:")
    manager.display_agent_recommendations(result['recommended_agents'])


if __name__ == "__main__":
    print("\n" + "#"*70)
    print("# 增强框架完整测试")
    print("#"*70)
    
    # 测试智能体搜索
    test_agent_search()
    
    # 测试本地模型集成
    test_with_local_model()
    
    print("\n\n" + "#"*70)
    print("# 测试完成")
    print("#"*70)
    print("\n💡 功能总结:")
    print("   ✅ 自动搜索GitHub上的相关智能体")
    print("   ✅ 评估智能体与任务的匹配度")
    print("   ✅ 生成详细的部署指南")
    print("   ✅ 集成本地NLP模型处理")
    print("   ✅ 提供完整的工作流程")