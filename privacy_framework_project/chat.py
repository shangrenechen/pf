#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
智能任务助手 - 对话式启动脚本
"""
from privacy_framework.core.interactive_manager import InteractiveManager


if __name__ == "__main__":
    print("""
    ╔══════════════════════════════════════════════════════════════╗
    ║                                                              ║
    ║           🤖 智能任务助手 - 交互式对话系统                    ║
    ║                                                              ║
    ║  功能特性:                                                    ║
    ║    ✓ 自然语言对话交互                                         ║
    ║    ✓ 智能判断执行策略                                         ║
    ║    ✓ 本地模型 / GitHub智能体 / 云端模型                      ║
    ║    ✓ 隐私保护与任务拆解                                       ║
    ║                                                              ║
    ╚══════════════════════════════════════════════════════════════╝
    """)
    
    # 启动交互式管理器
    manager = InteractiveManager()
    manager.start_conversation()