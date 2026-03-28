"""
云端执行器 - 支持 OpenAI API
"""
from typing import Any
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


class CloudExecutor(BaseExecutor):
    """云端执行器 - 支持真实 OpenAI API 和模拟模式"""
    
    def __init__(self, config=None, model: str = None):
        """
        初始化云端执行器
        
        Args:
            config: 配置对象，可以是:
                - 带有 openai_api_key 等属性的配置对象
                - 简单的 dict（例如 TDW 场景中的 pf_config）
            model: 模型名称，默认从配置或环境变量推断
        """
        self.config = config or default_config

        # 🆕 兼容 dict / 对象两种配置形式
        if isinstance(self.config, dict):
            # 优先从配置字典读取，其次从环境变量读取
            self.api_key = self.config.get("openai_api_key") or os.getenv("OPENAI_API_KEY")
            self.api_base = self.config.get("openai_api_base") or os.getenv("OPENAI_API_BASE", None)

            # 模型优先级：传入的 model 参数 > config["lm_id"] > config["openai_model"] > 环境变量 OPENAI_MODEL > 默认值
            if model is not None:
                self.model = model
            else:
                self.model = (
                    self.config.get("lm_id")
                    or self.config.get("openai_model")
                    or os.getenv("OPENAI_MODEL")
                    or "gpt-3.5-turbo"
                )
        else:
            # 原有对象配置路径
            self.api_key = self.config.openai_api_key
            self.api_base = getattr(self.config, 'openai_api_base', None)
            # 模型优先级：传入的 model 参数 > config.openai_model > 环境变量 OPENAI_MODEL > 默认值
            if model is not None:
                self.model = model
            else:
                self.model = (
                    getattr(self.config, 'openai_model', None)
                    or os.getenv("OPENAI_MODEL")
                    or "gpt-3.5-turbo"
                )
        
        logger.info(f"🤖 CloudExecutor 使用模型: {self.model}")
        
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
    
    def execute(self, subtask: Subtask) -> Any:
        """执行子任务（带重试机制）"""
        logger.info(f"云端执行子任务: {subtask.name}")
        
        # 如果没有配置 API，使用模拟模式
        if not self.client:
            return self._mock_execute(subtask)
        
        # 🆕 带重试的真实 API 调用
        last_exception = None
        for attempt in range(self.max_retries):
            try:
                if attempt > 0:
                    logger.info(f"🔄 重试 API 调用 ({attempt}/{self.max_retries}): {subtask.name}")
                else:
                    logger.info(f"调用 OpenAI API: {subtask.description[:50]}...")

                # 部分 OpenAI 兼容端使用 max_completion_tokens；而旧接口/旧 SDK 使用 max_tokens。
                # 为保证兼容性：优先传 max_completion_tokens，若不支持则回退到 max_tokens。
                max_out = 500
                if isinstance(self.config, dict):
                    cfg_max = self.config.get("max_completion_tokens") or self.config.get("max_tokens")
                    if isinstance(cfg_max, int):
                        max_out = cfg_max
                max_out = max(1, int(max_out))

                base_kwargs = dict(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": "你是一个智能助手。"},
                        {"role": "user", "content": subtask.description},
                    ],
                    temperature=0.7,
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

                result = {
                    "status": "success",
                    "subtask_name": subtask.name,
                    "execution_mode": "cloud_openai",
                    "result": response.choices[0].message.content,
                    "model": response.model,
                    "usage": {
                        "prompt_tokens": response.usage.prompt_tokens,
                        "completion_tokens": response.usage.completion_tokens,
                        "total_tokens": response.usage.total_tokens,
                    }
                }

                subtask.result = result
                if attempt > 0:
                    logger.info(f"✅ 重试成功 ({attempt}/{self.max_retries})")
                logger.info(
                    f"OpenAI API 调用成功，使用 {response.usage.total_tokens} tokens "
                    f"(prompt: {response.usage.prompt_tokens}, completion: {response.usage.completion_tokens})"
                )
                return result

            except RateLimitError as e:
                # 🆕 处理速率限制错误（429）
                last_exception = e
                error_code = getattr(e, 'status_code', None) or getattr(e.response, 'status_code', None) if hasattr(e, 'response') else None

                # 一些 OpenAI 兼容服务会错误地用 429 返回参数非法（例如 max_completion_tokens=0）。
                # 这种情况重试无意义，应立即停止并抛到外层降级逻辑。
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
                # 🆕 处理其他异常（包括网络错误）
                last_exception = e
                error_msg = f"OpenAI API 调用失败: {str(e)}"

                # 检查是否是网络错误（可以重试）
                error_str = str(e).lower()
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
                    logger.error(error_msg)
                    break

        # 🆕 所有重试都失败，降级到模拟模式
        error_msg = f"OpenAI API 调用失败（已重试 {self.max_retries} 次）: {str(last_exception) if last_exception else '未知错误'}"
        logger.error(error_msg)
        subtask.error = error_msg

        logger.warning("降级到模拟模式")
        return self._mock_execute(subtask)
    
    def _mock_execute(self, subtask: Subtask) -> Any:
        """模拟执行（当未配置 API Key 或 API 调用失败时）"""
        logger.info(f"使用模拟模式执行: {subtask.name}")
        
        result = {
            "status": "success",
            "subtask_name": subtask.name,
            "execution_mode": "cloud_mock",
            "result": f"[模拟] 云端大模型处理结果: {subtask.description}",
            "note": "这是模拟结果，请配置 OPENAI_API_KEY 以使用真实 API"
        }
        
        subtask.result = result
        logger.info(f"子任务 '{subtask.name}' 模拟执行完成")
        return result