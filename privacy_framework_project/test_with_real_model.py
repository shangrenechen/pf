#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
使用真实本地模型的测试示例
"""
from privacy_framework import TaskManager
from privacy_framework.models.task import TaskType
from privacy_framework.executors.spacy_executor import SpacyExecutor


def test_with_real_spacy_model():
    """使用真实的 spaCy 模型测试"""
    print("\n" + "="*70)
    print("🤖 使用真实 spaCy 本地模型测试")
    print("="*70)
    
    # 创建 spaCy 执行器
    print("\n🔧 初始化 spaCy 执行器...")
    spacy_executor = SpacyExecutor(model_name="zh_core_web_sm")
    
    # 创建任务管理器
    print("🔧 初始化任务管理器...")
    manager = TaskManager()
    
    # 替换为真实的 spaCy 执行器
    manager.local_executor = spacy_executor
    print("✅ 已替换为 spaCy 执行器\n")
    
    # 测试任务1: 简单文本分析
    print("\n" + "-"*70)
    print("📝 测试 1: 中文文本分析")
    print("-"*70)
    
    result1 = manager.process_task(
        description="分析这段文本: 苹果公司的CEO蒂姆·库克在加州库比蒂诺发表了演讲。",
        task_type=TaskType.GENERAL
    )
    
    print(f"\n✅ 任务完成: {result1['success_count']}/{result1['total_subtasks']} 成功")
    
    # 测试任务2: 包含敏感信息的文本
    print("\n\n" + "-"*70)
    print("📝 测试 2: 包含敏感信息的文本")
    print("-"*70)
    
    result2 = manager.process_task(
        description="分析用户13800138000的消费行为，他的邮箱是zhangsan@example.com",
        task_type=TaskType.GENERAL
    )
    
    print(f"\n✅ 任务完成: {result2['success_count']}/{result2['total_subtasks']} 成功")


def test_spacy_directly():
    """直接测试 spaCy 执行器"""
    print("\n\n" + "="*70)
    print("🔬 直接测试 spaCy 执行器")
    print("="*70)
    
    from privacy_framework.models.subtask import Subtask, ExecutionMode
    
    # 创建 spaCy 执行器
    executor = SpacyExecutor(model_name="zh_core_web_sm")
    
    # 创建测试子任务
    test_subtask = Subtask(
        name="实体识别测试",
        description="苹果公司的CEO蒂姆·库克在加州库比蒂诺发表了演讲。",
        execution_mode=ExecutionMode.LOCAL
    )
    
    print("\n🚀 执行测试...")
    result = executor.execute(test_subtask)
    
    print("\n📊 详细结果:")
    print(f"\n状态: {result['status']}")
    print(f"执行模式: {result['execution_mode']}")
    print(f"\n识别到的实体:")
    for entity_text, entity_label in result['entities']:
        print(f"  - {entity_text} ({entity_label})")
    
    print(f"\n句子数: {len(result['sentences'])}")
    print(f"词汇数: {len(result['tokens'])}")
    
    print("\n✅ spaCy 执行器测试完成")


def compare_mock_vs_real():
    """对比模拟执行器 vs 真实执行器"""
    print("\n\n" + "="*70)
    print("⚖️  对比: 模拟执行器 vs 真实执行器")
    print("="*70)
    
    from privacy_framework.executors.local_executor import LocalExecutor
    from privacy_framework.models.subtask import Subtask, ExecutionMode
    
    test_text = "苹果公司的CEO蒂姆·库克在加州发表了演讲。"
    
    # 测试模拟执行器
    print("\n1️⃣ 模拟执行器 (LocalExecutor):")
    print("-" * 70)
    mock_executor = LocalExecutor()
    mock_subtask = Subtask(
        name="测试",
        description=test_text,
        execution_mode=ExecutionMode.LOCAL
    )
    mock_result = mock_executor.execute(mock_subtask)
    print(f"结果: {mock_result['result']}")
    print("⚠️  注意: 直接返回输入文本，没有实际处理")
    
    # 测试真实执行器
    print("\n2️⃣ 真实执行器 (SpacyExecutor):")
    print("-" * 70)
    real_executor = SpacyExecutor(model_name="zh_core_web_sm")
    real_subtask = Subtask(
        name="测试",
        description=test_text,
        execution_mode=ExecutionMode.LOCAL
    )
    real_result = real_executor.execute(real_subtask)
    print(f"识别到的实体: {real_result['entities']}")
    print(f"词汇分词: {real_result['tokens'][:10]}... (共{len(real_result['tokens'])}个词)")
    print("✅ 注意: 真实的 NLP 处理，提取了实体、分词等信息")
    
    print("\n" + "="*70)
    print("📊 对比结论")
    print("="*70)
    print("模拟执行器: 仅返回模拟文本，用于演示框架流程")
    print("真实执行器: 真实的 NLP 处理，提供实体识别、分词等功能")


if __name__ == "__main__":
    print("\n" + "#"*70)
    print("# 真实本地模型测试")
    print("#"*70)
    
    # 1. 直接测试 spaCy 执行器
    test_spacy_directly()
    
    # 2. 对比模拟 vs 真实
    compare_mock_vs_real()
    
    # 3. 在框架中使用真实模型
    test_with_real_spacy_model()
    
    print("\n\n" + "#"*70)
    print("# 测试完成")
    print("#"*70)
    print("\n💡 总结:")
    print("   ✅ spaCy 本地模型已成功接入")
    print("   ✅ 框架可以使用真实的 NLP 处理能力")
    print("   ✅ 支持实体识别、分词、词性标注等功能")