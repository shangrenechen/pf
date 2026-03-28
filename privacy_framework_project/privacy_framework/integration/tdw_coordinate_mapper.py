"""
TDW 坐标映射器

将TDW环境中的房间名称映射为坐标，用于路径规划。
由于TDW环境没有精确的网格坐标，我们使用简化的坐标系统。
"""

from typing import Dict, Tuple, Optional, List
from ..utils.logger import default_logger as logger

Coordinate = Tuple[int, int]


class TdwCoordinateMapper:
    """
    TDW房间坐标映射器
    
    将房间名称映射为2D坐标，用于路径规划算法。
    坐标系统：
    - X轴：房间的水平位置
    - Y轴：房间的垂直位置
    """
    
    # 标准房间布局（基于常见的TDW场景）
    # 可以根据实际场景调整
    DEFAULT_ROOM_LAYOUT: Dict[str, Coordinate] = {
        "Livingroom": (0, 0),      # 客厅作为原点
        "Kitchen": (10, 0),        # 厨房在右侧
        "Bedroom": (0, 10),        # 卧室在上方
        "Office": (10, 10),        # 办公室在右上
        "Bathroom": (-10, 0),      # 卫生间在左侧
        "Diningroom": (0, -10),    # 餐厅在下方
    }
    
    def __init__(self, custom_layout: Optional[Dict[str, Coordinate]] = None):
        """
        初始化坐标映射器
        
        Args:
            custom_layout: 自定义房间布局，如果提供则覆盖默认布局
        """
        self.room_coordinates = custom_layout or self.DEFAULT_ROOM_LAYOUT.copy()
        logger.info(f"TDW坐标映射器初始化完成，支持 {len(self.room_coordinates)} 个房间")
    
    def get_room_coordinate(self, room_name: str) -> Optional[Coordinate]:
        """
        获取房间坐标
        
        Args:
            room_name: 房间名称（如 "Livingroom", "Kitchen"）
            
        Returns:
            房间坐标 (x, y)，如果房间不存在则返回None
        """
        # 尝试精确匹配
        if room_name in self.room_coordinates:
            return self.room_coordinates[room_name]
        
        # 尝试不区分大小写匹配
        room_lower = room_name.lower()
        for name, coord in self.room_coordinates.items():
            if name.lower() == room_lower:
                return coord
        
        # 尝试部分匹配（如 "Livingroom" 匹配 "Livingroom_1"）
        for name, coord in self.room_coordinates.items():
            if name.lower() in room_lower or room_lower in name.lower():
                logger.debug(f"部分匹配: {room_name} -> {name} ({coord})")
                return coord
        
        logger.warning(f"未找到房间坐标: {room_name}")
        return None
    
    def register_room(self, room_name: str, coordinate: Coordinate):
        """
        注册新房间或更新现有房间坐标
        
        Args:
            room_name: 房间名称
            coordinate: 房间坐标
        """
        self.room_coordinates[room_name] = coordinate
        logger.info(f"注册房间: {room_name} -> {coordinate}")
    
    def get_all_rooms(self) -> List[str]:
        """获取所有已注册的房间名称"""
        return list(self.room_coordinates.keys())
    
    def infer_room_coordinate(self, room_name: str, known_rooms: List[str]) -> Optional[Coordinate]:
        """
        根据已知房间推断新房间的坐标
        
        Args:
            room_name: 新房间名称
            known_rooms: 已知房间列表
            
        Returns:
            推断的坐标，如果无法推断则返回None
        """
        # 如果房间已存在，直接返回
        if room_name in self.room_coordinates:
            return self.room_coordinates[room_name]
        
        # 根据房间名称推断位置
        room_lower = room_name.lower()
        
        # 基于房间类型推断
        if "bed" in room_lower or "bedroom" in room_lower:
            return (0, 10)  # 卧室通常在楼上
        elif "kitchen" in room_lower:
            return (10, 0)  # 厨房通常在右侧
        elif "bath" in room_lower:
            return (-10, 0)  # 卫生间通常在左侧
        elif "office" in room_lower or "study" in room_lower:
            return (10, 10)  # 办公室通常在右上
        elif "dining" in room_lower:
            return (0, -10)  # 餐厅通常在下方
        
        # 如果无法推断，使用默认位置（相对于已知房间）
        if known_rooms:
            # 找到第一个已知房间的坐标
            first_known = known_rooms[0]
            base_coord = self.get_room_coordinate(first_known)
            if base_coord:
                # 在新位置（偏移）
                return (base_coord[0] + 5, base_coord[1] + 5)
        
        logger.warning(f"无法推断房间坐标: {room_name}")
        return None
    
    def get_adjacent_rooms(self, room_name: str, distance: int = 1) -> List[Tuple[str, Coordinate]]:
        """
        获取相邻房间
        
        Args:
            room_name: 当前房间名称
            distance: 相邻距离（曼哈顿距离）
            
        Returns:
            相邻房间列表 [(房间名, 坐标), ...]
        """
        current_coord = self.get_room_coordinate(room_name)
        if not current_coord:
            return []
        
        adjacent = []
        for name, coord in self.room_coordinates.items():
            if name == room_name:
                continue
            
            # 计算曼哈顿距离
            manhattan_dist = abs(coord[0] - current_coord[0]) + abs(coord[1] - current_coord[1])
            if manhattan_dist <= distance * 10:  # 每个房间间距约10单位
                adjacent.append((name, coord))
        
        return adjacent

