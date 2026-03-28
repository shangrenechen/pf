#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
LangChain 任务拆解测试
"""
from privacy_framework.core.langchain_decomposer import LangChainDecomposer
from privacy_framework.models.task import Task, TaskType

print("\n" + "="*60)
print("🧪 LangChain 任务拆解测试")
print("="*60)

# 创建拆解器
print("\n📦 初始化 LangChain 拆解器...")
decomposer = LangChainDecomposer()

# 创建测试任务（使用 DOCUMENT_SUMMARY 类型）
print("\n📝 创建测试任务...")
task = Task(
    description="分析用户评论的情感倾向并生成报告",
    task_type=TaskType.DOCUMENT_SUMMARY  # 使用正确的枚举值
)

print(f"任务描述: {task.description}")
print(f"任务类型: {task.task_type.value}")

# 执行拆解
print("\n🚀 开始拆解任务...")
subtasks = decomposer.decompose(task)

# 输出结果
print("\n" + "="*60)
print("📊 拆解结果")
print("="*60)
print(f"\n生成了 {len(subtasks)} 个子任务：\n")

for i, st in enumerate(subtasks, 1):
    print(f"{i}. **{st.name}**")
    print(f"   {st.description}")
    print()

print("="*60)
print("✅ LangChain 拆解测试完成！")
print("="*60 + "\n")