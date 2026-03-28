"""
实时反馈循环模块 - 核心优化组件

功能:
- 实时监控任务执行
- 动态调整执行计划
- 检测卡住和低效情况
- 进度监控和停滞检测
"""

from typing import Dict, Any, List, Optional
from dataclasses import dataclass
from enum import Enum
import time
from collections import deque

from ..utils.logger import default_logger as logger


class FeedbackType(Enum):
    """反馈类型"""
    SUCCESS = "success"
    PARTIAL_SUCCESS = "partial_success"
    FAILURE = "failure"
    STUCK = "stuck"
    INEFFICIENT = "inefficient"
    PREREQUISITE_MISSING = "prerequisite_missing"
    PROGRESS_STALLED = "progress_stalled"  # 🆕 进度停滞
    EXPLORATION_STALLED = "exploration_stalled"  # 🆕 探索停滞


@dataclass
class Feedback:
    """执行反馈"""
    type: FeedbackType
    subtask_name: str
    message: str
    progress: float  # 0.0 - 1.0
    needs_adjustment: bool = False
    recommendation: Optional[str] = None
    metrics: Optional[Dict[str, Any]] = None


class FeedbackLoop:
    """实时反馈循环"""
    
    def __init__(self, stuck_threshold: int = 10, efficiency_threshold: float = 0.3):
        """
        初始化反馈循环
        
        Args:
            stuck_threshold: 检测卡住的步数阈值
            efficiency_threshold: 效率阈值（低于此值认为低效）
        """
        self.stuck_threshold = stuck_threshold
        self.efficiency_threshold = efficiency_threshold
        self.progress_history = deque(maxlen=20)  # 最近20步的进度历史
        self.action_history = deque(maxlen=50)  # 最近50个动作历史
        self.stuck_counter = 0
        
        # 🆕 进度监控相关
        self.task_progress_history = deque(maxlen=10)  # 任务进度历史（如 3/5）
        self.progress_stall_counter = 0  # 进度停滞计数器
        self.last_task_progress = None  # 上次的任务进度
        self.last_evaluation_result = None  # 上次的评估结果
        self.recent_action_types = deque(maxlen=10)  # 🆕 最近的动作类型
        
        # 🆕 探索状态监控相关
        self.exploration_history = deque(maxlen=20)  # 探索状态历史 (room, status)
        self.exploration_stall_counter = 0  # 探索停滞计数器
        self.last_exploration_state = None  # 上次的探索状态
        
        # 🆕 旋转操作监控相关
        self.rotation_action_history = deque(maxlen=20)  # 旋转动作历史
        self.rotation_counter = 0  # 连续旋转次数计数器
        self.max_rotation_attempts = 3  # 最大旋转尝试次数（默认3次）
        self.rotation_stall_threshold = 5  # 旋转停滞阈值（连续5次旋转无进展）
        
    def analyze(self, subtask_result: Dict[str, Any], 
                current_obs: Dict[str, Any],
                previous_obs: Optional[Dict[str, Any]] = None,
                evaluation_result: Optional[Dict[str, Any]] = None) -> Feedback:
        """
        分析执行结果并生成反馈
        
        Args:
            subtask_result: 子任务执行结果
            current_obs: 当前游戏观察
            previous_obs: 之前的游戏观察（用于比较）
            evaluation_result: 🆕 任务评估结果（包含进度信息）
            
        Returns:
            Feedback: 反馈对象
        """
        status = subtask_result.get('status', 'unknown')
        subtask_name = subtask_result.get('subtask_name', 'unknown')
        
        # 🆕 记录动作类型
        action_type = subtask_result.get('action_type', 'unknown')
        self.recent_action_types.append(action_type)
        self.action_history.append({
            'action_type': action_type,
            'subtask_name': subtask_name,
            'status': status
        })
        
        # 🆕 更新评估结果
        if evaluation_result:
            self.last_evaluation_result = evaluation_result
            # 提取任务进度（如 current_quantity/target_quantity）
            current_qty = evaluation_result.get('current_quantity', 0)
            target_qty = evaluation_result.get('target_quantity', 0)
            if target_qty > 0:
                task_progress = (current_qty, target_qty)
                self.task_progress_history.append(task_progress)
                self.last_task_progress = task_progress
        
        # 计算进度
        progress = self._calculate_progress(subtask_result, current_obs, evaluation_result)
        self.progress_history.append(progress)
        
        # 🆕 检测旋转操作过度（优先检测，因为旋转容易卡住）
        is_rotation_excessive = self._detect_excessive_rotation(subtask_result)
        
        # 🆕 检测探索停滞（优先检测，因为探索是基础）
        is_exploration_stalled = self._detect_exploration_stall(current_obs, previous_obs)
        
        # 🆕 检测进度停滞
        is_progress_stalled = self._detect_progress_stall(evaluation_result)
        
        # 🆕 检测空步进循环（增强版）
        is_stuck = self._detect_stuck() or self._detect_empty_step_loop(subtask_result)
        
        # 检测低效
        is_inefficient = self._detect_inefficiency(progress)
        
        # 生成反馈
        recommendation = None  # 初始化recommendation变量
        if is_rotation_excessive:
            # 🆕 旋转操作过度：提供针对性建议
            feedback_type = FeedbackType.STUCK
            message = f"⚠️  旋转操作过度：连续执行了 {self.rotation_counter} 次旋转操作，可能陷入循环"
            needs_adjustment = True
            recommendation = (
                "检测到大量旋转操作，可能陷入旋转循环。\n"
                "建议：\n"
                "1. 跳过当前旋转操作，直接进行下一步（抓取或放置）\n"
                "2. 如果旋转是为了调整物品方向，考虑接受当前方向\n"
                "3. 检查物品是否已经可以抓取/放置，无需继续旋转\n"
                "4. 重新评估任务目标，可能需要不同的策略"
            )
        elif is_exploration_stalled:
            # 🆕 探索停滞：提供针对性建议
            feedback_type = FeedbackType.EXPLORATION_STALLED
            message = f"⚠️  探索停滞：当前房间探索状态一直未更新"
            needs_adjustment = True
            recommendation = (
                "探索状态一直未更新，可能卡在移动阶段或探索动作无效。\n"
                "建议：\n"
                "1. 切换到其他未探索的房间\n"
                "2. 如果当前房间有目标物体，优先抓取物体而非继续探索\n"
                "3. 检查是否需要先完成其他任务（如抓取容器）"
            )
        elif is_progress_stalled:
            # 🆕 进度停滞：提供针对性的建议
            feedback_type = FeedbackType.PROGRESS_STALLED
            message = f"⚠️  进度停滞：{subtask_name} 执行后进度未增加"
            needs_adjustment = True
            
            # 根据任务类型提供针对性建议
            task_type = subtask_result.get('task_type', 'unknown')
            if task_type == 'water' or 'water' in subtask_name.lower():
                recommendation = (
                    "进度没有增加，可能重复浇水了已浇过的作物。\n"
                    "建议：\n"
                    "1. 重新识别未浇水的作物（检查state=0或unwatered=true）\n"
                    "2. 避免重复浇水已浇过的作物\n"
                    "3. 寻找其他未浇水的作物位置"
                )
            elif task_type == 'harvest' or 'harvest' in subtask_name.lower():
                recommendation = (
                    "进度没有增加，可能重复收获了已收获的作物。\n"
                    "建议：重新识别成熟的、未收获的作物"
                )
            else:
                recommendation = (
                    "进度没有增加，可能重复执行了已完成的动作。\n"
                    "建议：\n"
                    "1. 检查目标状态是否已满足\n"
                    "2. 寻找其他未完成的目标\n"
                    "3. 重新评估当前进度"
                )
        elif status == 'success':
            feedback_type = FeedbackType.SUCCESS
            message = f"子任务 {subtask_name} 执行成功"
            needs_adjustment = False
            recommendation = None  # 成功时不需要建议
        elif status == 'partial_success':
            feedback_type = FeedbackType.PARTIAL_SUCCESS
            message = f"子任务 {subtask_name} 部分成功"
            needs_adjustment = True
            recommendation = "检查是否满足所有条件，可能需要调整策略"
        elif is_stuck:
            feedback_type = FeedbackType.STUCK
            message = f"检测到卡住：{subtask_name} 在 {self.stuck_counter} 步内无进展"
            needs_adjustment = True
            recommendation = "尝试不同的策略或跳过当前步骤"
        elif is_inefficient:
            feedback_type = FeedbackType.INEFFICIENT
            message = f"执行效率低：{subtask_name} 进度缓慢"
            needs_adjustment = True
            recommendation = "优化动作序列或合并重复操作"
        elif status == 'prerequisite_missing':
            feedback_type = FeedbackType.PREREQUISITE_MISSING
            message = f"缺少前置条件：{subtask_name}"
            needs_adjustment = True
            recommendation = "先完成前置任务"
        else:
            feedback_type = FeedbackType.FAILURE
            message = f"子任务 {subtask_name} 执行失败"
            needs_adjustment = True
            recommendation = "检查错误原因并重试"
        
        feedback = Feedback(
            type=feedback_type,
            subtask_name=subtask_name,
            message=message,
            progress=progress,
            needs_adjustment=needs_adjustment,
            recommendation=recommendation,
            metrics={
                'stuck_counter': self.stuck_counter,
                'progress_stall_counter': self.progress_stall_counter,  # 🆕
                'efficiency': self._calculate_efficiency(),
                'progress_trend': self._get_progress_trend(),
                'task_progress': self.last_task_progress,  # 🆕
                'exploration_stall_counter': self.exploration_stall_counter,  # 🆕
                'last_exploration_state': self.last_exploration_state,  # 🆕
                'rotation_counter': self.rotation_counter,  # 🆕
                'rotation_stall_detected': is_rotation_excessive,  # 🆕
            }
        )
        
        logger.info(f"📊 反馈分析: {feedback.message}")
        if feedback.recommendation:
            logger.info(f"   💡 建议: {feedback.recommendation}")
        
        return feedback
    
    def _calculate_progress(self, result: Dict[str, Any], obs: Dict[str, Any],
                           evaluation_result: Optional[Dict[str, Any]] = None) -> float:
        """
        计算当前进度
        
        Args:
            result: 子任务执行结果
            obs: 游戏观察
            evaluation_result: 🆕 任务评估结果
        """
        # 🆕 优先从评估结果中提取进度
        if evaluation_result:
            current_qty = evaluation_result.get('current_quantity', 0)
            target_qty = evaluation_result.get('target_quantity', 0)
            if target_qty > 0:
                return float(current_qty) / float(target_qty)
        
        # 从结果中提取进度信息
        if 'progress' in result:
            return float(result['progress'])
        
        # 从观察中推断进度
        if 'task_progress' in obs:
            return float(obs['task_progress'])
        
        # 默认返回0.5（不确定）
        return 0.5
    
    def _detect_progress_stall(self, evaluation_result: Optional[Dict[str, Any]] = None) -> bool:
        """
        🆕 检测进度是否停滞
        
        修复：区分"任务已完成"和"真正的进度停滞"
        
        Args:
            evaluation_result: 任务评估结果
            
        Returns:
            bool: 是否停滞
        """
        if not evaluation_result:
            return False
        
        current_qty = evaluation_result.get('current_quantity', 0)
        target_qty = evaluation_result.get('target_quantity', 0)
        is_suspicious = evaluation_result.get('is_suspicious', False)
        
        if target_qty <= 0:
            return False
        
        # 🔧 修复：如果任务已完成（current_qty == target_qty），不认为是停滞
        if current_qty >= target_qty:
            logger.info(f"✅ 任务已完成: {current_qty}/{target_qty}，重置停滞计数器")
            self.progress_stall_counter = 0
            return False
        
        current_progress = (current_qty, target_qty)
        
        # 检查进度是否与上次相同
        if self.last_task_progress:
            last_qty, last_target = self.last_task_progress
            
            # 如果数量没有增加，说明进度停滞
            if current_qty == last_qty and target_qty == last_target:
                self.progress_stall_counter += 1
                
                # 🆕 检查是否有有效动作
                has_meaningful_actions = self._has_meaningful_actions()
                
                # 如果评估结果被标记为可疑，且有有效动作，不认为是真正的停滞
                if is_suspicious and has_meaningful_actions:
                    logger.warning(
                        f"⚠️  进度未变 {current_qty}/{target_qty}，"
                        f"但检测到有效动作，可能是评估器时机问题（停滞次数: {self.progress_stall_counter}）"
                    )
                    # 不认为是真正的停滞，但记录警告
                    return False
                
                logger.warning(
                    f"⚠️  进度停滞检测: 当前进度 {current_qty}/{target_qty} "
                    f"与上次相同（停滞次数: {self.progress_stall_counter}）"
                )
                return True
        
        # 进度有增加，重置计数器
        if current_qty > (self.last_task_progress[0] if self.last_task_progress else 0):
            self.progress_stall_counter = 0
        
        return False
    
    def _detect_stuck(self) -> bool:
        """检测是否卡住"""
        if len(self.progress_history) < self.stuck_threshold:
            return False
        
        # 检查最近N步是否有进展
        recent_progress = list(self.progress_history)[-self.stuck_threshold:]
        if len(set(recent_progress)) == 1:  # 所有值相同
            self.stuck_counter += 1
            return True
        
        self.stuck_counter = 0
        return False
    
    def _detect_empty_step_loop(self, subtask_result: Dict[str, Any]) -> bool:
        """
        🆕 检测空步进循环（只有replicant_step，没有其他有效操作）
        
        检测逻辑：
        1. 检查最近的动作历史中是否只有replicant_step类型的动作
        2. 如果连续多次只有空步进，认为陷入循环
        
        Args:
            subtask_result: 子任务执行结果
            
        Returns:
            bool: 是否检测到空步进循环
        """
        # 检查动作类型
        action_type = subtask_result.get('action_type', 'unknown')
        subtask_name = subtask_result.get('subtask_name', '')
        
        # 如果动作类型是wait或unknown，且连续多次，可能是空步进
        if action_type in ['wait', 'unknown']:
            # 检查最近的动作历史
            if len(self.action_history) >= 5:
                recent_actions = list(self.action_history)[-5:]
                wait_count = sum(1 for a in recent_actions 
                               if a.get('action_type') in ['wait', 'unknown'])
                
                # 如果最近5个动作中有4个以上是wait/unknown，认为可能陷入空步进循环
                if wait_count >= 4:
                    logger.warning(
                        f"⚠️  检测到空步进循环：最近5个动作中有 {wait_count} 个是wait/unknown"
                    )
                    return True
        
        return False
    
    def _detect_excessive_rotation(self, subtask_result: Dict[str, Any]) -> bool:
        """
        🆕 检测旋转操作是否过度
        
        检测逻辑：
        1. 识别旋转相关动作（rotate, 调整方向等）
        2. 统计连续旋转次数
        3. 如果超过阈值，认为旋转过度
        
        Args:
            subtask_result: 子任务执行结果
            
        Returns:
            bool: 是否旋转过度
        """
        action_type = subtask_result.get('action_type', 'unknown')
        subtask_name = subtask_result.get('subtask_name', '')
        
        # 检查是否是旋转相关动作
        is_rotation = (
            'rotate' in action_type.lower() or 
            'rotate' in subtask_name.lower() or
            '旋转' in subtask_name or
            '调整' in subtask_name and '方向' in subtask_name
        )
        
        if is_rotation:
            self.rotation_counter += 1
            self.rotation_action_history.append({
                'action_type': action_type,
                'subtask_name': subtask_name,
                'timestamp': time.time()
            })
            
            # 检查是否超过阈值
            if self.rotation_counter >= self.rotation_stall_threshold:
                logger.warning(
                    f"⚠️  检测到旋转操作过度：连续执行了 {self.rotation_counter} 次旋转操作"
                )
                return True
        else:
            # 如果不是旋转操作，检查是否有进展
            # 如果执行了其他有效操作（如grasp, put），重置旋转计数器
            if action_type in ['grasp', 'put', 'navigate', 'explore', 'transport']:
                if self.rotation_counter > 0:
                    logger.info(
                        f"✅ 执行了有效操作 {action_type}，重置旋转计数器（之前: {self.rotation_counter}）"
                    )
                self.rotation_counter = 0
        
        return False
    
    def _detect_inefficiency(self, current_progress: float) -> bool:
        """检测是否低效"""
        if len(self.progress_history) < 5:
            return False
        
        # 计算平均进度变化率
        recent = list(self.progress_history)[-5:]
        progress_rate = (recent[-1] - recent[0]) / len(recent)
        
        return progress_rate < self.efficiency_threshold
    
    def _calculate_efficiency(self) -> float:
        """计算当前效率"""
        if len(self.progress_history) < 2:
            return 1.0
        
        # 计算进度变化率
        recent = list(self.progress_history)[-10:]
        if len(recent) < 2:
            return 1.0
        
        progress_rate = (recent[-1] - recent[0]) / len(recent)
        return max(0.0, min(1.0, progress_rate * 10))  # 归一化到0-1
    
    def _get_progress_trend(self) -> str:
        """获取进度趋势"""
        if len(self.progress_history) < 3:
            return "unknown"
        
        recent = list(self.progress_history)[-3:]
        if recent[-1] > recent[0]:
            return "improving"
        elif recent[-1] < recent[0]:
            return "declining"
        else:
            return "stable"
    
    def _has_meaningful_actions(self) -> bool:
        """
        🆕 检查最近是否有有效的动作
        
        Returns:
            bool: 是否有有效动作
        """
        if len(self.recent_action_types) < 3:
            return False
        
        # 关键动作类型
        key_actions = {'use', 'harvest', 'plant', 'water', 'move', 'grasp', 'navigate', 'explore'}
        
        # 检查最近5个动作中是否有关键动作
        recent_5 = list(self.recent_action_types)[-5:]
        meaningful_count = sum(1 for action in recent_5 if action in key_actions)
        
        # 如果有至少一个关键动作，认为有有效动作
        return meaningful_count > 0
    
    def _detect_exploration_stall(self, current_obs: Dict[str, Any], 
                                  previous_obs: Optional[Dict[str, Any]] = None) -> bool:
        """
        🆕 检测探索是否停滞
        
        检测逻辑：
        1. 如果当前房间探索状态一直是'part'，且执行了很多次explore动作
        2. 如果一直停留在同一房间，且探索状态未更新
        3. 如果探索动作执行多次但状态未从'part'变为'all'
        
        Args:
            current_obs: 当前观察
            previous_obs: 之前的观察
            
        Returns:
            bool: 是否探索停滞
        """
        if not current_obs:
            return False
        
        current_room = current_obs.get('room')
        rooms_explored = current_obs.get('rooms_explored', {})
        
        if not current_room or not rooms_explored:
            return False
        
        # 提取房间名称（去除格式）
        room_name = current_room
        if '<' in room_name and '>' in room_name:
            start = room_name.find('<') + 1
            end = room_name.find('>')
            if start > 0 and end > start:
                room_name = room_name[start:end]
        elif '(' in room_name:
            room_name = room_name.split('(')[0].strip()
        
        # 获取当前房间的探索状态
        current_status = rooms_explored.get(room_name, 'none')
        
        # 记录探索状态历史
        self.exploration_history.append((room_name, current_status))
        self.last_exploration_state = (room_name, current_status)
        
        # 检测1：如果状态一直是'part'，且执行了很多次explore动作
        if current_status == 'part':
            # 统计最近explore动作的次数
            explore_count = sum(1 for action_type in self.recent_action_types 
                              if action_type == 'explore')
            
            # 检查历史中是否有相同的状态
            if len(self.exploration_history) >= 5:
                recent_states = list(self.exploration_history)[-5:]
                same_status_count = sum(1 for r, s in recent_states 
                                      if r == room_name and s == 'part')
                
                # 如果连续5次都是'part'，且执行了很多次explore
                if same_status_count >= 5 and explore_count >= 10:
                    self.exploration_stall_counter += 1
                    logger.warning(
                        f"⚠️  探索停滞检测: 房间 {room_name} 状态一直是'part'，"
                        f"已执行 {explore_count} 次explore动作（停滞次数: {self.exploration_stall_counter}）"
                    )
                    return True
        
        # 检测2：如果一直停留在同一房间，且探索状态未更新
        if previous_obs:
            previous_room = previous_obs.get('room')
            if previous_room == current_room:
                previous_rooms_explored = previous_obs.get('rooms_explored', {})
                previous_status = previous_rooms_explored.get(room_name, 'none')
                
                # 如果状态没有变化，且执行了很多次explore
                if previous_status == current_status and current_status == 'part':
                    explore_count = sum(1 for action_type in self.recent_action_types 
                                      if action_type == 'explore')
                    if explore_count >= 8:
                        self.exploration_stall_counter += 1
                        logger.warning(
                            f"⚠️  探索停滞检测: 房间 {room_name} 状态未更新 "
                            f"（{previous_status} -> {current_status}），"
                            f"已执行 {explore_count} 次explore动作（停滞次数: {self.exploration_stall_counter}）"
                        )
                        return True
        
        # 如果探索状态有更新，重置计数器
        if current_status == 'all':
            self.exploration_stall_counter = 0
        
        return False
    
    def reset(self):
        """重置反馈循环状态"""
        self.progress_history.clear()
        self.action_history.clear()
        self.task_progress_history.clear()  # 🆕
        self.stuck_counter = 0
        self.progress_stall_counter = 0  # 🆕
        self.last_task_progress = None  # 🆕
        self.last_evaluation_result = None  # 🆕
        self.recent_action_types.clear()  # 🆕
        self.exploration_history.clear()  # 🆕
        self.exploration_stall_counter = 0  # 🆕
        self.last_exploration_state = None  # 🆕
        self.rotation_action_history.clear()  # 🆕
        self.rotation_counter = 0  # 🆕
        logger.info("反馈循环已重置")


class PlanAdjuster:
    """计划调整器"""
    
    def __init__(self):
        self.adjustment_history = []
    
    def adjust(self, plan: List[Any], feedback: Feedback, 
               current_obs: Dict[str, Any],
               progress_stall_clear_threshold: int = 10) -> List[Any]:
        """
        根据反馈调整计划
        
        Args:
            plan: 当前计划（子任务列表）
            feedback: 反馈信息
            current_obs: 当前游戏观察
            progress_stall_clear_threshold: 进度停滞多少次才清空计划（默认10，避免频繁重规划）
            
        Returns:
            调整后的计划
        """
        logger.info(f"🔧 调整计划: {feedback.message}")
        
        if feedback.type == FeedbackType.EXPLORATION_STALLED:
            # 🆕 探索停滞：强制切换到其他房间
            adjusted_plan = self._handle_exploration_stall(plan, feedback, current_obs)
        elif feedback.type == FeedbackType.PROGRESS_STALLED:
            # 🆕 进度停滞：提供针对性调整（使用可配置的清空计划阈值）
            adjusted_plan = self._handle_progress_stall(
                plan, feedback, current_obs,
                progress_stall_clear_threshold=progress_stall_clear_threshold,
            )
        elif feedback.type == FeedbackType.STUCK:
            # 卡住：跳过当前步骤或尝试替代方案
            adjusted_plan = self._handle_stuck(plan, feedback, current_obs)
        elif feedback.type == FeedbackType.PREREQUISITE_MISSING:
            # 缺少前置条件：重新排序或添加前置任务
            adjusted_plan = self._handle_prerequisite(plan, feedback, current_obs)
        elif feedback.type == FeedbackType.INEFFICIENT:
            # 低效：优化动作序列
            adjusted_plan = self._optimize_sequence(plan, feedback, current_obs)
        elif feedback.type == FeedbackType.FAILURE:
            # 失败：重试或使用替代方案
            adjusted_plan = self._handle_failure(plan, feedback, current_obs)
        else:
            # 其他情况：微调
            adjusted_plan = self._minor_adjustment(plan, feedback, current_obs)
        
        self.adjustment_history.append({
            'feedback': feedback,
            'original_plan_size': len(plan),
            'adjusted_plan_size': len(adjusted_plan),
            'timestamp': time.time()
        })
        
        return adjusted_plan
    
    def _handle_exploration_stall(self, plan: List[Any], feedback: Feedback,
                                  obs: Dict[str, Any]) -> List[Any]:
        """
        🆕 处理探索停滞：强制切换到其他房间
        
        当检测到探索停滞时，调整计划以避免继续在当前房间探索
        """
        logger.info(f"   🔄 处理探索停滞: {feedback.message}")
        
        current_room = obs.get('room')
        rooms_explored = obs.get('rooms_explored', {})
        
        if not current_room or not rooms_explored:
            return plan
        
        # 提取当前房间名称
        room_name = current_room
        if '<' in room_name and '>' in room_name:
            start = room_name.find('<') + 1
            end = room_name.find('>')
            if start > 0 and end > start:
                room_name = room_name[start:end]
        elif '(' in room_name:
            room_name = room_name.split('(')[0].strip()
        
        # 找到未探索或部分探索的房间
        unexplored_rooms = []
        for room, status in rooms_explored.items():
            if room != room_name and status != 'all':
                unexplored_rooms.append(room)
        
        if unexplored_rooms:
            # 优先选择未探索的房间（status == 'none' 或不在rooms_explored中）
            target_room = None
            for room in unexplored_rooms:
                if rooms_explored.get(room, 'none') == 'none':
                    target_room = room
                    break
            
            # 如果没有完全未探索的房间，选择部分探索的房间
            if not target_room:
                target_room = unexplored_rooms[0]
            
            logger.info(f"   🚀 强制切换到未探索房间: {target_room}")
            logger.info(f"   💡 提示：当前房间 {room_name} 探索停滞，切换到 {target_room}")
            
            # 创建导航动作（由于plan是PlanStep列表，需要创建新的PlanStep）
            # 这里简化处理：清空计划，让Agent重新规划时会优先选择其他房间
            plan.clear()
            logger.info(f"   📋 清空计划，强制重新规划（将优先选择 {target_room}）")
        else:
            logger.warning(f"   ⚠️  没有其他未探索的房间，保持原计划")
        
        return plan
    
    def _handle_progress_stall(self, plan: List[Any], feedback: Feedback,
                               obs: Dict[str, Any],
                               progress_stall_clear_threshold: int = 10) -> List[Any]:
        """
        🆕 处理进度停滞情况
        
        修复：检查任务是否已完成，如果已完成则不跳过计划。
        仅当连续停滞次数 >= progress_stall_clear_threshold 时才清空计划，避免频繁重规划。
        """
        logger.info(f"   🔄 处理进度停滞: {feedback.message}")
        
        # 🔧 修复：检查任务是否已完成
        task_progress = feedback.metrics.get('task_progress', None)
        if task_progress:
            current_qty, target_qty = task_progress
            if current_qty >= target_qty:
                logger.info(f"   ✅ 任务已完成 ({current_qty}/{target_qty})，不需调整计划")
                return plan  # 任务已完成，不需调整
        
        # 获取停滞次数
        stall_count = feedback.metrics.get('progress_stall_counter', 0)
        
        # 🆕 仅当停滞次数 >= 可配置阈值时才清空计划（默认 10），减少一次 episode 内 LLM_plan 的无效重规划
        if stall_count >= progress_stall_clear_threshold:
            logger.warning(
                f"   ⚠️  进度连续停滞 {stall_count} 次 (阈值={progress_stall_clear_threshold})，清空计划强制重新规划"
            )
            logger.info("   💡 提示：任务可能需要不同的动作类型（如interact而非move）")
            plan.clear()
            return plan
        
        # 根据任务类型调整策略
        task_type = feedback.metrics.get('task_progress', (0, 0))
        
        # 策略1: 如果是浇水任务，添加"重新识别未浇水作物"的子任务
        if 'water' in feedback.subtask_name.lower():
            logger.info("   💡 添加重新识别未浇水作物的步骤")
            # 这里可以插入一个重新识别的子任务
            # 由于plan是Subtask列表，需要创建新的Subtask对象
            # 暂时跳过当前步骤，让Agent重新规划
        
        # 策略2: 跳过可能导致重复的动作
        if plan:
            current_subtask = plan[0]
            logger.info(f"   ⏭️  跳过可能导致重复的动作: {current_subtask.name}")
            plan = plan[1:]  # 跳过当前步骤
        
        # 策略3: 如果反馈有建议，记录到日志
        if feedback.recommendation:
            logger.info(f"   📋 调整建议: {feedback.recommendation}")
        
        return plan
    
    def _handle_stuck(self, plan: List[Any], feedback: Feedback, 
                     obs: Dict[str, Any]) -> List[Any]:
        """
        处理卡住情况
        
        增强版：
        - 检测旋转操作过度，跳过旋转步骤
        - 提供针对性的替代方案
        """
        # 🆕 检查是否是旋转操作过度
        rotation_stall_detected = feedback.metrics.get('rotation_stall_detected', False)
        rotation_counter = feedback.metrics.get('rotation_counter', 0)
        
        if rotation_stall_detected and rotation_counter >= 5:
            logger.warning(f"   🔄 检测到旋转操作过度（{rotation_counter}次），跳过所有旋转相关步骤")
            
            # 策略1: 移除所有旋转相关的步骤
            original_count = len(plan)
            plan = [
                s for s in plan 
                if not (
                    'rotate' in s.name.lower() or 
                    '旋转' in s.name or 
                    '调整' in s.name and '方向' in s.name
                )
            ]
            removed_count = original_count - len(plan)
            if removed_count > 0:
                logger.info(f"   ✅ 已移除 {removed_count} 个旋转相关步骤")
            
            # 策略2: 如果计划为空，保持至少一个非旋转步骤
            if not plan:
                logger.warning("   ⚠️  移除旋转步骤后计划为空，保持原计划但标记跳过旋转")
                # 不返回空计划，而是返回原计划但跳过第一个旋转步骤
                return plan
        
        # 找到当前卡住的子任务
        stuck_subtask = None
        for subtask in plan:
            if subtask.name == feedback.subtask_name:
                stuck_subtask = subtask
                break
        
        if stuck_subtask:
            # 策略1: 跳过当前步骤
            logger.info(f"   ⏭️  跳过卡住的步骤: {stuck_subtask.name}")
            plan = [s for s in plan if s.name != stuck_subtask.name]
            
            # 策略2: 如果可能，添加替代方案
            alternative = self._find_alternative(stuck_subtask, obs)
            if alternative:
                logger.info(f"   🔄 添加替代方案: {alternative.name}")
                plan.insert(0, alternative)
        
        return plan
    
    def _handle_prerequisite(self, plan: List[Any], feedback: Feedback,
                            obs: Dict[str, Any]) -> List[Any]:
        """处理缺少前置条件"""
        # 识别并添加前置任务
        missing_prereq = self._identify_prerequisites(feedback.subtask_name, obs)
        
        if missing_prereq:
            # 将前置任务插入到计划前面
            for prereq in reversed(missing_prereq):
                if prereq not in [s.name for s in plan]:
                    logger.info(f"   ➕ 添加前置任务: {prereq}")
                    # 这里需要创建前置任务对象
                    # plan.insert(0, create_subtask(prereq))
        
        return plan
    
    def _optimize_sequence(self, plan: List[Any], feedback: Feedback,
                          obs: Dict[str, Any]) -> List[Any]:
        """优化动作序列"""
        # 合并重复动作
        plan = self._merge_duplicates(plan)
        
        # 重新排序以提高效率
        plan = self._reorder_for_efficiency(plan, obs)
        
        return plan
    
    def _handle_failure(self, plan: List[Any], feedback: Feedback,
                       obs: Dict[str, Any]) -> List[Any]:
        """处理失败情况"""
        # 找到失败的任务
        failed_subtask = None
        for subtask in plan:
            if subtask.name == feedback.subtask_name:
                failed_subtask = subtask
                break
        
        if failed_subtask:
            # 尝试使用替代方案
            alternative = self._find_alternative(failed_subtask, obs)
            if alternative:
                logger.info(f"   🔄 使用替代方案: {alternative.name}")
                plan = [s if s.name != failed_subtask.name else alternative 
                       for s in plan]
            else:
                # 如果没有替代方案，标记为需要重试
                logger.info(f"   🔁 标记重试: {failed_subtask.name}")
                failed_subtask.metadata['retry'] = True
                failed_subtask.metadata['retry_count'] = \
                    failed_subtask.metadata.get('retry_count', 0) + 1
        
        return plan
    
    def _minor_adjustment(self, plan: List[Any], feedback: Feedback,
                         obs: Dict[str, Any]) -> List[Any]:
        """微调计划"""
        # 根据反馈微调参数
        if feedback.recommendation:
            logger.info(f"   📝 微调: {feedback.recommendation}")
        
        return plan
    
    def _find_alternative(self, subtask: Any, obs: Dict[str, Any]) -> Optional[Any]:
        """查找替代方案"""
        # 根据子任务类型和当前状态查找替代方案
        # 这里需要实现具体的替代方案查找逻辑
        return None
    
    def _identify_prerequisites(self, subtask_name: str, 
                               obs: Dict[str, Any]) -> List[str]:
        """识别前置条件"""
        # 根据子任务名称和当前状态识别前置条件
        # 这里需要实现具体的前置条件识别逻辑
        return []
    
    def _merge_duplicates(self, plan: List[Any]) -> List[Any]:
        """合并重复动作"""
        # 识别并合并重复的子任务
        seen = set()
        merged = []
        for subtask in plan:
            key = (subtask.name, str(subtask.metadata))
            if key not in seen:
                seen.add(key)
                merged.append(subtask)
            else:
                # 合并重复项
                logger.info(f"   🔗 合并重复: {subtask.name}")
        return merged
    
    def _reorder_for_efficiency(self, plan: List[Any], 
                                obs: Dict[str, Any]) -> List[Any]:
        """重新排序以提高效率"""
        # 根据当前位置和目标位置优化顺序
        # 使用贪心算法或路径规划算法
        return plan

