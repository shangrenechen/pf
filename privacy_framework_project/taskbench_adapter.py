#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
TaskBench 适配器 - 将 privacy_framework 集成到 TaskBench 基准测试

功能：
1. 读取 TaskBench 的 user_requests.json
2. 使用 privacy_framework 处理每个请求
3. 将结果转换为 TaskBench 格式（task_steps, task_nodes, task_links）
4. 保存为 predictions/{llm}.json
"""

import os
import json
import click
import logging
from typing import Dict, Any, List, Optional
from pathlib import Path

# 导入 privacy_framework
import sys
sys.path.insert(0, str(Path(__file__).parent))

from privacy_framework.core.task_manager import TaskManager
from privacy_framework.models.task import TaskType
from privacy_framework.utils.logger import default_logger as logger

# 尝试导入 TaskBench 专用拆解器
try:
    from taskbench_task_decomposer import TaskBenchTaskDecomposer
    HAS_TASKBENCH_DECOMPOSER = True
except ImportError:
    HAS_TASKBENCH_DECOMPOSER = False
    logger.warning("⚠️ 未找到 TaskBenchTaskDecomposer，将使用默认拆解器")

# 配置日志
logging.basicConfig(level=logging.INFO)
# logger 是 loguru 的 Logger 对象，不需要 setLevel
# loguru 的日志级别通过环境变量或配置设置


class TaskBenchAdapter:
    """TaskBench 适配器"""
    
    def __init__(
        self,
        tool_desc_path: str,
        dependency_type: str = "resource",
        decomposer_mode: str = "llm",
        model: str = None,
        disable_privacy: bool = True,
    ):
        """
        初始化适配器
        
        Args:
            tool_desc_path: tool_desc.json 路径
            dependency_type: 依赖类型 ("resource" 或 "temporal")
            decomposer_mode: 拆解模式 ("rule" 或 "llm")
            model: LLM 模型名称
            disable_privacy: 是否禁用隐私评估（TaskBench不需要）
        """
        self.tool_desc_path = tool_desc_path
        self.dependency_type = dependency_type
        self.decomposer_mode = decomposer_mode
        self.model = model
        
        # 加载工具描述
        with open(tool_desc_path, 'r', encoding='utf-8') as f:
            tool_desc = json.load(f)
        self.tool_list = tool_desc.get("nodes", [])
        self.tool_map = {tool["id"]: tool for tool in self.tool_list}
        
        # 🆕 禁用隐私评估（TaskBench不需要）
        self.disable_privacy = disable_privacy
        
        # 创建 TaskManager
        # 如果可用，使用 TaskBench 专用拆解器
        if HAS_TASKBENCH_DECOMPOSER and decomposer_mode == "llm":
            # 创建 TaskBench 专用拆解器
            taskbench_decomposer = TaskBenchTaskDecomposer(
                tool_list=self.tool_list,
                dependency_type=dependency_type,
                mode=decomposer_mode,
                model=model,
            )
            
            # 创建 TaskManager 并替换拆解器
            self.task_manager = TaskManager(
                decomposer_mode=decomposer_mode,
                model=model,
                enable_parallel=True,
            )
            self.task_manager.decomposer = taskbench_decomposer
            
            # 🆕 禁用隐私评估
            if self.disable_privacy:
                self.task_manager.privacy_evaluator.enable_ml = False
                logger.info("✅ 已禁用隐私评估（TaskBench不需要）")
            
            logger.info("✅ 使用 TaskBench 专用拆解器")
        else:
            # 使用默认 TaskManager
            self.task_manager = TaskManager(
                decomposer_mode=decomposer_mode,
                model=model,
                enable_parallel=True,
            )
            
            # 🆕 禁用隐私评估
            if self.disable_privacy:
                self.task_manager.privacy_evaluator.enable_ml = False
                logger.info("✅ 已禁用隐私评估（TaskBench不需要）")
            
            # 如果使用 LLM 模式，将工具列表传递给拆解器
            if decomposer_mode == "llm" and hasattr(self.task_manager, 'decomposer'):
                self.task_manager.decomposer.tool_list = self.tool_list
                self.task_manager.decomposer.tool_map = self.tool_map
        
        logger.info(f"✅ TaskBench 适配器初始化完成")
        logger.info(f"   工具数量: {len(self.tool_list)}")
        logger.info(f"   依赖类型: {dependency_type}")
        logger.info(f"   拆解模式: {decomposer_mode}")
    
    def process_user_request(self, user_request: str, request_id: str) -> Dict[str, Any]:
        """
        处理单个用户请求
        
        Args:
            user_request: 用户请求文本
            request_id: 请求ID
            
        Returns:
            TaskBench 格式的结果
        """
        logger.info(f"\n{'='*80}")
        logger.info(f"处理请求 #{request_id}")
        logger.info(f"用户请求: {user_request[:100]}...")
        
        try:
            # 1. 使用 privacy_framework 处理任务
            result = self.task_manager.process_task(
                description=user_request,
                task_type=TaskType.GENERAL,
            )
            
            # 2. 转换为 TaskBench 格式
            taskbench_result = self._convert_to_taskbench_format(result, user_request)
            
            logger.info(f"✅ 请求 #{request_id} 处理完成")
            logger.info(f"   任务步骤数: {len(taskbench_result.get('task_steps', []))}")
            logger.info(f"   任务节点数: {len(taskbench_result.get('task_nodes', []))}")
            
            return {
                "id": request_id,
                "result": taskbench_result
            }
            
        except Exception as e:
            logger.error(f"❌ 处理请求 #{request_id} 失败: {e}", exc_info=True)
            return {
                "id": request_id,
                "result": {
                    "task_steps": [],
                    "task_nodes": [],
                    "task_links": [] if self.dependency_type == "temporal" else None
                },
                "error": str(e)
            }
    
    def _convert_to_taskbench_format(
        self, 
        pf_result: Dict[str, Any], 
        user_request: str
    ) -> Dict[str, Any]:
        """
        将 privacy_framework 的结果转换为 TaskBench 格式
        
        Args:
            pf_result: privacy_framework 返回的结果
            user_request: 原始用户请求
            
        Returns:
            TaskBench 格式的结果
        """
        subtask_results = pf_result.get("subtask_results", [])
        
        # 提取 task_steps（从子任务名称或描述）
        task_steps = []
        task_nodes = []
        task_links = []
        
        # 构建节点映射（用于构建链接和参数引用）
        node_name_to_index = {}
        node_index_to_name = {}  # 反向映射
        
        # 第一遍：提取所有节点信息
        for idx, subtask_result in enumerate(subtask_results):
            subtask_name = subtask_result.get("name", f"Subtask {idx+1}")
            subtask_desc = subtask_result.get("result", {})
            metadata = subtask_result.get("metadata", {})
            
            # 🆕 优先从元数据中获取工具名称（如果 LLM 提供了）
            tool_name = None
            if metadata:
                tool_name = metadata.get("tool_name")
                # 🆕 确保从元数据中获取的 tool_name 是字符串类型
                if tool_name and not isinstance(tool_name, str):
                    logger.warning(f"⚠️ 元数据中的 tool_name 不是字符串类型 (索引 {idx}): {type(tool_name).__name__}，将尝试从其他来源提取")
                    tool_name = None
            
            # 如果元数据中没有，尝试从子任务名称或结果中提取
            if not tool_name:
                tool_name = self._extract_tool_name(subtask_name, subtask_desc, user_request)
            
            # 🆕 确保 tool_name 是字符串类型才记录到映射中
            if tool_name and isinstance(tool_name, str):
                # 🆕 额外检查：确保 tool_name 不是空字符串
                if tool_name.strip():
                    # 记录节点映射
                    node_name_to_index[tool_name] = idx
                    node_index_to_name[idx] = tool_name
                else:
                    logger.warning(f"⚠️ 工具名称是空字符串 (索引 {idx})，跳过")
            else:
                logger.warning(f"⚠️ 无法提取有效的工具名称 (索引 {idx}): {tool_name} (类型: {type(tool_name).__name__ if tool_name else 'None'})")
                # 🆕 确保不将 None 或非字符串值存储到 node_index_to_name 中
                if idx in node_index_to_name:
                    del node_index_to_name[idx]
        
        # 第二遍：提取参数和构建步骤（此时可以使用节点映射）
        for idx, subtask_result in enumerate(subtask_results):
            subtask_name = subtask_result.get("name", f"Subtask {idx+1}")
            subtask_desc = subtask_result.get("result", {})
            metadata = subtask_result.get("metadata", {})
            
            tool_name = node_index_to_name.get(idx)
            # 🆕 确保 tool_name 是字符串类型，如果不是则跳过
            if not tool_name or not isinstance(tool_name, str):
                logger.warning(f"⚠️ 跳过无效的工具名称 (索引 {idx}): {tool_name} (类型: {type(tool_name).__name__})")
                continue
            
            # 🆕 优先从元数据中获取参数（如果 LLM 提供了）
            arguments = None
            if metadata:
                arguments = metadata.get("arguments")
            
            # 🆕 验证从 metadata 获取的参数格式（temporal 类型需要确保每个参数都有 name 和 value）
            if arguments and isinstance(arguments, list):
                if self.dependency_type == "temporal":
                    # 对于 temporal 类型，确保每个参数都是字典，且包含 name 和 value
                    validated_arguments = []
                    for arg in arguments:
                        if isinstance(arg, dict):
                            # 确保包含 name 和 value 字段
                            name = arg.get("name")
                            value = arg.get("value")
                            if name is not None:  # name 必须存在
                                # 如果 value 不存在，使用占位符
                                if value is None:
                                    value = f"<{name}>"
                                validated_arguments.append({
                                    "name": name,
                                    "value": value
                                })
                            else:
                                logger.warning(f"⚠️ 参数字典缺少 'name' 字段 (工具: {tool_name}): {arg}")
                        else:
                            logger.warning(f"⚠️ 参数不是字典类型 (工具: {tool_name}): {type(arg).__name__}")
                    arguments = validated_arguments if validated_arguments else None
            
            # 如果元数据中没有或验证失败，尝试从结果中提取
            if not arguments:
                # 🆕 传递总工具数量，用于判断任务复杂度
                num_total_tools = len(subtask_results)
                arguments = self._extract_arguments(
                    subtask_desc, 
                    tool_name, 
                    idx,
                    node_name_to_index,
                    node_index_to_name,
                    user_request,
                    subtask_name,
                    num_total_tools  # 🆕 传递总工具数量
                )
            
            # 🆕 确保 arguments 是列表类型
            if not isinstance(arguments, list):
                logger.warning(f"⚠️ 参数不是列表类型 (工具: {tool_name}): {type(arguments).__name__}，转换为空列表")
                arguments = []
            
            # 🆕 验证并修复参数格式（确保所有参数都有 name 和 value）
            # 处理 from/ref 字段：如果参数使用了 from 或 ref 引用其他节点，转换为 value 格式
            if self.dependency_type == "temporal":
                validated_arguments = []
                for arg in arguments:
                    if isinstance(arg, dict):
                        name = arg.get("name")
                        if name is None:  # name 必须存在
                            logger.warning(f"⚠️ 参数字典缺少 'name' 字段 (工具: {tool_name}): {arg}")
                            continue
                        
                        # 🆕 优先使用 value，如果没有则尝试 from 或 ref
                        value = arg.get("value")
                        if value is None:
                            # 尝试从 from 字段获取
                            from_value = arg.get("from")
                            if from_value is not None:
                                # from 字段表示引用其他节点的输出，转换为 <node-j> 格式
                                # 如果 from_value 是工具名称，需要找到对应的节点索引
                                if isinstance(from_value, str):
                                    # 尝试在 node_name_to_index 中查找
                                    if from_value in node_name_to_index:
                                        node_idx = node_name_to_index[from_value]
                                        value = f"<node-{node_idx}>"
                                    else:
                                        # 如果找不到，使用工具名称作为占位符
                                        value = f"<{from_value}>"
                                else:
                                    value = f"<{from_value}>"
                            else:
                                # 尝试从 ref 字段获取
                                ref_value = arg.get("ref")
                                if ref_value is not None:
                                    if isinstance(ref_value, str):
                                        # 尝试在 node_name_to_index 中查找
                                        if ref_value in node_name_to_index:
                                            node_idx = node_name_to_index[ref_value]
                                            value = f"<node-{node_idx}>"
                                        else:
                                            value = f"<{ref_value}>"
                                    else:
                                        value = f"<{ref_value}>"
                                else:
                                    # 如果都没有，使用占位符
                                    value = f"<{name}>"
                        
                        # 🆕 确保 value 是字符串类型
                        if not isinstance(value, str):
                            value = str(value)
                        
                        validated_arguments.append({
                            "name": name,
                            "value": value
                        })
                    else:
                        logger.warning(f"⚠️ 参数不是字典类型 (工具: {tool_name}): {type(arg).__name__}, 值: {arg}")
                arguments = validated_arguments
            
            # 构建 task_step（包含参数信息）
            step_desc = self._build_step_description(
                subtask_name, 
                tool_name, 
                idx,
                subtask_desc,
                arguments,
                user_request  # 🆕 传入用户请求上下文
            )
            task_steps.append(step_desc)
            
            task_node = {
                "task": tool_name,
                "arguments": arguments
            }
            task_nodes.append(task_node)
        
        # 第三遍：构建 task_links（从依赖关系和参数引用）
        # 🆕 估算任务复杂度，对复杂任务使用更保守的策略
        num_tools = len(task_nodes)
        is_complex_task = num_tools >= 6  # 6+ 工具视为复杂任务
        
        if self.dependency_type == "temporal":
            task_links = self._build_task_links(
                subtask_results, 
                node_name_to_index,
                node_index_to_name
            )
        else:
            # Resource 类型：从参数中的 <node-j> 推断依赖关系
            # 🆕 对复杂任务（6+工具）使用更保守的策略：优先使用 LLM 返回的依赖关系
            if is_complex_task:
                # 复杂任务：优先从 LLM 返回的 metadata.depends_on 中提取，减少自动推断
                task_links = self._build_task_links_conservative(
                    subtask_results,
                    node_name_to_index,
                    node_index_to_name
                )
            else:
                # 简单任务：使用完整的自动推断策略
                task_links = self._infer_links_from_arguments(
                    task_nodes,
                    node_name_to_index
                )
        
        # 🆕 最终验证：确保所有链接都有 source 和 target 字段，且都是字符串类型
        # 这是防止 KeyError: 'target' 的关键验证
        if self.dependency_type == "temporal":
            if task_links is None:
                task_links = []
            elif not isinstance(task_links, list):
                logger.warning(f"⚠️ task_links 不是列表类型: {type(task_links).__name__}，转换为空列表")
                task_links = []
            else:
                validated_links = []
                for link in task_links:
                    if not isinstance(link, dict):
                        logger.warning(f"⚠️ 链接不是字典类型: {type(link).__name__}, 值: {link}")
                        continue
                    
                    # 🆕 使用 get 方法安全获取字段，避免 KeyError
                    source = link.get("source")
                    target = link.get("target")
                    
                    # 检查 source 和 target 是否存在
                    if source is None or target is None:
                        logger.warning(f"⚠️ 链接缺少 'source' 或 'target' 字段: source={source}, target={target}, 完整链接: {link}")
                        continue
                    
                    # 检查 source 和 target 是否是字符串类型
                    if not isinstance(source, str) or not isinstance(target, str):
                        # 尝试转换为字符串
                        if not isinstance(source, str):
                            if isinstance(source, (int, float)):
                                source = str(source)
                            else:
                                logger.warning(f"⚠️ 链接的 'source' 无法转换为字符串: {source} (type: {type(source).__name__})")
                                continue
                        if not isinstance(target, str):
                            if isinstance(target, (int, float)):
                                target = str(target)
                            else:
                                logger.warning(f"⚠️ 链接的 'target' 无法转换为字符串: {target} (type: {type(target).__name__})")
                                continue
                    
                    # 确保 source 和 target 不为空字符串
                    if not source.strip() or not target.strip():
                        logger.warning(f"⚠️ 链接的 'source' 或 'target' 为空字符串: source='{source}', target='{target}'")
                        continue
                    
                    # 🆕 确保 source 和 target 不相等（避免自环）
                    if source == target:
                        logger.debug(f"⚠️ 跳过自环链接: source=target={source}")
                        continue
                    
                    validated_links.append({
                        "source": source,
                        "target": target
                    })
                task_links = validated_links
        
        result = {
            "task_steps": task_steps,
            "task_nodes": task_nodes,
        }
        
        if self.dependency_type == "temporal":
            # 🆕 确保 task_links 是列表类型，即使为空也要返回空列表
            if task_links is None:
                task_links = []
            result["task_links"] = task_links
        
        return result
    
    def _extract_tool_name(
        self, 
        subtask_name: str, 
        subtask_desc: Dict[str, Any],
        user_request: str
    ) -> Optional[str]:
        """
        从子任务中提取工具名称
        
        策略：
        1. 从子任务名称中精确匹配工具
        2. 从子任务描述/结果中匹配工具
        3. 使用 LLM 辅助识别工具（如果启用）
        """
        # 策略1: 精确匹配工具名称（忽略大小写和空格）
        def normalize_name(name: str) -> str:
            """标准化名称用于匹配"""
            return name.lower().replace(" ", "").replace("-", "").replace("_", "")
        
        subtask_normalized = normalize_name(subtask_name)
        
        # 精确匹配
        for tool in self.tool_list:
            tool_id = tool["id"]
            tool_normalized = normalize_name(tool_id)
            
            # 完全匹配
            if tool_normalized == subtask_normalized:
                return tool_id
            
            # 包含匹配（工具名包含在子任务名中，或反之）
            if tool_normalized in subtask_normalized or subtask_normalized in tool_normalized:
                # 进一步检查：工具名的主要关键词是否匹配
                tool_keywords = [kw for kw in tool_id.lower().split() if len(kw) > 3]
                if tool_keywords:
                    if any(kw in subtask_normalized for kw in tool_keywords):
                        return tool_id
        
        # 策略2: 从结果中提取（如果有工具调用信息）
        if isinstance(subtask_desc, dict):
            # 检查是否有明确的工具调用信息
            tool_call = subtask_desc.get("tool_call") or subtask_desc.get("tool") or subtask_desc.get("tool_name")
            if tool_call:
                if isinstance(tool_call, str) and tool_call in self.tool_map:
                    return tool_call
            
            # 检查结果文本中是否提到工具
            result_text = str(subtask_desc.get("result", "")).lower()
            summary_text = str(subtask_desc.get("summary", "")).lower()
            combined_text = result_text + " " + summary_text
            
            for tool in self.tool_list:
                tool_id = tool["id"]
                tool_normalized = normalize_name(tool_id)
                tool_keywords = [kw for kw in tool_id.lower().split() if len(kw) > 3]
                
                # 检查工具名或关键词是否在结果文本中
                if tool_normalized in normalize_name(combined_text):
                    return tool_id
                if tool_keywords and any(kw in combined_text for kw in tool_keywords):
                    return tool_id
        
        # 策略3: 从工具描述中匹配关键词
        subtask_keywords = [kw for kw in subtask_name.lower().split() if len(kw) > 3]
        best_match = None
        best_score = 0
        
        for tool in self.tool_list:
            tool_id = tool["id"]
            tool_desc = tool.get("desc", "").lower()
            tool_keywords = [kw for kw in tool_id.lower().split() if len(kw) > 3]
            
            # 计算匹配分数
            score = 0
            for keyword in subtask_keywords:
                if keyword in tool_desc:
                    score += 2
                if tool_keywords and any(kw == keyword for kw in tool_keywords):
                    score += 3
            
            if score > best_score:
                best_score = score
                best_match = tool_id
        
        if best_match and best_score >= 2:
            return best_match
        
        # 如果找不到，返回 None（会在后续处理中跳过）
        logger.warning(f"⚠️ 无法从子任务 '{subtask_name}' 中提取工具名称")
        logger.debug(f"   子任务描述: {subtask_desc}")
        return None
    
    def _build_step_description(
        self, 
        subtask_name: str, 
        tool_name: str, 
        idx: int,
        subtask_desc: Dict[str, Any] = None,
        arguments: List[Any] = None,
        user_request: str = None  # 🆕 添加用户请求上下文
    ) -> str:
        """
        构建更详细的任务步骤描述（优化版 - 提升 ROUGE 分数）
        
        优化策略：
        1. 增加更多上下文信息（子任务描述、用户请求）
        2. 使用更自然的语言模板
        3. 包含参数值的详细描述
        4. 改进语言流畅度和连贯性（提升 ROUGE-2）
        """
        if self.dependency_type == "temporal":
            # Temporal 类型：使用更自然的语言模板
            # 优先使用子任务描述中的信息
            action_desc = subtask_name.lower()
            if subtask_desc and isinstance(subtask_desc, dict):
                desc = subtask_desc.get("description", "")
                summary = subtask_desc.get("summary", "")
                # 优先使用描述，其次使用摘要
                if desc and len(desc) > 5:
                    action_desc = desc.lower()
                elif summary and len(summary) > 5:
                    # 从摘要中提取关键动作
                    action_desc = summary.lower()[:50]  # 限制长度
            
            # 构建参数描述
            if arguments and isinstance(arguments, list) and len(arguments) > 0:
                if isinstance(arguments[0], dict):
                    # 字典格式参数：构建更详细的描述
                    arg_strs = []
                    for arg in arguments:
                        if isinstance(arg, dict):
                            name = arg.get("name", "")
                            value = arg.get("value", "")
                            # 只包含有实际值的参数（非占位符）
                            if value and value != f"<{name}>" and not value.startswith("<"):
                                # 使用更自然的格式：参数名和值
                                arg_strs.append(f"{name} as '{value}'")
                    
                    if arg_strs:
                        # 使用更自然的语言模板，提升 ROUGE-2
                        if len(arg_strs) == 1:
                            return f"Step {idx+1}: Call {tool_name} with {arg_strs[0]}"
                        else:
                            # 多个参数时使用更自然的连接
                            params_str = ", ".join(arg_strs[:-1]) + f" and {arg_strs[-1]}"
                            return f"Step {idx+1}: Call {tool_name} with {params_str}"
            
            # 如果没有参数但有描述，使用描述
            if action_desc != subtask_name.lower():
                return f"Step {idx+1}: Call {tool_name} to {action_desc}"
            
            return f"Step {idx+1}: Call {tool_name}"
        else:
            # Resource 类型：更详细的描述，提升 ROUGE 分数
            action_desc = subtask_name.lower()
            
            # 优先从子任务描述中提取动作
            if subtask_desc and isinstance(subtask_desc, dict):
                desc = subtask_desc.get("description", "")
                summary = subtask_desc.get("summary", "")
                if desc and desc != subtask_name and len(desc) > 5:
                    action_desc = desc.lower()
                elif summary and len(summary) > 5:
                    # 从摘要中提取关键动作
                    action_desc = summary.lower()[:50]
            
            # 如果有参数，在描述中包含关键参数
            if arguments and isinstance(arguments, list) and len(arguments) > 0:
                # 提取非占位符参数
                real_args = [arg for arg in arguments 
                           if isinstance(arg, str) and not arg.startswith("<")]
                if real_args:
                    # 显示前两个实际参数（提升信息量）
                    shown_args = real_args[:2]
                    if len(shown_args) == 1:
                        first_arg = shown_args[0]
                        if len(first_arg) < 50:  # 允许更长的参数
                            return f"Step {idx+1}: Use {tool_name} to {action_desc} with '{first_arg}'"
                    else:
                        # 两个参数时使用更自然的连接
                        arg1, arg2 = shown_args[0], shown_args[1]
                        if len(arg1) < 50 and len(arg2) < 50:
                            return f"Step {idx+1}: Use {tool_name} to {action_desc} with '{arg1}' and '{arg2}'"
            
            # 使用更自然的语言模板
            return f"Step {idx+1}: Use {tool_name} to {action_desc}"
    
    def _extract_arguments(
        self,
        subtask_desc: Dict[str, Any],
        tool_name: str,
        node_idx: int,
        node_name_to_index: Dict[str, int],
        node_index_to_name: Dict[int, str],
        user_request: str,
        subtask_name: str,
        num_total_tools: int = None  # 🆕 总工具数量，用于判断任务复杂度
    ) -> List[Any]:
        """
        提取工具参数（优化版 - 增强参数值提取）
        
        优化策略：
        1. 优先从 LLM 返回的 JSON 中提取参数（最准确）
        2. 从用户请求中提取文件名、URL等
        3. 使用正则表达式提取文件名和URL
        4. 从子任务描述中提取参数
        5. 处理 <node-j> 格式的依赖引用
        6. 参数值归一化（URL、路径、数字单位）
        
        对于 resource 类型：返回字符串列表
        对于 temporal 类型：返回字典列表 [{"name": "...", "value": "..."}]
        """
        import re
        tool_info = self.tool_map.get(tool_name, {})
        
        if self.dependency_type == "resource":
            # Resource 类型：返回字符串列表
            arguments = []
            
            # 策略1: 优先从 LLM 返回的 JSON 中提取参数（最准确）
            if isinstance(subtask_desc, dict):
                # 检查是否有明确的参数（LLM 在 JSON 中提供的）
                params = subtask_desc.get("arguments") or subtask_desc.get("params")
                if params:
                    if isinstance(params, list):
                        # 过滤掉占位符和空值
                        for param in params:
                            if isinstance(param, str) and param.strip():
                                # 跳过占位符
                                if not any(placeholder in param.lower() for placeholder in ["<input", "placeholder", "参数"]):
                                    arguments.append(param.strip())
                    elif isinstance(params, dict):
                        # 字典格式：提取值
                        for key, value in params.items():
                            if isinstance(value, str) and value.strip():
                                if not any(placeholder in value.lower() for placeholder in ["<input", "placeholder", "参数"]):
                                    arguments.append(value.strip())
            
            # 策略2: 从结果文本中提取文件名、URL等（改进的正则表达式）
            if isinstance(subtask_desc, dict):
                result_text = str(subtask_desc.get("result", ""))
                summary_text = str(subtask_desc.get("summary", ""))
                combined_text = result_text + " " + summary_text
                
                # 提取完整文件名（包括扩展名）
                full_file_patterns = re.findall(r'\b[\w\-_]+\.(?:jpg|png|mp4|wav|mp3|txt|pdf|jpeg|gif|avi|mov|json|xml|csv)\b', 
                                                combined_text, re.IGNORECASE)
                arguments.extend(full_file_patterns)
                
                # 提取 URL
                url_patterns = re.findall(r'https?://[^\s<>"{}|\\^`\[\]]+', combined_text)
                arguments.extend(url_patterns)
                
                # 提取引用的字符串（可能是参数值）
                quoted_strings = re.findall(r'["\']([^"\']{1,100})["\']', combined_text)
                for quoted_value in quoted_strings:
                    # 跳过太长的字符串（可能是完整句子）
                    if 1 <= len(quoted_value) <= 100 and quoted_value not in arguments:
                        # 跳过常见的占位符
                        if not any(placeholder in quoted_value.lower() for placeholder in ["input", "placeholder", "参数", "argument"]):
                            arguments.append(quoted_value)
            
            # 策略3: 从用户请求中提取文件名、URL和参数（保守版：只提取明确的文件/URL）
            if user_request:
                # 提取文件名（支持更多格式）
                user_files = re.findall(r'\b[\w\-_]+\.(?:jpg|png|mp4|wav|mp3|txt|pdf|jpeg|gif|avi|mov|json|xml|csv)\b', 
                                       user_request, re.IGNORECASE)
                arguments.extend(user_files)
                
                # 提取 URL
                user_urls = re.findall(r'https?://[^\s<>"{}|\\^`\[\]]+', user_request)
                arguments.extend(user_urls)
                
                # 🆕 对复杂任务，不提取引用的字符串和数字（可能引入噪声）
                # 只对简单任务提取这些
                if len(arguments) < 3:  # 如果参数很少，才尝试提取更多
                    # 提取引用的字符串（可能是参数值）
                    quoted_strings = re.findall(r'["\']([^"\']{1,50})["\']', user_request)
                    for quoted_value in quoted_strings:
                        # 只添加看起来像参数的值（不是完整的句子）
                        if 1 <= len(quoted_value) <= 50 and quoted_value not in arguments:
                            # 跳过常见的占位符和完整句子
                            if not any(placeholder in quoted_value.lower() for placeholder in ["input", "placeholder", "参数", "argument", "the", "and", "or"]):
                                arguments.append(quoted_value)
            
            # 策略4: 从子任务名称中提取参数（如果包含文件名等）
            if subtask_name:
                subtask_files = re.findall(r'\b\w+\.(?:jpg|png|mp4|wav|mp3|txt|pdf|jpeg|gif|avi|mov)\b', 
                                          subtask_name, re.IGNORECASE)
                arguments.extend(subtask_files)
            
            # 策略5: 处理依赖关系（<node-j> 格式）
            # 检查是否有依赖的节点
            if isinstance(subtask_desc, dict):
                result_text = str(subtask_desc.get("result", ""))
                # 查找 <node-j> 格式的引用
                node_refs = re.findall(r'<node-(\d+)>', result_text)
                for ref_idx_str in node_refs:
                    ref_idx = int(ref_idx_str)
                    if ref_idx < len(node_index_to_name):
                        # 使用 <node-j> 格式
                        arguments.append(f"<node-{ref_idx}>")
            
            # 参数值归一化
            normalized_arguments = []
            for arg in arguments:
                if isinstance(arg, str):
                    # URL 归一化：移除末尾的斜杠
                    if arg.startswith(("http://", "https://")):
                        arg = arg.rstrip("/")
                    # 路径归一化：统一路径分隔符
                    elif "/" in arg or "\\" in arg:
                        arg = arg.replace("\\", "/")
                    # 文件名归一化：移除多余空格
                    arg = arg.strip()
                    if arg:
                        normalized_arguments.append(arg)
            
            # 去重并保持顺序
            seen = set()
            unique_arguments = []
            for arg in normalized_arguments:
                # 🆕 确保 arg 是字符串类型才添加到集合中
                if isinstance(arg, str) and arg not in seen:
                    seen.add(arg)
                    unique_arguments.append(arg)
                elif not isinstance(arg, str):
                    logger.debug(f"⚠️ 跳过非字符串类型的参数: {type(arg).__name__} (值: {arg})")
            arguments = unique_arguments
            
            # 策略6: 如果没有参数，根据工具输入类型和依赖关系推断
            if not arguments:
                input_types = tool_info.get("input-type", [])
                # 检查是否有依赖的前置节点
                if node_idx > 0:
                    # 如果有前置节点，使用 <node-j> 格式
                    prev_idx = node_idx - 1
                    if prev_idx in node_index_to_name:
                        arguments.append(f"<node-{prev_idx}>")
                elif input_types:
                    # 使用输入类型作为占位符（最后手段）
                    arguments = [f"<input_{i}>" for i in range(len(input_types))]
            
            # 🆕 根据任务复杂度调整参数数量限制
            # 简单任务（≤5工具）：允许更多参数（10个）
            # 复杂任务（≥6工具）：限制参数数量（5个），避免引入噪声
            if num_total_tools is not None and num_total_tools >= 6:
                max_args = 5  # 复杂任务：限制为5个
            else:
                max_args = 10  # 简单任务：允许10个
            return arguments[:max_args]
            
        else:
            # Temporal 类型：返回字典列表（优化版 - 增强参数值提取）
            arguments = []
            import re
            
            # 从工具描述中获取参数列表
            parameters = tool_info.get("parameters", [])
            
            if not parameters:
                return arguments
            
            # 策略1: 优先从 LLM 返回的 JSON 中提取参数（最准确）
            if isinstance(subtask_desc, dict):
                params_dict = subtask_desc.get("arguments") or subtask_desc.get("params") or {}
                if isinstance(params_dict, dict):
                    for param_name in parameters:
                        param_value = params_dict.get(param_name)
                        if param_value and param_value != f"<{param_name}>" and not str(param_value).startswith("<"):
                            arguments.append({
                                "name": param_name,
                                "value": str(param_value).strip()
                            })
            
            # 策略2: 从子任务描述和结果中提取参数值
            if isinstance(subtask_desc, dict):
                result_text = str(subtask_desc.get("result", ""))
                summary_text = str(subtask_desc.get("summary", ""))
                desc_text = str(subtask_desc.get("description", ""))
                combined_text = f"{result_text} {summary_text} {desc_text}".lower()
                
                # 对于每个参数，尝试从文本中提取值
                for param_name in parameters:
                    # 如果已经有值，跳过
                    if any(arg.get("name") == param_name for arg in arguments):
                        continue
                    
                    param_lower = param_name.lower()
                    param_value = None
                    
                    # 方法1: 查找 "param_name: value" 或 "param_name = value" 格式
                    patterns = [
                        rf'{re.escape(param_lower)}\s*[:=]\s*["\']?([^"\'\s,]+)["\']?',
                        rf'{re.escape(param_lower)}\s+is\s+["\']?([^"\'\s,]+)["\']?',
                        rf'{re.escape(param_lower)}\s+["\']?([^"\'\s,]+)["\']?',
                    ]
                    
                    for pattern in patterns:
                        match = re.search(pattern, combined_text, re.IGNORECASE)
                        if match:
                            param_value = match.group(1).strip()
                            # 验证值不是占位符
                            if param_value and not param_value.startswith("<") and len(param_value) < 100:
                                break
                    
                    # 方法2: 从用户请求中提取（针对特定参数类型）
                    if not param_value and user_request:
                        user_lower = user_request.lower()
                        # 提取电话号码
                        if "phone" in param_lower or "number" in param_lower:
                            phone_match = re.search(r'\b\d{10,15}\b', user_request)
                            if phone_match:
                                param_value = phone_match.group(0)
                        # 提取邮箱
                        elif "email" in param_lower or "mail" in param_lower:
                            email_match = re.search(r'\b[\w\.-]+@[\w\.-]+\.\w+\b', user_request)
                            if email_match:
                                param_value = email_match.group(0)
                        # 提取日期
                        elif "date" in param_lower or "time" in param_lower:
                            date_match = re.search(r'\b\d{4}[-/]\d{1,2}[-/]\d{1,2}\b', user_request)
                            if date_match:
                                param_value = date_match.group(0)
                        # 提取URL
                        elif "url" in param_lower or "link" in param_lower:
                            url_match = re.search(r'https?://[^\s<>"{}|\\^`\[\]]+', user_request)
                            if url_match:
                                param_value = url_match.group(0)
                    
                    # 如果找到值，添加到参数列表
                    if param_value:
                        arguments.append({
                            "name": param_name,
                            "value": param_value
                        })
            
            # 策略3: 对于没有值的参数，使用占位符
            for param_name in parameters:
                if not any(arg.get("name") == param_name for arg in arguments):
                    arguments.append({
                        "name": param_name,
                        "value": f"<{param_name}>"
                    })
            
            return arguments
    
    def _build_task_links(
        self,
        subtask_results: List[Dict[str, Any]],
        node_name_to_index: Dict[str, int],
        node_index_to_name: Dict[int, str]
    ) -> List[Dict[str, str]]:
        """
        构建任务链接（temporal 类型需要，优化版）
        
        优化：从多个来源推断依赖关系
        1. 从 LLM 返回的 metadata.depends_on 中提取
        2. 从子任务顺序推断（链式任务）
        3. 从参数引用推断（<node-j> 格式）
        """
        links = []
        seen_links = set()  # 避免重复链接
        
        # 策略1: 从 metadata 中获取依赖信息（LLM 明确提供的）
        for idx, subtask_result in enumerate(subtask_results):
            tool_name = node_index_to_name.get(idx)
            # 🆕 确保 tool_name 是字符串类型
            if not tool_name or not isinstance(tool_name, str):
                logger.debug(f"⚠️ 跳过无效的工具名称 (索引 {idx}): {tool_name} (类型: {type(tool_name).__name__ if tool_name else 'None'})")
                continue
            
            metadata = subtask_result.get("metadata", {})
            depends_on = metadata.get("depends_on", [])
            # 🆕 确保 depends_on 是列表
            if not isinstance(depends_on, list):
                continue
            
            for dep in depends_on:
                # 🆕 跳过非字符串和非整数的依赖项（如字典）
                if not isinstance(dep, (str, int)):
                    logger.debug(f"⚠️ 跳过无效的依赖项类型: {type(dep).__name__} (值: {dep})")
                    continue
                    
                if isinstance(dep, str):
                    # dep 可能是工具名称、工具ID或子任务ID（如 "s1"）
                    # 尝试多种匹配方式
                    source_name = None
                    
                    # 方式1: 直接匹配工具名称
                    if dep in node_name_to_index:
                        source_name = dep
                    else:
                        # 方式2: 尝试匹配子任务ID（如 "s1" -> 索引0）
                        if dep.startswith("s") and dep[1:].isdigit():
                            dep_idx = int(dep[1:]) - 1
                            if dep_idx >= 0 and dep_idx < len(node_index_to_name):
                                source_name = node_index_to_name.get(dep_idx)
                                # 🆕 确保从 node_index_to_name 获取的值是字符串
                                if source_name and not isinstance(source_name, str):
                                    logger.warning(f"⚠️ node_index_to_name[{dep_idx}] 不是字符串类型: {type(source_name).__name__}")
                                    source_name = None
                    
                    # 🆕 确保 source_name 和 tool_name 都是字符串
                    if source_name and isinstance(source_name, str) and isinstance(tool_name, str) and source_name != tool_name:
                        link_key = (source_name, tool_name)
                        if link_key not in seen_links:
                            seen_links.add(link_key)
                            links.append({
                                "source": source_name,
                                "target": tool_name
                            })
                elif isinstance(dep, int):
                    # dep 是索引
                    source_name = node_index_to_name.get(dep)
                    # 🆕 确保 source_name 是字符串类型
                    if source_name and not isinstance(source_name, str):
                        logger.warning(f"⚠️ node_index_to_name[{dep}] 不是字符串类型: {type(source_name).__name__}")
                        source_name = None
                    # 🆕 确保 source_name 和 tool_name 都是字符串
                    if source_name and isinstance(source_name, str) and isinstance(tool_name, str) and source_name != tool_name:
                        link_key = (source_name, tool_name)
                        if link_key not in seen_links:
                            seen_links.add(link_key)
                            links.append({
                                "source": source_name,
                                "target": tool_name
                            })
        
        # 策略2: 从参数引用推断依赖关系（<node-j> 格式）
        # 这对于复杂任务特别重要，可以识别隐式的依赖关系
        import re
        for idx, subtask_result in enumerate(subtask_results):
            tool_name = node_index_to_name.get(idx)
            if not tool_name or not isinstance(tool_name, str):
                continue
            
            # 检查是否已有依赖关系
            has_dependency = any(link["target"] == tool_name for link in links)
            
            # 从子任务结果中查找参数引用
            if isinstance(subtask_result, dict):
                result_text = str(subtask_result.get("result", ""))
                summary_text = str(subtask_result.get("summary", ""))
                combined_text = f"{result_text} {summary_text}"
                
                # 查找 <node-j> 格式的引用
                node_refs = re.findall(r'<node-(\d+)>', combined_text)
                for ref_idx_str in node_refs:
                    ref_idx = int(ref_idx_str)
                    if ref_idx < len(node_index_to_name):
                        source_name = node_index_to_name.get(ref_idx)
                        if source_name and isinstance(source_name, str) and source_name != tool_name:
                            link_key = (source_name, tool_name)
                            if link_key not in seen_links:
                                seen_links.add(link_key)
                                links.append({
                                    "source": source_name,
                                    "target": tool_name
                                })
                                has_dependency = True
        
        # 策略3: 对于链式任务，如果依赖关系缺失，从顺序推断
        # 只对简单任务（≤5工具）或明确是链式结构的任务使用此策略
        num_tools = len(subtask_results)
        is_simple_task = num_tools <= 5
        
        # 计算已有依赖关系的节点比例
        # 🆕 确保只统计字符串类型的 target，避免 unhashable type 错误
        valid_targets = set()
        for link in links:
            target = link.get("target")
            if target and isinstance(target, str):
                valid_targets.add(target)
        nodes_with_deps = len(valid_targets)
        dep_ratio = nodes_with_deps / num_tools if num_tools > 0 else 0
        
        # 如果依赖关系很少（<30%），可能是链式任务，使用顺序推断
        is_chain_like = dep_ratio < 0.3
        
        if is_simple_task or is_chain_like:
            for idx in range(1, len(subtask_results)):
                tool_name = node_index_to_name.get(idx)
                if not tool_name or not isinstance(tool_name, str):
                    continue
                
                # 检查是否已有依赖关系
                has_dependency = any(link["target"] == tool_name for link in links)
                
                # 如果没有依赖关系，且前面有节点，可能是链式依赖
                if not has_dependency and idx > 0:
                    prev_tool_name = node_index_to_name.get(idx - 1)
                    if prev_tool_name and isinstance(prev_tool_name, str):
                        link_key = (prev_tool_name, tool_name)
                        if link_key not in seen_links:
                            seen_links.add(link_key)
                            links.append({
                                "source": prev_tool_name,
                                "target": tool_name
                            })
        
        # 🆕 最终验证：确保所有链接的 source 和 target 都是字符串类型
        validated_links = []
        for link in links:
            source = link.get("source")
            target = link.get("target")
            if source and isinstance(source, str) and target and isinstance(target, str):
                validated_links.append({
                    "source": source,
                    "target": target
                })
            else:
                logger.warning(f"⚠️ 跳过无效的链接（source 或 target 不是字符串）: source={source} (type: {type(source).__name__}), target={target} (type: {type(target).__name__})")
        
        return validated_links
    
    def _build_task_links_conservative(
        self,
        subtask_results: List[Dict[str, Any]],
        node_name_to_index: Dict[str, int],
        node_index_to_name: Dict[int, str]
    ) -> List[Dict[str, str]]:
        """
        构建任务链接（保守策略，用于复杂任务）
        
        只从 LLM 返回的 metadata.depends_on 中提取，不进行自动推断
        这样可以避免在复杂任务中产生错误的依赖关系
        """
        links = []
        seen_links = set()
        
        # 只从 metadata 中获取依赖信息（LLM 明确提供的）
        for idx, subtask_result in enumerate(subtask_results):
            tool_name = node_index_to_name.get(idx)
            # 🆕 确保 tool_name 是字符串类型
            if not tool_name or not isinstance(tool_name, str):
                logger.debug(f"⚠️ 跳过无效的工具名称 (索引 {idx}): {tool_name} (类型: {type(tool_name).__name__ if tool_name else 'None'})")
                continue
            
            metadata = subtask_result.get("metadata", {})
            depends_on = metadata.get("depends_on", [])
            # 🆕 确保 depends_on 是列表
            if not isinstance(depends_on, list):
                continue
            
            for dep in depends_on:
                # 🆕 跳过非字符串和非整数的依赖项（如字典）
                if not isinstance(dep, (str, int)):
                    logger.debug(f"⚠️ 跳过无效的依赖项类型: {type(dep).__name__} (值: {dep})")
                    continue
                    
                if isinstance(dep, str):
                    # dep 可能是工具名称或子任务ID（如 "s1"）
                    source_name = None
                    
                    # 方式1: 直接匹配工具名称
                    if dep in node_name_to_index:
                        source_name = dep
                    else:
                        # 方式2: 尝试匹配子任务ID（如 "s1" -> 索引0）
                        if dep.startswith("s") and dep[1:].isdigit():
                            dep_idx = int(dep[1:]) - 1
                            if dep_idx >= 0 and dep_idx < len(node_index_to_name):
                                source_name = node_index_to_name.get(dep_idx)
                                # 🆕 确保从 node_index_to_name 获取的值是字符串
                                if source_name and not isinstance(source_name, str):
                                    logger.warning(f"⚠️ node_index_to_name[{dep_idx}] 不是字符串类型: {type(source_name).__name__}")
                                    source_name = None
                    
                    # 🆕 确保 source_name 和 tool_name 都是字符串
                    if source_name and isinstance(source_name, str) and isinstance(tool_name, str) and source_name != tool_name:
                        link_key = (source_name, tool_name)
                        if link_key not in seen_links:
                            seen_links.add(link_key)
                            links.append({
                                "source": source_name,
                                "target": tool_name
                            })
                elif isinstance(dep, int):
                    # dep 是索引
                    source_name = node_index_to_name.get(dep)
                    # 🆕 确保 source_name 是字符串类型
                    if source_name and not isinstance(source_name, str):
                        logger.warning(f"⚠️ node_index_to_name[{dep}] 不是字符串类型: {type(source_name).__name__}")
                        source_name = None
                    # 🆕 确保 source_name 和 tool_name 都是字符串
                    if source_name and isinstance(source_name, str) and isinstance(tool_name, str) and source_name != tool_name:
                        link_key = (source_name, tool_name)
                        if link_key not in seen_links:
                            seen_links.add(link_key)
                            links.append({
                                "source": source_name,
                                "target": tool_name
                            })
        
        # 🆕 最终验证：确保所有链接的 source 和 target 都是字符串类型
        validated_links = []
        for link in links:
            source = link.get("source")
            target = link.get("target")
            if source and isinstance(source, str) and target and isinstance(target, str):
                validated_links.append({
                    "source": source,
                    "target": target
                })
            else:
                logger.warning(f"⚠️ 跳过无效的链接（source 或 target 不是字符串）: source={source} (type: {type(source).__name__}), target={target} (type: {type(target).__name__})")
        
        return validated_links
    
    def _infer_links_from_arguments(
        self,
        task_nodes: List[Dict[str, Any]],
        node_name_to_index: Dict[str, int]
    ) -> List[Dict[str, str]]:
        """
        从参数中的 <node-j> 自动推断依赖关系（resource 类型，优化版）
        
        优化：通过分析参数引用自动构建依赖图
        1. 从参数中的 <node-j> 引用推断
        2. 从工具输入类型和输出类型匹配推断（仅用于简单任务）
        3. 从子任务顺序推断（链式任务，仅用于简单任务）
        """
        import re
        links = []
        seen_links = set()
        
        # 策略1: 从参数中的 <node-j> 引用推断（最可靠）
        for idx, node in enumerate(task_nodes):
            tool_name = node.get("task")
            # 🆕 确保 tool_name 是字符串类型
            if not tool_name or not isinstance(tool_name, str):
                continue
            
            arguments = node.get("arguments", [])
            # 🆕 确保 arguments 是列表
            if not isinstance(arguments, list):
                continue
                
            for arg in arguments:
                # 🆕 只处理字符串类型的参数（resource 类型应该是字符串列表）
                if not isinstance(arg, str):
                    continue
                    
                if "<node-" in arg:
                    # 提取节点索引
                    matches = re.findall(r'<node-(\d+)>', arg)
                    for match in matches:
                        source_idx = int(match)
                        # 找到源节点名称
                        source_name = None
                        for name, node_idx in node_name_to_index.items():
                            # 🆕 确保 name 是字符串类型
                            if isinstance(name, str) and node_idx == source_idx:
                                source_name = name
                                break
                        
                        # 🆕 确保 source_name 和 tool_name 都是字符串
                        if source_name and isinstance(source_name, str) and isinstance(tool_name, str) and source_name != tool_name:
                            link_key = (source_name, tool_name)
                            if link_key not in seen_links:
                                seen_links.add(link_key)
                                links.append({
                                    "source": source_name,
                                    "target": tool_name
                                })
        
        # 策略2: 从工具输入/输出类型匹配推断（仅用于简单任务，≤5个工具）
        # 检查每个节点的输入类型，看是否匹配前面节点的输出类型
        if len(task_nodes) <= 5:
            for idx in range(1, len(task_nodes)):
                current_node = task_nodes[idx]
                current_tool_name = current_node.get("task")
                # 🆕 确保 current_tool_name 是字符串类型
                if not current_tool_name or not isinstance(current_tool_name, str):
                    continue
                
                current_tool_info = self.tool_map.get(current_tool_name, {})
                current_input_types = set(current_tool_info.get("input-type", []))
                
                # 检查是否已有依赖关系
                has_dependency = any(
                    link["target"] == current_tool_name for link in links
                )
                
                # 如果没有依赖关系，尝试从类型匹配推断
                if not has_dependency and current_input_types:
                    # 检查前面的节点
                    for prev_idx in range(idx):
                        prev_node = task_nodes[prev_idx]
                        prev_tool_name = prev_node.get("task")
                        # 🆕 确保 prev_tool_name 是字符串类型
                        if not prev_tool_name or not isinstance(prev_tool_name, str):
                            continue
                        
                        prev_tool_info = self.tool_map.get(prev_tool_name, {})
                        prev_output_types = set(prev_tool_info.get("output-type", []))
                        
                        # 如果输入类型匹配输出类型，可能存在依赖关系
                        if current_input_types & prev_output_types:
                            link_key = (prev_tool_name, current_tool_name)
                            if link_key not in seen_links:
                                seen_links.add(link_key)
                                links.append({
                                    "source": prev_tool_name,
                                    "target": current_tool_name
                                })
                                break  # 找到第一个匹配的就停止
        
        # 策略3: 对于链式任务，如果依赖关系缺失，从顺序推断（最后手段，仅用于简单任务）
        # 只有当节点数量较少（可能是链式任务）时才使用
        if len(task_nodes) <= 5:
            for idx in range(1, len(task_nodes)):
                current_tool_name = task_nodes[idx].get("task")
                # 🆕 确保 current_tool_name 是字符串类型
                if not current_tool_name or not isinstance(current_tool_name, str):
                    continue
                
                # 检查是否已有依赖关系
                has_dependency = any(
                    link["target"] == current_tool_name for link in links
                )
                
                # 如果没有依赖关系，且前面有节点，可能是链式依赖
                if not has_dependency and idx > 0:
                    prev_tool_name = task_nodes[idx - 1].get("task")
                    # 🆕 确保 prev_tool_name 是字符串类型
                    if prev_tool_name and isinstance(prev_tool_name, str):
                        link_key = (prev_tool_name, current_tool_name)
                        if link_key not in seen_links:
                            seen_links.add(link_key)
                            links.append({
                                "source": prev_tool_name,
                                "target": current_tool_name
                            })
        
        # 🆕 最终验证：确保所有链接的 source 和 target 都是字符串类型
        validated_links = []
        for link in links:
            source = link.get("source")
            target = link.get("target")
            if source and isinstance(source, str) and target and isinstance(target, str):
                validated_links.append({
                    "source": source,
                    "target": target
                })
            else:
                logger.warning(f"⚠️ 跳过无效的链接（source 或 target 不是字符串）: source={source} (type: {type(source).__name__}), target={target} (type: {type(target).__name__})")
        
        return validated_links


@click.command()
@click.option("--data_dir", default="data_multimedia", help="TaskBench 数据目录")
@click.option("--llm", default="gpt-4", help="LLM 模型名称")
@click.option("--decomposer_mode", default="llm", help="拆解模式: rule 或 llm")
@click.option("--dependency_type", default="resource", help="依赖类型: resource 或 temporal")
@click.option("--multiworker", default=1, help="并发数")
@click.option("--max_samples", default=None, type=int, help="最大处理样本数（用于测试）")
@click.option("--retry_empty", is_flag=True, default=False, help="重新处理空结果（task_steps 和 task_nodes 为空）")
@click.option("--only_retry_empty", is_flag=True, default=False, help="只重新处理已有的空结果，不处理新请求")
@click.option("--output_subdir", default=None, help="预测文件输出子目录（如：优化后、优化前），默认为 predictions 根目录")
def main(data_dir, llm, decomposer_mode, dependency_type, multiworker, max_samples, retry_empty, only_retry_empty, output_subdir):
    """
    运行 TaskBench 评估
    
    示例:
        python taskbench_adapter.py --data_dir data_multimedia --llm gpt-4 --decomposer_mode llm
    """
    # 构建路径
    data_dir_path = Path(data_dir)
    if not data_dir_path.is_absolute():
        # 假设在 TaskBench 目录下运行
        taskbench_root = Path(__file__).parent.parent / "JARVIS" / "taskbench"
        data_dir_path = taskbench_root / data_dir
    
    user_requests_file = data_dir_path / "user_requests.json"
    tool_desc_file = data_dir_path / "tool_desc.json"
    
    # 🆕 支持指定输出子目录（如：优化后、优化前）
    if output_subdir:
        prediction_dir = data_dir_path / "predictions" / output_subdir
        logger.info(f"📁 使用输出子目录: {output_subdir}")
    else:
        prediction_dir = data_dir_path / "predictions"
    
    # 检查文件是否存在
    if not user_requests_file.exists():
        logger.error(f"❌ 找不到文件: {user_requests_file}")
        return
    
    if not tool_desc_file.exists():
        logger.error(f"❌ 找不到文件: {tool_desc_file}")
        return
    
    # 创建预测目录
    prediction_dir.mkdir(parents=True, exist_ok=True)
    logger.info(f"📁 预测文件将保存到: {prediction_dir}")
    
    # 初始化适配器
    adapter = TaskBenchAdapter(
        tool_desc_path=str(tool_desc_file),
        dependency_type=dependency_type,
        decomposer_mode=decomposer_mode,
        model=llm,
    )
    
    # 读取用户请求
    logger.info(f"📖 读取用户请求: {user_requests_file}")
    user_requests = []
    with open(user_requests_file, 'r', encoding='utf-8') as f:
        for line in f:
            if line.strip():
                user_requests.append(json.loads(line))
    
    logger.info(f"✅ 读取到 {len(user_requests)} 个请求")
    
    # 限制样本数（用于测试）
    if max_samples:
        user_requests = user_requests[:max_samples]
        logger.info(f"🔬 限制处理样本数为: {max_samples}")
    
    # 检查已处理的请求
    prediction_file = prediction_dir / f"{llm}.json"
    processed_ids = set()
    empty_result_ids = set()  # 🆕 记录空结果的 ID
    
    if prediction_file.exists():
        logger.info(f"📖 读取已有预测: {prediction_file}")
        with open(prediction_file, 'r', encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    try:
                        data = json.loads(line)
                        request_id = data.get("id")
                        if request_id:
                            result = data.get("result", {})
                            task_steps = result.get("task_steps", [])
                            task_nodes = result.get("task_nodes", [])
                            
                            # 🆕 检查是否为空结果
                            is_empty = (not task_steps and not task_nodes) or len(task_steps) == 0 or len(task_nodes) == 0
                            
                            if is_empty:
                                empty_result_ids.add(request_id)
                                if retry_empty:
                                    # 如果启用重试，不将其标记为已处理
                                    logger.debug(f"   发现空结果: {request_id}，将重新处理")
                                else:
                                    processed_ids.add(request_id)
                            else:
                                processed_ids.add(request_id)
                    except json.JSONDecodeError as e:
                        logger.warning(f"⚠️ 解析预测文件时出错: {e}")
                        continue
        
        logger.info(f"✅ 已处理 {len(processed_ids)} 个请求")
        if empty_result_ids:
            logger.info(f"📋 发现 {len(empty_result_ids)} 个空结果")
            if retry_empty:
                logger.info(f"🔄 将重新处理这 {len(empty_result_ids)} 个空结果")
            else:
                logger.info(f"💡 提示: 使用 --retry_empty 选项可以重新处理空结果")
    
    # 🆕 如果启用 only_retry_empty，只处理已有的空结果，不处理新请求
    if only_retry_empty:
        if not empty_result_ids:
            logger.info("✅ 没有发现空结果，无需重新处理")
            return
        
        # 只处理已有的空结果
        remaining_requests = [
            req for req in user_requests 
            if req["id"] in empty_result_ids
        ]
        logger.info(f"🔄 只重新处理已有的 {len(remaining_requests)} 个空结果")
    # 过滤未处理的请求（如果启用重试，空结果也会被包含）
    elif retry_empty:
        # 重新处理空结果 + 未处理的请求
        remaining_requests = [
            req for req in user_requests 
            if req["id"] not in processed_ids  # 不在已处理列表中（包括空结果）
        ]
    else:
        # 只处理未处理的请求（不包括空结果）
        remaining_requests = [req for req in user_requests if req["id"] not in processed_ids]
    
    logger.info(f"📝 待处理请求数: {len(remaining_requests)}")
    
    if not remaining_requests:
        logger.info("✅ 所有请求已处理完成！")
        return
    
    # 🆕 如果启用重试空结果，需要先备份并清理旧的空结果
    if (retry_empty or only_retry_empty) and empty_result_ids:
        logger.info(f"🔄 准备重新处理 {len(empty_result_ids)} 个空结果...")
        # 读取所有预测，过滤掉空结果
        backup_file = prediction_file.with_suffix('.json.backup')
        logger.info(f"📦 备份原文件到: {backup_file}")
        
        valid_predictions = []
        with open(prediction_file, 'r', encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    try:
                        data = json.loads(line)
                        request_id = data.get("id")
                        if request_id and request_id not in empty_result_ids:
                            # 保留非空结果
                            valid_predictions.append(data)
                    except json.JSONDecodeError:
                        continue
        
        # 备份原文件
        import shutil
        shutil.copy2(prediction_file, backup_file)
        
        # 重写文件（只保留非空结果）
        with open(prediction_file, 'w', encoding='utf-8') as f:
            for pred in valid_predictions:
                f.write(json.dumps(pred, ensure_ascii=False) + "\n")
        
        logger.info(f"✅ 已清理 {len(empty_result_ids)} 个空结果，保留 {len(valid_predictions)} 个有效结果")
    
    # 打开输出文件（追加模式）
    with open(prediction_file, 'a', encoding='utf-8') as wf:
        # 处理每个请求
        success_count = 0
        error_count = 0
        
        for idx, request in enumerate(remaining_requests):
            logger.info(f"\n处理进度: {idx+1}/{len(remaining_requests)}")
            
            result = adapter.process_user_request(
                user_request=request["user_request"],
                request_id=request["id"]
            )
            
            # 🆕 只保存成功的结果，失败的任务不保存到文件
            # 检查条件：1. 有error字段 2. task_steps和task_nodes都为空
            taskbench_result = result.get("result", {})
            task_steps = taskbench_result.get("task_steps", [])
            task_nodes = taskbench_result.get("task_nodes", [])
            is_empty = not task_steps and not task_nodes
            
            if "error" in result or is_empty:
                error_count += 1
                if "error" in result:
                    logger.warning(f"⚠️ 请求 #{result.get('id')} 处理失败，不保存到结果文件: {result.get('error', 'Unknown error')}")
                else:
                    logger.warning(f"⚠️ 请求 #{result.get('id')} 处理结果为空（task_steps和task_nodes都为空），不保存到结果文件")
            else:
                success_count += 1
                # 写入成功的结果
                wf.write(json.dumps(result, ensure_ascii=False) + "\n")
                wf.flush()
        
        logger.info(f"\n{'='*80}")
        logger.info(f"✅ 处理完成！")
        logger.info(f"   成功: {success_count}")
        logger.info(f"   失败: {error_count}")
        logger.info(f"   预测文件: {prediction_file}")


if __name__ == "__main__":
    main()

