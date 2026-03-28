"""
TDW 性能优化器

优化任务执行性能，减少不必要的开销。
"""

from typing import Dict, Any, Optional
from ..utils.logger import default_logger as logger


class TdwPerformanceOptimizer:
    """
    TDW 性能优化器
    
    优化策略：
    1. 简化任务拆解（减少子任务数量）
    2. 缓存路径规划结果
    3. 减少日志输出
    4. 优化子任务执行流程
    """
    
    def __init__(self):
        # 路径缓存：避免重复生成相同路径
        self.path_cache: Dict[str, Any] = {}
        # 任务拆解缓存：避免重复拆解相同任务
        self.decomposition_cache: Dict[str, Any] = {}
        logger.info("TDW 性能优化器初始化完成")
    
    def get_cached_path(self, start_room: str, goal_room: str) -> Optional[Any]:
        """
        获取缓存的路径
        
        Args:
            start_room: 起始房间
            goal_room: 目标房间
            
        Returns:
            缓存的路径候选，如果不存在则返回None
        """
        cache_key = f"{start_room}->{goal_room}"
        return self.path_cache.get(cache_key)
    
    def cache_path(self, start_room: str, goal_room: str, path_candidates: Any):
        """
        缓存路径结果
        
        Args:
            start_room: 起始房间
            goal_room: 目标房间
            path_candidates: 路径候选
        """
        cache_key = f"{start_room}->{goal_room}"
        self.path_cache[cache_key] = path_candidates
        logger.debug(f"✅ 路径已缓存: {cache_key}")
    
    def should_use_simple_decomposition(self, task_description: str) -> bool:
        """
        判断是否应该使用简化拆解
        
        Args:
            task_description: 任务描述
            
        Returns:
            是否使用简化拆解
        """
        # 如果任务描述很短或很简单，使用简化拆解
        if len(task_description) < 200:
            return True
        
        # 如果任务描述包含明确的动作，使用简化拆解
        simple_keywords = ["go to", "go grasp", "put", "transport"]
        if any(keyword in task_description.lower() for keyword in simple_keywords):
            return True
        
        return False
    
    def optimize_subtask_count(self, subtasks: list, max_subtasks: int = 3) -> list:
        """
        优化子任务数量，减少不必要的拆解
        
        Args:
            subtasks: 子任务列表
            max_subtasks: 最大子任务数量
            
        Returns:
            优化后的子任务列表
        """
        if len(subtasks) <= max_subtasks:
            return subtasks
        
        # 如果子任务太多，只保留最重要的
        # 优先保留导航子任务和策略规划子任务
        navigation_subtasks = [st for st in subtasks if "导航" in st.name]
        strategy_subtasks = [st for st in subtasks if "策略" in st.name or "规划" in st.name]
        other_subtasks = [st for st in subtasks if st not in navigation_subtasks + strategy_subtasks]
        
        # 组合：导航 + 策略 + 其他（最多max_subtasks个）
        optimized = navigation_subtasks[:1] + strategy_subtasks[:1] + other_subtasks[:max_subtasks-2]
        
        logger.info(f"📊 子任务数量优化: {len(subtasks)} -> {len(optimized)}")
        return optimized

