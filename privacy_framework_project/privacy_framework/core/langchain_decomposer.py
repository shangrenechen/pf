"""
基于 LangChain 的智能任务拆解器
"""
from typing import List
try:
    # LangChain 1.0+ 的新导入路径
    from langchain_openai import ChatOpenAI
    from langchain_core.prompts import ChatPromptTemplate
    from langchain_core.output_parsers import PydanticOutputParser
    LANGCHAIN_AVAILABLE = True
except ImportError:
    try:
        # 兼容旧版本
        from langchain.chat_models import ChatOpenAI
        from langchain.prompts import ChatPromptTemplate
        from langchain.output_parsers import PydanticOutputParser
        LANGCHAIN_AVAILABLE = True
    except ImportError:
        LANGCHAIN_AVAILABLE = False

from pydantic import BaseModel, Field
from ..models.task import Task
from ..models.subtask import Subtask
from ..utils.logger import default_logger as logger
from ..utils.config import default_config


class SubtaskList(BaseModel):
    """子任务列表模型"""
    subtasks: List[dict] = Field(description="子任务列表")


class LangChainDecomposer:
    """基于 LangChain 的任务拆解器"""
    
    def __init__(self, config=None):
        if not LANGCHAIN_AVAILABLE:
            raise ImportError(
                "LangChain 未安装。请运行: pip install langchain langchain-openai"
            )
        
        self.config = config or default_config
        
        # 初始化 LLM
        self.llm = ChatOpenAI(
            model="gpt-3.5-turbo",
            api_key=self.config.openai_api_key,
            temperature=0.3
        )
        
        # 创建输出解析器
        self.parser = PydanticOutputParser(pydantic_object=SubtaskList)
        
        # 创建提示模板
        self.prompt = ChatPromptTemplate.from_messages([
            ("system", "你是一个任务规划专家，擅长将复杂任务拆解为可执行的子任务。"),
            ("user", """
请将以下任务拆解为3-5个子任务：

任务描述：{task_description}
任务类型：{task_type}

要求：
1. 每个子任务应该独立且可执行
2. 子任务之间可以有依赖关系
3. 子任务名称要简洁明确
4. 子任务描述要详细具体

请以JSON格式返回，例如：
{{
  "subtasks": [
    {{"name": "子任务名称", "description": "详细描述"}},
    {{"name": "子任务名称", "description": "详细描述"}}
  ]
}}
""")
        ])
        
        logger.info("LangChain 任务拆解器初始化完成")
    
    def decompose(self, task: Task) -> List[Subtask]:
        """使用 LLM 拆解任务"""
        logger.info(f"使用 LangChain 拆解任务: {task.description}")
        
        try:
            # 构建提示
            prompt_value = self.prompt.format_prompt(
                task_description=task.description,
                task_type=task.task_type.value
            )
            
            # 调用 LLM (LangChain 1.0+ 使用 invoke 方法)
            response = self.llm.invoke(prompt_value.to_messages())
            
            logger.debug(f"LLM 返回内容: {response.content}")
            
            # 解析输出
            import json
            # 尝试直接解析 JSON
            try:
                # 提取 JSON 部分（去除可能的 markdown 代码块）
                content = response.content.strip()
                if "```json" in content:
                    content = content.split("```json")[1].split("```")[0].strip()
                elif "```" in content:
                    content = content.split("```")[1].split("```")[0].strip()
                
                data = json.loads(content)
                subtasks_data = data.get("subtasks", [])
            except json.JSONDecodeError:
                # 如果 JSON 解析失败，尝试使用 Pydantic 解析器
                parsed = self.parser.parse(response.content)
                subtasks_data = parsed.subtasks
            
            # 创建 Subtask 对象
            subtasks = []
            for i, st_dict in enumerate(subtasks_data):
                # 确保 st_dict是字典类型
                if isinstance(st_dict, dict):
                    name = st_dict.get("name", f"子任务{i+1}")
                    description = st_dict.get("description", "")
                else:
                    name = f"子任务{i+1}"
                    description = str(st_dict)
                
                subtask = Subtask(
                    name=name,
                    description=description,
                )
                subtasks.append(subtask)
                logger.debug(f"创建子任务: {name} - {description}")
            
            logger.info(f"LangChain 拆解完成，生成 {len(subtasks)} 个子任务")
            return subtasks
            
        except Exception as e:
            logger.error(f"LangChain 拆解失败: {e}")
            # 降级到规则拆解
            from .task_decomposer import TaskDecomposer
            fallback = TaskDecomposer()
            return fallback.decompose(task)