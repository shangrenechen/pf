"""
语义拓扑图 - 支持 DeepPlanner 风格的语义规划

将 SubtaskGraph 扩展为语义拓扑图，支持：
- 语义区域节点（SemanticNode）
- 拓扑连接关系
- 高层语义规划（不依赖地图像素）
"""
import networkx as nx
from typing import List, Dict, Any, Set, Optional, Tuple
from collections import defaultdict

from ..models.subtask import Subtask
from ..models.semantic_node import SemanticNode
from .subtask_graph import SubtaskGraph
from ..utils.logger import default_logger as logger


class EnhancedSubtaskGraph(SubtaskGraph):
    """
    增强的子任务图，支持语义拓扑规划
    
    扩展 SubtaskGraph，添加：
    - 语义节点管理
    - 语义区域提取
    - 拓扑图构建
    - 子任务到语义节点的映射
    """
    
    def __init__(self, use_aoe: bool = True):
        super().__init__(use_aoe)
        self.semantic_nodes: Dict[str, SemanticNode] = {}
        self.semantic_to_subtask: Dict[str, List[str]] = defaultdict(list)  # 语义节点 → 子任务ID列表
        self.subtask_to_semantic: Dict[str, str] = {}  # 子任务ID → 语义节点ID
        self.topological_graph: Optional[nx.DiGraph] = None  # 拓扑图（仅语义节点）
        
        logger.info("🧠 语义拓扑图已初始化")
    
    def add_semantic_node(self, semantic_node: SemanticNode):
        """添加语义节点"""
        self.semantic_nodes[semantic_node.semantic_id] = semantic_node
        logger.debug(f"添加语义节点: {semantic_node.semantic_type} - {semantic_node.name}")
    
    def build_semantic_topology(
        self, 
        subtasks: List[Subtask], 
        obs: Dict[str, Any]
    ) -> None:
        """
        从观察和子任务构建语义拓扑图
        
        类似 DeepPlanner：
        - 从 obs 提取语义区域（房间、区域、交互点）
        - 将子任务映射到语义节点
        - 构建拓扑连接关系
        """
        logger.info("🔨 开始构建语义拓扑图...")
        
        # 1. 从观察提取语义区域
        semantic_regions = self._extract_semantic_regions(obs)
        logger.info(f"提取到 {len(semantic_regions)} 个语义区域")
        
        # 2. 为每个区域创建语义节点
        for region in semantic_regions:
            node = SemanticNode(
                semantic_type=region.get("type", "unknown"),
                semantic_id=region.get("id", f"region_{len(self.semantic_nodes)}"),
                name=region.get("name", ""),
                properties=region.get("properties", {}),
                topological_edges=region.get("connected_regions", []),
                position=region.get("position")
            )
            self.add_semantic_node(node)
        
        # 3. 将子任务映射到语义节点
        for subtask in subtasks:
            target_region_id = self._infer_target_semantic_region(subtask, obs)
            if target_region_id:
                self.semantic_to_subtask[target_region_id].append(subtask.subtask_id)
                self.subtask_to_semantic[subtask.subtask_id] = target_region_id
        
        # 4. 构建拓扑图（基于语义节点间的连接）
        self._build_topological_graph()
        
        logger.info(f"✅ 语义拓扑图构建完成: {len(self.semantic_nodes)} 个语义节点, "
                   f"{len(self.topological_graph.edges()) if self.topological_graph else 0} 条拓扑边")
    
    def _extract_semantic_regions(self, obs: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        从观察中提取语义区域
        
        示例：从 StarDojo 观察提取
        - "farm_area": 农场区域
        - "house": 房屋区域
        - "shop": 商店区域
        - "interaction_point": 交互点
        """
        regions = []
        
        # 1. 从 current_location 提取位置区域
        if "current_location" in obs:
            location = obs["current_location"]
            regions.append({
                "type": "location",
                "id": f"location_{location}",
                "name": location,
                "properties": {
                    "location_name": location,
                    "type": "location"
                },
                "connected_regions": [],
                "position": obs.get("player", {}).get("position")
            })
        
        # 2. 从 target_positions 提取交互点
        target_positions = obs.get("target_positions") or obs.get("target_position")
        if target_positions:
            # 标准化为列表格式
            if not isinstance(target_positions, list):
                target_positions = [target_positions]
            
            for idx, item in enumerate(target_positions):
                # 提取位置信息
                if isinstance(item, dict):
                    # 如果是字典，尝试提取 position 字段
                    pos = item.get("position")
                    obj_type = item.get("type") or item.get("object_type", "unknown")
                elif isinstance(item, (list, tuple)) and len(item) >= 2:
                    # 如果是列表/元组，直接使用
                    pos = list(item[:2])  # 只取前两个元素作为坐标
                    obj_type = "unknown"
                else:
                    continue  # 跳过无效项
                
                if pos and len(pos) >= 2:
                    # 确保位置是列表格式
                    pos_list = list(pos[:2])
                    region_id = f"interaction_{pos_list[0]}_{pos_list[1]}"
                    
                    regions.append({
                        "type": "interaction_point",
                        "id": region_id,
                        "name": f"interaction_point_{obj_type}_{idx}",
                        "properties": {
                            "position": pos_list,
                            "object_type": obj_type
                        },
                        "connected_regions": [],
                        "position": pos_list  # 确保是列表 [x, y]
                    })
        
        # 3. 从 surroundings 推断区域边界
        if "surroundings" in obs or "surroundingsdata" in obs:
            tiles_raw = obs.get("surroundings") or obs.get("surroundingsdata", [])
            if tiles_raw:
                # 将不同格式的 surroundings 转换为统一的瓦片列表
                tiles = self._normalize_tiles(tiles_raw)
                if tiles:
                    # 根据瓦片密度和类型推断区域
                    area_regions = self._infer_areas_from_tiles(tiles, obs)
                    regions.extend(area_regions)
        
        # 4. 从 buildings 提取建筑区域
        buildings = obs.get("buildings") or obs.get("Buildings", [])
        if buildings:
            for building in buildings:
                if isinstance(building, dict):
                    building_name = building.get("name") or building.get("type", "building")
                    regions.append({
                        "type": "building",
                        "id": f"building_{building_name}",
                        "name": building_name,
                        "properties": building,
                        "connected_regions": [],
                        "position": building.get("position")
                    })
                elif isinstance(building, str):
                    regions.append({
                        "type": "building",
                        "id": f"building_{building}",
                        "name": building,
                        "properties": {"name": building},
                        "connected_regions": []
                    })
        
        # 5. 推断连接关系
        regions = self._infer_connected_regions(regions, obs)
        
        return regions
    
    def _normalize_tiles(self, tiles_raw: Any) -> List[Dict[str, Any]]:
        """
        将不同格式的瓦片数据标准化为字典列表
        
        支持格式：
        - 字典：{"up": {...}, "down": {...}} -> 转换为列表
        - 列表：[{...}, {...}] -> 直接返回
        """
        tiles = []
        
        if isinstance(tiles_raw, dict):
            # 如果是字典，可能是方向键 -> 瓦片数据
            for key, value in tiles_raw.items():
                if isinstance(value, dict):
                    # 添加方向信息
                    tile = value.copy()
                    tile["direction"] = key
                    tiles.append(tile)
                elif isinstance(value, (str, int, float, bool)):
                    # 简单值，创建一个字典
                    tiles.append({"direction": key, "value": value})
        elif isinstance(tiles_raw, list):
            # 如果已经是列表，直接使用
            for item in tiles_raw:
                if isinstance(item, dict):
                    tiles.append(item)
                else:
                    # 非字典项，跳过或包装
                    logger.debug(f"跳过非字典瓦片项: {item}")
        
        return tiles
    
    def _infer_areas_from_tiles(
        self, 
        tiles: List[Dict], 
        obs: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """从瓦片数据推断区域"""
        regions = []
        
        # 按对象类型分组，推断不同类型的区域
        type_groups = defaultdict(list)
        for tile in tiles:
            # 确保 tile 是字典
            if not isinstance(tile, dict):
                logger.debug(f"跳过非字典瓦片: {tile}")
                continue
            
            # 尝试从不同字段提取对象信息
            objects = tile.get("object") or tile.get("objects", [])
            obj_type = tile.get("type")  # 也可能在 type 字段中
            
            if isinstance(objects, list):
                for obj in objects:
                    if isinstance(obj, str):
                        type_groups[obj].append(tile)
            
            # 如果 tile 有 type 字段，也使用它
            if obj_type and isinstance(obj_type, str):
                type_groups[obj_type].append(tile)
        
        # 为每种对象类型创建一个区域（如果足够多）
        for obj_type, tile_list in type_groups.items():
            if len(tile_list) >= 3:  # 至少3个瓦片才认为是一个区域
                regions.append({
                    "type": "area",
                    "id": f"area_{obj_type.lower()}",
                    "name": f"{obj_type}_area",
                    "properties": {
                        "object_type": obj_type,
                        "tile_count": len(tile_list)
                    },
                    "connected_regions": []
                })
        
        return regions
    
    def _infer_connected_regions(
        self, 
        regions: List[Dict[str, Any]], 
        obs: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """推断语义区域之间的连接关系"""
        region_dict = {r["id"]: r for r in regions}
        
        for region in regions:
            region_id = region["id"]
            connected = []
            
            # 1. 位置区域连接到附近的交互点
            if region["type"] == "location":
                for other in regions:
                    if other["type"] == "interaction_point":
                        # 简单启发式：如果交互点在位置区域内（可以基于坐标判断）
                        connected.append(other["id"])
            
            # 2. 交互点之间如果距离很近，可以连接
            if region["type"] == "interaction_point":
                region_pos = region.get("position")
                # 确保位置是有效的数字列表
                if region_pos and isinstance(region_pos, (list, tuple)) and len(region_pos) >= 2:
                    try:
                        region_x, region_y = float(region_pos[0]), float(region_pos[1])
                    except (ValueError, TypeError):
                        continue  # 跳过无效位置
                    
                    for other in regions:
                        if other["id"] != region_id and other.get("position"):
                            other_pos = other.get("position")
                            # 确保 other_pos 也是有效的数字列表
                            if other_pos and isinstance(other_pos, (list, tuple)) and len(other_pos) >= 2:
                                try:
                                    other_x, other_y = float(other_pos[0]), float(other_pos[1])
                                except (ValueError, TypeError):
                                    continue  # 跳过无效位置
                                
                                # 计算曼哈顿距离
                                distance = abs(region_x - other_x) + abs(region_y - other_y)
                                if distance <= 5:  # 阈值：5格以内认为可连接
                                    connected.append(other["id"])
            
            region["connected_regions"] = list(set(connected))
        
        return regions
    
    def _infer_target_semantic_region(
        self, 
        subtask: Subtask, 
        obs: Dict[str, Any]
    ) -> Optional[str]:
        """
        推断子任务的目标语义区域
        
        根据子任务的描述和元数据，推断它应该映射到哪个语义区域
        """
        metadata = subtask.metadata or {}
        
        # 1. 从 metadata 中直接获取
        target_region = metadata.get("target_semantic_region")
        if target_region:
            return target_region
        
        # 2. 从目标位置推断
        target_pos = metadata.get("target_position") or metadata.get("target_positions")
        if target_pos:
            if isinstance(target_pos[0], (list, tuple)):
                target_pos = target_pos[0]
            
            # 查找匹配的交互点
            for node_id, node in self.semantic_nodes.items():
                if node.position and len(node.position) >= 2:
                    if abs(node.position[0] - target_pos[0]) < 0.5 and \
                       abs(node.position[1] - target_pos[1]) < 0.5:
                        return node_id
        
        # 3. 从子任务描述推断（简单关键词匹配）
        desc_lower = subtask.description.lower()
        if "farm" in desc_lower or "农场" in desc_lower:
            for node_id, node in self.semantic_nodes.items():
                if "farm" in node.name.lower() or "农场" in node.name.lower():
                    return node_id
        
        if "house" in desc_lower or "房屋" in desc_lower:
            for node_id, node in self.semantic_nodes.items():
                if "house" in node.name.lower() or "房屋" in node.name.lower():
                    return node_id
        
        # 4. 默认返回当前位置区域
        if "current_location" in obs:
            location_id = f"location_{obs['current_location']}"
            if location_id in self.semantic_nodes:
                return location_id
        
        return None
    
    def _build_topological_graph(self):
        """构建拓扑图（仅包含语义节点）"""
        self.topological_graph = nx.DiGraph()
        
        # 添加语义节点
        for node_id, node in self.semantic_nodes.items():
            self.topological_graph.add_node(
                node_id,
                semantic_type=node.semantic_type,
                name=node.name,
                properties=node.properties,
                position=node.position
            )
        
        # 添加拓扑边
        for node_id, node in self.semantic_nodes.items():
            for connected_id in node.topological_edges:
                if connected_id in self.semantic_nodes:
                    self.topological_graph.add_edge(node_id, connected_id)
                    logger.debug(f"添加拓扑边: {node.name} -> {self.semantic_nodes[connected_id].name}")
    
    def get_semantic_path(
        self, 
        start_region_id: str, 
        goal_region_ids: List[str]
    ) -> Optional[List[str]]:
        """
        在语义拓扑图上找到从起点到目标的最短路径
        
        Returns:
            语义节点ID序列，如果不可达返回None
        """
        if not self.topological_graph:
            logger.warning("拓扑图未构建，无法计算语义路径")
            return None
        
        if start_region_id not in self.topological_graph:
            logger.warning(f"起点区域 {start_region_id} 不在拓扑图中")
            return None
        
        # 尝试找到到任一目标区域的路径
        shortest_path = None
        shortest_length = float('inf')
        
        for goal_id in goal_region_ids:
            if goal_id not in self.topological_graph:
                continue
            
            try:
                path = nx.shortest_path(
                    self.topological_graph,
                    start_region_id,
                    goal_id
                )
                if len(path) < shortest_length:
                    shortest_path = path
                    shortest_length = len(path)
            except nx.NetworkXNoPath:
                continue
        
        if shortest_path:
            logger.info(f"找到语义路径: {' -> '.join([self.semantic_nodes[nid].name for nid in shortest_path])}")
        
        return shortest_path
    
    def get_subtasks_for_semantic_region(self, semantic_region_id: str) -> List[Subtask]:
        """获取映射到指定语义区域的所有子任务"""
        subtask_ids = self.semantic_to_subtask.get(semantic_region_id, [])
        subtasks = []
        
        for subtask_id in subtask_ids:
            # 尝试从 graph 节点中获取
            if self.graph.has_node(subtask_id):
                node_data = self.graph.nodes[subtask_id]
                if "subtask" in node_data:
                    subtasks.append(node_data["subtask"])
                elif "name" in node_data:
                    # 如果没有 subtask 对象，尝试创建临时对象（用于兼容）
                    from ..models.subtask import Subtask
                    subtasks.append(Subtask(
                        subtask_id=subtask_id,
                        name=node_data.get("name", subtask_id),
                        description="",
                        dependencies=[],
                        metadata={}
                    ))
        
        return subtasks
    
    def get_semantic_statistics(self) -> Dict[str, Any]:
        """获取语义拓扑图统计信息"""
        stats = {
            "semantic_nodes_count": len(self.semantic_nodes),
            "topological_edges_count": len(self.topological_graph.edges()) if self.topological_graph else 0,
            "subtask_mappings": len(self.subtask_to_semantic),
            "node_types": {}
        }
        
        # 统计各类型节点数量
        for node in self.semantic_nodes.values():
            node_type = node.semantic_type
            stats["node_types"][node_type] = stats["node_types"].get(node_type, 0) + 1
        
        return stats
    
    def visualize_semantic_topology(self, output_path: str = None) -> str:
        """
        🆕 可视化语义拓扑图
        
        展示：
        - 语义节点（按类型用不同颜色）
        - 拓扑连接（边）
        - 子任务映射关系
        
        Args:
            output_path: 输出文件路径（可选，默认自动生成）
        
        Returns:
            输出文件路径
        """
        if not self.topological_graph or not self.semantic_nodes:
            logger.warning("语义拓扑图未构建，无法可视化")
            return ""
        
        try:
            import matplotlib.pyplot as plt
            import matplotlib.patches as mpatches
            from matplotlib import rcParams
            
            # 配置中文字体
            plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS', 'DejaVu Sans']
            plt.rcParams['axes.unicode_minus'] = False
            
            # 创建图形
            fig, ax = plt.subplots(figsize=(16, 12))
            ax.set_title("语义拓扑图 (Semantic Topology Graph)", fontsize=16, fontweight='bold', pad=20)
            
            # 使用分层布局（按语义类型分层）
            node_types = {}
            for node_id, node in self.semantic_nodes.items():
                node_type = node.semantic_type
                if node_type not in node_types:
                    node_types[node_type] = []
                node_types[node_type].append(node_id)
            
            # 计算位置
            pos = {}
            type_order = ["location", "building", "area", "interaction_point", "inventory_zone"]
            layer_height = 1.0 / (len(node_types) + 1)
            
            for layer_idx, node_type in enumerate(type_order):
                if node_type not in node_types:
                    continue
                y_pos = 1.0 - (layer_idx + 1) * layer_height
                nodes_in_layer = node_types[node_type]
                layer_width = 1.0 / (len(nodes_in_layer) + 1)
                
                for node_idx, node_id in enumerate(nodes_in_layer):
                    x_pos = (node_idx + 1) * layer_width
                    pos[node_id] = (x_pos, y_pos)
            
            # 如果某些类型不在预定义列表中，使用spring布局
            if not pos:
                pos = nx.spring_layout(self.topological_graph, k=2, iterations=50)
            
            # 定义节点颜色（按类型）
            node_colors = {
                "location": "#FF6B6B",        # 红色 - 位置区域
                "building": "#4ECDC4",        # 青色 - 建筑
                "area": "#95E1D3",           # 浅青色 - 区域
                "interaction_point": "#FFE66D",  # 黄色 - 交互点
                "inventory_zone": "#A8E6CF",  # 浅绿色 - 库存区
            }
            
            # 绘制边（拓扑连接）
            for edge in self.topological_graph.edges():
                source, target = edge
                if source in pos and target in pos:
                    ax.plot(
                        [pos[source][0], pos[target][0]],
                        [pos[source][1], pos[target][1]],
                        'k-', alpha=0.3, linewidth=1.5, zorder=1
                    )
            
            # 绘制节点（按类型）
            for node_type in type_order:
                if node_type not in node_types:
                    continue
                nodes_in_type = node_types[node_type]
                node_positions = {nid: pos[nid] for nid in nodes_in_type if nid in pos}
                
                if node_positions:
                    nx.draw_networkx_nodes(
                        self.topological_graph,
                        pos=node_positions,
                        node_color=node_colors.get(node_type, "#CCCCCC"),
                        node_size=2000,
                        alpha=0.8,
                        ax=ax,
                        nodelist=list(node_positions.keys())
                    )
            
            # 绘制节点标签
            labels = {}
            for node_id, node in self.semantic_nodes.items():
                # 显示节点名称和ID（简化）
                display_name = node.name if node.name else node_id
                if len(display_name) > 15:
                    display_name = display_name[:12] + "..."
                labels[node_id] = f"{display_name}\n({node.semantic_type})"
            
            nx.draw_networkx_labels(
                self.topological_graph,
                pos,
                labels,
                font_size=8,
                font_weight='bold',
                ax=ax
            )
            
            # 添加图例
            legend_elements = []
            for node_type, color in node_colors.items():
                if node_type in node_types:
                    count = len(node_types[node_type])
                    legend_elements.append(
                        mpatches.Patch(facecolor=color, alpha=0.8, label=f"{node_type} ({count})")
                    )
            
            if legend_elements:
                ax.legend(handles=legend_elements, loc='upper left', fontsize=10)
            
            # 添加统计信息
            stats = self.get_semantic_statistics()
            stats_text = (
                f"语义节点数: {stats['semantic_nodes_count']}\n"
                f"拓扑边数: {stats['topological_edges_count']}\n"
                f"子任务映射: {stats['subtask_mappings']}"
            )
            ax.text(0.02, 0.02, stats_text, transform=ax.transAxes,
                   fontsize=10, verticalalignment='bottom',
                   bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))
            
            ax.axis('off')
            plt.tight_layout()
            
            # 保存文件
            if output_path is None:
                from pathlib import Path
                import time
                output_dir = Path("dependency_graphs")
                output_dir.mkdir(exist_ok=True)
                timestamp = int(time.time())
                output_path = output_dir / f"semantic_topology_{timestamp}.png"
            
            plt.savefig(str(output_path), dpi=150, bbox_inches='tight')
            plt.close()
            
            logger.info(f"✅ 语义拓扑图已保存到: {output_path}")
            return str(output_path)
            
        except ImportError:
            logger.warning("matplotlib 未安装，无法可视化语义拓扑图")
            return ""
        except Exception as e:
            logger.warning(f"可视化语义拓扑图失败: {e}")
            import traceback
            logger.debug(traceback.format_exc())
            return ""

