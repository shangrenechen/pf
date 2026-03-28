"""
集成模块 (Integration Modules)

将智能任务处理框架集成到不同的环境中
"""

from .stardojo_task_adapter import StardojoTaskAdapter
from .game_action_executor import GameActionExecutor
from .stardojo_task_manager import StardojoTaskManager
from .evaluation_bridge import EvaluationBridge

# 🆕 导入增强版任务管理器
try:
    from .enhanced_stardojo_task_manager import EnhancedStardojoTaskManager
    STARDOJO_ALL = [
        "StardojoTaskAdapter",
        "GameActionExecutor",
        "StardojoTaskManager",
        "EvaluationBridge",
        "EnhancedStardojoTaskManager",  # 🆕 增强版管理器
    ]
except ImportError:
    # 如果增强版管理器导入失败，继续使用标准版
    STARDOJO_ALL = [
        "StardojoTaskAdapter",
        "GameActionExecutor",
        "StardojoTaskManager",
        "EvaluationBridge",
    ]

# 🆕 ALFRED集成模块（延迟导入，避免不必要的警告）
# 不在这里导入，只在真正需要时才导入，避免警告信息
# 如果需要使用 ALFRED 功能，请直接导入：
# from privacy_framework.integration.alfred_agent import ALFREDAgent
ALFRED_ALL = []

# 合并所有导出
__all__ = STARDOJO_ALL + ALFRED_ALL

