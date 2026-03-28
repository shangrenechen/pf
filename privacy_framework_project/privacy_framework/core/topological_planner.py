"""
拓扑规划器 - 基于语义拓扑图进行高层规划

类似 DeepPlanner 的 subgoal planner，在语义拓扑图上规划子目标序列
"""
from typing import List, Dict, Any, Optional, Tuple
from ..models.semantic_node import SemanticNode
from ..core.semantic_topology import EnhancedSubtaskGraph
from ..utils.logger import default_logger as logger

# 延迟导入 PathPlanner（避免循环导入）
try:
    from ..integration.path_planner import PathPlanner, PathCandidate, Coordinate
except ImportError:
    PathPlanner = None
    PathCandidate = None
    Coordinate = None


class TopologicalPlanner:
    """
    拓扑规划器 - 基于语义拓扑图进行高层规划
    
    类似 DeepPlanner：
    - 高层：在语义拓扑图上规划子目标序列（语义区域序列）
    - 低层：将语义区域转换为具体的路径和技能调用
    """
    
    def __init__(self):
        logger.info("🗺️ 拓扑规划器已初始化")
    
    def plan_subgoal_sequence(
        self,
        semantic_graph: EnhancedSubtaskGraph,
        start_region_id: Optional[str] = None,
        goal_region_ids: Optional[List[str]] = None
    ) -> List[str]:
        """
        在语义拓扑图上规划子目标序列
        
        Args:
            semantic_graph: 语义拓扑图
            start_region_id: 起点语义区域ID（如果为None，将自动推断）
            goal_region_ids: 目标语义区域ID列表（如果为None，将从子任务推断）
        
        Returns:
            List[str]: 语义节点ID序列，例如 ["location_farm", "interaction_5_10", "location_house"]
        """
        if not semantic_graph.semantic_nodes:
            logger.warning("语义节点为空，无法规划")
            return []
        
        # 1. 推断起点区域
        if start_region_id is None:
            start_region_id = self._infer_start_region(semantic_graph)
        
        if not start_region_id:
            logger.warning("无法推断起点区域")
            return []
        
        # 2. 推断目标区域
        if goal_region_ids is None:
            goal_region_ids = self._infer_goal_regions(semantic_graph)
        
        if not goal_region_ids:
            logger.warning("无法推断目标区域")
            return []
        
        # 3. 在拓扑图上规划路径
        semantic_path = semantic_graph.get_semantic_path(start_region_id, goal_region_ids)
        
        if semantic_path:
            logger.info(f"✅ 规划出语义路径: {' -> '.join([semantic_graph.semantic_nodes[nid].name for nid in semantic_path])}")
            return semantic_path
        else:
            logger.warning("⚠️ 无法找到语义路径，返回直接目标列表")
            return goal_region_ids
    
    def subgoal_to_skill_calls(
        self,
        subgoal_region_id: str,
        semantic_graph: EnhancedSubtaskGraph,
        path_planner: PathPlanner,
        current_position: Coordinate,
        grid: Optional[Dict[Coordinate, bool]] = None
    ) -> List[str]:
        """
        将语义子目标转换为低层技能调用
        
        类似 DeepPlanner：
        - 高层：语义区域（如 "farm_area"）
        - 低层：具体路径的 skill_calls（如 ["move(x=5,y=10)", "move(x=6,y=10)"]）
        
        Args:
            subgoal_region_id: 子目标语义区域ID
            semantic_graph: 语义拓扑图
            path_planner: 路径规划器（用于生成具体路径）
            current_position: 当前位置坐标
            grid: 可通行网格（可选）
        
        Returns:
            List[str]: 技能调用序列
        """
        # 1. 获取子目标区域的实际位置
        target_node = semantic_graph.semantic_nodes.get(subgoal_region_id)
        if not target_node:
            logger.warning(f"语义节点 {subgoal_region_id} 不存在")
            return []
        
        target_pos = target_node.position
        if not target_pos or len(target_pos) < 2:
            logger.warning(f"语义节点 {subgoal_region_id} 没有位置信息")
            return []
        
        # 2. 使用 PathPlanner 生成路径
        if PathPlanner is None or path_planner is None:
            logger.warning("PathPlanner 未导入，无法生成路径")
            return []
        
        try:
            # 将坐标转换为 PathPlanner 需要的格式
            if isinstance(current_position, tuple) or isinstance(current_position, list):
                start_coord = Coordinate(x=current_position[0], y=current_position[1]) if Coordinate else current_position
            else:
                start_coord = current_position
            
            target_coord = Coordinate(x=target_pos[0], y=target_pos[1]) if Coordinate else (target_pos[0], target_pos[1])
            
            candidates = path_planner.generate_candidates(
                start=start_coord,
                goals=[target_coord],
                k=3,
                grid=grid
            )
            
            if not candidates:
                logger.warning(f"无法为子目标 {subgoal_region_id} 生成路径")
                return []
            
            # 3. 选择最优路径（按步数）
            best_path = min(candidates, key=lambda c: c.cost.get("steps", float('inf')))
            
            logger.info(f"✅ 子目标 {target_node.name} -> {len(best_path.skill_calls)} 个技能调用")
            return list(best_path.skill_calls)
        
        except Exception as e:
            logger.error(f"生成路径失败: {e}")
            return []
    
    def _infer_start_region(
        self, 
        semantic_graph: EnhancedSubtaskGraph
    ) -> Optional[str]:
        """推断起点区域"""
        # 优先查找 "location" 类型的节点
        for node_id, node in semantic_graph.semantic_nodes.items():
            if node.semantic_type == "location":
                return node_id
        
        # 如果没有 location，返回第一个节点
        if semantic_graph.semantic_nodes:
            return list(semantic_graph.semantic_nodes.keys())[0]
        
        return None
    
    def _infer_goal_regions(
        self, 
        semantic_graph: EnhancedSubtaskGraph
    ) -> List[str]:
        """从子任务推断目标区域"""
        goal_regions = []
        
        # 查找所有映射了子任务的语义区域
        for region_id, subtask_ids in semantic_graph.semantic_to_subtask.items():
            if subtask_ids:  # 有子任务映射的区域就是目标
                goal_regions.append(region_id)
        
        # 如果没有找到，查找 "interaction_point" 类型的节点
        if not goal_regions:
            for node_id, node in semantic_graph.semantic_nodes.items():
                if node.semantic_type == "interaction_point":
                    goal_regions.append(node_id)
        
        logger.info(f"推断出 {len(goal_regions)} 个目标区域")
        return goal_regions
    
    def create_subgoal_plan(
        self,
        semantic_graph: EnhancedSubtaskGraph,
        path_planner: PathPlanner,
        current_position: Coordinate,
        grid: Optional[Dict[Coordinate, bool]] = None
    ) -> Dict[str, Any]:
        """
        创建完整的子目标规划（包含语义路径和技能调用）
        
        Returns:
            {
                "semantic_path": List[str],  # 语义节点ID序列
                "subgoal_sequence": List[Dict],  # 每个子目标的详细信息
                "total_skill_calls": List[str]  # 所有子目标的技能调用合并
            }
        """
        # 1. 规划语义路径
        semantic_path = self.plan_subgoal_sequence(semantic_graph)
        
        if not semantic_path:
            return {
                "semantic_path": [],
                "subgoal_sequence": [],
                "total_skill_calls": []
            }
        
        # 2. 为每个子目标生成技能调用
        subgoal_sequence = []
        total_skill_calls = []
        current_pos = current_position
        
        for region_id in semantic_path:
            node = semantic_graph.semantic_nodes.get(region_id)
            if not node:
                continue
            
            # 生成该子目标的技能调用
            skill_calls = self.subgoal_to_skill_calls(
                region_id,
                semantic_graph,
                path_planner,
                current_pos,
                grid
            )
            
            subgoal_sequence.append({
                "semantic_region_id": region_id,
                "semantic_region_name": node.name,
                "semantic_type": node.semantic_type,
                "position": node.position,
                "skill_calls": skill_calls,
                "num_skills": len(skill_calls)
            })
            
            total_skill_calls.extend(skill_calls)
            
            # 更新当前位置（假设执行完技能调用后的位置）
            if node.position and len(node.position) >= 2:
                current_pos = (node.position[0], node.position[1])
        
        logger.info(f"✅ 创建完整子目标规划: {len(subgoal_sequence)} 个子目标, {len(total_skill_calls)} 个技能调用")
        
        return {
            "semantic_path": semantic_path,
            "subgoal_sequence": subgoal_sequence,
            "total_skill_calls": total_skill_calls
        }

