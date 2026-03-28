"""
本地执行器
"""
from typing import Any
from .base_executor import BaseExecutor
from ..models.subtask import Subtask
from ..utils.logger import default_logger as logger


class LocalExecutor(BaseExecutor):
    def __init__(self):
        self.models = {}
        logger.info("本地执行器初始化完成")
    
    def execute(self, subtask: Subtask) -> Any:
        logger.info(f"本地执行子任务: {subtask.name}")
        try:
            result = {
                "status": "success",
                "subtask_name": subtask.name,
                "execution_mode": "local",
                "result": f"本地模型处理结果: {subtask.description}",
                "usage": {
                    "total_tokens": 0,  # 本地执行不使用 token
                    "prompt_tokens": 0,
                    "completion_tokens": 0
                }
            }
            subtask.result = result
            logger.info(f"子任务 '{subtask.name}' 本地执行完成")
            return result
        except Exception as e:
            error_msg = f"本地执行失败: {str(e)}"
            logger.error(error_msg)
            subtask.error = error_msg
            return {"status": "error", "message": error_msg}
