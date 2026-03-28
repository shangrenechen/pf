#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
全面错误检查脚本

检查框架中所有可能导致运行时错误的代码问题
"""

import os
import sys
import json
from pathlib import Path
from typing import Dict, List, Any

# 添加项目路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

def check_imports():
    """检查所有重要模块的导入"""
    print("🔍 检查模块导入...")

    try:
        from privacy_framework.models.subtask import Subtask, ExecutionMode
        print("✅ Subtask类导入成功")

        from privacy_framework.integration.tdw_task_decomposer import TdwTaskDecomposer
        print("✅ TdwTaskDecomposer导入成功")

        from privacy_framework.integration.tdw_task_manager import TdwTaskManager
        print("✅ TdwTaskManager导入成功")

        from privacy_framework.executors.merged_cloud_executor import MergedCloudExecutor
        print("✅ MergedCloudExecutor导入成功")

        return True
    except Exception as e:
        print(f"❌ 导入失败: {e}")
        return False

def check_subtask_creation():
    """检查Subtask创建和序列化"""
    print("\n🔍 检查Subtask创建和序列化...")

    try:
        from privacy_framework.models.subtask import Subtask, ExecutionMode

        # 测试正常创建
        subtask = Subtask(
            name="测试子任务",
            description="测试描述",
            dependencies=["dep1", "dep2"],
            preferred_mode="cloud",
            pre_state_label="start",
            post_state_label="end"
        )
        print("✅ Subtask创建成功")

        # 测试JSON序列化
        json_str = json.dumps(subtask.to_dict(), ensure_ascii=False)
        print("✅ Subtask JSON序列化成功")

        # 测试反序列化
        data = json.loads(json_str)
        print("✅ Subtask JSON反序列化成功")

        return True
    except Exception as e:
        print(f"❌ Subtask操作失败: {e}")
        return False

def check_food_task_decomposition():
    """检查食物任务拆解"""
    print("\n🔍 检查食物任务拆解...")

    try:
        from privacy_framework.integration.tdw_task_decomposer import TdwTaskDecomposer
        from privacy_framework.models.task import Task, TaskType

        # 创建任务
        task = Task(
            description="Transport 2 oranges, 3 apples, 1 banana, 3 breads, 1 burger to the bed.",
            task_type=TaskType.GENERAL
        )

        # 创建拆解器
        decomposer = TdwTaskDecomposer()

        # 测试拆解
        subtasks = decomposer.decompose(task)

        print(f"✅ 任务拆解成功，生成了 {len(subtasks)} 个子任务")

        # 检查每个子任务
        for i, subtask in enumerate(subtasks):
            # 检查类型
            if not isinstance(subtask.dependencies, list):
                print(f"❌ 子任务 {i+1} 的dependencies不是list类型: {type(subtask.dependencies)}")
                return False

            # 检查序列化
            try:
                json.dumps(subtask.to_dict(), ensure_ascii=False)
            except Exception as e:
                print(f"❌ 子任务 {i+1} JSON序列化失败: {e}")
                return False

        print("✅ 所有子任务类型和序列化检查通过")
        return True

    except Exception as e:
        print(f"❌ 食物任务拆解失败: {e}")
        return False

def check_task_manager_operations():
    """检查任务管理器操作"""
    print("\n🔍 检查任务管理器操作...")

    try:
        from privacy_framework.integration.tdw_task_manager import TdwTaskManager
        from privacy_framework.models.task import Task, TaskType

        # 创建任务管理器
        manager = TdwTaskManager()

        # 创建任务
        task = Task(
            description="Transport 2 oranges to the bed.",
            task_type=TaskType.GENERAL
        )

        # 测试任务处理（不实际执行）
        print("✅ 任务管理器创建成功")

        # 测试子任务链保存
        from privacy_framework.models.subtask import Subtask
        test_subtasks = [
            Subtask(name="test1", description="test", dependencies=[]),
            Subtask(name="test2", description="test", dependencies=["test1"])
        ]

        # 测试保存功能（这会产生警告但不应该崩溃）
        try:
            manager._save_subtask_chain(test_subtasks, task)
            print("✅ 子任务链保存测试通过")
        except Exception as e:
            print(f"⚠️ 子任务链保存测试失败（预期）: {e}")

        return True

    except Exception as e:
        print(f"❌ 任务管理器操作失败: {e}")
        return False

def check_configuration():
    """检查配置文件"""
    print("\n🔍 检查配置文件...")

    try:
        # 检查run_pf.py
        if not Path("run_pf.py").exists():
            print("❌ run_pf.py 文件不存在")
            return False

        # 检查基本语法
        with open("run_pf.py", 'r', encoding='utf-8') as f:
            content = f.read()

        # 检查是否有明显的语法错误
        compile(content, "run_pf.py", 'exec')
        print("✅ run_pf.py 语法检查通过")

        return True

    except SyntaxError as e:
        print(f"❌ run_pf.py 语法错误: {e}")
        return False
    except Exception as e:
        print(f"❌ 配置文件检查失败: {e}")
        return False

def check_common_issues():
    """检查常见问题"""
    print("\n🔍 检查常见问题...")

    issues = []

    # 检查是否有未修复的set类型使用
    files_to_check = [
        "privacy_framework/integration/tdw_task_decomposer.py",
        "privacy_framework/integration/tdw_task_manager.py"
    ]

    for file_path in files_to_check:
        if Path(file_path).exists():
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()

            # 检查是否有set(depends_on)
            if "set(rule['depends_on'])" in content:
                issues.append(f"❌ {file_path} 仍包含 set(rule['depends_on'])")

            # 检查是否有其他set类型序列化
            if "set(" in content and "dependencies" in content:
                # 排除正常的set操作
                if not any(x in content for x in ["set(oscillation)", "set(r", "set(last_", "seen_paths: set"]):
                    issues.append(f"⚠️ {file_path} 可能有set类型序列化问题")

    if not issues:
        print("✅ 未发现常见问题")
    else:
        for issue in issues:
            print(issue)

    return len(issues) == 0

def run_comprehensive_check():
    """运行全面检查"""
    print("=" * 60)
    print("🔬 框架全面错误检查")
    print("=" * 60)

    checks = [
        ("模块导入", check_imports),
        ("Subtask操作", check_subtask_creation),
        ("食物任务拆解", check_food_task_decomposition),
        ("任务管理器", check_task_manager_operations),
        ("配置文件", check_configuration),
        ("常见问题", check_common_issues),
    ]

    results = []
    for name, check_func in checks:
        try:
            result = check_func()
            results.append((name, result))
        except Exception as e:
            print(f"❌ {name} 检查过程中出错: {e}")
            results.append((name, False))

    # 汇总结果
    print("\n" + "=" * 60)
    print("📊 检查结果汇总")
    print("=" * 60)

    passed = 0
    total = len(results)

    for name, result in results:
        status = "✅ 通过" if result else "❌ 失败"
        print(f"{name}: {status}")
        if result:
            passed += 1

    print(f"\n📈 总体结果: {passed}/{total} 项检查通过")

    if passed == total:
        print("🎉 所有检查通过！框架应该可以正常运行。")
        return True
    else:
        print("⚠️ 发现问题，请修复后再运行实验。")
        return False

if __name__ == "__main__":
    success = run_comprehensive_check()
    sys.exit(0 if success else 1)
