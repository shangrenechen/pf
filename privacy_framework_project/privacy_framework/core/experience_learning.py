"""
经验学习模块 - 从历史执行中学习

功能:
- 记录成功和失败的模式
- 基于经验优化任务拆解
- Q-Learning强化学习
"""

import json
import os
import hashlib
import time
from typing import Dict, Any, List, Optional
from collections import defaultdict
from dataclasses import dataclass, asdict
from enum import Enum
import numpy as np

from ..utils.logger import default_logger as logger


@dataclass
class ExecutionExperience:
    """执行经验"""
    task_id: str
    task_type: str
    task_description: str
    plan: List[Dict[str, Any]]
    result: Dict[str, Any]
    execution_time: float
    steps: int
    success: bool
    timestamp: float


class ExperienceDatabase:
    """经验数据库"""
    
    def __init__(self, db_path: str = "experience_db.json"):
        self.db_path = db_path
        self.experiences: List[ExecutionExperience] = []
        self.success_patterns: Dict[str, List[ExecutionExperience]] = defaultdict(list)
        self.failure_patterns: Dict[str, List[ExecutionExperience]] = defaultdict(list)
        self._load()
    
    def _load(self):
        """加载经验数据"""
        if os.path.exists(self.db_path):
            try:
                with open(self.db_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.experiences = [
                        ExecutionExperience(**exp) for exp in data.get('experiences', [])
                    ]
                    self._index_patterns()
                    logger.info(f"✅ 加载了 {len(self.experiences)} 条经验")
            except Exception as e:
                logger.warning(f"⚠️  加载经验数据失败: {e}")
    
    def _index_patterns(self):
        """索引成功和失败模式"""
        for exp in self.experiences:
            key = self._get_task_key(exp)
            if exp.success:
                self.success_patterns[key].append(exp)
            else:
                self.failure_patterns[key].append(exp)
    
    def _get_task_key(self, exp: ExecutionExperience) -> str:
        """生成任务键（用于匹配相似任务）"""
        # 🔧 修复：基于任务类型和ID生成键，而不是描述
        # 这样可以确保相同任务的经验能被正确匹配
        key_str = f"{exp.task_type}:{exp.task_id}"
        return hashlib.md5(key_str.encode()).hexdigest()[:16]
    
    def save_experience(self, experience: ExecutionExperience):
        """保存执行经验"""
        self.experiences.append(experience)
        
        # 更新模式索引
        key = self._get_task_key(experience)
        if experience.success:
            self.success_patterns[key].append(experience)
        else:
            self.failure_patterns[key].append(experience)
        
        # 持久化
        self._save()
        
        logger.info(f"💾 保存经验: {experience.task_id} "
                   f"({'成功' if experience.success else '失败'})")
    
    def _serialize_for_json(self, obj: Any) -> Any:
        """
        递归序列化对象，将枚举转换为字符串值
        
        Args:
            obj: 要序列化的对象
            
        Returns:
            可JSON序列化的对象
        """
        if isinstance(obj, Enum):
            # 枚举类型：返回其值
            return obj.value
        elif isinstance(obj, dict):
            # 字典：递归处理每个值
            return {k: self._serialize_for_json(v) for k, v in obj.items()}
        elif isinstance(obj, (list, tuple)):
            # 列表或元组：递归处理每个元素
            return [self._serialize_for_json(item) for item in obj]
        elif hasattr(obj, '__dict__'):
            # 对象：尝试转换为字典
            try:
                return self._serialize_for_json(asdict(obj))
            except (TypeError, ValueError):
                # 如果无法转换为字典，尝试使用 to_dict 方法
                if hasattr(obj, 'to_dict'):
                    return self._serialize_for_json(obj.to_dict())
                # 否则返回字符串表示
                return str(obj)
        else:
            # 基本类型：直接返回
            return obj
    
    def _save(self):
        """保存到文件"""
        try:
            # 先转换为字典，然后序列化枚举
            experiences_data = []
            for exp in self.experiences:
                exp_dict = asdict(exp)
                # 递归处理枚举类型
                serialized_dict = self._serialize_for_json(exp_dict)
                experiences_data.append(serialized_dict)
            
            data = {
                'experiences': experiences_data
            }
            with open(self.db_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"❌ 保存经验数据失败: {e}")
            import traceback
            logger.error(f"   详细错误: {traceback.format_exc()}")
    
    def find_similar_tasks(self, task_id: str, task_type: str) -> List[ExecutionExperience]:
        """查找相似任务"""
        # 🔧 修复：使用task_id而不是task_description来匹配
        key_str = f"{task_type}:{task_id}"
        key = hashlib.md5(key_str.encode()).hexdigest()[:16]
        
        # 查找成功的相似任务
        similar = self.success_patterns.get(key, [])
        
        # 按成功率排序
        similar.sort(key=lambda x: (
            1.0 if x.success else 0.0,
            -x.execution_time  # 执行时间越短越好
        ), reverse=True)
        
        return similar[:5]  # 返回前5个最相似的
    
    def get_best_plan(self, task_id: str, task_type: str) -> Optional[List[Dict[str, Any]]]:
        """获取最优计划（基于历史经验）"""
        similar = self.find_similar_tasks(task_id, task_type)
        
        if similar:
            # 使用最成功的计划
            best = similar[0]
            logger.info(f"📚 找到相似任务经验: {best.task_id} "
                      f"(成功率: {best.success}, 步数: {best.steps})")
            return best.plan
        
        return None
    
    def get_failure_reasons(self, task_id: str, task_type: str) -> List[str]:
        """获取失败原因"""
        # 🔧 修复：使用task_id而不是task_description
        key_str = f"{task_type}:{task_id}"
        key = hashlib.md5(key_str.encode()).hexdigest()[:16]
        
        failures = self.failure_patterns.get(key, [])
        reasons = []
        
        for failure in failures:
            error = failure.result.get('error', '')
            if error and error not in reasons:
                reasons.append(error)
        
        return reasons


class QLearningOptimizer:
    """Q-Learning优化器"""
    
    def __init__(self, learning_rate: float = 0.1, 
                 discount_factor: float = 0.9,
                 epsilon: float = 0.2):
        self.learning_rate = learning_rate
        self.discount_factor = discount_factor
        self.epsilon = epsilon
        self.q_table: Dict[tuple, float] = {}
        self.q_table_file = "q_table.json"
        self._load_q_table()
    
    def _load_q_table(self):
        """加载Q表"""
        if os.path.exists(self.q_table_file):
            try:
                with open(self.q_table_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    # 将字符串键转换为元组
                    self.q_table = {
                        tuple(k.split('|')): v 
                        for k, v in data.items()
                    }
                    logger.info(f"✅ 加载Q表: {len(self.q_table)} 个状态-动作对")
            except Exception as e:
                logger.warning(f"⚠️  加载Q表失败: {e}")
    
    def _save_q_table(self):
        """保存Q表"""
        try:
            # 将元组键转换为字符串
            data = {
                '|'.join(k): v 
                for k, v in self.q_table.items()
            }
            with open(self.q_table_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            logger.error(f"❌ 保存Q表失败: {e}")
    
    def get_action(self, state: tuple) -> str:
        """根据状态选择动作（ε-贪心策略）"""
        if np.random.random() < self.epsilon:
            # 探索：随机选择
            return self._random_action()
        else:
            # 利用：选择Q值最高的动作
            return self._best_action(state)
    
    def _random_action(self) -> str:
        """随机动作"""
        actions = ['decompose_fine', 'decompose_coarse', 'decompose_medium']
        return np.random.choice(actions)
    
    def _best_action(self, state: tuple) -> str:
        """最佳动作"""
        best_value = float('-inf')
        best_action = None
        
        actions = ['decompose_fine', 'decompose_coarse', 'decompose_medium']
        
        for action in actions:
            key = state + (action,)
            value = self.q_table.get(key, 0.0)
            if value > best_value:
                best_value = value
                best_action = action
        
        return best_action or self._random_action()
    
    def update(self, state: tuple, action: str, reward: float, 
               next_state: tuple):
        """更新Q值"""
        key = state + (action,)
        
        # 获取当前Q值
        current_q = self.q_table.get(key, 0.0)
        
        # 获取下一状态的最大Q值
        next_max_q = max([
            self.q_table.get(next_state + (a,), 0.0)
            for a in ['decompose_fine', 'decompose_coarse', 'decompose_medium']
        ])
        
        # Q-Learning更新公式
        new_q = current_q + self.learning_rate * (
            reward + self.discount_factor * next_max_q - current_q
        )
        
        self.q_table[key] = new_q
        
        # 定期保存
        if len(self.q_table) % 10 == 0:
            self._save_q_table()
    
    def calculate_reward(self, success: bool, steps: int, 
                        expected_steps: int) -> float:
        """计算奖励"""
        if success:
            # 成功：奖励基于效率
            efficiency = max(0, 1.0 - (steps / expected_steps))
            return 10.0 * efficiency
        else:
            # 失败：惩罚
            return -5.0


class ExperienceLearning:
    """经验学习主类"""
    
    def __init__(self, enable_rl: bool = True):
        self.db = ExperienceDatabase()
        self.rl_optimizer = QLearningOptimizer() if enable_rl else None
        self.enable_rl = enable_rl
    
    def learn_from_execution(self, task_id: str, task_type: str,
                            task_description: str, plan: List[Dict[str, Any]],
                            result: Dict[str, Any], execution_time: float,
                            steps: int):
        """从执行中学习"""
        success = result.get('status') == 'success'
        normalized_plan = self._normalize_plan(plan)
        
        experience = ExecutionExperience(
            task_id=task_id,
            task_type=task_type,
            task_description=task_description,
            plan=normalized_plan,
            result=result,
            execution_time=execution_time,
            steps=steps,
            success=success,
            timestamp=time.time()
        )
        
        # 保存经验
        self.db.save_experience(experience)
        
        # RL学习
        if self.enable_rl and self.rl_optimizer:
            self._rl_learn(experience)
    
    def _rl_learn(self, experience: ExecutionExperience):
        """强化学习"""
        # 构建状态
        state = self._build_state(experience)
        
        # 计算奖励
        expected_steps = 100  # 预期步数（可以根据任务类型调整）
        reward = self.rl_optimizer.calculate_reward(
            experience.success,
            experience.steps,
            expected_steps
        )
        
        # 更新Q表（需要知道使用的动作，这里简化处理）
        # 实际应用中需要记录执行时选择的动作
        action = 'decompose_medium'  # 默认动作
        next_state = state  # 简化处理
        
        self.rl_optimizer.update(state, action, reward, next_state)
    
    def _build_state(self, experience: ExecutionExperience) -> tuple:
        """构建状态表示"""
        # 基于任务特征构建状态
        # 简化版本：使用任务类型和描述长度
        return (
            experience.task_type,
            str(len(experience.task_description)),
            str(len(experience.plan))
        )
    
    def get_optimal_plan(self, task_id: str, task_type: str) -> Optional[List[Dict[str, Any]]]:
        """获取最优计划"""
        # 🔧 修复：使用task_id而不是task_description
        # 从经验数据库获取
        plan = self.db.get_best_plan(task_id, task_type)
        
        if plan:
            normalized_plan = self._normalize_plan(plan)
            logger.info(f"📚 使用历史最优计划")
            return normalized_plan
        
        # 如果启用RL，使用Q-Learning选择策略
        if self.enable_rl and self.rl_optimizer:
            state = self._build_state_from_task(task_id, task_type)
            action = self.rl_optimizer.get_action(state)
            logger.info(f"🤖 RL选择策略: {action}")
        
        return None
    
    def _build_state_from_task(self, task_id: str, task_type: str) -> tuple:
        """从任务构建状态"""
        return (
            task_type,
            str(len(task_id)),
            '0'  # 计划长度未知
        )

    def _normalize_plan(self, plan: Any) -> List[Dict[str, Any]]:
        """确保经验计划包含结构化的动作信息"""
        normalized: List[Dict[str, Any]] = []
        if not isinstance(plan, list):
            return normalized
        for idx, action in enumerate(plan):
            if isinstance(action, dict):
                entry = action.copy()
                entry.setdefault('name', entry.get('description', f'action_{idx}'))
                metadata = entry.get('metadata') or {}
                entry['metadata'] = dict(metadata)
                entry.setdefault('action_type', entry['metadata'].get('action_type', 'generic'))
                if 'action_sequence' not in entry:
                    entry['action_sequence'] = entry.get('action_sequence', [])
                normalized.append(entry)
            else:
                entry = {
                    "name": str(action),
                    "description": str(action),
                    "action_type": "generic",
                    "metadata": {},
                    "action_sequence": []
                }
                normalized.append(entry)
        return normalized
    
    def get_failure_insights(self, task_id: str, task_type: str) -> Dict[str, Any]:
        """获取失败洞察"""
        # 🔧 修复：使用task_id而不是task_description
        reasons = self.db.get_failure_reasons(task_id, task_type)
        similar = self.db.find_similar_tasks(task_id, task_type)
        
        success_rate = sum(1 for exp in similar if exp.success) / len(similar) \
                      if similar else 0.0
        
        return {
            'failure_reasons': reasons,
            'success_rate': success_rate,
            'similar_tasks_count': len(similar),
            'recommendations': self._generate_recommendations(reasons, success_rate)
        }
    
    def _generate_recommendations(self, reasons: List[str], 
                                 success_rate: float) -> List[str]:
        """生成建议"""
        recommendations = []
        
        if success_rate < 0.3:
            recommendations.append("成功率较低，建议调整任务拆解策略")
        
        if 'prerequisite' in str(reasons).lower():
            recommendations.append("注意检查前置条件")
        
        if 'timeout' in str(reasons).lower():
            recommendations.append("执行超时，建议优化动作序列")
        
        return recommendations


# 导入time模块
import time
import uuid


class ExperienceQuality:
    """
    🆕 经验质量评估器
    
    评估经验的可靠性，过滤低质量经验
    """
    
    @staticmethod
    def assess_reliability(experience: Dict[str, Any]) -> float:
        """
        评估经验的可靠性分数 (0-1)
        
        Args:
            experience: 经验数据
            
        Returns:
            float: 可靠性分数，0表示完全不可靠，1表示完全可靠
        """
        reliability = 1.0
        
        # 因素1: 进度停滞警告
        progress_stall_count = experience.get('progress_stall_count', 0)
        if progress_stall_count > 5:
            # 停滞超过5次，可靠性降低70%
            reliability *= 0.3
            logger.debug(f"经验可靠性降低: 进度停滞{progress_stall_count}次")
        elif progress_stall_count > 2:
            # 停滞2-5次，可靠性降低30%
            reliability *= 0.7
        
        # 因素2: 评估结果可疑
        if experience.get('evaluation_suspicious', False):
            reliability *= 0.5
            logger.debug("经验可靠性降低: 评估结果被标记为可疑")
        
        # 因素3: 有动作但进度为0
        final_quantity = experience.get('final_quantity', 0)
        steps = experience.get('steps', 0)
        
        if final_quantity == 0 and steps > 10:
            # 执行了多步但进度为0，可能是评估器问题
            reliability *= 0.4
            logger.debug(f"经验可靠性降低: 执行{steps}步但进度为0")
        
        # 因素4: 任务失败但执行时间合理
        if not experience.get('success', False):
            execution_time = experience.get('execution_time', 0)
            if execution_time > 10 and execution_time < 300:  # 10秒到5分钟
                # 执行时间合理但失败，可能是评估器问题
                reliability *= 0.6
                logger.debug("经验可靠性降低: 执行时间合理但被标记为失败")
        
        return reliability
    
    @staticmethod
    def should_filter(experience: Dict[str, Any], threshold: float = 0.5) -> bool:
        """
        判断是否应该过滤该经验
        
        Args:
            experience: 经验数据
            threshold: 可靠性阈值，低于此值的经验将被过滤
            
        Returns:
            bool: 是否应该过滤
        """
        reliability = ExperienceQuality.assess_reliability(experience)
        return reliability < threshold

