"""
脱敏云端执行器
"""
from typing import Any
from .cloud_executor import CloudExecutor
from ..models.subtask import Subtask
from ..privacy.data_sanitizer import DataSanitizer
from ..utils.logger import default_logger as logger


class SanitizedCloudExecutor(CloudExecutor):
    def __init__(self, config=None):
        super().__init__(config)
        self.sanitizer = DataSanitizer()
        logger.info("脱敏云端执行器初始化完成")
    
    def execute(self, subtask: Subtask) -> Any:
        logger.info(f"脱敏云端执行子任务: {subtask.name}")
        try:
            original_desc = subtask.description
            sanitized_result = self.sanitizer.sanitize(original_desc)
            
            if sanitized_result["is_sanitized"]:
                logger.warning(f"检测到敏感信息，已脱敏 {len(sanitized_result['replacements'])} 处")
                subtask.description = sanitized_result["sanitized_text"]
            
            result = super().execute(subtask)
            subtask.description = original_desc
            
            if isinstance(result, dict):
                result["execution_mode"] = "sanitized_cloud"
                result["was_sanitized"] = sanitized_result["is_sanitized"]
            
            return result
        except Exception as e:
            error_msg = f"脱敏云端执行失败: {str(e)}"
            logger.error(error_msg)
            subtask.error = error_msg
            return {"status": "error", "message": error_msg}
