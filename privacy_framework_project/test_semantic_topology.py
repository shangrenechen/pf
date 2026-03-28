"""
测试语义拓扑图功能

演示如何使用 EnhancedSubtaskGraph 和 TopologicalPlanner
"""

from privacy_framework.core.semantic_topology import EnhancedSubtaskGraph
from privacy_framework.core.topological_planner import TopologicalPlanner
from privacy_framework.models.subtask import Subtask
from privacy_framework.models.semantic_node import SemanticNode
from privacy_framework.utils.logger import default_logger as logger

def create_sample_observation():
    """创建示例观察数据"""
    return {
        "current_location": "Farm",
        "player_position": [0, 0],
        "target_positions": [
            {"position": [5, 10], "type": "weed"},
            {"position": [6, 11], "type": "weed"},
            {"position": [7, 12], "type": "crop"},
        ],
        "surroundings": {
            "up": {"type": "grass", "passable": True},
            "down": {"type": "dirt", "passable": True},
            "left": {"type": "water", "passable": False},
            "right": {"type": "dirt", "passable": True},
        },
        "buildings": [
            {"name": "FarmHouse", "position": [10, 10]},
        ],
        "path_planning_config": {
            "grid": {
                "passable": [[i, j] for i in range(15) for j in range(15)],
                "blocked": [[3, 3], [3, 4], [4, 3]],
            }
        }
    }

def create_sample_subtasks():
    """创建示例子任务"""
    subtasks = [
        Subtask(
            subtask_id="subtask_1",
            name="导航到农场区域",
            description="移动到农场中心位置",
            dependencies=[],
            metadata={
                "action_type": "navigation",
                "target_location": "Farm",
                "target_position": [5, 10]
            }
        ),
        Subtask(
            subtask_id="subtask_2",
            name="清理杂草",
            description="清理位置 [5, 10] 的杂草",
            dependencies=["导航到农场区域"],  # 使用名称
            metadata={
                "action_type": "action",
                "object": "weed",
                "target_position": [5, 10]
            }
        ),
        Subtask(
            subtask_id="subtask_3",
            name="清理第二个杂草",
            description="清理位置 [6, 11] 的杂草",
            dependencies=["导航到农场区域"],  # 使用名称
            metadata={
                "action_type": "action",
                "object": "weed",
                "target_position": [6, 11]
            }
        ),
        Subtask(
            subtask_id="subtask_4",
            name="验证清理结果",
            description="检查所有杂草是否已清理",
            dependencies=["清理杂草", "清理第二个杂草"],  # 使用名称
            metadata={
                "action_type": "verification"
            }
        ),
    ]
    return subtasks

def test_semantic_topology():
    """测试语义拓扑图功能"""
    logger.info("=" * 70)
    logger.info("🧪 测试语义拓扑图功能")
    logger.info("=" * 70)
    
    # 1. 创建观察数据和子任务
    obs = create_sample_observation()
    subtasks = create_sample_subtasks()
    
    logger.info(f"\n📋 创建了 {len(subtasks)} 个子任务")
    for subtask in subtasks:
        logger.info(f"   - {subtask.name} (ID: {subtask.subtask_id})")
    
    # 2. 创建增强的子任务图
    logger.info("\n📊 构建语义拓扑图...")
    semantic_graph = EnhancedSubtaskGraph(use_aoe=True)
    
    # 3. 构建普通子任务图
    semantic_graph.build_from_subtasks(subtasks)
    logger.info(f"✅ 子任务依赖图构建完成: {semantic_graph.graph.number_of_nodes()} 个节点, "
                f"{semantic_graph.graph.number_of_edges()} 条边")
    
    # 4. 构建语义拓扑
    semantic_graph.build_semantic_topology(subtasks, obs)
    
    # 5. 显示语义节点
    logger.info(f"\n🗺️ 语义节点 ({len(semantic_graph.semantic_nodes)} 个):")
    for node_id, node in semantic_graph.semantic_nodes.items():
        logger.info(f"   - {node.name} ({node.semantic_type}, ID: {node.semantic_id})")
        if node.position:
            logger.info(f"     位置: {node.position}")
        # 从 semantic_to_subtask 字典获取关联的子任务
        subtask_ids = semantic_graph.semantic_to_subtask.get(node_id, [])
        if subtask_ids:
            logger.info(f"     关联子任务: {subtask_ids}")
        if node.topological_edges:
            logger.info(f"     连接节点: {node.topological_edges}")
    
    # 6. 使用拓扑规划器规划
    logger.info("\n🗺️ 拓扑规划...")
    planner = TopologicalPlanner()
    
    # 手动指定起点和目标
    semantic_path = planner.plan_subgoal_sequence(
        semantic_graph,
        start_region_id=None,  # 自动推断
        goal_region_ids=None   # 自动推断
    )
    
    if semantic_path:
        logger.info(f"✅ 语义路径规划成功: {len(semantic_path)} 个区域")
        logger.info("   路径序列:")
        for i, region_id in enumerate(semantic_path):
            node = semantic_graph.semantic_nodes.get(region_id)
            if node:
                logger.info(f"     {i+1}. {node.name} ({node.semantic_type})")
            else:
                logger.info(f"     {i+1}. {region_id} (未知节点)")
    else:
        logger.warning("⚠️ 无法规划语义路径")
    
    # 7. 显示语义统计
    stats = semantic_graph.get_semantic_statistics()
    logger.info(f"\n📈 语义拓扑统计:")
    logger.info(f"   语义节点数: {stats['semantic_nodes_count']}")
    logger.info(f"   拓扑边数: {stats['topological_edges_count']}")
    logger.info(f"   节点类型分布: {stats['node_types']}")
    
    # 8. 显示子任务到语义节点的映射
    logger.info(f"\n🔗 子任务-语义节点映射:")
    for subtask_id, semantic_id in semantic_graph.subtask_to_semantic.items():
        subtask = next((s for s in subtasks if s.subtask_id == subtask_id), None)
        semantic_node = semantic_graph.semantic_nodes.get(semantic_id)
        if subtask and semantic_node:
            logger.info(f"   {subtask.name} -> {semantic_node.name}")
    
    logger.info("\n" + "=" * 70)
    logger.info("✅ 测试完成")
    logger.info("=" * 70)

if __name__ == "__main__":
    test_semantic_topology()

