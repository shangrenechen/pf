"""
状态压缩工具 - 压缩TDW状态描述，减少token消耗

优化策略：
1. 使用短ID替代长名称（R1: kitchen, O3: apple(id=368)）
2. 使用diff状态而不是完整历史
3. 裁剪历史上下文（只保留最近K步）
4. 移除冗余信息
"""
from typing import Dict, List, Any, Optional
from ..utils.logger import default_logger as logger


class StateCompressor:
    """状态压缩器"""
    
    def __init__(self, max_history_steps: int = 3, use_ids: bool = True, max_frames: int = 3000):
        """
        初始化状态压缩器

        Args:
            max_history_steps: 保留的最大历史步数
            use_ids: 是否使用短ID替代长名称
            max_frames: 最大步数，用于状态显示
        """
        self.max_history_steps = max_history_steps
        self.use_ids = use_ids
        self.max_frames = max_frames
        self.room_id_map: Dict[str, str] = {}  # room_name -> R1, R2, ...
        self.object_id_map: Dict[str, str] = {}  # object_name -> O1, O2, ...
        self.room_counter = 0
        self.object_counter = 0
    
    def compress_state_description(
        self,
        current_step: int,
        current_room: str,
        rooms_explored: Dict,
        holding_objects: List,
        satisfied: List,
        obj_per_room: Dict,
        action_history: List,
        goal_objects: Dict[str, int],
        opponent_grabbed_objects: List = None,
        opponent_last_room: str = None,
    ) -> str:
        """
        压缩状态描述
        
        Args:
            current_step: 当前步数
            current_room: 当前房间
            rooms_explored: 已探索房间
            holding_objects: 持有物体列表
            satisfied: 已满足目标列表
            obj_per_room: 每个房间的物体
            action_history: 动作历史
            goal_objects: 目标物体
            opponent_grabbed_objects: 对手抓取的物体
            opponent_last_room: 对手最后所在房间
        
        Returns:
            压缩后的状态描述字符串
        """
        lines = []
        
        # 1. 基础信息（压缩）
        lines.append(f"Step: {current_step}/{self.max_frames}")
        
        # 2. 当前房间（使用ID）
        if self.use_ids:
            room_id = self._get_room_id(current_room)
            lines.append(f"Room: {room_id}({current_room})")
        else:
            lines.append(f"Room: {current_room}")
        
        # 3. 持有物体（压缩）
        if holding_objects:
            holding_str = self._compress_object_list(holding_objects)
            lines.append(f"Holding: {holding_str}")
        else:
            lines.append("Holding: none")
        
        # 4. 目标进度（只显示剩余）
        remaining_goals = {}
        for obj_name, target_count in goal_objects.items():
            satisfied_count = sum(1 for s in satisfied if obj_name in str(s))
            remaining = target_count - satisfied_count
            if remaining > 0:
                remaining_goals[obj_name] = remaining
        
        if remaining_goals:
            goal_str = ", ".join([f"{self._get_object_id(k)}({k}):{v}" if self.use_ids else f"{k}:{v}" 
                                 for k, v in remaining_goals.items()])
            lines.append(f"Remaining: {goal_str}")
        else:
            lines.append("Remaining: none")
        
        # 5. 当前房间物体（只显示目标物体）
        if current_room in obj_per_room:
            room_objects = obj_per_room[current_room]
            if isinstance(room_objects, (list, tuple)) and len(room_objects) > 0:
                target_objects = room_objects[0] if isinstance(room_objects[0], list) else []
                # 只保留目标物体
                target_names = []
                for obj in target_objects:
                    if isinstance(obj, dict):
                        obj_name = obj.get("name", "")
                        obj_id = obj.get("id", "")
                        if any(goal_name in obj_name for goal_name in goal_objects.keys()):
                            if self.use_ids:
                                obj_id_short = self._get_object_id(obj_name)
                                target_names.append(f"{obj_id_short}({obj_name},id={obj_id})")
                            else:
                                target_names.append(f"{obj_name}(id={obj_id})")
                
                if target_names:
                    lines.append(f"Room objects: {', '.join(target_names[:5])}")  # 最多5个
        
        # 6. 最近动作历史（裁剪）
        if action_history:
            recent_actions = action_history[-self.max_history_steps:]
            # 压缩动作描述
            compressed_actions = []
            for action in recent_actions:
                if action:
                    # 简化动作描述
                    compressed = self._compress_action(action)
                    compressed_actions.append(compressed)
            if compressed_actions:
                lines.append(f"Recent: {', '.join(compressed_actions)}")
        
        # 7. 对手信息（如果有，压缩）
        if opponent_grabbed_objects:
            opp_objects = self._compress_object_list(opponent_grabbed_objects)
            lines.append(f"Opponent: {opp_objects}")
            if opponent_last_room:
                opp_room_id = self._get_room_id(opponent_last_room) if self.use_ids else opponent_last_room
                lines.append(f"Opponent last: {opp_room_id}")
        
        return "\n".join(lines)
    
    def _get_room_id(self, room_name: str) -> str:
        """获取房间ID"""
        if room_name not in self.room_id_map:
            self.room_counter += 1
            self.room_id_map[room_name] = f"R{self.room_counter}"
        return self.room_id_map[room_name]
    
    def _get_object_id(self, object_name: str) -> str:
        """获取物体ID"""
        if object_name not in self.object_id_map:
            self.object_counter += 1
            self.object_id_map[object_name] = f"O{self.object_counter}"
        return self.object_id_map[object_name]
    
    def _compress_object_list(self, objects: List) -> str:
        """压缩物体列表"""
        if not objects:
            return "none"
        
        compressed = []
        for obj in objects[:5]:  # 最多5个
            if isinstance(obj, dict):
                obj_name = obj.get("name", "")
                obj_id = obj.get("id", "")
                if self.use_ids:
                    obj_id_short = self._get_object_id(obj_name)
                    compressed.append(f"{obj_id_short}({obj_name},id={obj_id})")
                else:
                    compressed.append(f"{obj_name}(id={obj_id})")
            else:
                obj_str = str(obj)
                if self.use_ids:
                    obj_id_short = self._get_object_id(obj_str)
                    compressed.append(f"{obj_id_short}({obj_str})")
                else:
                    compressed.append(obj_str)
        
        result = ", ".join(compressed)
        if len(objects) > 5:
            result += f" (+{len(objects)-5} more)"
        return result
    
    def _compress_action(self, action: str) -> str:
        """压缩动作描述"""
        if not action:
            return ""
        
        # 简化常见动作
        action = action.replace("go to", "→")
        action = action.replace("go grasp", "✋")
        action = action.replace("put", "⬇")
        action = action.replace("transport", "🚚")
        
        # 限制长度
        if len(action) > 30:
            action = action[:27] + "..."
        
        return action
    
    def reset(self):
        """重置ID映射（新episode时调用）"""
        self.room_id_map.clear()
        self.object_id_map.clear()
        self.room_counter = 0
        self.object_counter = 0
        logger.debug("状态压缩器已重置")

