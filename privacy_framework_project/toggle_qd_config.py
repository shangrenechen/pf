#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
快速切换QD配置脚本

方便地在有QD优化和无QD优化之间切换
"""

import json
import sys
import re
from pathlib import Path

def _find_latest_qd_repertoire(default_path: str = "experiments/qd_results/qd_repertoire.json") -> str:
    """
    找到最新的 QD repertoire 文件。
    - 优先：experiments/qd_results/qd_repertoire*.json 中修改时间最新者
    - 回退：default_path（即使不存在也返回，便于后续提示）
    """
    base = Path("experiments") / "qd_results"
    if not base.exists():
        return default_path
    candidates = list(base.glob("qd_repertoire*.json"))
    if not candidates:
        return default_path
    candidates.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return candidates[0].as_posix()

def toggle_qd_config(enable_qd: bool = None):
    """切换QD配置"""

    config_file = Path("run_pf.py")

    if not config_file.exists():
        print("❌ 找不到配置文件: run_pf.py")
        return False

    # 读取配置文件
    with open(config_file, 'r', encoding='utf-8') as f:
        content = f.read()

    # 如果没有指定enable_qd，则询问用户
    if enable_qd is None:
        print("🔧 当前QD配置状态检查...")
        if '"enable_qd_online": True' in content:
            current_state = "启用"
        elif '"enable_qd_online": False' in content:
            current_state = "禁用"
        else:
            current_state = "未找到"

        print(f"当前QD状态: {current_state}")

        response = input("是否启用QD优化? (y=启用/n=禁用): ").strip().lower()
        enable_qd = response in ['y', 'yes', 'true', '1']

    # 修改配置
    if enable_qd:
        # 启用QD优化
        content = content.replace('"enable_qd_online": False', '"enable_qd_online": True')
        content = content.replace('"enable_state_cache": False', '"enable_state_cache": True')
        # 自动指向最新 repertoire（避免"训练了但在线还在用旧文件/不存在文件"）
        latest_rep = _find_latest_qd_repertoire()
        if '"qd_repertoire_path":' in content:
            # 直接替换整行（尽量稳健：按 key 替换，不依赖具体路径字符串）
            new_lines = []
            for line in content.splitlines():
                if '"qd_repertoire_path":' in line:
                    prefix = line.split('"qd_repertoire_path":')[0]
                    new_lines.append(f'{prefix}"qd_repertoire_path": "{latest_rep}",')
                else:
                    new_lines.append(line)
            content = "\n".join(new_lines)
        # 🆕 不强制修改输出目录，保留用户手动设置的目录名（如 round2）
        new_output_dir = None  # 不修改输出目录
        status = "✅ 已启用QD优化"
    else:
        # 禁用QD优化
        content = content.replace('"enable_qd_online": True', '"enable_qd_online": False')
        content = content.replace('"enable_state_cache": True', '"enable_state_cache": False')
        new_output_dir = "results_baseline"
        status = "✅ 已禁用QD优化"

    # 🆕 更新输出目录（只在禁用QD时修改，启用时保留原设置）
    if new_output_dir and 'output_dir' in content:
        # 使用正则表达式精确匹配 output_dir 的值，避免误替换
        # 匹配 "output_dir": "任意字符串"
        pattern = r'"output_dir":\s*"[^"]*"'
        replacement = f'"output_dir": "{new_output_dir}"'
        content = re.sub(pattern, replacement, content)

    # 保存修改
    with open(config_file, 'w', encoding='utf-8') as f:
        f.write(content)

    print(status)
    if new_output_dir:
        print(f"输出目录: {new_output_dir}")
    else:
        print("输出目录: 保持不变（保留原设置）")
    if enable_qd:
        print(f"QD repertoire: { _find_latest_qd_repertoire() }")
    print(f"配置文件已更新: {config_file}")

    return True

def show_current_config():
    """显示当前配置"""

    config_file = Path("run_pf.py")

    if not config_file.exists():
        print("❌ 找不到配置文件: run_pf.py")
        return

    with open(config_file, 'r', encoding='utf-8') as f:
        content = f.read()

    print("🔍 当前配置状态:")
    print("-" * 30)

    # 检查各个配置项
    configs = [
        ("enable_merged_execution", "合并LLM调用"),
        ("compress_prompt", "Prompt压缩"),
        ("enable_state_cache", "状态缓存"),
        ("enable_qd_online", "QD在线优化"),
        ("enable_state_transition_graph", "状态转移图")
    ]

    for key, desc in configs:
        if f'"{key}": True' in content:
            status = "✅ 启用"
        elif f'"{key}": False' in content:
            status = "❌ 禁用"
        else:
            status = "⚪ 未设置"

        print(f"{desc}: {status}")

    # 输出目录
    if '"output_dir":' in content:
        for line in content.split('\n'):
            if '"output_dir":' in line:
                print(f"输出目录: {line.strip()}")
                break

def main():
    """主函数"""

    if len(sys.argv) > 1:
        if sys.argv[1].lower() in ['enable', 'on', 'true', '1']:
            toggle_qd_config(enable_qd=True)
        elif sys.argv[1].lower() in ['disable', 'off', 'false', '0']:
            toggle_qd_config(enable_qd=False)
        elif sys.argv[1].lower() in ['status', 'show', 'check']:
            show_current_config()
        else:
            print("❌ 无效参数")
            print("用法:")
            print("  python toggle_qd_config.py enable   # 启用QD")
            print("  python toggle_qd_config.py disable  # 禁用QD")
            print("  python toggle_qd_config.py status   # 查看配置")
    else:
        # 交互模式
        show_current_config()
        toggle_qd_config()

if __name__ == "__main__":
    main()
