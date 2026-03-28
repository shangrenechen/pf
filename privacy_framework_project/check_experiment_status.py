#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
实验状态检查脚本

检查实验环境配置，验证各组件状态，为实验执行做准备。
"""

import os
import sys
import json
from pathlib import Path
from typing import Dict, List, Tuple, Any

def check_python_environment() -> Tuple[bool, str]:
    """检查Python环境"""
    version = sys.version_info
    if version >= (3, 8):
        return True, f"Python {version.major}.{version.minor}.{version.micro}"
    else:
        return False, f"Python {version.major}.{version.minor}.{version.micro} (需要3.8+)"

def check_project_structure() -> Tuple[bool, List[str]]:
    """检查项目结构"""

    required_dirs = [
        "privacy_framework/core",
        "privacy_framework/integration",
        "privacy_framework/executors",
        "privacy_framework/models",
        "privacy_framework/utils",
        "experiments",
        "results_pf_merged_pf"
    ]

    missing_dirs = []
    for dir_path in required_dirs:
        if not Path(dir_path).exists():
            missing_dirs.append(dir_path)

    return len(missing_dirs) == 0, missing_dirs

def check_core_components() -> Tuple[bool, List[str]]:
    """检查核心组件"""

    required_files = [
        # 核心功能
        "privacy_framework/core/task_manager.py",
        "privacy_framework/core/task_decomposer.py",
        "privacy_framework/core/subtask_graph.py",

        # 新增高级功能
        "privacy_framework/core/state_cache.py",
        "privacy_framework/core/state_transition_graph.py",
        "privacy_framework/core/qd_planner.py",

        # 执行器
        "privacy_framework/executors/tdw_executor.py",
        "privacy_framework/executors/cloud_executor.py",
        "privacy_framework/executors/merged_cloud_executor.py",

        # 集成组件
        "privacy_framework/integration/tdw_task_manager.py",
        "privacy_framework/integration/tdw_pf_agent.py",
        "privacy_framework/integration/tdw_task_decomposer.py",

        # 实验脚本
        "experiments/run_experiments.py",
        "experiments/analyze_results.py",
        "experiments/qd_offline_eval.py",

        # 配置文件
        "run_pf.py",
        "requirements.txt"
    ]

    missing_files = []
    for file_path in required_files:
        if not Path(file_path).exists():
            missing_files.append(file_path)

    return len(missing_files) == 0, missing_files

def check_dependencies() -> Tuple[bool, List[str]]:
    """检查依赖包"""

    required_packages = [
        "openai",
        "networkx",
        "matplotlib",
        "numpy",
        "pandas",
        "seaborn"
    ]

    missing_packages = []
    for package in required_packages:
        try:
            __import__(package)
        except ImportError:
            missing_packages.append(package)

    # 检查可选依赖
    optional_packages = ["gym", "gymnasium"]
    gym_available = any(
        __import__(pkg) is not None for pkg in optional_packages
        if pkg in sys.modules or check_package_available(pkg)
    )

    return len(missing_packages) == 0, missing_packages + (["gym/gymnasium (可选)"] if not gym_available else [])

def check_package_available(package_name: str) -> bool:
    """检查包是否可用"""
    try:
        __import__(package_name)
        return True
    except ImportError:
        return False

def check_llm_configuration() -> Tuple[bool, str]:
    """检查LLM配置"""

    # 检查环境变量
    api_key = os.environ.get("OPENAI_API_KEY", "")
    base_url = os.environ.get("OPENAI_BASE_URL", "")
    model = os.environ.get("OPENAI_MODEL", "")

    if not api_key:
        return False, "OPENAI_API_KEY 未设置"

    if not base_url:
        base_url = "https://api.openai.com/v1"  # 默认值

    if not model:
        model = "gpt-4"  # 默认值

    return True, f"API配置正常 (model: {model}, base_url: {base_url})"

def check_tdw_environment() -> Tuple[bool, str]:
    """检查TDW环境"""

    # 检查是否在正确的conda环境中
    conda_env = os.environ.get("CONDA_DEFAULT_ENV", "")
    if "tdw" in conda_env.lower():
        return True, f"TDW环境已激活: {conda_env}"
    else:
        return False, f"未检测到TDW环境 (当前: {conda_env or 'base'})"

def check_existing_experiments() -> Dict[str, Any]:
    """检查现有实验结果"""

    results_dir = Path("results_pf_merged_pf")
    experiments_dir = Path("experiments")

    status = {
        "previous_runs": results_dir.exists(),
        "experiment_configs": experiments_dir.exists(),
        "experiment_reports": (experiments_dir / "experiment_report.json").exists(),
        "qd_models": (experiments_dir / "qd_results" / "qd_repertoire.json").exists(),
        "analysis_results": (experiments_dir / "analysis_results").exists(),
    }

    return status

def check_disk_space() -> Tuple[bool, str]:
    """检查磁盘空间"""

    try:
        stat = os.statvfs(Path(".").resolve())
        free_gb = (stat.f_bavail * stat.f_frsize) / (1024**3)

        if free_gb > 2:
            return True, f"可用空间: {free_gb:.1f}GB"
        else:
            return False, f"可用空间不足: {free_gb:.1f}GB (建议至少2GB)"
    except:
        return True, "无法检查磁盘空间"

def generate_recommendations(issues: List[str]) -> List[str]:
    """生成修复建议"""

    recommendations = []

    for issue in issues:
        if "Python" in issue and "需要" in issue:
            recommendations.append("升级Python到3.8+: https://www.python.org/downloads/")
        elif "目录" in issue:
            recommendations.append(f"检查项目完整性，缺失目录: {issue}")
        elif "文件" in issue:
            recommendations.append(f"检查项目完整性，缺失文件: {issue}")
        elif "OPENAI_API_KEY" in issue:
            recommendations.append("设置OpenAI API密钥: export OPENAI_API_KEY='your-key'")
        elif "tdw_mat" in issue:
            recommendations.append("激活TDW环境: conda activate tdw_mat")
        elif "依赖" in issue:
            recommendations.append(f"安装缺失依赖: pip install {issue.split()[0]}")
        elif "磁盘空间" in issue:
            recommendations.append("清理磁盘空间或使用更大的存储设备")

    return recommendations

def main():
    """主检查函数"""

    print("🔍 TDW高级功能实验环境检查")
    print("=" * 60)

    checks = [
        ("Python环境", check_python_environment),
        ("项目结构", check_project_structure),
        ("核心组件", check_core_components),
        ("依赖包", check_dependencies),
        ("LLM配置", check_llm_configuration),
        ("TDW环境", check_tdw_environment),
        ("磁盘空间", check_disk_space),
    ]

    results = {}
    all_passed = True
    issues = []

    for check_name, check_func in checks:
        print(f"\n📋 检查: {check_name}")
        try:
            passed, detail = check_func()
            results[check_name] = {"passed": passed, "detail": detail}

            if passed:
                print(f"   ✅ 通过: {detail}")
            else:
                print(f"   ❌ 失败: {detail}")
                all_passed = False
                issues.append(f"{check_name}: {detail}")

        except Exception as e:
            print(f"   ⚠️  检查出错: {e}")
            results[check_name] = {"passed": False, "detail": str(e)}
            all_passed = False
            issues.append(f"{check_name}: {str(e)}")

    # 检查现有实验状态
    print(f"\n📊 实验状态检查")
    experiment_status = check_existing_experiments()

    print("   历史实验结果:", "✅ 存在" if experiment_status["previous_runs"] else "❌ 不存在")
    print("   实验配置:", "✅ 存在" if experiment_status["experiment_configs"] else "❌ 不存在")
    print("   实验报告:", "✅ 存在" if experiment_status["experiment_reports"] else "❌ 不存在")
    print("   QD模型:", "✅ 存在" if experiment_status["qd_models"] else "❌ 不存在")
    print("   分析结果:", "✅ 存在" if experiment_status["analysis_results"] else "❌ 不存在")

    print("\n" + "=" * 60)

    if all_passed:
        print("🎉 环境检查全部通过！可以开始实验。")
        print("\n🚀 快速开始:")
        print("   python quick_start_experiment.py    # 一键运行基础实验")
        print("   python experiments/run_experiments.py --all    # 运行所有实验")
        print("\n📖 详细指南:")
        print("   EXPERIMENT_GUIDE.md                 # 完整实验指南")
        print("   FRAMEWORK_STATE_TRANSITION_ANALYSIS.md  # 框架分析")
    else:
        print("⚠️  发现配置问题，需要修复后才能运行实验。")
        print("\n🔧 修复建议:")

        recommendations = generate_recommendations(issues)
        for i, rec in enumerate(recommendations, 1):
            print(f"   {i}. {rec}")

        print("\n📞 修复完成后，重新运行此检查脚本。")

    # 显示实验执行建议
    print(f"\n💡 实验执行建议:")
    if experiment_status["experiment_reports"]:
        print("   📊 已有实验报告，建议查看: experiments/experiment_report.json")
    else:
        print("   🆕 首次运行，建议从基础实验开始")

    if experiment_status["qd_models"]:
        print("   🎯 QD模型已存在，可以运行qd_online实验")
    else:
        print("   📚 需要先运行qd_offline实验训练QD模型")

    if experiment_status["analysis_results"]:
        print("   📈 已有分析结果，查看: experiments/analysis_results/")
    else:
        print("   🔍 运行实验后可以使用: python experiments/analyze_results.py")

    print("\n" + "=" * 60)
    print("✅ 检查完成")


if __name__ == "__main__":
    main()
