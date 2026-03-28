"""
ALFRED环境桥接器 - 连接AI2THOR环境和框架
"""

from typing import Dict, Any, List, Optional, Tuple
import numpy as np
from ..utils.logger import default_logger as logger


class ALFREDEnvironmentBridge:
    """
    ALFRED环境桥接器
    
    负责在AI2THOR环境和框架之间转换数据格式
    """
    
    def __init__(self, thor_env=None):
        """
        初始化环境桥接器
        
        Args:
            thor_env: AI2THOR环境实例（ThorEnv）
        """
        self.env = thor_env
        logger.info("ALFRED环境桥接器已初始化")
    
    def set_env(self, thor_env):
        """设置AI2THOR环境实例"""
        self.env = thor_env
        logger.info("✅ AI2THOR环境已绑定")
    
    def get_observation(self) -> Dict[str, Any]:
        """
        获取当前观察并转换为框架格式
        
        Returns:
            Dict: 框架格式的观察
        """
        if self.env is None or self.env.last_event is None:
            logger.warning("环境未初始化或没有事件数据")
            return self._empty_observation()
        
        event = self.env.last_event
        
        # 提取RGB图像
        rgb = None
        if hasattr(event, 'frame'):
            rgb = event.frame
        elif hasattr(event, 'frames') and len(event.frames) > 0:
            rgb = event.frames[0]
        
        # 提取深度图像（如果可用）
        depth = None
        if hasattr(event, 'depth_frame'):
            depth = event.depth_frame
        
        # 提取场景状态
        scene_state = self._extract_scene_state(event)
        
        # 提取物体信息
        objects = self._extract_objects(event)
        
        # 提取Agent状态
        agent_state = self._extract_agent_state(event)
        
        # 构建框架格式的观察
        observation = {
            "rgb": rgb,
            "depth": depth,
            "scene_state": scene_state,
            "objects": objects,
            "agent_state": agent_state,
            "metadata": {
                "success": getattr(event, 'metadata', {}).get('lastActionSuccess', False),
                "error_message": getattr(event, 'metadata', {}).get('errorMessage', ''),
            }
        }
        
        return observation
    
    def _extract_scene_state(self, event) -> Dict[str, Any]:
        """提取场景状态"""
        metadata = getattr(event, 'metadata', {})
        
        return {
            "scene_name": metadata.get('sceneName', ''),
            "agent_position": metadata.get('agent', {}).get('position', {}),
            "agent_rotation": metadata.get('agent', {}).get('rotation', {}),
            "camera_position": metadata.get('cameraPosition', {}),
            "camera_horizon": metadata.get('cameraHorizon', 0),
        }
    
    def _extract_objects(self, event) -> List[Dict[str, Any]]:
        """提取物体列表"""
        metadata = getattr(event, 'metadata', {})
        objects = metadata.get('objects', [])
        
        object_list = []
        for obj in objects:
            object_list.append({
                "object_id": obj.get('objectId', ''),
                "object_type": obj.get('objectType', ''),
                "position": obj.get('position', {}),
                "rotation": obj.get('rotation', {}),
                "visible": obj.get('visible', False),
                "distance": obj.get('distance', float('inf')),
                "receptacle": obj.get('receptacle', False),
                "pickupable": obj.get('pickupable', False),
                "toggleable": obj.get('toggleable', False),
                "openable": obj.get('openable', False),
                "is_open": obj.get('isOpen', False),
                "is_heated": obj.get('isHeated', False),
                "is_cooled": obj.get('isCooled', False),
                "dirtyable": obj.get('dirtyable', False),
                "is_dirty": obj.get('isDirty', False),
            })
        
        return object_list
    
    def _extract_agent_state(self, event) -> Dict[str, Any]:
        """提取Agent状态"""
        metadata = getattr(event, 'metadata', {})
        agent = metadata.get('agent', {})
        
        # 获取手持物体
        inventory_objects = []
        if hasattr(self.env, 'inventory_objects'):
            inventory_objects = self.env.inventory_objects
        
        return {
            "position": agent.get('position', {}),
            "rotation": agent.get('rotation', {}),
            "camera_horizon": metadata.get('cameraHorizon', 0),
            "holding_objects": inventory_objects,
        }
    
    def execute_action(self, action: Dict[str, Any]) -> Dict[str, Any]:
        """
        执行动作并返回结果
        
        Args:
            action: 框架格式的动作（需要转换为ALFRED格式）
            
        Returns:
            Dict: 执行结果
        """
        if self.env is None:
            logger.error("环境未初始化，无法执行动作")
            return {"success": False, "error": "Environment not initialized"}
        
        # 将框架动作转换为ALFRED动作格式
        alfred_action = self._convert_to_alfred_action(action)
        
        # 执行动作
        try:
            action_name = alfred_action.get("action", "unknown")
            logger.debug(f"🔧 环境桥接器执行动作: {action_name}")
            
            event = self.env.step(alfred_action)
            
            # 检查执行是否成功
            metadata = getattr(event, 'metadata', {})
            success = metadata.get('lastActionSuccess', False)
            error_message = metadata.get('errorMessage', '')
            
            # 🆕 详细记录执行结果
            if success:
                logger.debug(f"✅ 动作执行成功: {action_name}")
            else:
                logger.warning(f"❌ 动作执行失败: {action_name}, 错误: {error_message}")
            
            # 更新观察
            observation = self.get_observation()
            
            return {
                "success": success,
                "error_message": error_message,
                "observation": observation,
                "event": event,
                "action_name": action_name,  # 🆕 添加动作名称，方便日志记录
            }
        except Exception as e:
            logger.error(f"❌ 执行动作异常: {action_name if 'action_name' in locals() else 'unknown'}, 异常: {e}")
            return {
                "success": False,
                "error": str(e),
                "error_message": str(e),
                "observation": self.get_observation(),
            }
    
    def _convert_to_alfred_action(self, action: Dict[str, Any]) -> Dict[str, Any]:
        """
        将框架动作转换为ALFRED动作格式
        
        ALFRED动作格式:
        {
            "action": "MoveAhead",
            # 或
            "action": "PickupObject",
            "objectId": "...",
            "mask": ...  # 交互mask（numpy array）
        }
        
        Args:
            action: 框架格式的动作
            
        Returns:
            Dict: ALFRED格式的动作
        """
        action_type = action.get("action_type", "")
        action_name = action.get("action", "")
        
        # 基础动作映射
        action_mapping = {
            "MoveAhead": "MoveAhead",
            "MoveBack": "MoveBack",
            "RotateLeft": "RotateLeft",
            "RotateRight": "RotateRight",
            "RotateLookUp": "LookUp",
            "RotateLookDown": "LookDown",
            "PickupObject": "PickupObject",
            "PutObject": "PutObject",
            "ToggleObject": "ToggleObjectOn",  # 或 ToggleObjectOff
            "OpenObject": "OpenObject",
            "CloseObject": "CloseObject",
            "SliceObject": "SliceObject",
            "CleanObject": "CleanObject",
            "HeatObject": "HeatObject",
            "CoolObject": "CoolObject",
            "BreakObject": "BreakObject",
        }
        
        # 构建ALFRED动作
        alfred_action = {
            "action": action_mapping.get(action_name, action_name),
        }
        
        # 添加对象ID（如果有）
        if "object_id" in action:
            alfred_action["objectId"] = action["object_id"]
        
        # 添加交互mask（如果有）
        if "mask" in action:
            alfred_action["objectId"] = action.get("object_id", "")
            # mask需要是numpy array格式
            if isinstance(action["mask"], np.ndarray):
                alfred_action["objectMask"] = action["mask"]
            else:
                logger.warning(f"Mask格式不正确: {type(action['mask'])}")
        
        # 特殊处理Toggle动作
        if action_name in ["ToggleObject", "ToggleObjectOn", "ToggleObjectOff"]:
            if "toggle_state" in action:
                alfred_action["action"] = "ToggleObjectOn" if action["toggle_state"] else "ToggleObjectOff"
            else:
                # 默认使用ToggleObject
                alfred_action["action"] = "ToggleObject"
        
        return alfred_action
    
    def reset(self, scene_name_or_num, **kwargs) -> Dict[str, Any]:
        """
        重置环境
        
        Args:
            scene_name_or_num: 场景名称或编号
            **kwargs: 其他重置参数
            
        Returns:
            Dict: 初始观察
        """
        if self.env is None:
            logger.error("环境未初始化，无法重置")
            return self._empty_observation()
        
        try:
            event = self.env.reset(scene_name_or_num, **kwargs)
            observation = self.get_observation()
            logger.info(f"✅ 环境已重置: {scene_name_or_num}")
            return observation
        except Exception as e:
            logger.error(f"重置环境失败: {e}")
            return self._empty_observation()
    
    def _empty_observation(self) -> Dict[str, Any]:
        """返回空的观察"""
        return {
            "rgb": None,
            "depth": None,
            "scene_state": {},
            "objects": [],
            "agent_state": {},
            "metadata": {
                "success": False,
                "error_message": "Environment not initialized",
            }
        }
    
    def get_visible_objects(self) -> List[Dict[str, Any]]:
        """获取当前可见的物体"""
        observation = self.get_observation()
        objects = observation.get("objects", [])
        return [obj for obj in objects if obj.get("visible", False)]
    
    def get_held_objects(self) -> List[str]:
        """获取当前手持的物体"""
        agent_state = self.get_observation().get("agent_state", {})
        return agent_state.get("holding_objects", [])
    
    def is_object_visible(self, object_id: str) -> bool:
        """检查物体是否可见"""
        visible_objects = self.get_visible_objects()
        return any(obj.get("object_id") == object_id for obj in visible_objects)
    
    def get_object_by_id(self, object_id: str) -> Optional[Dict[str, Any]]:
        """根据ID获取物体信息"""
        objects = self.get_observation().get("objects", [])
        for obj in objects:
            if obj.get("object_id") == object_id:
                return obj
        return None

