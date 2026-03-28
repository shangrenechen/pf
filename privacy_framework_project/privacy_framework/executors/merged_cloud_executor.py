"""
合并云端执行器 - 将多个子任务合并为一次LLM调用

优化方案：将4个子任务（状态分析、目标识别、策略规划、动作生成）合并为一次LLM调用，
要求模型一次性输出4个字段的JSON，减少API调用次数和token消耗。
"""
from typing import Any, List, Dict
import json
import os
import time
from .base_executor import BaseExecutor
from ..models.subtask import Subtask
from ..utils.logger import default_logger as logger
from ..utils.config import default_config

try:
    from openai import OpenAI
    from openai import RateLimitError, APIError
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False
    RateLimitError = None
    APIError = None
    logger.warning("OpenAI 未安装，将使用模拟模式。安装: pip install openai")


class MergedCloudExecutor(BaseExecutor):
    """
    合并云端执行器
    
    将多个子任务合并为一次LLM调用，要求模型输出包含多个字段的JSON。
    这样可以减少API调用次数，同时降低token消耗（因为共享prompt前缀）。
    """
    
    def __init__(self, config=None, model: str = None):
        """
        初始化合并云端执行器
        
        Args:
            config: 配置对象（dict或配置对象）
            model: 模型名称
        """
        self.config = config or default_config
        
        # 兼容 dict / 对象两种配置形式
        if isinstance(self.config, dict):
            self.api_key = self.config.get("openai_api_key") or os.getenv("OPENAI_API_KEY")
            self.api_base = self.config.get("openai_api_base") or os.getenv("OPENAI_API_BASE", None)
            if model is not None:
                self.model = model
            else:
                self.model = (
                    self.config.get("lm_id")
                    or self.config.get("openai_model")
                    or os.getenv("OPENAI_MODEL")
                    or "gpt-4"
                )
        else:
            self.api_key = self.config.openai_api_key
            self.api_base = getattr(self.config, 'openai_api_base', None)
            if model is not None:
                self.model = model
            else:
                self.model = (
                    getattr(self.config, 'openai_model', None)
                    or os.getenv("OPENAI_MODEL")
                    or "gpt-4"
                )
        
        logger.info(f"🤖 MergedCloudExecutor 使用模型: {self.model}")
        
        # 🆕 重试配置
        self.max_retries = 5  # 最大重试次数
        self.base_wait_time = 1  # 基础等待时间（秒）
        self.max_wait_time = 60  # 最大等待时间（秒）
        
        # 初始化 OpenAI 客户端
        if OPENAI_AVAILABLE and self.api_key:
            try:
                client_kwargs = {"api_key": self.api_key}
                if self.api_base:
                    client_kwargs["base_url"] = self.api_base
                
                self.client = OpenAI(**client_kwargs)
                logger.info(f"OpenAI 客户端初始化成功 (base_url: {self.api_base or 'default'})")
            except Exception as e:
                logger.error(f"OpenAI 客户端初始化失败: {e}")
                self.client = None
        else:
            self.client = None
            if not OPENAI_AVAILABLE:
                logger.warning("OpenAI 库未安装，使用模拟模式")
            elif not self.api_key:
                logger.warning("未配置 OPENAI_API_KEY，使用模拟模式")
    
    def execute_merged(self, subtasks: List[Subtask], task_description: str) -> Dict[str, Any]:
        """
        合并执行多个子任务
        
        Args:
            subtasks: 子任务列表（通常为4个：状态分析、目标识别、策略规划、动作生成）
            task_description: 主任务描述（包含状态、动作选项等）
        
        Returns:
            包含所有子任务结果的字典
        """
        if not subtasks:
            logger.warning("没有子任务需要执行")
            return {}
        
        # 如果没有配置 API，使用模拟模式
        if not self.client:
            return self._mock_execute_merged(subtasks)
        
        # 构建合并的prompt
        merged_prompt = self._build_merged_prompt(subtasks, task_description)
        
        # 🆕 带重试的真实 API 调用
        last_exception = None
        for attempt in range(self.max_retries):
            try:
                if attempt > 0:
                    logger.info(f"🔄 重试合并执行 ({attempt}/{self.max_retries}): {len(subtasks)} 个子任务")
                else:
                    logger.info(f"🚀 合并执行 {len(subtasks)} 个子任务，一次LLM调用")
                
                # 兼容不同服务端的 token 参数名：优先 max_completion_tokens，不支持则回退 max_tokens
                max_out = 1500
                if isinstance(self.config, dict):
                    cfg_max = self.config.get("max_completion_tokens") or self.config.get("max_tokens")
                    if isinstance(cfg_max, int):
                        max_out = cfg_max
                max_out = max(1, int(max_out))

                base_kwargs = dict(
                    model=self.model,
                    messages=[
                        {
                            "role": "system",
                            "content": "你是一个智能任务规划助手。请严格按照JSON格式输出，不要添加任何解释性文字。"
                        },
                        {"role": "user", "content": merged_prompt},
                    ],
                    temperature=0.7,
                    response_format={"type": "json_object"},
                )
                try:
                    response = self.client.chat.completions.create(
                        **base_kwargs,
                        max_completion_tokens=max_out,
                    )
                except TypeError:
                    response = self.client.chat.completions.create(
                        **base_kwargs,
                        max_tokens=max_out,
                    )
                
                # 解析JSON响应
                raw_result = response.choices[0].message.content
                try:
                    result_json = json.loads(raw_result)
                except json.JSONDecodeError as e:
                    logger.error(f"JSON解析失败: {e}")
                    logger.debug(f"原始响应: {raw_result[:500]}")
                    # JSON解析错误不重试，直接降级
                    return self._mock_execute_merged(subtasks)
                
                # 将JSON结果分配给各个子任务
                results = {}
                total_tokens = response.usage.total_tokens
                
                # 预期的字段名映射
                field_mapping = {
                    "状态分析": ["state_analysis", "state", "current_state"],
                    "目标识别": ["goal_identification", "goal", "targets"],
                    "策略规划": ["strategy", "strategy_planning", "plan"],
                    "动作序列生成": ["actions", "action_sequence", "action_generation"]
                }
                
                for subtask in subtasks:
                    subtask_name = subtask.name
                    field_found = False
                    
                    # 尝试匹配字段
                    for field_key, possible_names in field_mapping.items():
                        if field_key in subtask_name or any(name in subtask_name for name in ["状态", "目标", "策略", "动作"]):
                            for name in possible_names:
                                if name in result_json:
                                    # 找到匹配的字段
                                    field_value = result_json[name]
                                    results[subtask.subtask_id] = {
                                        "status": "success",
                                        "subtask_name": subtask_name,
                                        "execution_mode": "cloud_merged",
                                        "result": field_value if isinstance(field_value, str) else json.dumps(field_value, ensure_ascii=False),
                                        "field_name": name,
                                        "tokens": total_tokens // len(subtasks)  # 平均分配token
                                    }
                                    subtask.result = results[subtask.subtask_id]
                                    field_found = True
                                    break
                            if field_found:
                                break
                    
                    # 如果没有找到匹配字段，使用默认值
                    if not field_found:
                        # 尝试使用子任务索引
                        idx = subtasks.index(subtask)
                        default_field_names = ["state_analysis", "goal_identification", "strategy", "actions"]
                        if idx < len(default_field_names) and default_field_names[idx] in result_json:
                            field_value = result_json[default_field_names[idx]]
                            results[subtask.subtask_id] = {
                                "status": "success",
                                "subtask_name": subtask_name,
                                "execution_mode": "cloud_merged",
                                "result": field_value if isinstance(field_value, str) else json.dumps(field_value, ensure_ascii=False),
                                "field_name": default_field_names[idx],
                                "tokens": total_tokens // len(subtasks)
                            }
                            subtask.result = results[subtask.subtask_id]
                        else:
                            # 使用整个JSON作为结果
                            results[subtask.subtask_id] = {
                                "status": "success",
                                "subtask_name": subtask_name,
                                "execution_mode": "cloud_merged",
                                "result": raw_result,
                                "tokens": total_tokens // len(subtasks)
                            }
                            subtask.result = results[subtask.subtask_id]
                
                if attempt > 0:
                    logger.info(f"✅ 重试成功 ({attempt}/{self.max_retries})")
                logger.info(
                    f"✅ 合并执行完成，使用 {total_tokens} tokens "
                    f"(prompt: {response.usage.prompt_tokens}, completion: {response.usage.completion_tokens})"
                )
                
                return {
                    "status": "success",
                    "results": results,
                    "total_tokens": total_tokens,
                    "prompt_tokens": response.usage.prompt_tokens,
                    "completion_tokens": response.usage.completion_tokens,
                    "model": response.model
                }
                
            except RateLimitError as e:
                # 🆕 处理速率限制错误（429）
                last_exception = e
                error_code = getattr(e, 'status_code', None) or getattr(e.response, 'status_code', None) if hasattr(e, 'response') else None

                # 一些 OpenAI 兼容服务会用 429 返回参数非法（例如 max_completion_tokens=0）。
                # 这种情况重试无意义，应立即停止并进入降级逻辑。
                msg = str(e)
                if "Invalid 'max_completion_tokens'" in msg or "max_completion_tokens" in msg and "below minimum" in msg:
                    logger.error(f"❌ 429 但实际为请求参数错误，停止重试: {msg}")
                    break
                
                if error_code == 429:
                    # 尝试从响应头获取 retry-after 时间
                    retry_after = None
                    if hasattr(e, 'response') and hasattr(e.response, 'headers'):
                        retry_after_header = e.response.headers.get('retry-after')
                        if retry_after_header:
                            try:
                                retry_after = int(retry_after_header)
                            except ValueError:
                                pass
                    
                    # 计算等待时间（指数退避 + retry-after）
                    if retry_after:
                        wait_time = min(retry_after, self.max_wait_time)
                        logger.warning(f"⏳ 速率限制（429），等待 {wait_time} 秒后重试（来自 retry-after 头）")
                    else:
                        # 指数退避：1s, 2s, 4s, 8s, 16s...
                        wait_time = min(self.base_wait_time * (2 ** attempt), self.max_wait_time)
                        logger.warning(f"⏳ 速率限制（429），等待 {wait_time} 秒后重试（指数退避）")
                    
                    if attempt < self.max_retries - 1:
                        time.sleep(wait_time)
                        continue
                    else:
                        logger.error(f"❌ 达到最大重试次数 ({self.max_retries})，速率限制仍未解除")
                        break
                else:
                    # 其他类型的 RateLimitError
                    wait_time = min(self.base_wait_time * (2 ** attempt), self.max_wait_time)
                    logger.warning(f"⏳ API 速率限制，等待 {wait_time} 秒后重试")
                    if attempt < self.max_retries - 1:
                        time.sleep(wait_time)
                        continue
                    else:
                        break
                        
            except APIError as e:
                # 🆕 处理其他 API 错误（如 500, 502, 503 等）
                last_exception = e
                error_code = getattr(e, 'status_code', None) or getattr(e.response, 'status_code', None) if hasattr(e, 'response') else None
                
                # 对于服务器错误（5xx），可以重试
                if error_code and 500 <= error_code < 600:
                    wait_time = min(self.base_wait_time * (2 ** attempt), self.max_wait_time)
                    logger.warning(f"⚠️ 服务器错误 ({error_code})，等待 {wait_time} 秒后重试")
                    if attempt < self.max_retries - 1:
                        time.sleep(wait_time)
                        continue
                    else:
                        break
                else:
                    # 其他错误（如 400, 401, 403）不重试
                    logger.error(f"❌ API 错误 ({error_code}): {str(e)}")
                    break
                    
            except Exception as e:
                # 🆕 处理其他异常（包括JSON解析错误）
                last_exception = e
                error_str = str(e).lower()
                
                # JSON解析错误不重试（直接降级）
                if 'json' in error_str and 'decode' in error_str:
                    logger.error(f"❌ JSON解析失败: {str(e)}")
                    break
                
                # 检查是否是网络错误（可以重试）
                if any(keyword in error_str for keyword in ['timeout', 'connection', 'network', 'unreachable']):
                    wait_time = min(self.base_wait_time * (2 ** attempt), self.max_wait_time)
                    logger.warning(f"⚠️ 网络错误，等待 {wait_time} 秒后重试: {str(e)}")
                    if attempt < self.max_retries - 1:
                        time.sleep(wait_time)
                        continue
                    else:
                        break
                else:
                    # 其他错误不重试
                    logger.error(f"❌ 合并执行失败: {str(e)}")
                    break
        
        # 🆕 所有重试都失败，降级到模拟模式
        error_msg = f"合并执行失败（已重试 {self.max_retries} 次）: {str(last_exception) if last_exception else '未知错误'}"
        logger.error(error_msg)
        logger.warning("降级到模拟模式")
        return self._mock_execute_merged(subtasks)
    
    def _build_merged_prompt(self, subtasks: List[Subtask], task_description: str) -> str:
        """
        构建合并的prompt
        
        要求模型一次性输出4个字段的JSON：
        - state_analysis: 状态分析结果
        - goal_identification: 目标识别结果
        - strategy: 策略规划结果
        - actions: 动作序列生成结果
        """
        # 提取子任务描述
        subtask_descriptions = []
        for i, subtask in enumerate(subtasks):
            subtask_descriptions.append(f"{i+1}. {subtask.name}: {subtask.description}")
        
        prompt = f"""请分析以下任务，并一次性输出包含4个字段的JSON结果。

任务描述：
{task_description}

子任务要求：
{chr(10).join(subtask_descriptions)}

请严格按照以下JSON格式输出，不要添加任何解释性文字：
{{
  "state_analysis": "状态分析结果（分析当前环境状态、位置、持有物品等）",
  "goal_identification": "目标识别结果（识别需要完成的目标、剩余任务等）",
  "strategy": "策略规划结果（制定执行策略、优先级等）",
  "actions": "动作序列生成结果（生成具体的下一步动作，如 'go to kitchen' 或 'go grasp apple'）"
}}

注意：
- 所有字段都必须是字符串类型
- actions字段必须输出具体的动作指令，格式如 "go to <room>" 或 "go grasp <object>"
- 不要输出任何JSON之外的内容
"""
        return prompt
    
    def _mock_execute_merged(self, subtasks: List[Subtask]) -> Dict[str, Any]:
        """模拟合并执行"""
        logger.info(f"使用模拟模式合并执行 {len(subtasks)} 个子任务")
        
        results = {}
        for subtask in subtasks:
            results[subtask.subtask_id] = {
                "status": "success",
                "subtask_name": subtask.name,
                "execution_mode": "cloud_merged_mock",
                "result": f"[模拟] 合并执行结果: {subtask.description}",
                "tokens": 0
            }
            subtask.result = results[subtask.subtask_id]
        
        return {
            "status": "success",
            "results": results,
            "total_tokens": 0,
            "note": "这是模拟结果，请配置 OPENAI_API_KEY 以使用真实 API"
        }
    
    def execute(self, subtask: Subtask) -> Any:
        """
        单个子任务执行（兼容接口）
        
        注意：此方法不应该被直接调用，应该使用execute_merged
        """
        logger.warning("MergedCloudExecutor.execute() 被调用，建议使用 execute_merged()")
        # 降级到单个执行
        from .cloud_executor import CloudExecutor
        cloud_executor = CloudExecutor(self.config, self.model)
        return cloud_executor.execute(subtask)

