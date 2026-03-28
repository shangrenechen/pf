#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
快速错误检查
"""

import sys
from pathlib import Path

# 添加项目路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

def main():
    print("🔍 快速错误检查...")

    try:
        # 测试导入
        from privacy_framework.models.subtask import Subtask, ExecutionMode
        print("✅ 导入成功")

        # 测试Subtask创建
        subtask = Subtask(
            name="测试",
            description="测试",
            dependencies=["dep1"],
            preferred_mode="cloud"
        )
        print("✅ Subtask创建成功")

        # 测试序列化
        import json
        data = subtask.to_dict()
        json_str = json.dumps(data, ensure_ascii=False)
        print("✅ 序列化成功")

        # 测试食物任务拆解
        from privacy_framework.integration.tdw_task_decomposer import TdwTaskDecomposer
        from privacy_framework.models.task import Task, TaskType

        task = Task(
            description="Transport 2 oranges to the bed.",
            task_type=TaskType.GENERAL
        )

        decomposer = TdwTaskDecomposer()
        subtasks = decomposer.decompose(task)

        print(f"✅ 任务拆解成功: {len(subtasks)} 个子任务")

        # 检查每个子任务
        for i, st in enumerate(subtasks):
            if hasattr(st, 'dependencies') and not isinstance(st.dependencies, list):
                print(f"❌ 子任务 {i+1} dependencies类型错误: {type(st.dependencies)}")
                return False

            # 测试序列化
            try:
                json.dumps(st.to_dict(), ensure_ascii=False)
            except Exception as e:
                print(f"❌ 子任务 {i+1} 序列化失败: {e}")
                return False

        print("✅ 所有检查通过")
        return True

    except Exception as e:
        print(f"❌ 检查失败: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
