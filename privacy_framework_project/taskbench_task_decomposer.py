#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
TaskBench 专用任务拆解器

增强功能：
1. 理解 TaskBench 的工具列表
2. 生成符合 TaskBench 格式的工具调用
3. 支持 resource 和 temporal 两种依赖类型
"""

from typing import List, Dict, Any, Optional
import json
from privacy_framework.core.task_decomposer import TaskDecomposer
from privacy_framework.models.task import Task
from privacy_framework.models.subtask import Subtask
from privacy_framework.executors.cloud_executor import CloudExecutor
from privacy_framework.utils.logger import default_logger as logger


class TaskBenchTaskDecomposer(TaskDecomposer):
    """TaskBench 专用任务拆解器"""
    
    def __init__(
        self,
        tool_list: List[Dict[str, Any]],
        dependency_type: str = "resource",
        **kwargs
    ):
        """
        初始化 TaskBench 拆解器
        
        Args:
            tool_list: TaskBench 工具列表
            dependency_type: 依赖类型 ("resource" 或 "temporal")
            **kwargs: 传递给父类的其他参数
        """
        super().__init__(**kwargs)
        self.tool_list = tool_list
        self.dependency_type = dependency_type
        self.tool_map = {tool["id"]: tool for tool in tool_list}
        
        logger.info(f"✅ TaskBench 拆解器初始化完成")
        logger.info(f"   工具数量: {len(tool_list)}")
        logger.info(f"   依赖类型: {dependency_type}")
    
    def _decompose_with_llm(self, task: Task) -> List[Subtask]:
        """
        使用 LLM 进行任务拆解，并生成符合 TaskBench 格式的工具调用
        """
        logger.info("🔍 使用 LLM 进行 TaskBench 任务拆解")
        
        # 构建工具列表字符串
        tool_string = self._build_tool_string()
        
        # 构建提示词
        if self.dependency_type == "resource":
            prompt = self._build_resource_prompt(task, tool_string)
        else:
            prompt = self._build_temporal_prompt(task, tool_string)
        
        # 创建临时子任务，调用 LLM
        temp_subtask = Subtask(
            name="TaskBench Task Decomposition",
            description=prompt,
            metadata={
                "parent_task_id": task.task_id,
                "role": "decomposer",
            },
        )
        
        cloud = CloudExecutor(config=self.config, model=self.model)
        cloud.execute(temp_subtask)
        
        # 解析 LLM 输出
        raw_result = ""
        execution_mode = None
        if isinstance(temp_subtask.result, dict):
            raw_result = temp_subtask.result.get("result", "") or temp_subtask.result.get("content", "")
            execution_mode = temp_subtask.result.get("execution_mode", "")
            
            # 记录 token 使用
            tokens = temp_subtask.result.get("tokens", 0)
            if tokens > 0:
                if not hasattr(task, 'metadata') or task.metadata is None:
                    task.metadata = {}
                task.metadata["decomposition_tokens"] = tokens
        
        # 🆕 检测模拟模式：如果 execution_mode 是 "cloud_mock"，说明 API 调用失败
        if execution_mode == "cloud_mock":
            logger.error("❌ API 调用失败，降级到模拟模式。无法进行任务拆解。")
            logger.error("   请检查 API 配额和配置，或配置有效的 OPENAI_API_KEY。")
            # 返回空列表，让 adapter 知道这个请求失败了
            return []
        
        if not raw_result:
            logger.warning("⚠️ LLM 拆解结果为空，回退到规则拆解")
            return super()._decompose_with_llm(task)
        
        # 解析 JSON
        try:
            content = self._extract_json(raw_result)
            data = json.loads(content)
        except json.JSONDecodeError as e:
            # 尝试修复截断的 JSON
            logger.warning(f"⚠️ JSON 解析失败，尝试修复: {e}")
            try:
                fixed_content = self._fix_truncated_json(content)
                data = json.loads(fixed_content)
                logger.info("✅ 通过修复截断的 JSON 成功解析")
            except Exception as e2:
                logger.warning(f"⚠️ JSON 修复失败，回退到父类方法: {e2}")
                return super()._decompose_with_llm(task)
        except Exception as e:
            logger.warning(f"⚠️ JSON 解析失败，回退到父类方法: {e}")
            return super()._decompose_with_llm(task)
        
        # 转换为 Subtask 列表
        subtasks_data = data.get("subtasks", [])
        if not isinstance(subtasks_data, list):
            logger.warning("⚠️ subtasks 字段无效，回退到父类方法")
            return super()._decompose_with_llm(task)
        
        # 🆕 检测占位符值：如果所有子任务的名称都是占位符，说明这是模拟模式的响应
        placeholder_names = ["子任务名称", "Subtask Name", "子任务", "Subtask"]
        all_placeholders = all(
            item.get("name", "") in placeholder_names or 
            item.get("description", "").strip() in ["对子任务要做什么的详细说明", "Detailed description of what this step does"]
            for item in subtasks_data if isinstance(item, dict)
        )
        if all_placeholders and len(subtasks_data) > 0:
            logger.error("❌ 检测到占位符值，这可能是模拟模式的响应。返回空结果。")
            return []
        
        subtasks = []
        id_map = {}
        
        for idx, item in enumerate(subtasks_data):
            if not isinstance(item, dict):
                continue
            
            llm_id = item.get("id") or f"s{idx+1}"
            name = item.get("name") or f"Subtask {idx+1}"
            desc = item.get("description") or name
            
            # 🆕 提取工具名称（如果 LLM 提供了）
            tool_name = item.get("tool") or item.get("tool_name")
            if tool_name and tool_name in self.tool_map:
                # 将工具名称添加到元数据中
                metadata = {
                    "parent_task_id": task.task_id,
                    "llm_id": llm_id,
                    "depends_on": item.get("depends_on", []),
                    "tool_name": tool_name,  # 🆕 保存工具名称
                    "arguments": item.get("arguments", []),  # 🆕 保存参数
                }
            else:
                metadata = {
                    "parent_task_id": task.task_id,
                    "llm_id": llm_id,
                    "depends_on": item.get("depends_on", []),
                }
            
            st = Subtask(
                name=name,
                description=desc,
                metadata=metadata,
            )
            subtasks.append(st)
            id_map[llm_id] = st
        
        # 处理依赖关系
        for st in subtasks:
            depends_on = st.metadata.get("depends_on", [])
            if depends_on:
                # 将依赖的 ID 转换为 Subtask 对象引用（如果需要）
                pass  # 依赖关系会在 SubtaskGraph 中处理
        
        logger.info(f"✅ 成功创建 {len(subtasks)} 个子任务")
        return subtasks
    
    def _build_tool_string(self) -> str:
        """构建工具列表字符串"""
        tool_string = "# TASK LIST #:\n"
        for tool in self.tool_list:
            tool_string += json.dumps(tool, ensure_ascii=False) + "\n"
        return tool_string
    
    def _build_resource_prompt(self, task: Task, tool_string: str) -> str:
        """构建 resource 类型的提示词（自适应优化版）"""
        # 估算任务复杂度（基于工具数量）
        estimated_tools = len(task.description.split()) // 3  # 粗略估算
        is_complex_task = estimated_tools >= 6
        
        # 对复杂任务使用简洁的提示词（优化前版本），对简单任务使用详细提示词（优化后版本）
        if is_complex_task:
            # 复杂任务：使用简洁提示词（优化前版本）
            prompt = f"""
# GOAL #: Based on the above tools, I want you generate task steps and task nodes to solve the # USER REQUEST #. 
The format must in a strict JSON format, like: 
{{
  "subtasks": [
    {{
      "id": "s1",
      "name": "Step 1 description",
      "description": "Detailed description of what this step does",
      "tool": "Tool Name from TASK LIST",
      "arguments": ["argument1", "argument2"],
      "depends_on": []
    }}
  ]
}}

# REQUIREMENTS #: 
1. The generated task steps and task nodes can resolve the given user request # USER REQUEST # perfectly. 
   Tool name must be selected from # TASK LIST #;
2. The task steps should strictly aligned with the task nodes, and the number of task steps should be same with the task nodes;
3. The dependencies among task steps should align with the argument dependencies of the task nodes;
4. The tool arguments should be align with the input-type field of # TASK LIST #;
5. Use "<node-j>" (starting from 0) to refer to the output of the j-th node when needed.

{tool_string}

# USER REQUEST #: {task.description}

Now please generate your result in a strict JSON format:
# RESULT #:
"""
        else:
            # 简单任务：使用详细提示词（优化后版本）
            prompt = f"""
# GOAL #: Based on the above tools, I want you generate task steps and task nodes to solve the # USER REQUEST #. 
The format must in a strict JSON format, like: 
{{
  "subtasks": [
    {{
      "id": "s1",
      "name": "Step 1 description",
      "description": "Detailed description of what this step does",
      "tool": "Tool Name from TASK LIST",
      "arguments": ["argument1", "argument2"],
      "depends_on": []
    }}
  ]
}}

# REQUIREMENTS #: 
1. The generated task steps and task nodes can resolve the given user request # USER REQUEST # perfectly. 
   Tool name must be selected from # TASK LIST #;
2. The task steps should strictly aligned with the task nodes, and the number of task steps should be same with the task nodes;
3. The dependencies among task steps should align with the argument dependencies of the task nodes;
4. **IMPORTANT**: The tool arguments should be align with the input-type field of # TASK LIST #. 
   - Extract EXACT parameter values from the user request (file names, URLs, text content, etc.)
   - Use "<node-j>" (starting from 0) to refer to the output of the j-th node when a tool needs input from another tool's output
   - For file names, URLs, or specific values mentioned in the user request, use them EXACTLY as they appear
5. **DEPENDENCY REQUIREMENTS**:
   - If a tool's input depends on another tool's output, you MUST:
     a) Add the source tool's ID to "depends_on" list
     b) Use "<node-j>" in the arguments where j is the index of the source tool (starting from 0)
   - For chain tasks, each step should depend on the previous step
6. **PARAMETER VALUE EXTRACTION**:
   - Extract concrete values from the user request (e.g., file names like "image.jpg", URLs, text content)
   - Do NOT use placeholders like "<input_0>" unless the value is truly unknown
   - If a parameter value is mentioned in the user request, use it EXACTLY as specified

{tool_string}

# USER REQUEST #: {task.description}

Now please generate your result in a strict JSON format:
# RESULT #:
"""
        return prompt
    
    def _build_temporal_prompt(self, task: Task, tool_string: str) -> str:
        """构建 temporal 类型的提示词（自适应优化版）"""
        # 估算任务复杂度
        estimated_tools = len(task.description.split()) // 3
        is_complex_task = estimated_tools >= 6
        
        if is_complex_task:
            # 复杂任务：使用简洁提示词（优化前版本）
            prompt = f"""
# GOAL #: Based on the above tools, I want you generate task steps and task nodes to solve the # USER REQUEST #. 
The format must in a strict JSON format, like: 
{{
  "subtasks": [
    {{
      "id": "s1",
      "name": "Step 1: Call xxx tool",
      "description": "Step 1: Call xxx tool with xxx: 'xxx' and xxx: 'xxx'",
      "tool": "Tool Name from TASK LIST",
      "arguments": [
        {{"name": "parameter name", "value": "parameter value"}}
      ],
      "depends_on": []
    }}
  ]
}}

# REQUIREMENTS #: 
1. The generated task steps and task nodes can resolve the given user request # USER REQUEST # perfectly. 
   Tool name must be selected from # TASK LIST #;
2. The task steps should strictly aligned with the task nodes, and the number of task steps should be same with the task nodes;
3. The task links (task_links) should reflect the temporal dependencies among task nodes, i.e. the order in which the APIs are invoked;
4. Format task steps as "Step x: Call xxx tool with xxx: 'xxx' and xxx: 'xxx'".

{tool_string}

# USER REQUEST #: {task.description}

Now please generate your result in a strict JSON format:
# RESULT #:
"""
        else:
            # 简单任务：使用详细提示词（优化后版本）
            prompt = f"""
# GOAL #: Based on the above tools, I want you generate task steps and task nodes to solve the # USER REQUEST #. 
The format must in a strict JSON format, like: 
{{
  "subtasks": [
    {{
      "id": "s1",
      "name": "Step 1: Call xxx tool",
      "description": "Step 1: Call xxx tool with xxx: 'xxx' and xxx: 'xxx'",
      "tool": "Tool Name from TASK LIST",
      "arguments": [
        {{"name": "parameter name", "value": "parameter value"}}
      ],
      "depends_on": []
    }}
  ]
}}

# REQUIREMENTS #: 
1. The generated task steps and task nodes can resolve the given user request # USER REQUEST # perfectly. 
   Tool name must be selected from # TASK LIST #;
2. The task steps should strictly aligned with the task nodes, and the number of task steps should be same with the task nodes;
3. **IMPORTANT**: The task links (task_links) should reflect the temporal dependencies among task nodes, i.e. the order in which the APIs are invoked.
   - For each subtask, specify ALL dependencies in the "depends_on" field (list of subtask IDs that must complete before this one)
   - For chain tasks, each step should depend on the previous step
4. Format task steps as "Step x: Call xxx tool with xxx: 'xxx' and xxx: 'xxx'".
5. **PARAMETER VALUE EXTRACTION**:
   - Extract EXACT parameter values from the user request
   - For each parameter, provide both "name" and "value" fields
   - Use concrete values (file names, URLs, text content) from the user request, not placeholders
   - If a parameter value is mentioned in the user request, use it EXACTLY as specified

{tool_string}

# USER REQUEST #: {task.description}

Now please generate your result in a strict JSON format:
# RESULT #:
"""
        return prompt
    
    def _extract_json(self, content: str) -> str:
        """从 LLM 输出中提取 JSON"""
        content = content.strip()
        
        # 移除 markdown 代码块
        if "```json" in content:
            parts = content.split("```json")
            if len(parts) > 1:
                content = parts[1].split("```")[0].strip()
        elif "```" in content:
            parts = content.split("```")
            if len(parts) >= 3:
                content = parts[1].strip()
                if content.startswith("json"):
                    content = content[4:].strip()
        
        # 查找 JSON 对象
        if "# RESULT #:" in content:
            content = content.split("# RESULT #:")[-1].strip()
        
        # 查找第一个 { 和最后一个 }
        start_idx = content.find("{")
        end_idx = content.rfind("}")
        
        if start_idx >= 0 and end_idx > start_idx:
            return content[start_idx:end_idx+1]
        
        return content
    
    def _fix_truncated_json(self, content: str) -> str:
        """
        尝试修复截断的 JSON
        
        策略：
        1. 提取所有完整的子任务对象
        2. 重新构建 JSON 结构
        """
        import re
        
        # 查找所有完整的子任务对象 { ... }
        subtask_pattern = r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}'
        matches = re.finditer(subtask_pattern, content)
        
        subtasks = []
        for match in matches:
            try:
                # 验证是否是有效的 JSON 对象
                test_obj = json.loads(match.group())
                # 检查是否包含子任务所需的字段
                if isinstance(test_obj, dict) and ('id' in test_obj or 'name' in test_obj):
                    subtasks.append(match.group())
            except:
                continue
        
        # 如果找到了完整的子任务，重新构建 JSON
        if subtasks:
            subtasks_json = ',\n    '.join(subtasks)
            fixed = f'{{\n  "subtasks": [\n    {subtasks_json}\n  ]\n}}'
            return fixed
        
        # 如果无法提取子任务，尝试补全基本的 JSON 结构
        # 补全缺失的括号
        open_braces = content.count('{')
        close_braces = content.count('}')
        if open_braces > close_braces:
            content += '}' * (open_braces - close_braces)
        
        open_brackets = content.count('[')
        close_brackets = content.count(']')
        if open_brackets > close_brackets:
            content += ']' * (open_brackets - close_brackets)
        
        # 如果最后一个字符串没有闭合，尝试补全
        if content.rstrip().endswith('"') and content.count('"') % 2 != 0:
            # 检查最后一个引号前是否有未闭合的字符串
            last_quote_idx = content.rfind('"')
            if last_quote_idx > 0:
                # 尝试补全
                before_quote = content[:last_quote_idx+1]
                after_quote = content[last_quote_idx+1:]
                # 如果引号后没有闭合，补上
                if not after_quote.strip().startswith(('}', ']', ',')):
                    content = before_quote + '", "description": "..."}' + after_quote
        
        return content

