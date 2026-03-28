#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
模型选择模块 - 根据多目标优化选择执行模式

优化特性:
    - 多目标优化：平衡复杂度、成本、延迟（已移除隐私评估依赖）
- Pareto最优解
- 自适应权重调整
- 历史性能反馈
"""
from typing import Dict, List, Tuple, Optional
import numpy as np
from collections import defaultdict
from ..models.subtask import Subtask, ExecutionMode
from ..utils.logger import default_logger as logger
from ..utils.config import default_config


class ModelSelector:
    """
    模型选择器（优化版）
    
    算法特性:
    - 多目标优化：考虑复杂度、隐私、成本、延迟等多个目标
    - Pareto最优：寻找多目标平衡的最优解
    - 自适应权重：根据历史性能动态调整权重
    - 性能反馈：从历史执行结果中学习
    """
    
    def __init__(self, config=None, enable_adaptive=True):
        """
        初始化模型选择器
        
        Args:
            config: 配置对象
            enable_adaptive: 是否启用自适应权重调整
        """
        self.config = config or default_config
        self.enable_adaptive = enable_adaptive
        
        # 基础权重配置
        self.weights = self._init_weights()
        
        # 执行模式的成本和性能配置
        self.mode_profiles = self._init_mode_profiles()
        
        # 历史性能数据
        self.performance_history = defaultdict(list)
        
        # 阈值配置
        self.local_threshold = self.config.get("model_selection.local_threshold", 0.4)
        self.sanitized_threshold = self.config.get("model_selection.sanitized_threshold", 0.7)
        
        logger.info(
            f"模型选择器初始化完成 [自适应模式: {enable_adaptive}]"
        )
    
    def _init_weights(self) -> Dict[str, float]:
        """初始化多目标权重"""
        # 隐私评估模块已删除：这里将 privacy 权重置 0，避免对 privacy_risk_score 的依赖。
        return {
            "complexity": 0.45,    # 任务复杂度
            "privacy": 0.0,        # 保留字段以兼容旧报告，但不参与决策
            "cost": 0.35,          # 执行成本
            "latency": 0.20,       # 延迟敏感度
        }
    
    def _init_mode_profiles(self) -> Dict[ExecutionMode, Dict[str, float]]:
        """
        初始化执行模式的性能配置
        
        每个模式的特征:
        - capability: 处理能力 (0-1)
        - cost: 成本 (0-1)
        - latency: 延迟 (0-1, 越低越好)
        - privacy_protection: 隐私保护能力 (0-1)
        """
        return {
            ExecutionMode.LOCAL: {
                "capability": 0.5,
                "cost": 0.1,
                "latency": 0.2,
                "privacy_protection": 1.0,
            },
            ExecutionMode.CLOUD: {
                "capability": 1.0,
                "cost": 0.5,
                "latency": 0.4,
                "privacy_protection": 0.3,
            },
            ExecutionMode.SANITIZED_CLOUD: {
                "capability": 0.9,
                "cost": 0.6,
                "latency": 0.5,
                "privacy_protection": 0.7,
            },
            ExecutionMode.SECURE_CONTAINER: {
                "capability": 0.8,
                "cost": 0.8,
                "latency": 0.6,
                "privacy_protection": 0.95,
            },
        }
    
    def estimate_complexity(self, subtask: Subtask) -> float:
        """
        估算子任务的复杂度（增强版）
        
        考虑因素:
        1. 文本长度
        2. 关键词复杂度
        3. 依赖关系数量
        4. 元数据提示
        
        Args:
            subtask: 子任务对象
        
        Returns:
            复杂度分数 (0-1)
        """
        text = f"{subtask.name} {subtask.description}"
        complexity = 0.0
        
        # 因素1: 文本长度
        text_len = len(text)
        if text_len > 500:
            complexity += 0.35
        elif text_len > 200:
            complexity += 0.25
        elif text_len > 100:
            complexity += 0.15
        else:
            complexity += 0.05
        
        # 因素2: 关键词复杂度
        complex_keywords = [
            "分析", "推理", "生成", "创作", "规划", "总结",
            "理解", "预测", "优化", "设计"
        ]
        simple_keywords = [
            "提取", "识别", "检测", "分类", "查找", "匹配"
        ]
        
        complex_count = sum(1 for kw in complex_keywords if kw in text)
        simple_count = sum(1 for kw in simple_keywords if kw in text)
        
        if complex_count > 0:
            complexity += min(0.4, complex_count * 0.15)
        elif simple_count > 0:
            complexity += min(0.2, simple_count * 0.1)
        
        # 因素3: 依赖关系数量
        dep_count = len(subtask.dependencies)
        complexity += min(0.15, dep_count * 0.05)
        
        # 因素4: 元数据提示
        if "complexity_hint" in subtask.metadata:
            hint = subtask.metadata["complexity_hint"]
            complexity = 0.7 * complexity + 0.3 * hint
        
        subtask.complexity_score = min(complexity, 1.0)
        return subtask.complexity_score
    
    def select_execution_mode(self, subtask: Subtask) -> ExecutionMode:
        """
        选择子任务的执行模式（多目标优化版）
        
        算法流程:
        1. 计算每个模式的多目标得分
        2. 寻找Pareto最优解
        3. 根据约束条件筛选
        4. 选择最佳模式
        
        Args:
            subtask: 子任务对象
        
        Returns:
            执行模式
        """
        # 步骤1: 计算每个模式的得分
        mode_scores = self._calculate_mode_scores(subtask)
        
        # 步骤2: 寻找Pareto最优解
        pareto_modes = self._find_pareto_optimal(mode_scores)
        
        # 步骤3: 应用约束条件
        feasible_modes = self._apply_constraints(pareto_modes, subtask)
        
        # 步骤4: 选择最佳模式
        if feasible_modes:
            best_mode = max(feasible_modes.items(), key=lambda x: x[1])[0]
        else:
            # 如果没有可行解，使用安全的默认选择
            best_mode = self._fallback_selection(subtask)
        
        subtask.execution_mode = best_mode
        
        # 记录详细信息
        subtask.metadata["mode_scores"] = mode_scores
        subtask.metadata["pareto_modes"] = list(pareto_modes.keys())
        
        logger.info(
            f"子任务 '{subtask.name}' - "
            f"复杂度: {subtask.complexity_score:.2f}, "
            f"隐私风险: {subtask.privacy_risk_score:.2f}, "
            f"选择模式: {best_mode.value}, "
            f"综合得分: {mode_scores[best_mode]:.3f}"
        )
        
        return best_mode
    
    def _calculate_mode_scores(
        self, 
        subtask: Subtask
    ) -> Dict[ExecutionMode, float]:
        """
        计算每个执行模式的多目标得分
        
        得分公式:
        score = Σ (weight_i * objective_i)
        """
        scores = {}
        
        for mode, profile in self.mode_profiles.items():
            # 目标1: 能力匹配度
            capability_score = self._score_capability(
                subtask.complexity_score, 
                profile["capability"]
            )
            
            # 目标2: 隐私保护（兼容项：不再依赖隐私评估，直接给满分）
            privacy_score = 1.0
            
            # 目标3: 成本效益
            cost_score = 1.0 - profile["cost"]  # 成本越低越好
            
            # 目标4: 延迟性能
            latency_score = 1.0 - profile["latency"]  # 延迟越低越好
            
            # 加权组合
            total_score = (
                self.weights["complexity"] * capability_score +
                self.weights["privacy"] * privacy_score +
                self.weights["cost"] * cost_score +
                self.weights["latency"] * latency_score
            )
            
            scores[mode] = total_score
        
        return scores
    
    def _score_capability(self, required: float, provided: float) -> float:
        """
        评估能力匹配度
        
        如果提供的能力 >= 需求，得分高
        如果提供的能力 < 需求，得分降低
        """
        if provided >= required:
            return 1.0
        else:
            return provided / required if required > 0 else 0.0
    
    def _score_privacy(self, risk: float, protection: float) -> float:
        """
        评估隐私保护匹配度
        
        风险越高，需要的保护能力越强
        """
        required_protection = risk
        if protection >= required_protection:
            return 1.0
        else:
            # 保护不足，得分降低
            return protection / required_protection if required_protection > 0 else 1.0
    
    def _find_pareto_optimal(
        self, 
        mode_scores: Dict[ExecutionMode, float]
    ) -> Dict[ExecutionMode, float]:
        """
        寻找Pareto最优解
        
        Pareto最优：没有其他解在所有目标上都更优
        
        简化实现：选择得分前N的模式
        """
        # 按得分排序
        sorted_modes = sorted(
            mode_scores.items(), 
            key=lambda x: x[1], 
            reverse=True
        )
        
        # 选择前3个作为Pareto最优集
        pareto_set = dict(sorted_modes[:3])
        
        return pareto_set
    
    def _apply_constraints(
        self,
        candidate_modes: Dict[ExecutionMode, float],
        subtask: Subtask
    ) -> Dict[ExecutionMode, float]:
        """
        应用约束条件
        
        约束条件:
        1. 高隐私风险任务不能使用普通云端
        2. 高复杂度任务需要足够的计算能力
        3. 用户偏好设置
        """
        feasible = {}
        
        # 隐私约束已移除：仅保留通用可行性过滤（目前不做额外过滤）
        for mode, score in candidate_modes.items():
            feasible[mode] = score
        
        return feasible
    
    def _fallback_selection(self, subtask: Subtask) -> ExecutionMode:
        """
        回退选择策略
        
        当没有可行解时，使用安全的默认选择
        """
        if subtask.complexity_score > 0.7:
            return ExecutionMode.CLOUD
        else:
            return ExecutionMode.LOCAL
    
    def update_performance(
        self, 
        subtask: Subtask, 
        execution_time: float,
        success: bool
    ):
        """
        更新性能历史数据
        
        用于自适应权重调整
        
        Args:
            subtask: 子任务对象
            execution_time: 执行时间
            success: 是否成功
        """
        mode = subtask.execution_mode
        
        self.performance_history[mode].append({
            "complexity": subtask.complexity_score,
            "privacy_risk": subtask.privacy_risk_score,
            "execution_time": execution_time,
            "success": success
        })
        
        # 如果启用自适应，调整权重
        if self.enable_adaptive and len(self.performance_history[mode]) > 10:
            self._adapt_weights()
    
    def _adapt_weights(self):
        """
        自适应权重调整
        
        根据历史性能数据调整目标权重
        """
        # 简化实现：根据成功率调整
        total_success = 0
        total_count = 0
        
        for mode_history in self.performance_history.values():
            for record in mode_history[-20:]:  # 最近20条
                total_count += 1
                if record["success"]:
                    total_success += 1
        
        if total_count > 0:
            success_rate = total_success / total_count
            
            # 如果成功率低，增加隐私和能力的权重
            if success_rate < 0.8:
                self.weights["privacy"] = min(0.5, self.weights["privacy"] * 1.1)
                self.weights["complexity"] = min(0.4, self.weights["complexity"] * 1.1)
                
                # 重新归一化
                total = sum(self.weights.values())
                for key in self.weights:
                    self.weights[key] /= total
                
                logger.info(f"自适应权重调整: {self.weights}")
    
    def get_selection_report(self, subtask: Subtask) -> Dict[str, any]:
        """
        生成模型选择报告
        
        Returns:
            包含详细选择信息的字典
        """
        return {
            "subtask_name": subtask.name,
            "complexity_score": subtask.complexity_score,
            "privacy_risk_score": subtask.privacy_risk_score,
            "selected_mode": subtask.execution_mode.value,
            "mode_scores": subtask.metadata.get("mode_scores", {}),
            "pareto_modes": subtask.metadata.get("pareto_modes", []),
            "current_weights": self.weights.copy(),
        }