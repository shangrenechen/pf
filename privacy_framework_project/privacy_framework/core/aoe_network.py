"""
AOE网（Activity On Edge Network）实现 - 关键路径法（CPM）

AOE网特点：
- 边（Edge）表示活动（Activity），有权重（活动持续时间）
- 节点（Node）表示事件（Event），即活动的开始或结束时刻
- 用于计算关键路径、最早/最晚开始时间、时间余量等

优势：
1. 识别关键路径（Critical Path）- 决定项目总工期的路径
2. 计算时间余量（Slack）- 非关键活动的可延迟时间
3. 优化资源分配 - 优先保证关键活动的资源
4. 项目进度管理 - 实时监控项目进度
"""
import networkx as nx
from typing import List, Dict, Any, Tuple, Optional
from collections import defaultdict
from ..models.subtask import Subtask
from ..utils.logger import default_logger as logger


class AOENetwork:
    """
    AOE网管理器
    
    将子任务图转换为AOE网，计算关键路径和时间参数
    """
    
    def __init__(self):
        self.graph = nx.DiGraph()  # AOE网：节点=事件，边=活动
        self.subtask_to_edge = {}  # 子任务ID -> (源节点, 目标节点)
        self.edge_to_subtask = {}  # (源节点, 目标节点) -> 子任务ID
        self.event_nodes = {}  # 事件节点信息
        self.critical_path = []  # 关键路径
        self.earliest_times = {}  # 最早开始时间
        self.latest_times = {}  # 最晚开始时间
        self.slack_times = {}  # 时间余量
        
    def build_from_subtasks(self, subtasks: List[Subtask]) -> None:
        """
        从子任务列表构建AOE网
        
        转换规则：
        - 每个子任务转换为一条边（活动）
        - 子任务的依赖关系转换为事件节点
        - 边的权重 = 子任务的执行时间（或复杂度）
        
        Args:
            subtasks: 子任务列表
        """
        self.graph.clear()
        self.subtask_to_edge.clear()
        self.edge_to_subtask.clear()
        self.event_nodes.clear()
        
        # 步骤1: 创建事件节点
        # 为每个子任务创建开始和结束事件节点
        event_counter = 0
        subtask_events = {}  # subtask_id -> (start_event, end_event)
        
        for subtask in subtasks:
            start_event = f"E{event_counter}"
            end_event = f"E{event_counter + 1}"
            event_counter += 2
            
            subtask_events[subtask.subtask_id] = (start_event, end_event)
            
            # 添加事件节点
            self.graph.add_node(start_event, event_type="start", subtask_id=subtask.subtask_id)
            self.graph.add_node(end_event, event_type="end", subtask_id=subtask.subtask_id)
            self.event_nodes[start_event] = {"type": "start", "subtask_id": subtask.subtask_id}
            self.event_nodes[end_event] = {"type": "end", "subtask_id": subtask.subtask_id}
        
        # 步骤2: 创建活动边（子任务）
        for subtask in subtasks:
            start_event, end_event = subtask_events[subtask.subtask_id]
            
            # 计算活动持续时间（权重）
            # 使用复杂度分数或执行时间作为权重
            duration = self._calculate_activity_duration(subtask)
            
            # 添加活动边
            self.graph.add_edge(
                start_event, 
                end_event,
                weight=duration,
                subtask_id=subtask.subtask_id,
                subtask_name=subtask.name,
                duration=duration
            )
            
            # 记录映射关系
            self.subtask_to_edge[subtask.subtask_id] = (start_event, end_event)
            self.edge_to_subtask[(start_event, end_event)] = subtask.subtask_id
        
        # 步骤3: 处理依赖关系
        # 如果子任务A依赖子任务B，则A的开始事件必须在B的结束事件之后
        name_to_id = {s.name: s.subtask_id for s in subtasks}
        
        for subtask in subtasks:
            for dep_name in subtask.dependencies:
                dep_id = name_to_id.get(dep_name)
                if dep_id and dep_id in subtask_events:
                    # 依赖任务的结束事件 -> 当前任务的开始事件
                    dep_end_event, _ = subtask_events[dep_id]
                    curr_start_event, _ = subtask_events[subtask.subtask_id]
                    
                    # 添加依赖边（权重为0，表示依赖关系）
                    self.graph.add_edge(
                        dep_end_event,
                        curr_start_event,
                        weight=0,
                        dependency=True
                    )
        
        # 步骤4: 添加虚拟起始和结束节点
        # 找到所有入度为0的节点（起始事件）
        start_events = [n for n in self.graph.nodes() if self.graph.in_degree(n) == 0]
        end_events = [n for n in self.graph.nodes() if self.graph.out_degree(n) == 0]
        
        if start_events:
            self.virtual_start = "START"
            self.graph.add_node(self.virtual_start, event_type="virtual_start")
            for start_event in start_events:
                self.graph.add_edge(self.virtual_start, start_event, weight=0, virtual=True)
        
        if end_events:
            self.virtual_end = "END"
            self.graph.add_node(self.virtual_end, event_type="virtual_end")
            for end_event in end_events:
                self.graph.add_edge(end_event, self.virtual_end, weight=0, virtual=True)
        
        logger.info(f"✅ AOE网构建完成: {len(subtasks)} 个活动, {len(self.graph.nodes())} 个事件节点")
    
    def _calculate_activity_duration(self, subtask: Subtask) -> float:
        """
        计算活动持续时间（权重）
        
        使用复杂度分数、隐私风险等指标估算执行时间
        """
        # 基础时间
        base_time = 1.0
        
        # 复杂度影响（0-1，越高时间越长）
        complexity = getattr(subtask, 'complexity_score', 0.5)
        complexity_factor = 1.0 + complexity * 2.0  # 1.0 - 3.0倍
        
        # 隐私风险影响（高风险任务可能需要更多时间）
        privacy_risk = getattr(subtask, 'privacy_risk_score', 0.3)
        privacy_factor = 1.0 + privacy_risk * 0.5  # 1.0 - 1.5倍
        
        # 执行模式影响
        execution_mode = getattr(subtask, 'execution_mode', None)
        if execution_mode:
            mode_factors = {
                'local': 1.0,
                'cloud': 0.8,  # 云端可能更快
                'sanitized_cloud': 0.9,
                'secure_container': 1.2  # 安全容器可能更慢
            }
            mode_factor = mode_factors.get(execution_mode.value, 1.0)
        else:
            mode_factor = 1.0
        
        duration = base_time * complexity_factor * privacy_factor * mode_factor
        return round(duration, 2)
    
    def calculate_critical_path(self) -> List[str]:
        """
        计算关键路径（Critical Path）
        
        关键路径：从起始节点到结束节点的最长路径
        关键路径上的活动延迟会导致整个项目延迟
        
        Returns:
            关键路径上的子任务ID列表
        """
        if not hasattr(self, 'virtual_start') or not hasattr(self, 'virtual_end'):
            logger.warning("⚠️  AOE网未正确初始化，无法计算关键路径")
            return []
        
        try:
            # 计算从起始节点到结束节点的最长路径
            if self.virtual_start not in self.graph or self.virtual_end not in self.graph:
                logger.warning("⚠️  虚拟起始/结束节点不存在，无法计算关键路径")
                return []
            
            longest_paths = nx.dag_longest_path(
                self.graph, 
                weight='weight',
                default_weight=0
            )
            
            if not longest_paths or len(longest_paths) < 2:
                logger.warning("⚠️  无法找到关键路径")
                return []
            
            # 提取关键路径上的活动（边）
            critical_activities = []
            for i in range(len(longest_paths) - 1):
                u, v = longest_paths[i], longest_paths[i + 1]
                edge_data = self.graph.get_edge_data(u, v)
                
                # 跳过虚拟边和依赖边
                if edge_data and not edge_data.get('virtual', False) and not edge_data.get('dependency', False):
                    subtask_id = edge_data.get('subtask_id')
                    if subtask_id:
                        critical_activities.append(subtask_id)
            
            self.critical_path = critical_activities
            logger.info(f"✅ 关键路径计算完成: {len(critical_activities)} 个关键活动")
            return critical_activities
            
        except Exception as e:
            logger.error(f"❌ 关键路径计算失败: {e}")
            return []
    
    def calculate_time_parameters(self) -> Dict[str, Any]:
        """
        计算时间参数：最早开始时间、最晚开始时间、时间余量
        
        Returns:
            包含所有时间参数的字典
        """
        if not hasattr(self, 'virtual_start') or not hasattr(self, 'virtual_end'):
            logger.warning("⚠️  AOE网未正确初始化，无法计算时间参数")
            return {}
        
        try:
            # 1. 计算最早开始时间（从起始节点向前计算）
            self.earliest_times = {}
            topological_order = list(nx.topological_sort(self.graph))
            
            # 起始节点的最早时间为0
            self.earliest_times[self.virtual_start] = 0
            
            for node in topological_order:
                if node == self.virtual_start:
                    continue
                
                # 最早时间 = max(所有前驱节点的最早时间 + 活动持续时间)
                max_earliest = 0
                for pred in self.graph.predecessors(node):
                    pred_earliest = self.earliest_times.get(pred, 0)
                    edge_weight = self.graph[pred][node].get('weight', 0)
                    candidate = pred_earliest + edge_weight
                    max_earliest = max(max_earliest, candidate)
                
                self.earliest_times[node] = max_earliest
            
            # 2. 计算最晚开始时间（从结束节点向后计算）
            self.latest_times = {}
            project_duration = self.earliest_times.get(self.virtual_end, 0)
            
            # 结束节点的最晚时间 = 项目总工期
            self.latest_times[self.virtual_end] = project_duration
            
            # 反向拓扑排序
            reverse_order = list(reversed(topological_order))
            
            for node in reverse_order:
                if node == self.virtual_end:
                    continue
                
                # 最晚时间 = min(所有后继节点的最晚时间 - 活动持续时间)
                min_latest = project_duration
                for succ in self.graph.successors(node):
                    succ_latest = self.latest_times.get(succ, project_duration)
                    edge_weight = self.graph[node][succ].get('weight', 0)
                    candidate = succ_latest - edge_weight
                    min_latest = min(min_latest, candidate)
                
                self.latest_times[node] = min_latest
            
            # 3. 计算时间余量（Slack）
            self.slack_times = {}
            for node in self.graph.nodes():
                if node in self.earliest_times and node in self.latest_times:
                    slack = self.latest_times[node] - self.earliest_times[node]
                    self.slack_times[node] = slack
            
            # 4. 计算活动的关键性
            activity_slack = {}
            for (u, v), subtask_id in self.edge_to_subtask.items():
                # 活动的总时差 = 目标事件的最晚时间 - 源事件的最早时间 - 活动持续时间
                earliest_start = self.earliest_times.get(u, 0)
                latest_finish = self.latest_times.get(v, project_duration)
                duration = self.graph[u][v].get('weight', 0)
                slack = latest_finish - earliest_start - duration
                activity_slack[subtask_id] = slack
            
            result = {
                'project_duration': project_duration,
                'earliest_times': self.earliest_times,
                'latest_times': self.latest_times,
                'slack_times': self.slack_times,
                'activity_slack': activity_slack,
                'critical_path': self.critical_path
            }
            
            logger.info(f"✅ 时间参数计算完成: 项目总工期 = {project_duration:.2f}")
            return result
            
        except Exception as e:
            logger.error(f"❌ 时间参数计算失败: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return {}
    
    def get_critical_activities(self) -> List[str]:
        """
        获取关键活动列表（时间余量为0的活动）
        
        Returns:
            关键活动的子任务ID列表
        """
        if not self.slack_times:
            self.calculate_time_parameters()
        
        critical_activities = []
        for (u, v), subtask_id in self.edge_to_subtask.items():
            # 活动的总时差
            earliest_start = self.earliest_times.get(u, 0)
            latest_finish = self.latest_times.get(v, 0)
            duration = self.graph[u][v].get('weight', 0)
            slack = latest_finish - earliest_start - duration
            
            # 时间余量为0或接近0的活动是关键活动
            if abs(slack) < 0.01:
                critical_activities.append(subtask_id)
        
        return critical_activities
    
    def optimize_execution_order(self, subtasks: List[Subtask]) -> List[Subtask]:
        """
        优化执行顺序：优先执行关键路径上的任务
        
        Args:
            subtasks: 原始子任务列表
            
        Returns:
            优化后的子任务列表（关键任务优先）
        """
        # 计算关键路径和时间参数
        self.calculate_critical_path()
        time_params = self.calculate_time_parameters()
        
        if not time_params:
            logger.warning("⚠️  无法计算时间参数，返回原始顺序")
            return subtasks
        
        # 创建子任务映射
        subtask_map = {s.subtask_id: s for s in subtasks}
        
        # 分离关键任务和非关键任务
        critical_activities = set(self.get_critical_activities())
        critical_subtasks = []
        non_critical_subtasks = []
        
        for subtask in subtasks:
            if subtask.subtask_id in critical_activities:
                critical_subtasks.append(subtask)
            else:
                non_critical_subtasks.append(subtask)
        
        # 按最早开始时间排序关键任务
        critical_subtasks.sort(
            key=lambda s: self.earliest_times.get(
                self.subtask_to_edge.get(s.subtask_id, (None, None))[0], 0
            )
        )
        
        # 按最早开始时间排序非关键任务
        non_critical_subtasks.sort(
            key=lambda s: self.earliest_times.get(
                self.subtask_to_edge.get(s.subtask_id, (None, None))[0], 0
            )
        )
        
        # 合并：关键任务在前，非关键任务在后
        optimized_order = critical_subtasks + non_critical_subtasks
        
        logger.info(f"✅ 执行顺序优化完成: {len(critical_subtasks)} 个关键任务优先")
        return optimized_order
    
    def get_statistics(self) -> Dict[str, Any]:
        """获取AOE网统计信息"""
        time_params = self.calculate_time_parameters()
        
        return {
            'total_activities': len(self.edge_to_subtask),
            'total_events': len(self.event_nodes),
            'project_duration': time_params.get('project_duration', 0),
            'critical_path_length': len(self.critical_path),
            'critical_activities': len(self.get_critical_activities()),
            'is_dag': nx.is_directed_acyclic_graph(self.graph)
        }

