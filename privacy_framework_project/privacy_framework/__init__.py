"""任务混合拆解反馈框架 (Task Hybrid Decomposition Feedback Framework)

该框架提供:
- 自动任务拆解
- 隐私风险评估
- 动态模型选择(本地/云端)
- 数据脱敏与加密
- 结果聚合
"""

__version__ = "0.1.0"
__author__ = "Privacy Framework Team"

from .core.task_manager import TaskManager
from .core.task_decomposer import TaskDecomposer
from .core.model_selector import ModelSelector
from .executors.local_executor import LocalExecutor
from .executors.cloud_executor import CloudExecutor
from .core.result_aggregator import ResultAggregator

# 导入 integration 模块以支持 StarDojo 集成
# 注意：ALFRED 模块不会自动导入，避免不必要的警告
try:
    from . import integration
except Exception:
    # 静默失败，不影响核心功能
    pass

__all__ = [
    "TaskManager",
    "TaskDecomposer",
    "ModelSelector",
    "LocalExecutor",
    "CloudExecutor",
    "ResultAggregator",
    "integration",  # 添加 integration 模块
]
