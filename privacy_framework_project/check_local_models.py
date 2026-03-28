#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
检测本地模型是否接入 - 诊断工具
"""
import sys
import os


def check_spacy():
    """检测 spaCy 模型"""
    print("\n" + "="*70)
    print("🔍 检测 spaCy 本地 NLP 模型")
    print("="*70)
    
    try:
        import spacy
        print("✅ spaCy 已安装")
        print(f"   版本: {spacy.__version__}")
        
        # 检测中文模型
        models_to_check = [
            "zh_core_web_sm",  # 中文小模型
            "zh_core_web_md",  # 中文中模型
            "en_core_web_sm",  # 英文小模型
        ]
        
        available_models = []
        for model_name in models_to_check:
            try:
                nlp = spacy.load(model_name)
                available_models.append(model_name)
                print(f"✅ 模型可用: {model_name}")
            except OSError:
                print(f"❌ 模型未安装: {model_name}")
        
        if available_models:
            print(f"\n✅ 可用模型数: {len(available_models)}")
            return True, available_models
        else:
            print("\n⚠️  未找到任何可用的 spaCy 模型")
            print("\n安装方法:")
            print("   pip install spacy")
            print("   python -m spacy download zh_core_web_sm  # 中文")
            return False, []
            
    except ImportError:
        print("❌ spaCy 未安装")
        print("\n安装方法:")
        print("   pip install spacy")
        print("   python -m spacy download zh_core_web_sm")
        return False, []


def check_current_executor():
    """检测当前框架执行器"""
    print("\n" + "="*70)
    print("🔍 检测当前框架执行器")
    print("="*70)
    
    try:
        from privacy_framework.executors.local_executor import LocalExecutor
        import inspect
        
        source = inspect.getsource(LocalExecutor.execute)
        
        if "本地模型处理结果" in source or "模拟" in source:
            print("⚠️  当前 LocalExecutor 是模拟实现")
            print("   返回模拟结果，未接入真实本地模型")
            print("\n特征:")
            print("   - 返回固定格式的模拟文本")
            print("   - 没有实际的模型推理")
            print("   - self.models = {} (空字典)")
            return False
        else:
            print("✅ LocalExecutor 可能接入了真实模型")
            return True
            
    except Exception as e:
        print(f"❌ 检测失败: {e}")
        return False


def test_local_execution():
    """测试本地执行器实际运行"""
    print("\n" + "="*70)
    print("🧪 测试本地执行器实际运行")
    print("="*70)
    
    try:
        from privacy_framework.executors.local_executor import LocalExecutor
        from privacy_framework.models.subtask import Subtask, ExecutionMode
        
        executor = LocalExecutor()
        test_subtask = Subtask(
            name="测试任务",
            description="这是一个测试文本，用于检测本地模型是否真实运行",
            execution_mode=ExecutionMode.LOCAL
        )
        
        print("\n执行测试任务...")
        result = executor.execute(test_subtask)
        
        print(f"\n结果: {result}")
        
        # 判断是否是模拟结果
        if isinstance(result, dict) and "result" in result:
            result_text = str(result["result"])
            if "本地模型处理结果" in result_text and test_subtask.description in result_text:
                print("\n⚠️  这是模拟结果（直接返回输入文本）")
                print("   说明: 未接入真实本地模型")
                return False
            else:
                print("\n✅ 可能是真实模型的输出")
                return True
        
        return False
        
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        return False


def main():
    """主函数"""
    print("\n" + "#"*70)
    print("# 本地模型接入检测工具")
    print("#"*70)
    
    results = {}
    
    # 1. 检测 spaCy
    spacy_ok, spacy_models = check_spacy()
    results["spaCy"] = spacy_ok
    
    # 2. 检测当前执行器
    executor_ok = check_current_executor()
    results["Current Executor"] = executor_ok
    
    # 3. 测试实际运行
    test_ok = test_local_execution()
    results["Actual Execution"] = test_ok
    
    # 总结
    print("\n" + "="*70)
    print("📊 检测结果汇总")
    print("="*70)
    
    for name, status in results.items():
        icon = "✅" if status else "❌"
        print(f"{icon} {name}: {'已接入' if status else '未接入/模拟'}")
    
    print("\n" + "="*70)
    print("💡 结论")
    print("="*70)
    
    if not results["Current Executor"] and not results["Actual Execution"]:
        print("\n❌ 框架当前使用模拟执行器（未接入真实本地模型）")
        print("\n这意味着:")
        print("   - LocalExecutor 返回模拟文本")
        print("   - 没有实际的 NLP 处理")
        print("   - 仅用于演示框架流程")
        
        if results["spaCy"]:
            print("\n✅ 但 spaCy 模型已安装，可以接入！")
            print("\n接入方法: 修改 TaskManager 使用 SpacyExecutor")
        else:
            print("\n建议: 安装 spaCy 模型")
            print("   pip install spacy")
            print("   python -m spacy download zh_core_web_sm")
    
    print("\n" + "#"*70)
    print("# 检测完成")
    print("#"*70)


if __name__ == "__main__":
    main()