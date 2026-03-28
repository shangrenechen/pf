#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
任务拆解模块 - 将复杂任务拆解为多个子任务

优化特性:
- 混合式拆解：规则基 + 启发式
- 自动依赖关系识别
- 复杂度评估
- 智能分割算法
- 强化学习优化（Q-Learning）
"""
from typing import List, Dict, Any
import re
import json
import os
import random
import numpy as np
from collections import defaultdict
from ..models.task import Task, TaskType
from ..models.subtask import Subtask
from ..utils.logger import default_logger as logger
from ..executors.cloud_executor import CloudExecutor


class TaskDecomposer:
    """
    任务拆解器（优化版 + RL增强）
    
    算法特性:
    - 混合层次拆解：结合规则、启发式方法
    - 智能依赖识别：自动分析子任务之间的依赖关系
    - 复杂度评估：基于多维特征评估任务复杂度
    - 强化学习：Q-Learning自适应拆解策略
    """
    
    def __init__(
        self,
        enable_rl: bool = False,
        q_table_file: str = "q_table.json",
        mode: str = "rule",
        config: Any = None,
        model: str = None,
    ):
        self.decomposition_rules = self._init_rules()
        self.keywords = self._init_keywords()
        # 拆解模式: "rule" / "llm" / "hybrid"
        self.mode = mode
        self.config = config
        self.model = model
        
        # 强化学习配置
        self.enable_rl = enable_rl
        self.q_table_file = q_table_file
        
        if enable_rl:
            self.learning_rate = 0.1
            self.discount_factor = 0.9
            self.epsilon = 0.2  # 探索率
            self.epsilon_decay = 0.995
            self.min_epsilon = 0.05
            self.q_table = self._load_q_table()
            self.experience_buffer = []
            logger.info("任务拆解器初始化完成 [优化版 + RL增强]")
        else:
            logger.info("任务拆解器初始化完成 [优化版]")
    
    def _init_rules(self) -> Dict[TaskType, List[Dict[str, Any]]]:
        """初始化任务拆解规则（增强版）"""
        return {
            TaskType.DIALOGUE: [
                {"name": "意图识别", "complexity": 0.3, "dependencies": []},
                {"name": "实体提取", "complexity": 0.4, "dependencies": []},
                {"name": "上下文理解", "complexity": 0.5, "dependencies": [0, 1]},
                {"name": "回复生成", "complexity": 0.6, "dependencies": [2]}
            ],
            TaskType.DOCUMENT_SUMMARY: [
                {"name": "文档分段", "complexity": 0.2, "dependencies": []},
                {"name": "关键信息提取", "complexity": 0.5, "dependencies": [0]},
                {"name": "主题聚类", "complexity": 0.6, "dependencies": [1]},
                {"name": "摘要生成", "complexity": 0.7, "dependencies": [2]}
            ],
            TaskType.IMAGE_UNDERSTANDING: [
                {"name": "目标检测", "complexity": 0.6, "dependencies": []},
                {"name": "场景识别", "complexity": 0.5, "dependencies": []},
                {"name": "图像描述生成", "complexity": 0.7, "dependencies": [0, 1]}
            ],
            TaskType.PLANNING: [
                {"name": "状态分析", "complexity": 0.4, "dependencies": []},
                {"name": "目标识别", "complexity": 0.5, "dependencies": [0]},
                {"name": "策略规划", "complexity": 0.7, "dependencies": [1]},
                {"name": "动作序列生成", "complexity": 0.6, "dependencies": [2]}
            ],
            # TDW 环境决策任务专用规则
            TaskType.GENERAL: [
                {"name": "环境状态理解", "complexity": 0.3, "dependencies": []},
                {"name": "目标优先级评估", "complexity": 0.4, "dependencies": [0]},
                {"name": "最优动作选择", "complexity": 0.5, "dependencies": [1]}
            ],
        }
    
    def _init_keywords(self) -> Dict[str, List[str]]:
        """初始化关键词库"""
        return {
            "analysis": ["分析", "研究", "评估", "检查", "审查"],
            "extraction": ["提取", "获取", "收集", "采集"],
            "generation": ["生成", "创建", "产生", "制作"],
            "classification": ["分类", "分组", "聚类", "归类"],
            "transformation": ["转换", "变换", "改变", "修改"],
            "summary": ["总结", "摘要", "概括", "归纳"],
        }
    
    def decompose(self, task: Task) -> List[Subtask]:
        """
        混合式任务拆解（支持RL增强 + 智能复杂度自适应）
        
        算法流程:
        1. 评估任务复杂度
        2. 根据复杂度自动调整拆解粒度
        3. 如果启用RL，使用Q-Learning选择策略
        4. 否则使用规则基或启发式拆解
        5. 自动识别依赖关系
        
        Args:
            task: 主任务对象
        
        Returns:
            子任务列表
        """
        logger.info(f"开始拆解任务: {task.description}")

        # 模式1：完全由 LLM 规划子任务链
        if getattr(self, "mode", "rule") == "llm":
            logger.info("使用 LLM 模式进行任务拆解 (mode='llm')")
            try:
                return self._decompose_with_llm(task)
            except Exception as e:
                logger.warning(f"LLM 拆解失败，回退到规则拆解: {e}")
        
        # 步骤0: 评估任务复杂度（优先级最高）
        complexity = self._estimate_task_complexity(task)
        logger.info(f"任务复杂度评估: {complexity:.2f} (简单<0.3, 中等0.3-0.7, 复杂>0.7)")
        
        # 步骤1: 根据复杂度自动调整拆解策略
        subtasks = self._adaptive_decompose(task, complexity)
        
        # 步骤2: 识别依赖关系
        self._identify_dependencies(subtasks, task.description)
        
        # 步骤3: 评估复杂度
        self._estimate_complexity(subtasks)
        
        logger.info(
            f"任务拆解完成，生成 {len(subtasks)} 个子任务 (复杂度: {complexity:.2f}), "
            f"{self._count_dependencies(subtasks)} 个依赖关系"
        )
        return subtasks
    
    def _estimate_task_complexity(self, task: Task) -> float:
        """
        评估任务复杂度（0-1之间）
        
        评估维度:
        1. 描述长度 - 更长的描述通常表示更复杂的任务
        2. 关键词数量 - 更多动作关键词表示更复杂
        3. 依赖关系 - 更多依赖表示更复杂
        4. 任务类型 - 某些类型天生更复杂
        """
        score = 0.0
        
        # 维度1: 描述长度
        desc_length = len(task.description)
        if desc_length < 20:
            score += 0.1  # 简单
        elif desc_length < 50:
            score += 0.2  # 中等
        elif desc_length < 100:
            score += 0.3  # 较复杂
        else:
            score += 0.4  # 复杂
        
        # 维度2: 关键词数量
        action_count = 0
        for keywords in self.keywords.values():
            for keyword in keywords:
                if keyword in task.description:
                    action_count += 1
        score += min(action_count * 0.1, 0.3)  # 最多加0.3
        
        # 维度3: 任务类型复杂度
        type_complexity = {
            "simple": 0.1,
            "medium": 0.2,
            "complex": 0.3,
        }
        task_type_str = str(task.task_type).lower()
        for key, val in type_complexity.items():
            if key in task_type_str:
                score += val
                break
        
        return min(score, 1.0)  # 限制在0-1之间
    
    def _adaptive_decompose(self, task: Task, complexity: float) -> List[Subtask]:
        """
        根据复杂度自动调整拆解粒度
        
        策略:
        - 简单任务 (complexity < 0.3): 不拆解或最少拆解
        - 中等任务 (0.3 <= complexity < 0.7): 拆成2-3个子任务
        - 复杂任务 (complexity >= 0.7): 拆成4-5个子任务
        """
        if complexity < 0.3:
            # 简单任务：不拆解
            logger.info("简单任务 - 不拆解，直接执行")
            return [Subtask(
                name="执行",
                description=task.description,
                metadata={"parent_task_id": task.task_id, "complexity": complexity}
            )]
        
        elif complexity < 0.7:
            # 中等任务：拆成2-4个子任务（放宽限制，允许完整规则拆解）
            logger.info("中等任务 - 拆成2-4个子任务")
            if self.enable_rl:
                state = self._encode_state(task)
                action = self._select_action(state)
                subtasks = self._execute_rl_action(task, action)
                self._record_experience(state, action, task, subtasks)
            else:
                if task.task_type in self.decomposition_rules:
                    # 🆕 对于有明确规则的任务类型（如PLANNING），使用完整规则
                    subtasks = self._rule_based_decompose(task)
                    logger.info(f"使用完整规则拆解，生成 {len(subtasks)} 个子任务")
                else:
                    subtasks = self._heuristic_decompose(task)
            
            # 🆕 放宽限制：允许最多4个子任务（而不是3个）
            # 这样可以保留完整的PLANNING规则（4个子任务）
            if len(subtasks) > 4:
                logger.info(f"减少子任务数量: {len(subtasks)} → 4")
                subtasks = subtasks[:4]
            
            return subtasks
        
        else:
            # 复杂任务：完整拆解
            logger.info("复杂任务 - 完整拆解")
            if self.enable_rl:
                state = self._encode_state(task)
                action = self._select_action(state)
                subtasks = self._execute_rl_action(task, action)
                self._record_experience(state, action, task, subtasks)
            else:
                if task.task_type in self.decomposition_rules:
                    subtasks = self._rule_based_decompose(task)
                else:
                    subtasks = self._heuristic_decompose(task)
            
            return subtasks

    def _decompose_with_llm(self, task: Task) -> List[Subtask]:
        """
        使用 LLM 进行任务拆解：让大模型产出子任务链(JSON)，框架负责执行。
        JSON Schema:
        {
          "subtasks": [
            {
              "id": "s1",
              "name": "...",
              "description": "...",
              "depends_on": [],
              "complexity_hint": 0.5,
              "preferred_mode": "cloud"
            },
            ...
          ]
        }
        """
        logger.info("🔍 使用 LLM 进行任务拆解 (_decompose_with_llm)")

        # 构造提示词
        prompt = f"""
你现在是一个任务规划专家。请阅读下面的任务描述，并将其拆解为一条有序的子任务链。

要求：
- 只输出 JSON，无需任何解释性文字。
- JSON 格式必须为：
{{
  "subtasks": [
    {{
      "id": "s1",
      "name": "子任务名称",
      "description": "对子任务要做什么的详细说明",
      "depends_on": [],
      "complexity_hint": 0.5,
      "preferred_mode": "cloud"
    }}
  ]
}}
- id 为字符串，如 "s1"、"s2"...
- depends_on 是 id 列表，用于表示依赖关系，可以为空列表。
- preferred_mode 只能是 "cloud"、"local" 或 "secure"。

任务描述：
{task.description}
"""
        # 创建临时子任务，复用 CloudExecutor 调用大模型
        temp_subtask = Subtask(
            name="Task Decomposition (LLM)",
            description=prompt,
            metadata={
                "parent_task_id": task.task_id,
                "role": "decomposer",
            },
        )

        cloud = CloudExecutor(config=self.config, model=self.model)
        cloud.execute(temp_subtask)

        # 🆕 记录LLM原始输出
        raw_result = ""
        execution_mode = None
        if isinstance(temp_subtask.result, dict):
            raw_result = temp_subtask.result.get("result", "") or temp_subtask.result.get(
                "content", ""
            )
            execution_mode = temp_subtask.result.get("execution_mode", "")
            
            # 记录完整的LLM响应
            logger.info("="*80)
            logger.info("📝 LLM 原始输出 (任务拆解)")
            logger.info("="*80)
            logger.info(f"任务ID: {task.task_id}")
            logger.info(f"任务描述: {task.description[:200]}..." if len(task.description) > 200 else f"任务描述: {task.description}")
            logger.info(f"LLM响应长度: {len(raw_result)} 字符")
            logger.info(f"LLM响应内容:\n{raw_result[:2000]}{'...' if len(raw_result) > 2000 else ''}")
            logger.info("="*80)
            
            # 🆕 将拆解时的 token 信息保存到 task.metadata，供 TaskManager 累计
            tokens = temp_subtask.result.get("tokens", 0)
            if tokens > 0:
                if not hasattr(task, 'metadata') or task.metadata is None:
                    task.metadata = {}
                task.metadata["decomposition_tokens"] = tokens
                logger.info(f"📊 LLM 拆解消耗 {tokens} tokens，已保存到 task.metadata")
        
        # 🆕 检测模拟模式：如果 execution_mode 是 "cloud_mock"，说明 API 调用失败
        if execution_mode == "cloud_mock":
            logger.error("❌ API 调用失败，降级到模拟模式。无法进行任务拆解。")
            logger.error("   请检查 API 配额和配置，或配置有效的 OPENAI_API_KEY。")
            # 回退到规则拆解
            logger.warning("⚠️ 回退到规则拆解")
            complexity = self._estimate_task_complexity(task)
            return self._adaptive_decompose(task, complexity)

        if not raw_result:
            logger.warning("⚠️ LLM 拆解结果为空，回退到规则拆解")
            complexity = self._estimate_task_complexity(task)
            return self._adaptive_decompose(task, complexity)

        # 🆕 改进 JSON 提取逻辑：去除可能的 markdown 代码块标记
        content = raw_result.strip()
        
        # 尝试提取 JSON 部分（如果被 markdown 代码块包裹）
        if "```json" in content:
            # 提取 ```json ... ``` 之间的内容
            parts = content.split("```json")
            if len(parts) > 1:
                content = parts[1].split("```")[0].strip()
        elif "```" in content:
            # 提取 ``` ... ``` 之间的内容
            parts = content.split("```")
            if len(parts) >= 3:
                content = parts[1].strip()
                # 如果第一个代码块不是 JSON，跳过标记行
                if content.startswith("json"):
                    content = content[4:].strip()
        
        # 尝试查找 JSON 对象的开始和结束
        if content and not content.startswith("{"):
            # 查找第一个 {
            start_idx = content.find("{")
            if start_idx >= 0:
                content = content[start_idx:]
        
        try:
            data = json.loads(content)
        except json.JSONDecodeError as e:
            # 🆕 记录原始内容的前 500 字符用于调试
            logger.warning(f"⚠️ LLM 拆解结果不是合法 JSON，回退到规则拆解")
            logger.debug(f"JSON 解析错误: {e}")
            logger.debug(f"原始内容前500字符: {content[:500]}")
            
            # 🆕 尝试修复常见的 JSON 问题
            try:
                # 尝试修复未闭合的字符串（简单尝试）
                # 如果 JSON 被截断，尝试找到最后一个完整的子任务
                last_brace = content.rfind("}")
                if last_brace > 0:
                    # 尝试解析到最后一个 } 为止的内容
                    truncated = content[:last_brace + 1]
                    # 确保有完整的结构
                    if truncated.count("{") <= truncated.count("}") + 1:
                        # 尝试添加缺失的闭合括号
                        open_braces = truncated.count("{")
                        close_braces = truncated.count("}")
                        if open_braces > close_braces:
                            truncated += "}" * (open_braces - close_braces)
                        truncated = truncated.rstrip(",")  # 移除末尾的逗号
                        data = json.loads(truncated)
                        logger.info("✅ 通过修复截断的 JSON 成功解析")
                    else:
                        raise json.JSONDecodeError("无法修复", content, last_brace)
                else:
                    raise e
            except (json.JSONDecodeError, ValueError) as e2:
                # 如果修复也失败，回退到规则拆解
                logger.warning(f"⚠️ JSON 修复失败，回退到规则拆解: {e2}")
                complexity = self._estimate_task_complexity(task)
                return self._adaptive_decompose(task, complexity)
        except Exception as e:
            logger.warning(f"⚠️ LLM 拆解结果解析异常，回退到规则拆解: {e}")
            complexity = self._estimate_task_complexity(task)
            return self._adaptive_decompose(task, complexity)

        subtasks_data = data.get("subtasks")
        if not isinstance(subtasks_data, list) or not subtasks_data:
            logger.warning("⚠️ LLM 拆解结果中没有有效的 subtasks 字段，回退到规则拆解")
            complexity = self._estimate_task_complexity(task)
            return self._adaptive_decompose(task, complexity)
        
        # 🆕 检测占位符值：如果所有子任务的名称都是占位符，说明这是模拟模式的响应
        placeholder_names = ["子任务名称", "Subtask Name", "子任务", "Subtask"]
        all_placeholders = all(
            item.get("name", "") in placeholder_names or 
            item.get("description", "").strip() in ["对子任务要做什么的详细说明", "Detailed description of what this step does"]
            for item in subtasks_data if isinstance(item, dict)
        )
        if all_placeholders and len(subtasks_data) > 0:
            logger.error("❌ 检测到占位符值，这可能是模拟模式的响应。回退到规则拆解。")
            complexity = self._estimate_task_complexity(task)
            return self._adaptive_decompose(task, complexity)

        # 将 LLM 的 JSON 转换为 Subtask 列表
        subtasks: List[Subtask] = []
        id_map: Dict[str, Subtask] = {}

        logger.info("="*80)
        logger.info("📋 任务拆解结果")
        logger.info("="*80)
        logger.info(f"任务ID: {task.task_id}")
        logger.info(f"解析得到的子任务数量: {len(subtasks_data)}")

        for idx, item in enumerate(subtasks_data):
            if not isinstance(item, dict):
                logger.warning(f"⚠️ 子任务 {idx} 不是字典格式，跳过")
                continue

            llm_id = item.get("id") or f"s{idx + 1}"
            name = item.get("name") or f"Subtask {idx + 1}"
            desc = item.get("description") or f"{name}: {task.description}"

            metadata = {
                "parent_task_id": task.task_id,
                "llm_id": llm_id,
                "depends_on": item.get("depends_on", []),
                "complexity_hint": item.get("complexity_hint"),
                "preferred_mode": item.get("preferred_mode"),
            }

            st = Subtask(
                name=name,
                description=desc,
                metadata=metadata,
            )
            subtasks.append(st)
            id_map[llm_id] = st
            
            # 记录每个子任务的详细信息
            logger.info(f"  子任务 {idx + 1}: {name}")
            logger.info(f"    ID: {llm_id}")
            logger.info(f"    描述: {desc[:100]}{'...' if len(desc) > 100 else ''}")
            logger.info(f"    依赖: {item.get('depends_on', [])}")
            logger.info(f"    复杂度提示: {item.get('complexity_hint', 'N/A')}")
            logger.info(f"    偏好模式: {item.get('preferred_mode', 'N/A')}")
        
        logger.info(f"✅ 成功创建 {len(subtasks)} 个子任务")
        logger.info("="*80)

        # 根据 LLM 的 depends_on 字段填充内部依赖关系
        for item in subtasks_data:
            if not isinstance(item, dict):
                continue
            llm_id = item.get("id")
            if not llm_id or llm_id not in id_map:
                continue

            st = id_map[llm_id]
            depends_on = item.get("depends_on", []) or []
            dependencies_internal: List[str] = []
            for dep_id in depends_on:
                dep_st = id_map.get(dep_id)
                if dep_st is not None:
                    dependencies_internal.append(dep_st.subtask_id)

            st.dependencies = dependencies_internal

        logger.info(f"✅ LLM 拆解完成，生成 {len(subtasks)} 个子任务")
        return subtasks
    
    def _rule_based_decompose(self, task: Task) -> List[Subtask]:
        """基于规则的任务拆解（增强版）"""
        subtasks = []
        rules = self.decomposition_rules.get(task.task_type, [])

        # ------------------------------
        # 🆕 为规则拆解补齐里程碑状态标签（让 StateTransitionGraph/StateCache 真正“动起来”）
        # - 先用阶段 phase labels（手工定义），后续可用环境观测聚类/修正
        # ------------------------------
        if task.task_type == TaskType.PLANNING:
            phases = ["analyze_state", "select_goal", "plan_strategy", "generate_actions", "verify"]
        elif task.task_type == TaskType.GENERAL:
            phases = ["understand_env", "prioritize_goals", "select_action", "verify"]
        else:
            # 其他类型按“步骤序列”兜底
            phases = ["phase_0", "phase_1", "phase_2", "phase_3", "phase_4"]
        
        for i, rule in enumerate(rules):
            subtask = Subtask(
                name=rule["name"],
                description=f"{rule['name']}: {task.description}",
                metadata={
                    "parent_task_id": task.task_id,
                    "order": i,
                    "complexity_hint": rule["complexity"],
                    "rule_dependencies": rule["dependencies"]
                }
            )

            # 🆕 phase labels（pre/post）
            pre_idx = min(i, len(phases) - 2) if len(phases) >= 2 else 0
            post_idx = min(i + 1, len(phases) - 1) if len(phases) >= 2 else 0
            subtask.pre_state_label = phases[pre_idx]
            subtask.post_state_label = phases[post_idx]
            
            # 设置依赖关系
            if rule["dependencies"]:
                subtask.dependencies = [
                    subtasks[dep_idx].subtask_id 
                    for dep_idx in rule["dependencies"]
                ]
            
            subtasks.append(subtask)
        
        return subtasks
    
    def _heuristic_decompose(self, task: Task) -> List[Subtask]:
        """
        启发式任务拆解（增强版）
        
        算法:
        1. 识别序列标记
        2. 检测关键动词
        3. 智能分割
        """
        description = task.description
        steps = []
        
        # 方法1: 检测序列标记
        if any(kw in description for kw in ["首先", "然后", "最后", "接着"]):
            steps = self._split_by_sequence_markers(description)
        
        # 方法2: 检测多个动作
        elif self._has_multiple_actions(description):
            steps = self._split_by_punctuation(description)
        
        # 方法3: 默认拆解
        else:
            steps = self._default_split(description)
        
        # 创建子任务
        subtasks = []
        for i, step in enumerate(steps):
            subtask = Subtask(
                name=f"步骤{i+1}",
                description=step,
                metadata={
                    "parent_task_id": task.task_id,
                    "order": i,
                    "decomposition_method": "heuristic"
                }
            )
            subtasks.append(subtask)
        
        return subtasks
    
    def _split_by_sequence_markers(self, description: str) -> List[str]:
        """根据序列标记分割"""
        markers = ["首先", "然后", "接着", "最后", "同时"]
        pattern = "|".join(markers)
        steps = re.split(pattern, description)
        return [s.strip() for s in steps if s.strip()]
    
    def _has_multiple_actions(self, description: str) -> bool:
        """检测是否包含多个动作"""
        action_count = 0
        for keywords in self.keywords.values():
            for keyword in keywords:
                if keyword in description:
                    action_count += 1
        return action_count >= 2
    
    def _split_by_punctuation(self, description: str) -> List[str]:
        """根据标点符号分割"""
        steps = re.split(r'[，。；,]', description)
        return [s.strip() for s in steps if s.strip()]
    
    def _default_split(self, description: str) -> List[str]:
        """默认拆解策略（优化版 - 减少过度拆解）"""
        # 只拆成2个步骤而不是3个，避免过度拆解
        return [
            f"执行: {description}",
            f"验证: {description}"
        ]
    
    def _identify_dependencies(self, subtasks: List[Subtask], description: str):
        """
        自动识别依赖关系
        
        算法:
        1. 检测并行标记
        2. 默认顺序依赖
        """
        # 如果已经有依赖关系，跳过
        if any(subtask.dependencies for subtask in subtasks):
            return
        
        # 检测并行标记
        if "同时" in description or "并行" in description:
            return  # 无依赖
        
        # 默认顺序依赖：每个任务依赖于前一个
        for i in range(1, len(subtasks)):
            subtasks[i].dependencies = [subtasks[i-1].subtask_id]
    
    def _estimate_complexity(self, subtasks: List[Subtask]):
        """
        评估子任务复杂度
        
        评估因素:
        1. 描述长度
        2. 依赖关系数量
        3. 基础复杂度
        """
        for subtask in subtasks:
            # 如果已有复杂度提示，使用它
            if "complexity_hint" in subtask.metadata:
                continue
            
            # 计算复杂度
            desc_len = len(subtask.description)
            dep_count = len(subtask.dependencies)
            
            # 简单的线性评估
            complexity = min(1.0, (
                0.3 * (desc_len / 100) +
                0.3 * (dep_count / 3) +
                0.4  # 基础复杂度
            ))
            
            subtask.metadata["estimated_complexity"] = complexity
    
    def _count_dependencies(self, subtasks: List[Subtask]) -> int:
        """统计依赖关系数量"""
        return sum(len(st.dependencies) for st in subtasks)
    
    # ==================== 强化学习方法 ====================
    
    def _encode_state(self, task: Task) -> str:
        """将任务编码为RL状态"""
        task_type = task.task_type.value
        desc_len_bucket = len(task.description) // 50
        has_complex = any(kw in task.description for kw in ["分析", "生成", "规划"])
        return f"{task_type}_{desc_len_bucket}_{int(has_complex)}"
    
    def _select_action(self, state: str) -> int:
        """
        ε-greedy策略选择动作
        
        动作空间:
        0: 规则基拆解
        1: 启发式拆解
        2: 细粒度拆解
        3: 粗粒度拆解
        """
        # 探索
        if random.random() < self.epsilon:
            return random.randint(0, 3)
        
        # 利用
        if state in self.q_table:
            q_values = self.q_table[state]
            return max(q_values.items(), key=lambda x: x[1])[0]
        else:
            self.q_table[state] = {i: 0.0 for i in range(4)}
            return random.randint(0, 3)
    
    def _execute_rl_action(self, task: Task, action: int) -> List[Subtask]:
        """执行RL选择的动作"""
        if action == 0:
            return self._rule_based_decompose(task) if task.task_type in self.decomposition_rules else self._heuristic_decompose(task)
        elif action == 1:
            return self._heuristic_decompose(task)
        elif action == 2:
            return self._fine_grained_decompose(task)
        else:
            return self._coarse_grained_decompose(task)
    
    def _fine_grained_decompose(self, task: Task) -> List[Subtask]:
        """细粒度拆解（更多子任务）"""
        subtasks = self._heuristic_decompose(task)
        refined = []
        for st in subtasks:
            if len(st.description) > 50:
                mid = len(st.description) // 2
                refined.append(Subtask(
                    name=f"{st.name}_A",
                    description=st.description[:mid],
                    metadata=st.metadata
                ))
                refined.append(Subtask(
                    name=f"{st.name}_B",
                    description=st.description[mid:],
                    metadata=st.metadata
                ))
            else:
                refined.append(st)
        return refined
    
    def _coarse_grained_decompose(self, task: Task) -> List[Subtask]:
        """粗粒度拆解（更少子任务）"""
        return [
            Subtask(
                name="准备与分析",
                description=f"准备和分析: {task.description}",
                metadata={"parent_task_id": task.task_id, "order": 0}
            ),
            Subtask(
                name="执行与验证",
                description=f"执行和验证: {task.description}",
                metadata={"parent_task_id": task.task_id, "order": 1}
            )
        ]
    
    def _record_experience(self, state: str, action: int, task: Task, subtasks: List[Subtask]):
        """记录经验到回放缓冲区"""
        self.experience_buffer.append({
            "state": state,
            "action": action,
            "task_id": task.task_id,
            "num_subtasks": len(subtasks)
        })
        if len(self.experience_buffer) > 1000:
            self.experience_buffer.pop(0)
    
    def update_q_value(self, task_id: str, reward: float):
        """
        更新Q值
        
        Q(s,a) ← Q(s,a) + α[r + γ·max Q(s',a') - Q(s,a)]
        """
        if not self.enable_rl:
            return
        
        experience = next((exp for exp in self.experience_buffer if exp["task_id"] == task_id), None)
        if not experience:
            return
        
        state = experience["state"]
        action = experience["action"]
        current_q = self.q_table[state][action]
        new_q = current_q + self.learning_rate * (reward - current_q)
        self.q_table[state][action] = new_q
        self.epsilon = max(self.min_epsilon, self.epsilon * self.epsilon_decay)
        
        logger.info(f"Q值更新: 状态={state}, 动作={action}, 奖励={reward:.2f}, 新Q={new_q:.3f}")
    
    def calculate_reward(self, subtasks: List[Subtask], execution_results: Dict) -> float:
        """
        计算奖励函数
        
        奖励 = 成功率 * 0.6 + 效率 * 0.4
        """
        success_count = sum(1 for st in subtasks if execution_results.get(st.subtask_id, {}).get("success", False))
        success_rate = success_count / len(subtasks) if subtasks else 0
        
        # 效率（子任务数量适中）
        optimal_count = 4
        efficiency = 1.0 - abs(len(subtasks) - optimal_count) / optimal_count
        efficiency = max(0, efficiency)
        
        return 0.6 * success_rate + 0.4 * efficiency
    
    def _load_q_table(self) -> Dict:
        """加载Q表"""
        if os.path.exists(self.q_table_file):
            try:
                with open(self.q_table_file, 'r') as f:
                    data = json.load(f)
                    return {state: {int(k): v for k, v in actions.items()} for state, actions in data.items()}
            except:
                pass
        return {}
    
    def save_q_table(self):
        """保存Q表"""
        if not self.enable_rl:
            return
        try:
            data = {state: {str(k): v for k, v in actions.items()} for state, actions in self.q_table.items()}
            with open(self.q_table_file, 'w') as f:
                json.dump(data, f, indent=2)
            logger.info(f"Q表已保存: {len(self.q_table)}个状态")
        except Exception as e:
            logger.error(f"保存Q表失败: {e}")
    
    def get_rl_statistics(self) -> Dict[str, Any]:
        """获取RL统计信息"""
        if not self.enable_rl:
            return {}
        
        return {
            "q_table_size": len(self.q_table),
            "experience_buffer_size": len(self.experience_buffer),
            "epsilon": self.epsilon,
            "learning_rate": self.learning_rate,
            "avg_q_value": np.mean([v for actions in self.q_table.values() for v in actions.values()]) if self.q_table else 0.0
        }