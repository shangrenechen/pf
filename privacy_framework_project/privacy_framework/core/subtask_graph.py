"""
子任务图构建器 - 使用NetworkX管理任务依赖
支持AOE网（Activity On Edge Network）和关键路径法（CPM）
"""
import networkx as nx
from typing import List, Dict, Any, Set, Optional
from ..models.subtask import Subtask
from ..utils.logger import default_logger as logger
from .aoe_network import AOENetwork

# 🆕 为了避免在多线程环境下触发 Tkinter / Tcl 的崩溃（"main thread is not in main loop",
# "Tcl_AsyncDelete: async handler deleted by the wrong thread"），
# 这里强制 Matplotlib 使用无 GUI 的 Agg 后端。
# 注意：必须在任何地方 import matplotlib.pyplot 之前设置。
try:
    import matplotlib  # type: ignore

    matplotlib.use("Agg")
except Exception:
    # 如果 Matplotlib 未安装或设置后端失败，后面的可视化代码会自行捕获 ImportError
    pass


class SubtaskGraph:
    """子任务图管理器（支持AOE网和关键路径法）"""
    
    def __init__(self, use_aoe: bool = True):
        self.graph = nx.DiGraph()
        self.use_aoe = use_aoe
        self.aoe_network: Optional[AOENetwork] = None
        if use_aoe:
            self.aoe_network = AOENetwork()
        logger.info(f"子任务图初始化完成 [AOE网: {'启用' if use_aoe else '禁用'}]")
    
    def add_subtask(self, subtask: Subtask):
        """添加子任务到图中"""
        self.graph.add_node(
            subtask.subtask_id,
            subtask=subtask,
            name=subtask.name,
            status="pending"
        )
    
    def add_dependency(self, from_id: str, to_id: str):
        """添加依赖关系: from_id 必须在 to_id 之前执行"""
        self.graph.add_edge(from_id, to_id)
    
    def build_from_subtasks(self, subtasks: List[Subtask]):
        """
        从子任务列表构建图
        """
        # 添加所有节点
        for subtask in subtasks:
            self.add_subtask(subtask)
        
        # 创建名称到ID的映射
        name_to_id = {
            self.graph.nodes[node_id]["name"]: node_id 
            for node_id in self.graph.nodes()
        }
        
        # 添加依赖关系（dependencies存储的是名称，需要转换为ID）
        for subtask in subtasks:
            for dep_name in subtask.dependencies:
                dep_id = name_to_id.get(dep_name)
                if dep_id:
                    self.add_dependency(dep_id, subtask.subtask_id)
        
        logger.info(f"子任务图构建完成: {len(subtasks)} 个节点, {self.graph.number_of_edges()} 条边")
        
        # 🆕 如果启用AOE网，同时构建AOE网
        if self.use_aoe and self.aoe_network:
            try:
                self.aoe_network.build_from_subtasks(subtasks)
                # 计算关键路径和时间参数
                self.aoe_network.calculate_critical_path()
                time_params = self.aoe_network.calculate_time_parameters()
                
                if time_params:
                    logger.info(f"📊 AOE网分析完成:")
                    logger.info(f"   项目总工期: {time_params.get('project_duration', 0):.2f}")
                    logger.info(f"   关键活动数: {len(self.aoe_network.get_critical_activities())}")
                    logger.info(f"   关键路径长度: {len(self.aoe_network.critical_path)}")
            except Exception as e:
                logger.warning(f"⚠️  AOE网构建失败: {e}")
    
    def get_executable_subtasks(self) -> List[Subtask]:
        """
        获取当前可执行的子任务（没有未完成的依赖）
        """
        executable = []
        
        for node_id in self.graph.nodes():
            node_data = self.graph.nodes[node_id]
            
            # 已经执行过的跳过
            if node_data["status"] != "pending":
                continue
            
            # 检查所有依赖是否已完成
            predecessors = list(self.graph.predecessors(node_id))
            all_deps_completed = all(
                self.graph.nodes[pred]["status"] == "completed"
                for pred in predecessors
            )
            
            if all_deps_completed:
                executable.append(node_data["subtask"])
        
        return executable
    
    def mark_completed(self, subtask_id: str):
        """标记子任务为已完成"""
        if subtask_id in self.graph:
            self.graph.nodes[subtask_id]["status"] = "completed"
    
    def mark_failed(self, subtask_id: str):
        """标记子任务为失败"""
        if subtask_id in self.graph:
            self.graph.nodes[subtask_id]["status"] = "failed"
    
    def get_execution_order(self) -> List[List[str]]:
        """
        获取执行顺序（按层级返回子任务名称，同一层可并行执行）
        
        Returns:
            List[List[str]]: 每层包含可并行执行的子任务名称列表
        """
        if not nx.is_directed_acyclic_graph(self.graph):
            logger.error("检测到循环依赖！")
            raise ValueError("子任务图包含循环依赖")
        
        # 使用拓扑排序分层
        layers = []
        remaining_nodes = set(self.graph.nodes())
        
        while remaining_nodes:
            # 找到当前层：没有未处理的前置节点
            current_layer = []
            for node_id in list(remaining_nodes):
                predecessors = set(self.graph.predecessors(node_id))
                if not predecessors.intersection(remaining_nodes):
                    # 返回实际的 Subtask 对象
                    current_layer.append(self.graph.nodes[node_id]["subtask"])
                    remaining_nodes.remove(node_id)
            
            if current_layer:
                layers.append(current_layer)
            else:
                break
        
        logger.info(f"执行顺序分为 {len(layers)} 层")
        return layers
    
    def visualize(self, output_path: str = None) -> str:
        """
        可视化子任务图 - 增强版，支持中文显示和详细信息
        """
        try:
            import matplotlib.pyplot as plt
            import matplotlib.font_manager as fm
            from matplotlib import rcParams
            
            # 配置中文字体
            plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS', 'DejaVu Sans']
            plt.rcParams['axes.unicode_minus'] = False  # 解决负号显示问题
            
            # 创建图形（调整尺寸以避免像素限制）
            fig, ax = plt.subplots(figsize=(14, 10))
            
            # 使用分层布局，让依赖关系更清晰
            layers = None
            layer_height = None
            try:
                # 尝试使用分层布局
                layers = self.get_execution_order()
                pos = {}
                layer_height = 1.0 / (len(layers) + 1)
                
                for layer_idx, layer_subtasks in enumerate(layers):
                    y_pos = 1.0 - (layer_idx + 1) * layer_height
                    layer_width = 1.0 / (len(layer_subtasks) + 1)
                    
                    for node_idx, subtask in enumerate(layer_subtasks):
                        # layer_subtasks 现在是 Subtask 对象列表，需要获取对应的 node_id
                        node_id = None
                        # 通过 subtask_id 或 name 查找对应的 node_id
                        if hasattr(subtask, 'subtask_id'):
                            node_id = subtask.subtask_id if subtask.subtask_id in self.graph.nodes() else None
                        if not node_id and hasattr(subtask, 'name'):
                            # 如果通过 subtask_id 找不到，尝试通过 name 查找
                            for nid in self.graph.nodes():
                                if self.graph.nodes[nid]["name"] == subtask.name:
                                    node_id = nid
                                    break
                        
                        if node_id:
                            x_pos = (node_idx + 1) * layer_width
                            pos[node_id] = (x_pos, y_pos)
            except Exception as e:
                # 如果分层布局失败，使用spring布局
                logger.warning(f"分层布局失败，使用spring布局: {e}")
                pos = nx.spring_layout(self.graph, k=2, iterations=50)
            
            # 🆕 获取关键路径（用于高亮显示）
            critical_activities = set()
            if self.use_aoe and self.aoe_network:
                try:
                    critical_activities = set(self.aoe_network.get_critical_activities())
                except:
                    pass
            
            # 准备节点信息
            node_colors = []
            node_labels = {}
            node_sizes = []
            node_edge_colors = []
            node_edge_widths = []
            
            for node_id in self.graph.nodes():
                node_data = self.graph.nodes[node_id]
                status = node_data["status"]
                name = node_data["name"]
                subtask = node_data.get("subtask")
                # 获取子任务ID（优先从subtask对象获取，否则使用node_id）
                if subtask and hasattr(subtask, 'subtask_id'):
                    subtask_id = subtask.subtask_id
                else:
                    subtask_id = node_data.get("subtask_id", node_id)
                
                # 🆕 检查是否为关键活动
                is_critical = subtask_id in critical_activities
                
                # 根据状态和关键性设置颜色
                if status == "completed":
                    node_colors.append("#90EE90")  # 浅绿色
                elif status == "failed":
                    node_colors.append("#FF6B6B")  # 浅红色
                else:
                    # 🆕 关键活动使用更深的蓝色
                    node_colors.append("#4169E1" if is_critical else "#87CEEB")  # 深蓝色/天蓝色
                
                # 🆕 关键活动的边框更粗、颜色不同
                if is_critical:
                    node_edge_colors.append("#FFD700")  # 金色边框
                    node_edge_widths.append(3)
                else:
                    node_edge_colors.append("black")
                    node_edge_widths.append(2)
                
                # 构建标签：显示名称和状态
                label_parts = [name]
                
                # 🆕 如果是关键活动，添加标记
                if is_critical:
                    label_parts[0] = "⭐ " + label_parts[0]  # 添加星号标记
                
                if status != "pending":
                    status_icon = "✓" if status == "completed" else "✗"
                    label_parts.append(f"({status_icon})")
                
                # 如果有子任务信息，添加执行模式
                if subtask and hasattr(subtask, 'execution_mode'):
                    mode_short = {
                        'local': '本地',
                        'cloud': '云端',
                        'sanitized_cloud': '脱敏云端'
                    }.get(subtask.execution_mode.value, subtask.execution_mode.value)
                    label_parts.append(f"[{mode_short}]")
                
                node_labels[node_id] = "\n".join(label_parts)
                # 🆕 关键活动的节点更大
                node_sizes.append(6000 if is_critical else (5000 if status != "pending" else 4000))
            
            # 🆕 分离关键路径的边和普通边
            critical_edges = []
            normal_edges = []
            
            if self.use_aoe and self.aoe_network and critical_activities:
                # 找出关键路径上的边
                for (u, v) in self.graph.edges():
                    edge_data = self.graph.get_edge_data(u, v)
                    if edge_data and not edge_data.get('virtual', False) and not edge_data.get('dependency', False):
                        subtask_id = edge_data.get('subtask_id')
                        if subtask_id and subtask_id in critical_activities:
                            critical_edges.append((u, v))
                        else:
                            normal_edges.append((u, v))
                    else:
                        normal_edges.append((u, v))
            else:
                normal_edges = list(self.graph.edges())
            
            # 先绘制普通边
            if normal_edges:
                nx.draw_networkx_edges(
                    self.graph, pos,
                    edgelist=normal_edges,
                    edge_color='#666666',
                    width=2,
                    alpha=0.4,
                    arrows=True,
                    arrowsize=20,
                    arrowstyle='->',
                    ax=ax
                )
            
            # 🆕 再绘制关键路径的边（更粗、更醒目）
            if critical_edges:
                nx.draw_networkx_edges(
                    self.graph, pos,
                    edgelist=critical_edges,
                    edge_color='#FFD700',  # 金色
                    width=4,
                    alpha=0.8,
                    arrows=True,
                    arrowsize=25,
                    arrowstyle='->',
                    style='dashed',  # 虚线
                    ax=ax
                )
            
            # 绘制节点（使用自定义边框颜色和宽度）
            nx.draw_networkx_nodes(
                self.graph, pos,
                node_color=node_colors,
                node_size=node_sizes,
                alpha=0.9,
                edgecolors=node_edge_colors,
                linewidths=node_edge_widths,
                ax=ax
            )
            
            # 绘制标签
            nx.draw_networkx_labels(
                self.graph, pos,
                labels=node_labels,
                font_size=10,
                font_weight='bold',
                font_family='sans-serif',
                ax=ax
            )
            
            # 添加标题和统计信息
            stats = self.get_statistics()
            title_parts = [f"任务依赖图\n节点数: {stats['total_nodes']} | 边数: {stats['total_edges']} | 最大深度: {stats['max_depth'] or 'N/A'}"]
            
            # 🆕 添加AOE网信息
            if stats.get('aoe_enabled'):
                title_parts.append(f"项目总工期: {stats.get('project_duration', 0):.2f} | 关键活动: {stats.get('critical_activities', 0)}")
            
            ax.set_title("\n".join(title_parts), fontsize=14, fontweight='bold', pad=20)
            
            # 添加图例
            from matplotlib.patches import Patch
            from matplotlib.lines import Line2D
            legend_elements = [
                Patch(facecolor='#87CEEB', edgecolor='black', label='待执行 (Pending)'),
                Patch(facecolor='#4169E1', edgecolor='#FFD700', label='关键活动 (Critical)'),
                Patch(facecolor='#90EE90', edgecolor='black', label='已完成 (Completed)'),
                Patch(facecolor='#FF6B6B', edgecolor='black', label='失败 (Failed)')
            ]
            
            # 🆕 添加关键路径图例
            if critical_edges:
                legend_elements.append(
                    Line2D([0], [0], color='#FFD700', linewidth=4, linestyle='--', label='关键路径 (Critical Path)')
                )
            
            ax.legend(handles=legend_elements, loc='upper right', fontsize=9)
            
            # 添加执行层级标注（如果有分层信息）
            if layers and layer_height:
                for layer_idx, layer_names in enumerate(layers):
                    y_pos = 1.0 - (layer_idx + 1) * layer_height
                    ax.text(-0.05, y_pos, f'第{layer_idx+1}层', 
                           fontsize=9, verticalalignment='center',
                           bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))
            
            ax.axis('off')
            plt.tight_layout()
            
            if output_path:
                # 降低DPI以避免图像尺寸过大（限制在65536像素以内）
                # 14x10英寸 @ 150 DPI = 2100x1500像素，安全范围内
                plt.savefig(output_path, dpi=150, bbox_inches='tight', facecolor='white')
                logger.info(f"子任务图已保存到: {output_path}")
            else:
                plt.show()
            
            plt.close()
            return output_path or "displayed"
        except ImportError:
            logger.warning("matplotlib 未安装，无法可视化")
            return None
        except Exception as e:
            logger.error(f"可视化失败: {str(e)}")
            import traceback
            traceback.print_exc()
            return None
    
    def visualize_aoe_network(self, output_path: str = None) -> str:
        """
        🆕 绘制真正的AOE网（Activity On Edge Network）
        - 节点 = 事件（Event）
        - 边 = 活动（Activity/Task）
        """
        if not self.use_aoe or not self.aoe_network:
            logger.warning("AOE网未启用，无法绘制AOE网图")
            return None
        
        try:
            import matplotlib.pyplot as plt
            import matplotlib.patches as mpatches
            from matplotlib.patches import FancyArrowPatch
            
            # 配置中文字体
            plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS', 'DejaVu Sans']
            plt.rcParams['axes.unicode_minus'] = False
            
            fig, ax = plt.subplots(figsize=(16, 12))
            
            # 获取执行层级
            try:
                execution_layers = self.get_execution_order()
            except:
                logger.warning("无法获取执行层级")
                return None
            
            # 计算事件节点位置
            # 每一层的任务之间需要事件节点
            event_positions = {}  # event_id -> (x, y)
            event_counter = 0
            
            # 创建事件节点位置
            layer_height = 1.0 / (len(execution_layers) + 1)
            
            for layer_idx, layer_subtasks in enumerate(execution_layers):
                y_pos = 1.0 - (layer_idx + 1) * layer_height
                layer_width = 1.0 / (len(layer_subtasks) + 2)  # +2 for start and end events
                
                # 每层的开始事件
                if layer_idx == 0:
                    event_positions[event_counter] = (layer_width, y_pos)
                    event_counter += 1
                
                # 每个任务对应一个结束事件
                for task_idx, subtask in enumerate(layer_subtasks):
                    x_pos = (task_idx + 2) * layer_width
                    event_positions[event_counter] = (x_pos, y_pos)
                    event_counter += 1
            
            # 获取关键活动
            critical_activities = set(self.aoe_network.get_critical_activities())
            
            # 绘制事件节点（圆圈）
            for event_id, (x, y) in event_positions.items():
                circle = mpatches.Circle((x, y), 0.03, color='#87CEEB', ec='black', linewidth=2, zorder=3)
                ax.add_patch(circle)
                ax.text(x, y, str(event_id), ha='center', va='center', fontsize=8, fontweight='bold', zorder=4)
            
            # 绘制活动边（任务）
            event_id = 0
            for layer_idx, layer_subtasks in enumerate(execution_layers):
                for task_idx, subtask in enumerate(layer_subtasks):
                    # 从事件 event_id 到 event_id+1
                    start_event = event_id
                    end_event = event_id + 1
                    
                    if start_event in event_positions and end_event in event_positions:
                        x1, y1 = event_positions[start_event]
                        x2, y2 = event_positions[end_event]
                        
                        # 获取任务名称和ID
                        task_name = subtask.name if hasattr(subtask, 'name') else str(subtask)
                        task_id = subtask.subtask_id if hasattr(subtask, 'subtask_id') else None
                        
                        # 检查是否为关键活动
                        is_critical = False
                        if task_id:
                            is_critical = task_id in critical_activities
                        else:
                            # 如果没有 task_id，尝试通过名称匹配
                            is_critical = any(task_name in str(act) for act in critical_activities)
                        
                        # 绘制箭头
                        arrow_color = '#FFD700' if is_critical else '#666666'
                        arrow_width = 3 if is_critical else 2
                        arrow_style = 'dashed' if is_critical else 'solid'
                        
                        arrow = FancyArrowPatch(
                            (x1, y1), (x2, y2),
                            arrowstyle='->', mutation_scale=20,
                            color=arrow_color, linewidth=arrow_width,
                            linestyle=arrow_style, zorder=2
                        )
                        ax.add_patch(arrow)
                        
                        # 在边上标注任务名称和额外信息
                        mid_x, mid_y = (x1 + x2) / 2, (y1 + y2) / 2
                        
                        # 🆕 获取任务的额外信息（复杂度、执行模式等）
                        task_info = task_name
                        if hasattr(subtask, 'metadata'):
                            complexity = subtask.metadata.get('complexity_hint') or subtask.metadata.get('estimated_complexity')
                            if complexity:
                                task_info += f"\n(复杂度: {complexity:.2f})"
                            exec_mode = subtask.metadata.get('execution_mode')
                            if exec_mode:
                                mode_short = {'local': '本地', 'cloud': '云端', 'sanitized_cloud': '脱敏'}.get(str(exec_mode), str(exec_mode))
                                task_info += f"\n[{mode_short}]"
                        
                        ax.text(mid_x, mid_y + 0.02, task_info, ha='center', va='bottom',
                               fontsize=8, fontweight='bold' if is_critical else 'normal',
                               bbox=dict(boxstyle='round,pad=0.3', facecolor='white', alpha=0.9, edgecolor='#FFD700' if is_critical else 'gray'))
                    
                    event_id += 1
            
            # 添加标题和图例
            stats = self.get_statistics()
            title_parts = ["AOE网（Activity On Edge Network）"]
            if stats.get('aoe_enabled'):
                title_parts.append(f"项目总工期: {stats.get('project_duration', 0):.2f}")
                title_parts.append(f"关键活动: {stats.get('critical_activities', 0)}")
            
            ax.set_title("\n".join(title_parts), fontsize=14, fontweight='bold', pad=20)
            
            # 添加图例
            from matplotlib.lines import Line2D
            legend_elements = [
                Line2D([0], [0], color='#666666', linewidth=2, label='普通活动'),
                Line2D([0], [0], color='#FFD700', linewidth=3, linestyle='--', label='关键活动'),
                mpatches.Circle((0, 0), 0.03, color='#87CEEB', ec='black', linewidth=2, label='事件节点')
            ]
            ax.legend(handles=legend_elements, loc='upper right', fontsize=10)
            
            ax.set_xlim(-0.1, 1.1)
            ax.set_ylim(-0.1, 1.1)
            ax.set_aspect('equal')
            ax.axis('off')
            plt.tight_layout()
            
            if output_path:
                plt.savefig(output_path, dpi=150, bbox_inches='tight', facecolor='white')
                logger.info(f"AOE网已保存到: {output_path}")
            else:
                plt.show()
            
            plt.close()
            return output_path or "displayed"
        
        except Exception as e:
            logger.error(f"AOE网可视化失败: {str(e)}")
            import traceback
            traceback.print_exc()
            return None
    
    def get_statistics(self) -> Dict[str, Any]:
        """获取图统计信息（包含AOE网统计）"""
        stats = {
            "total_nodes": self.graph.number_of_nodes(),
            "total_edges": self.graph.number_of_edges(),
            "is_dag": nx.is_directed_acyclic_graph(self.graph),
            "max_depth": nx.dag_longest_path_length(self.graph) if nx.is_directed_acyclic_graph(self.graph) else None,
        }
        
        # 🆕 添加AOE网统计
        if self.use_aoe and self.aoe_network:
            try:
                aoe_stats = self.aoe_network.get_statistics()
                stats.update({
                    "aoe_enabled": True,
                    "project_duration": aoe_stats.get('project_duration', 0),
                    "critical_path_length": aoe_stats.get('critical_path_length', 0),
                    "critical_activities": aoe_stats.get('critical_activities', 0),
                })
            except Exception as e:
                logger.warning(f"⚠️  获取AOE统计失败: {e}")
                stats["aoe_enabled"] = False
        else:
            stats["aoe_enabled"] = False
        
        return stats
    
    def get_critical_path(self) -> List[str]:
        """
        🆕 获取关键路径上的子任务ID列表
        
        Returns:
            关键路径上的子任务ID列表
        """
        if self.use_aoe and self.aoe_network:
            return self.aoe_network.critical_path
        return []
    
    def get_critical_activities(self) -> List[str]:
        """
        🆕 获取关键活动列表
        
        Returns:
            关键活动的子任务ID列表
        """
        if self.use_aoe and self.aoe_network:
            return self.aoe_network.get_critical_activities()
        return []
    
    def optimize_execution_order(self, subtasks: List[Subtask]) -> List[Subtask]:
        """
        🆕 使用AOE网优化执行顺序（关键任务优先）
        
        Args:
            subtasks: 原始子任务列表
            
        Returns:
            优化后的子任务列表
        """
        if self.use_aoe and self.aoe_network:
            return self.aoe_network.optimize_execution_order(subtasks)
        return subtasks
