"""
TDW 专用任务管理器

简化版：路径生成在决策层直接进行，不通过子任务。
"""

from typing import List, Dict, Any, Optional
from pathlib import Path
import time
from ..core.task_manager import TaskManager
from ..models.subtask import Subtask, ExecutionMode
from ..models.task import Task, TaskStatus
from .path_planner import PathPlanner, PathCandidate, Coordinate
from .tdw_coordinate_mapper import TdwCoordinateMapper
from .path_planner import PathVisualizer
from .tdw_performance_optimizer import TdwPerformanceOptimizer  # 🆕 性能优化器
from ..utils.logger import default_logger as logger
# 🆕 语义拓扑图支持
from ..core.semantic_topology import EnhancedSubtaskGraph
from ..core.topological_planner import TopologicalPlanner
from ..models.semantic_node import SemanticNode


class TdwTaskManager(TaskManager):
    """
    TDW 专用任务管理器
    
    简化版：路径生成在决策层（PFDecisionMaker）直接进行，不通过子任务。
    保留快速模式和性能优化功能。
    """
    
    def __init__(
        self,
        config=None,
        enable_parallel=True,
        max_workers=4,
        retry_limit=3,
        fast_mode=False,
        model: str = None,
        decomposer_mode: str = "llm",
        enable_semantic_topology: bool = True,  # 🆕 默认启用语义拓扑图
        enable_merged_execution: bool = False,  # 🆕 启用合并执行模式（4个子任务合并为1次LLM调用）
        compress_prompt: bool = True,  # 🆕 启用prompt压缩（状态描述压缩、裁剪历史）
    ):
        """
        Args:
            config: PF 框架配置（dict）
            decomposer_mode: 任务拆解模式，"rule" / "llm" / "hybrid"
            enable_semantic_topology: 是否启用语义拓扑图功能
        """
        # 🆕 传递模型参数和拆解模式到父类
        super().__init__(
            config,
            enable_parallel,
            max_workers,
            retry_limit,
            model=model,
            decomposer_mode=decomposer_mode,
        )
        self.decomposer_mode = decomposer_mode
        
        # 🆕 快速模式：跳过不必要的步骤
        self.fast_mode = fast_mode
        
        # 🆕 性能优化器（路径缓存等）
        self.performance_optimizer = TdwPerformanceOptimizer()
        
        # 🆕 语义拓扑图配置
        self.enable_semantic_topology = enable_semantic_topology
        if self.enable_semantic_topology:
            self.topological_planner = TopologicalPlanner()
            self.semantic_graph: Optional[EnhancedSubtaskGraph] = None
            logger.info("✅ 语义拓扑图规划已启用（TDW）")
        else:
            self.topological_planner = None
            self.semantic_graph = None
        
        # 🆕 合并执行模式配置
        self.enable_merged_execution = enable_merged_execution
        self.compress_prompt = compress_prompt
        if self.enable_merged_execution:
            from ..executors.merged_cloud_executor import MergedCloudExecutor
            self.merged_executor = MergedCloudExecutor(self.config, model=model)
            logger.info("✅ 合并执行模式已启用（4个子任务合并为1次LLM调用）")
        else:
            self.merged_executor = None
        
        logger.info(
            f"TDW 专用任务管理器初始化完成 [简化版：路径生成在决策层进行, decomposer_mode={self.decomposer_mode}, "
            f"semantic_topology={'启用' if self.enable_semantic_topology else '禁用'}, "
            f"merged_execution={'启用' if self.enable_merged_execution else '禁用'}, "
            f"compress_prompt={'启用' if self.compress_prompt else '禁用'}]"
        )
    
    def process_task(self, description: str, task_type=None, privacy_level: Optional[str] = None, 
                     **kwargs) -> Dict[str, Any]:
        """
        简化的任务处理：直接调用父类方法
        
        路径生成在决策层（PFDecisionMaker）直接进行，不需要在这里处理。
        """
        # 🆕 重写 process_task，在拆解后、执行前强制改为 CLOUD 模式
        logger.info(f"\n{'='*60}")
        logger.info(f"开始处理任务: {description[:100]}...")
        logger.info(f"{'='*60}\n")
        
        from ..models.task import Task, TaskStatus
        task = Task(description=description, task_type=task_type)
        task.status = TaskStatus.DECOMPOSING

        # 🧠/🧬 提取用于 StateCache/QD 的标签与任务签名（由上层 PFDecisionMaker 传入）
        task_signature = kwargs.get("task_signature") or description[:120]
        start_state_label = kwargs.get("start_state_label")
        goal_state_label = kwargs.get("goal_state_label")
        observed_state_label = kwargs.get("observed_state_label")
        
        try:
            logger.info("步骤1: 任务拆解")
            subtasks = self.decomposer.decompose(task)
            task.subtasks = subtasks
            
            # 🆕 保存子任务链到文件（便于查看）
            self._save_subtask_chain(subtasks, task)
            
            # 🆕 构建语义拓扑图（在拆解后、执行前）
            if self.enable_semantic_topology and self.topological_planner:
                # 从 kwargs 中获取 current_state（TDW 环境的状态信息）
                current_state = kwargs.get("current_state", {})
                if current_state:
                    self._build_semantic_topology(subtasks, current_state)
            
            # 🆕 在拆解后、执行前强制所有子任务使用 CLOUD 模式
            for subtask in subtasks:
                if subtask.execution_mode != ExecutionMode.CLOUD:
                    logger.info(f"🔄 强制将子任务 '{subtask.name}' 的执行模式改为 CLOUD（TDW 场景需要 LLM）")
                    subtask.execution_mode = ExecutionMode.CLOUD
            
            logger.info("\n步骤2: 模型选择（已移除隐私评估）")
            for subtask in subtasks:
                subtask.privacy_risk_score = 0.0
                self.model_selector.estimate_complexity(subtask)
                # 🆕 由于已经强制改为 CLOUD，这里的选择结果会被覆盖，但保留调用以保持一致性
                self.model_selector.select_execution_mode(subtask)
                # 🆕 再次确保是 CLOUD 模式（防止被覆盖）
                subtask.execution_mode = ExecutionMode.CLOUD
            
            logger.info("\n步骤3: 执行子任务")
            task.status = TaskStatus.EXECUTING
            
            # 🆕 合并执行模式：将4个子任务合并为1次LLM调用
            if self.enable_merged_execution and self.merged_executor and len(subtasks) == 4:
                logger.info("🚀 使用合并执行模式：4个子任务合并为1次LLM调用")
                merged_result = self.merged_executor.execute_merged(subtasks, description)

                # 将合并结果分配给各个子任务
                if merged_result.get("status") == "success" and "results" in merged_result:
                    for subtask in subtasks:
                        if subtask.subtask_id in merged_result["results"]:
                            subtask.result = merged_result["results"][subtask.subtask_id]

                    # 累计token
                    total_tokens = merged_result.get("total_tokens", 0)
                    if not hasattr(task, 'metadata') or task.metadata is None:
                        task.metadata = {}
                    task.metadata["execution_tokens"] = total_tokens
                    logger.info(f"📊 合并执行完成，总token: {total_tokens}")
                else:
                    logger.warning("⚠️ 合并执行失败，降级到并行执行")
                    # 降级到并行执行
                    if self.enable_parallel:
                        exec_stats = self._execute_parallel_no_viz(
                            subtasks,
                            task_signature=task_signature,
                            start_state_label=start_state_label,
                            goal_state_label=goal_state_label,
                            observed_state_label=observed_state_label,
                        )
                        logger.info(f"\n并行执行统计: {exec_stats}")
                    else:
                        for subtask in subtasks:
                            self._execute_subtask(subtask)

                # 🆕 即使使用合并执行，也可能需要生成可视化图表（如果配置要求）
                disable_graph_visualization = self.config.get("disable_graph_visualization", True) if self.config else True
                if not disable_graph_visualization and self.enable_parallel:
                    logger.info("📊 生成依赖图和AOE图可视化...")
                    if not hasattr(self, '_graph_generated'):
                        self._graph_generated = False
                    if not self._graph_generated:
                        # 临时构建图表进行可视化
                        from ..core.subtask_graph import SubtaskGraph
                        temp_graph = SubtaskGraph()
                        temp_graph.build_from_subtasks(subtasks)

                        # 生成可视化
                        try:
                            project_root = Path(__file__).parent.parent.parent
                            graph_output_dir = project_root / "dependency_graphs"
                            graph_output_dir.mkdir(exist_ok=True)
                            timestamp = int(time.time())
                            graph_path = graph_output_dir / f"dependency_graph_{timestamp}.png"
                            temp_graph.visualize(str(graph_path))
                            logger.info(f"📊 任务依赖图已保存到: {graph_path}")

                            # 如果启用了 AOE 网，也保存 AOE 网图
                            if temp_graph.use_aoe and temp_graph.aoe_network:
                                aoe_path = graph_output_dir / f"aoe_network_{timestamp}.png"
                                temp_graph.visualize_aoe_network(str(aoe_path))
                                logger.info(f"📊 AOE网图已保存到: {aoe_path}")
                        except Exception as e:
                            logger.warning(f"⚠️ 生成可视化图表时出错: {e}")

                        self._graph_generated = True
            # 🚀 性能优化：只在第一次生成可视化图
            elif not hasattr(self, '_graph_generated'):
                self._graph_generated = False

            if not self.enable_merged_execution and self.enable_parallel:
                # 🚀 轻量模式：在TDW下关掉依赖图/AOE图PNG的保存
                disable_graph_visualization = self.config.get("disable_graph_visualization", True) if self.config else True
                
                if disable_graph_visualization:
                    # 跳过可视化图生成，直接执行（但仍然应用 StateCache/QD 排序）
                    exec_stats = self._execute_parallel_no_viz(
                        subtasks,
                        task_signature=task_signature,
                        start_state_label=start_state_label,
                        goal_state_label=goal_state_label,
                        observed_state_label=observed_state_label,
                    )
                    logger.info("⚡ 轻量模式：已跳过依赖图/AOE图可视化（TDW专用）")
                else:
                    # 🚀 性能优化：只在第一次生成可视化图
                    if not hasattr(self, '_graph_generated'):
                        self._graph_generated = False
                    
                    if not self._graph_generated:
                        exec_stats = self._execute_parallel(
                            subtasks,
                            task_signature=task_signature,
                            start_state_label=start_state_label,
                            goal_state_label=goal_state_label,
                            observed_state_label=observed_state_label,
                        )
                        self._graph_generated = True
                    else:
                        # 跳过可视化图生成，直接执行（使用父类方法但禁用可视化）
                        exec_stats = self._execute_parallel_no_viz(
                            subtasks,
                            task_signature=task_signature,
                            start_state_label=start_state_label,
                            goal_state_label=goal_state_label,
                            observed_state_label=observed_state_label,
                        )
                logger.info(f"\n并行执行统计: {exec_stats}")
            else:
                for subtask in subtasks:
                    self._execute_subtask(subtask)
            
            logger.info("\n步骤4: 聚合结果")
            result = self.result_aggregator.aggregate(task, subtasks)
            
            # 🆕 累计拆解时的 token（如果有）
            if hasattr(task, 'metadata') and task.metadata and "decomposition_tokens" in task.metadata:
                decomp_tokens = task.metadata["decomposition_tokens"]
                if decomp_tokens > 0:
                    # 将拆解 token 添加到结果中
                    if "total_tokens" in result:
                        result["total_tokens"] = result.get("total_tokens", 0) + decomp_tokens
                    else:
                        result["total_tokens"] = decomp_tokens
                    logger.info(f"📊 累计拆解 token: {decomp_tokens}，总 token: {result.get('total_tokens', 0)}")
            
            task.result = result
            task.status = TaskStatus.COMPLETED
            
            logger.info(f"\n{'='*60}")
            logger.info("任务处理完成!")
            logger.info(f"{'='*60}\n")
            return result
        except Exception as e:
            error_msg = f"任务处理失败: {str(e)}"
            logger.error(error_msg)
            task.status = TaskStatus.FAILED
            return {"status": "error", "task_id": task.task_id, "error": error_msg}
    
    def _execute_subtask(self, subtask: Subtask):
        """
        简化的子任务执行：直接调用父类方法
        
        路径生成在决策层（PFDecisionMaker）直接进行，不需要在这里处理。
        """
        # 🆕 快速模式：只跳过 LOCAL 模式，CLOUD 模式必须执行（需要统计 token）
        if self.fast_mode and subtask.execution_mode == ExecutionMode.LOCAL:
            # 简单子任务直接返回，不调用executor
            subtask.result = {
                "status": "success",
                "subtask_name": subtask.name,
                "execution_mode": "local",
                "result": f"快速执行: {subtask.description[:50]}..."
            }
            logger.debug(f"⚡ 快速模式: 跳过执行 '{subtask.name}' (LOCAL 模式)")
            return
        
        # 🆕 CLOUD 模式必须执行（获取 token 统计）
        # 调用父类方法执行
        super()._execute_subtask(subtask)
    
    def _generate_paths_for_navigation_subtask(self, subtask: Subtask):
        """
        为导航子任务生成多条路径候选
        
        Args:
            subtask: 导航子任务
        """
        metadata = subtask.metadata or {}
        
        # 提取目标信息
        target_room = metadata.get("target_room")
        target_room_id = metadata.get("target_room_id")
        navigation_type = metadata.get("navigation_type", "room")
        
        # 🆕 如果是物体导航，从当前状态推断物体所在房间
        if not target_room and navigation_type == "object":
            target_object = metadata.get("target_object")
            target_object_id = metadata.get("target_object_id")
            
            if target_object and target_object_id:
                # 从obj_per_room中查找物体所在房间
                target_room = self._find_object_room(target_object_id)
                if target_room:
                    metadata["target_room"] = target_room
                    logger.info(f"✅ 推断物体 {target_object} ({target_object_id}) 所在房间: {target_room}")
                else:
                    logger.warning(f"⚠️ 无法找到物体 {target_object} ({target_object_id}) 所在房间")
                    # 跳过路径生成，但不报错
                    return
        
        if not target_room:
            logger.warning(f"⚠️ 导航子任务 '{subtask.name}' 缺少目标房间信息")
            return
        
        # 提取起点（当前房间）
        start_room = self._extract_room_name(self.current_room) if self.current_room else None
        if not start_room:
            logger.warning(f"⚠️ 无法获取起点房间信息")
            return
        
        logger.info(f"🧭 为导航子任务 '{subtask.name}' 生成路径: {start_room} -> {target_room}")
        
        # 🆕 检查缓存
        cached_paths = self.performance_optimizer.get_cached_path(start_room, target_room)
        if cached_paths:
            logger.debug(f"✅ 使用缓存的路径: {start_room} -> {target_room}")
            path_candidates = cached_paths
        else:
            # 生成路径候选
            path_candidates = self._generate_path_candidates(start_room, target_room)
            # 缓存路径
            if path_candidates:
                self.performance_optimizer.cache_path(start_room, target_room, path_candidates)
        
        if path_candidates:
            # 将路径信息注入到子任务metadata中
            metadata["path_candidates"] = [cand.to_dict() for cand in path_candidates]
            metadata["path_count"] = len(path_candidates)
            
            # 生成可视化文件
            try:
                start_coord = self.coordinate_mapper.get_room_coordinate(start_room)
                goal_coord = self.coordinate_mapper.get_room_coordinate(target_room)
                
                if start_coord and goal_coord:
                    task_tag = f"tdw_{start_room}_{target_room}"
                    viz_files = self.path_visualizer.render_ascii(
                        start_coord, goal_coord, path_candidates, task_tag=task_tag
                    )
                    metadata["path_visualizations"] = viz_files
                    logger.info(f"🗺️ 路径可视化文件已保存: {len(viz_files)} 个文件")
            except Exception as e:
                logger.warning(f"⚠️ 路径可视化生成失败: {e}")
            
            # 构建路径摘要信息（供LLM参考）
            path_summary = self._build_path_summary(path_candidates)
            metadata["path_summary"] = path_summary
            
            logger.info(f"✅ 成功为导航子任务生成 {len(path_candidates)} 条路径候选")
        else:
            logger.warning(f"⚠️ 路径生成失败: {start_room} -> {target_room}")
    
    def _generate_path_candidates(self, start_room: str, goal_room: str) -> List[PathCandidate]:
        """生成路径候选"""
        start_coord = self.coordinate_mapper.get_room_coordinate(start_room)
        goal_coord = self.coordinate_mapper.get_room_coordinate(goal_room)
        
        if not start_coord or not goal_coord:
            # 尝试推断
            if not start_coord:
                start_coord = self.coordinate_mapper.infer_room_coordinate(start_room, self.rooms)
            if not goal_coord:
                goal_coord = self.coordinate_mapper.infer_room_coordinate(goal_room, self.rooms)
            
            if not start_coord or not goal_coord:
                logger.warning(f"⚠️ 无法获取房间坐标: {start_room} -> {goal_room}")
                return []
        
        candidates = self.path_planner.generate_candidates(
            start=start_coord,
            goals=[goal_coord],
            k=3,
            strategy="axis_combo",
            grid=None
        )
        
        return candidates
    
    def _build_path_summary(self, candidates: List[PathCandidate]) -> str:
        """构建路径摘要信息"""
        lines = [f"共生成 {len(candidates)} 条路径候选："]
        
        for i, cand in enumerate(candidates):
            steps = len(cand.moves)
            cost_info = cand.cost
            total_cost = cost_info.get('total', steps)
            turns = cost_info.get('turns', 0)
            
            lines.append(f"  路径{i+1}: {steps}步, {turns}次转弯, 总代价={total_cost:.2f}")
        
        return "\n".join(lines)
    
    def _extract_room_name(self, room_str: str) -> str:
        """从房间字符串中提取房间名称"""
        if not room_str:
            return ""
        
        if "<" in room_str and ">" in room_str:
            start = room_str.find("<") + 1
            end = room_str.find(">")
            if start > 0 and end > start:
                return room_str[start:end]
        
        if "(" in room_str:
            return room_str.split("(")[0].strip()
        
        return room_str.strip()
    
    def _find_object_room(self, object_id: str) -> Optional[str]:
        """
        🆕 从obj_per_room中查找物体所在房间
        
        Args:
            object_id: 物体ID（字符串或数字）
            
        Returns:
            房间名称，如果找不到则返回None
        """
        if not self.obj_per_room:
            return None
        
        # 转换object_id为整数（如果是字符串）
        try:
            obj_id_int = int(object_id)
        except (ValueError, TypeError):
            obj_id_int = None
        
        # 遍历所有房间查找物体
        for room_name, room_objects in self.obj_per_room.items():
            if not isinstance(room_objects, (list, tuple)) or len(room_objects) < 1:
                continue
            
            # room_objects[0] 是目标物体列表
            target_objects = room_objects[0] if isinstance(room_objects[0], list) else []
            
            for obj in target_objects:
                if isinstance(obj, dict):
                    obj_id = obj.get('id')
                    # 匹配物体ID
                    if obj_id_int is not None:
                        if obj_id == obj_id_int:
                            room_name_clean = self._extract_room_name(room_name)
                            logger.debug(f"✅ 找到物体 {object_id} 在房间: {room_name_clean}")
                            return room_name_clean
                    else:
                        if str(obj_id) == str(object_id):
                            room_name_clean = self._extract_room_name(room_name)
                            logger.debug(f"✅ 找到物体 {object_id} 在房间: {room_name_clean}")
                            return room_name_clean
        
        logger.warning(f"⚠️ 未找到物体 {object_id} 所在房间")
        return None
    
    def _save_subtask_chain(self, subtasks: List[Subtask], task: Task):
        """
        🆕 保存子任务链到文件（便于查看和分析）
        
        Args:
            subtasks: 子任务列表
            task: 主任务对象
        """
        try:
            import json
            import time
            
            # 确定输出目录（与结果目录一致）
            output_dir = Path("results_pf_debug_pf")
            output_dir.mkdir(exist_ok=True)
            
            # 生成文件名（包含时间戳和任务ID）
            timestamp = int(time.time())
            task_id_short = task.task_id[:8] if hasattr(task, 'task_id') and task.task_id else "unknown"
            filename = output_dir / f"subtask_chain_{task_id_short}_{timestamp}.json"
            
            # 构建子任务链数据
            chain_data = {
                "task_id": task.task_id if hasattr(task, 'task_id') else None,
                "task_description": task.description[:200] if task.description else "",  # 只保存前200字符
                "decomposition_mode": getattr(self.decomposer, 'mode', 'unknown'),
                "decomposition_timestamp": timestamp,
                "total_subtasks": len(subtasks),
                "subtasks": []
            }
            
            # 添加每个子任务的详细信息
            for idx, subtask in enumerate(subtasks):
                subtask_info = {
                    "index": idx + 1,
                    "id": subtask.subtask_id,
                    "name": subtask.name,
                    "description": subtask.description[:500] if subtask.description else "",  # 只保存前500字符
                    "execution_mode": subtask.execution_mode.value if subtask.execution_mode else None,
                    "dependencies": subtask.dependencies if subtask.dependencies else [],
                    "metadata": {}
                }
                
                # 添加metadata中的关键信息
                if subtask.metadata:
                    # 只保存重要的metadata字段
                    important_keys = ["llm_id", "depends_on", "complexity_hint", "preferred_mode", "parent_task_id"]
                    for key in important_keys:
                        if key in subtask.metadata:
                            subtask_info["metadata"][key] = subtask.metadata[key]
                
                chain_data["subtasks"].append(subtask_info)
            
            # 保存到JSON文件
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(chain_data, f, ensure_ascii=False, indent=2)
            
            logger.info(f"📋 子任务链已保存到: {filename}")
            logger.info(f"   共 {len(subtasks)} 个子任务: {', '.join([st.name for st in subtasks[:5]])}{'...' if len(subtasks) > 5 else ''}")
            
        except Exception as e:
            logger.warning(f"⚠️ 保存子任务链失败: {e}")
    
    def _execute_parallel_no_viz(
        self,
        subtasks: List[Subtask],
        *,
        task_signature: str = "",
        start_state_label: Optional[str] = None,
        goal_state_label: Optional[str] = None,
        observed_state_label: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        🚀 性能优化：并行执行子任务，但不生成可视化图
        
        用于后续决策，避免重复生成相同的依赖图和AOE网图
        """
        from concurrent.futures import ThreadPoolExecutor, as_completed
        
        # 当前抽象状态（由环境适配器提供 observed_state_label，或由已完成子任务推进）
        current_state_label = observed_state_label or start_state_label

        # 🧠/🧬 在 TDW 轻量模式下，同样应用 StateCache + QD 排序偏好（仅影响同层顺序，不改依赖）
        try:
            self._apply_state_cache_and_qd_priorities(
                subtasks=subtasks,
                task_signature=task_signature or "",
                current_state_label=current_state_label,
            )
        except Exception as e:
            logger.warning(f"⚠️ TDW _execute_parallel_no_viz 应用 StateCache/QD 排序失败(忽略): {e}")

        # 构建执行顺序（但不生成可视化图）
        if not hasattr(self, 'graph') or not self.graph:
            from ..core.subtask_graph import SubtaskGraph
            self.graph = SubtaskGraph(use_aoe=True)
            self.graph.build_from_subtasks(subtasks)
        
        execution_order = self.graph.get_execution_order()
        
        results = {}
        total_time = 0.0
        start_time = time.time()
        
        # 按层执行
        for layer_idx, layer_subtasks in enumerate(execution_order):
            # 🧠 同层内按 preferred_order（来自 StateCache/QD）做一次排序（保持并行层不变）
            layer_subtasks = sorted(
                layer_subtasks,
                key=lambda s: s.metadata.get("preferred_order", 10**9),
            )
            logger.info(f"\n🚀 执行第 {layer_idx + 1}/{len(execution_order)} 层: {len(layer_subtasks)} 个并行任务")
            
            with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
                future_to_subtask = {
                    executor.submit(self._execute_subtask, subtask): subtask
                    for subtask in layer_subtasks
                }
                
                for future in as_completed(future_to_subtask):
                    subtask = future_to_subtask[future]
                    try:
                        future.result()
                        results[subtask.subtask_id] = True
                        logger.info(f"   ✅ {subtask.name}")
                    except Exception as e:
                        logger.error(f"   ❌ {subtask.name}: {e}")
                        results[subtask.subtask_id] = False
        
        total_time = time.time() - start_time
        
        return {
            "total_subtasks": len(subtasks),
            "executed": sum(1 for v in results.values() if v),
            "failed": sum(1 for v in results.values() if not v),
            "layers": len(execution_order),
            "elapsed_time": total_time,
            "parallelism_factor": len(subtasks) / total_time if total_time > 0 else 0
        }
    
    def _build_semantic_topology(self, subtasks: List[Subtask], current_state: Dict[str, Any]) -> None:
        """
        🆕 构建语义拓扑图（TDW 版本）
        
        从 TDW 的 current_state 中提取语义区域，构建语义拓扑图。
        
        Args:
            subtasks: 子任务列表
            current_state: TDW 当前状态（包含房间、物体等信息）
        """
        if not self.enable_semantic_topology or not self.topological_planner:
            return
        
        try:
            # 1. 将 current_state 转换为观察格式（兼容语义拓扑图构建）
            obs = self._convert_tdw_state_to_obs(current_state)
            if not obs:
                logger.debug("⚠️ 无法从 current_state 提取观察数据，跳过语义拓扑图构建")
                return
            
            # 2. 创建增强的子任务图（支持语义拓扑）
            use_aoe = getattr(self.graph, 'use_aoe', True) if hasattr(self, 'graph') and self.graph else True
            self.semantic_graph = EnhancedSubtaskGraph(use_aoe=use_aoe)
            
            # 3. 先构建普通的子任务图（继承 SubtaskGraph 的功能）
            self.semantic_graph.build_from_subtasks(subtasks)
            
            # 4. 构建语义拓扑（添加语义节点和拓扑关系）
            self.semantic_graph.build_semantic_topology(subtasks, obs)
            
            # 5. 使用拓扑规划器生成子目标序列
            if self.topological_planner and self.semantic_graph:
                semantic_path = self.topological_planner.plan_subgoal_sequence(
                    self.semantic_graph
                )
                
                if semantic_path:
                    semantic_path_names = [
                        self.semantic_graph.semantic_nodes[nid].name 
                        if nid in self.semantic_graph.semantic_nodes 
                        else nid
                        for nid in semantic_path
                    ]
                    logger.info(f"✅ 语义拓扑规划完成（TDW）: {' -> '.join(semantic_path_names)}")
                    
                    # 6. 将语义路径信息注入到子任务 metadata
                    for i, region_id in enumerate(semantic_path):
                        # 找到映射到这个语义区域的子任务
                        mapped_subtasks = self.semantic_graph.get_subtasks_for_semantic_region(region_id)
                        for subtask in mapped_subtasks:
                            if not subtask.metadata:
                                subtask.metadata = {}
                            subtask.metadata["semantic_region_id"] = region_id
                            subtask.metadata["semantic_region_order"] = i
                            subtask.metadata["semantic_region_name"] = self.semantic_graph.semantic_nodes.get(
                                region_id, SemanticNode("unknown", semantic_id=region_id)
                            ).name
                    
                    # 7. 输出语义统计信息
                    semantic_stats = self.semantic_graph.get_semantic_statistics()
                    logger.info(
                        f"📊 语义拓扑统计（TDW）: {semantic_stats['semantic_nodes_count']} 个语义节点, "
                        f"{semantic_stats['topological_edges_count']} 条拓扑边"
                    )
                    
                    # 🆕 按配置决定是否生成语义拓扑可视化
                    disable_graph_visualization = (
                        self.config.get("disable_graph_visualization", True) if self.config else True
                    )
                    if disable_graph_visualization:
                        logger.info("⚡ 已禁用语义拓扑可视化（配置 disable_graph_visualization=True）")
                    else:
                        try:
                            from pathlib import Path
                            output_dir = Path("dependency_graphs")
                            output_dir.mkdir(exist_ok=True)
                            viz_path = self.semantic_graph.visualize_semantic_topology()
                            if viz_path:
                                logger.info(f"📊 语义拓扑图可视化已保存: {viz_path}")
                        except Exception as e:
                            logger.warning(f"⚠️ 生成语义拓扑图可视化失败: {e}")
                else:
                    logger.warning("⚠️ 语义拓扑规划失败，将使用原始子任务顺序")
            
            # 8. 如果语义图构建成功，替换原有的图（保持向后兼容）
            if self.semantic_graph and hasattr(self, 'graph'):
                self.graph = self.semantic_graph
                
        except Exception as e:
            logger.warning(f"⚠️ 构建语义拓扑图失败（TDW）: {e}，将使用原始子任务顺序")
            import traceback
            logger.debug(traceback.format_exc())
    
    def _convert_tdw_state_to_obs(self, current_state: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        🆕 将 TDW 的 current_state 转换为语义拓扑图需要的观察格式
        
        Args:
            current_state: TDW 当前状态
                {
                    "current_room": str,
                    "rooms": List[str],
                    "rooms_explored": Dict,
                    "holding_objects": List,
                    "object_list": List,
                    "obj_per_room": Dict
                }
        
        Returns:
            观察数据字典，格式兼容语义拓扑图构建
        """
        if not current_state:
            return None
        
        obs = {
            # 位置信息
            "current_location": current_state.get("current_room", ""),
            "rooms": current_state.get("rooms", []),
            "rooms_explored": current_state.get("rooms_explored", {}),
            
            # 物体信息
            "holding_objects": current_state.get("holding_objects", []),
            "object_list": current_state.get("object_list", []),
            "obj_per_room": current_state.get("obj_per_room", {}),
            
            # 目标位置（从 object_list 和 obj_per_room 中提取）
            "target_positions": [],
            "surroundings": {},
        }
        
        # 从 obj_per_room 中提取目标位置
        obj_per_room = current_state.get("obj_per_room", {})
        for room_name, room_objects in obj_per_room.items():
            if isinstance(room_objects, (list, tuple)) and len(room_objects) > 0:
                # room_objects[0] 是目标物体列表
                target_objects = room_objects[0] if isinstance(room_objects[0], list) else []
                for obj in target_objects:
                    if isinstance(obj, dict) and "id" in obj:
                        # 提取物体位置（如果有）
                        if "position" in obj:
                            obs["target_positions"].append(obj["position"])
                        elif "x" in obj and "y" in obj:
                            obs["target_positions"].append([obj["x"], obj["y"]])
        
        # 构建 surroundings（按房间分组）
        for room_name, room_objects in obj_per_room.items():
            if isinstance(room_objects, (list, tuple)) and len(room_objects) > 0:
                target_objects = room_objects[0] if isinstance(room_objects[0], list) else []
                obj_types = {}
                for obj in target_objects:
                    if isinstance(obj, dict):
                        obj_type = obj.get("type", "unknown")
                        obj_name = obj.get("name", "unknown")
                        if obj_type not in obj_types:
                            obj_types[obj_type] = []
                        obj_types[obj_type].append(obj_name)
                if obj_types:
                    obs["surroundings"][room_name] = obj_types
        
        return obs

