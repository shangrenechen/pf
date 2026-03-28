"""
ALFRED动作执行器 - 将框架子任务转换为ALFRED动作序列
"""

from typing import Dict, Any, List, Optional, Tuple
import numpy as np
from ..models.subtask import Subtask, ExecutionMode
from ..executors.base_executor import BaseExecutor
from ..utils.logger import default_logger as logger


class ALFREDActionExecutor(BaseExecutor):
    """
    ALFRED动作执行器
    
    将框架的子任务转换为ALFRED动作序列（MoveAhead, PickupObject等）
    """
    
    # 子任务类型到ALFRED动作的映射
    SUBTASK_TO_ACTIONS = {
        "导航": ["MoveAhead", "RotateLeft", "RotateRight", "LookUp", "LookDown"],
        "感知": [],  # 感知不产生动作，只是观察
        "抓取": ["PickupObject"],
        "放置": ["PutObject"],
        "打开": ["OpenObject"],
        "关闭": ["CloseObject"],
        "切换": ["ToggleObject"],
        "切片": ["SliceObject"],
        "清洁": ["CleanObject"],
        "加热": ["HeatObject"],
        "冷却": ["CoolObject"],
        "打破": ["BreakObject"],
    }
    
    def __init__(self, env_bridge=None):
        """
        初始化动作执行器
        
        Args:
            env_bridge: ALFREDEnvironmentBridge实例
        """
        super().__init__()
        self.env_bridge = env_bridge
        self.action_history = []
        logger.info("ALFRED动作执行器已初始化")
    
    def set_env_bridge(self, env_bridge):
        """设置环境桥接器"""
        self.env_bridge = env_bridge
        logger.info("✅ 环境桥接器已绑定到动作执行器")
    
    def execute(self, subtask: Subtask) -> Dict[str, Any]:
        """
        执行子任务，生成ALFRED动作序列
        
        Args:
            subtask: 要执行的子任务
            
        Returns:
            Dict: 执行结果，包含生成的动作序列
        """
        logger.info(f"🎮 执行ALFRED动作: {subtask.name}")
        
        try:
            # 根据子任务的类型和元数据生成动作
            action_type = subtask.metadata.get("action_type", "generic")
            action_sequence = []
            
            if action_type == "navigation":
                action_sequence = self._generate_navigation_actions(subtask)
            elif action_type == "perception":
                # 感知不产生动作，只是观察
                action_sequence = []
            elif action_type == "interaction":
                action_sequence = self._generate_interaction_actions(subtask)
            elif action_type == "pickup":
                action_sequence = self._generate_pickup_actions(subtask)
            elif action_type == "put":
                action_sequence = self._generate_put_actions(subtask)
            else:
                action_sequence = self._generate_generic_actions(subtask)
            
            # 记录执行历史
            self.action_history.append({
                "subtask_name": subtask.name,
                "action_type": action_type,
                "action_sequence": action_sequence,
            })
            
            result = {
                "action_sequence": action_sequence,
                "subtask_name": subtask.name,
                "status": "success" if action_sequence else "no_action_needed",
            }
            
            subtask.result = result
            logger.info(f"✅ 生成动作序列: {len(action_sequence)} 个动作")
            
            return result
        except Exception as e:
            error_msg = f"执行动作失败: {str(e)}"
            logger.error(error_msg)
            subtask.result = {"status": "error", "error": error_msg}
            return subtask.result
    
    def _generate_navigation_actions(self, subtask: Subtask) -> List[Dict[str, Any]]:
        """生成导航动作序列"""
        actions = []
        metadata = subtask.metadata
        
        # 目标位置
        target_location = metadata.get("target_location", "")
        direction = metadata.get("direction", "")
        distance = metadata.get("distance", 0)
        
        # 根据描述生成导航动作
        description = subtask.description.lower()
        
        if "turn left" in description or "向左转" in description:
            actions.append({"action": "RotateLeft"})
        elif "turn right" in description or "向右转" in description:
            actions.append({"action": "RotateRight"})
        elif "look up" in description or "向上看" in description:
            actions.append({"action": "LookUp"})
        elif "look down" in description or "向下看" in description:
            actions.append({"action": "LookDown"})
        elif "move forward" in description or "move ahead" in description or "前进" in description:
            actions.append({"action": "MoveAhead"})
        elif "move back" in description or "后退" in description:
            actions.append({"action": "MoveBack"})
        else:
            # 默认前进
            actions.append({"action": "MoveAhead"})
        
        return actions
    
    def _generate_interaction_actions(self, subtask: Subtask) -> List[Dict[str, Any]]:
        """生成交互动作序列"""
        actions = []
        metadata = subtask.metadata
        description = subtask.description.lower()
        
        # 提取目标物体ID
        object_id = metadata.get("object_id", "")
        object_type = metadata.get("object_type", "")
        
        # 根据描述确定交互类型
        if "open" in description or "打开" in description:
            actions.append({
                "action": "OpenObject",
                "object_id": object_id,
            })
        elif "close" in description or "关闭" in description:
            actions.append({
                "action": "CloseObject",
                "object_id": object_id,
            })
        elif "toggle" in description or "切换" in description:
            actions.append({
                "action": "ToggleObject",
                "object_id": object_id,
            })
        elif "clean" in description or "清洁" in description:
            actions.append({
                "action": "CleanObject",
                "object_id": object_id,
            })
        elif "heat" in description or "cook" in description or "加热" in description:
            actions.append({
                "action": "HeatObject",
                "object_id": object_id,
            })
        elif "cool" in description or "chill" in description or "冷却" in description:
            actions.append({
                "action": "CoolObject",
                "object_id": object_id,
            })
        elif "slice" in description or "cut" in description or "切片" in description:
            actions.append({
                "action": "SliceObject",
                "object_id": object_id,
            })
        elif "break" in description or "打破" in description:
            actions.append({
                "action": "BreakObject",
                "object_id": object_id,
            })
        
        return actions
    
    def _generate_pickup_actions(self, subtask: Subtask) -> List[Dict[str, Any]]:
        """生成抓取动作序列"""
        actions = []
        metadata = subtask.metadata
        
        object_id = metadata.get("object_id", "")
        mask = metadata.get("mask", None)
        
        action = {
            "action": "PickupObject",
            "object_id": object_id,
        }
        
        # 添加交互mask（如果提供）
        if mask is not None:
            if isinstance(mask, np.ndarray):
                action["mask"] = mask
            else:
                logger.warning(f"Mask格式不正确: {type(mask)}")
        
        actions.append(action)
        return actions
    
    def _generate_put_actions(self, subtask: Subtask) -> List[Dict[str, Any]]:
        """生成放置动作序列"""
        actions = []
        metadata = subtask.metadata
        
        target_object_id = metadata.get("target_object_id", "")
        receptacle_id = metadata.get("receptacle_id", "")
        mask = metadata.get("mask", None)
        
        # PutObject需要指定receptacle
        action = {
            "action": "PutObject",
            "object_id": target_object_id,
            "receptacle_object_id": receptacle_id,
        }
        
        # 添加交互mask（如果提供）
        if mask is not None:
            if isinstance(mask, np.ndarray):
                action["mask"] = mask
            else:
                logger.warning(f"Mask格式不正确: {type(mask)}")
        
        actions.append(action)
        return actions
    
    def _generate_generic_actions(self, subtask: Subtask) -> List[Dict[str, Any]]:
        """生成通用动作序列（基于描述）"""
        actions = []
        description = subtask.description.lower()
        metadata = subtask.metadata
        
        # 尝试从描述中推断动作类型
        if "pick up" in description or "grab" in description or "抓取" in description:
            return self._generate_pickup_actions(subtask)
        elif "put" in description or "place" in description or "放置" in description:
            return self._generate_put_actions(subtask)
        elif "go to" in description or "move to" in description or "前往" in description:
            return self._generate_navigation_actions(subtask)
        else:
            # 无法推断，返回空序列（由LLM生成的plan中包含具体动作）
            logger.warning(f"无法从描述推断动作类型: {subtask.description}")
            return []
    
    def execute_action_sequence(self, action_sequence: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        执行动作序列
        
        Args:
            action_sequence: 动作序列
            
        Returns:
            List[Dict]: 执行结果列表
        """
        if self.env_bridge is None:
            logger.error("环境桥接器未设置，无法执行动作")
            return []
        
        results = []
        for action in action_sequence:
            result = self.env_bridge.execute_action(action)
            results.append(result)
            
            # 如果动作失败，可能需要停止
            if not result.get("success", False):
                logger.warning(f"动作执行失败: {action.get('action', 'unknown')}")
                # 可以选择继续或停止
        
        return results
    
    def get_action_history(self) -> List[Dict[str, Any]]:
        """获取动作执行历史"""
        return self.action_history.copy()
    
    def clear_action_history(self):
        """清空动作执行历史"""
        self.action_history.clear()
        logger.info("✅ 动作执行历史已清空")

