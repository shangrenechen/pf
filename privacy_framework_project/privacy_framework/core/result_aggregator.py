"""
结果聚合器
"""
from typing import List, Dict, Any
from ..models.task import Task
from ..models.subtask import Subtask
from ..utils.logger import default_logger as logger


class ResultAggregator:
    def aggregate(self, task: Task, subtasks: List[Subtask]) -> Dict[str, Any]:
        logger.info(f"开始聚合任务 '{task.description}' 的结果")
        subtask_results = []
        success_count = 0
        error_count = 0
        
        for subtask in subtasks:
            if not isinstance(subtask, Subtask):
                logger.warning(f"跳过无效子任务对象: {subtask}")
                continue
            if subtask.result:
                entry = {
                    "name": subtask.name,
                    "result": subtask.result,
                    "execution_mode": subtask.execution_mode.value if subtask.execution_mode else None
                }
                # 🆕 保存metadata（包含路径信息等）
                if subtask.metadata:
                    entry["metadata"] = subtask.metadata
                
                token_usage = None
                if isinstance(subtask.result, dict):
                    usage_info = subtask.result.get("usage")
                    if usage_info and isinstance(usage_info, dict):
                        token_usage = usage_info.get("total_tokens")
                    # 🆕 如果 usage 中没有，尝试从顶层获取（兼容不同的返回格式）
                    if token_usage is None:
                        token_usage = subtask.result.get("total_tokens")
                
                if token_usage is not None:
                    entry["tokens"] = token_usage
                    logger.debug(f"📊 提取 token: {subtask.name} = {token_usage}")
                else:
                    # 本地执行模式没有 token 信息是正常的，只输出 DEBUG 级别日志
                    exec_mode = subtask.execution_mode.value if subtask.execution_mode else 'None'
                    if exec_mode == 'local':
                        logger.debug(f"ℹ️ 子任务 '{subtask.name}' 本地执行，无 token 信息（正常）")
                    else:
                        # 云端执行模式应该有 token 信息，输出警告
                        logger.warning(f"⚠️ 子任务 '{subtask.name}' 没有 token 信息 (execution_mode: {exec_mode})")
                subtask_results.append(entry)
                success_count += 1
            elif subtask.error:
                subtask_results.append({"name": subtask.name, "error": subtask.error})
                error_count += 1
        
        # 🆕 累计所有 token（包括子任务和拆解时的 token）
        total_tokens = 0
        for entry in subtask_results:
            if "tokens" in entry and entry["tokens"]:
                total_tokens += entry["tokens"]
        
        # 🆕 累计拆解时的 token（如果有）
        if hasattr(task, 'metadata') and task.metadata and "decomposition_tokens" in task.metadata:
            decomp_tokens = task.metadata["decomposition_tokens"]
            if decomp_tokens > 0:
                total_tokens += decomp_tokens
                logger.info(f"📊 累计拆解 token: {decomp_tokens}，总 token: {total_tokens}")
        
        aggregated_result = {
            "task_id": task.task_id,
            "task_description": task.description,
            "total_subtasks": len(subtasks),
            "success_count": success_count,
            "error_count": error_count,
            "subtask_results": subtask_results,
            "summary": self._generate_summary(subtask_results),
            "total_tokens": total_tokens  # 🆕 添加总 token 数
        }
        
        logger.info(f"任务结果聚合完成: 总计{len(subtasks)}个子任务, 成功{success_count}个, 失败{error_count}个, 总token: {total_tokens}")
        return aggregated_result
    
    def _generate_summary(self, subtask_results: List[Dict[str, Any]]) -> str:
        if not subtask_results:
            return "没有可用的子任务结果"
        summary_parts = []
        for item in subtask_results:
            if "result" in item:
                summary_parts.append(f"{item['name']}: 执行成功")
            elif "error" in item:
                summary_parts.append(f"{item['name']}: 执行失败")
        return "; ".join(summary_parts)
