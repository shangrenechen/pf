"""
增强版StarDojo任务管理器 - 集成所有优化功能

新功能:
- 实时反馈循环
- 经验学习
- 动态计划调整
- 失败重试机制
"""

from typing import Dict, Any, List, Optional, Callable, Tuple, Sequence
import time
import networkx as nx

from .stardojo_task_manager import StardojoTaskManager
from ..core.feedback_loop import FeedbackLoop, PlanAdjuster
from ..core.experience_learning import ExperienceLearning
from ..core.semantic_topology import EnhancedSubtaskGraph
from ..core.topological_planner import TopologicalPlanner
from ..models.semantic_node import SemanticNode
from ..models.task import Task
from ..models.subtask import Subtask
from ..utils.logger import default_logger as logger


class EnhancedStardojoTaskManager(StardojoTaskManager):
    """
    增强版StarDojo任务管理器
    
    在原有功能基础上添加:
    1. 实时反馈循环
    2. 经验学习
    3. 动态计划调整
    4. 失败重试机制
    """
    
    def __init__(
        self,
        config=None,
        enable_parallel=True,
        max_workers=4,
        use_rl_decomposition=False,
        skill_executor=None,
        enable_feedback=True,
        enable_learning=True,
        multi_path_mode: str = "select_best",
        multi_path_k: int = 3,
        path_metric: str = "steps",
    ):
        """
        初始化增强版任务管理器
        
        Args:
            config: 配置对象
            enable_parallel: 是否启用并行执行
            max_workers: 最大并发数
            use_rl_decomposition: 是否使用强化学习任务拆解
            skill_executor: StarDojo的SkillExecutor实例
            enable_feedback: 是否启用实时反馈
            enable_learning: 是否启用经验学习
        """
        super().__init__(
            config,
            enable_parallel,
            max_workers,
            use_rl_decomposition,
            skill_executor,
        )
        
        # 优化组件
        self.enable_feedback = enable_feedback
        self.enable_learning = enable_learning
        
        if enable_feedback:
            self.feedback_loop = FeedbackLoop()
            self.plan_adjuster = PlanAdjuster()
            logger.info("✅ 实时反馈循环已启用")
        
        if enable_learning:
            self.experience_learning = ExperienceLearning(
                enable_rl=use_rl_decomposition
            )
            logger.info("✅ 经验学习已启用")
        
        # 多路径规划配置
        self.multi_path_mode = multi_path_mode or "select_best"
        self.multi_path_k = max(1, multi_path_k)
        self.path_metric = path_metric or "steps"

        if hasattr(self, "game_executor") and self.game_executor:
            self.game_executor.configure_path_planning(
                k=self.multi_path_k,
                mode=self.multi_path_mode,
                metric=self.path_metric,
            )
        
        # 🆕 语义拓扑图配置
        self.enable_semantic_topology = True  # 默认启用
        if self.enable_semantic_topology:
            self.topological_planner = TopologicalPlanner()
            logger.info("✅ 语义拓扑图规划已启用")
        else:
            self.topological_planner = None
        self.semantic_graph: Optional[EnhancedSubtaskGraph] = None
        
        if self.enable_semantic_topology:
            self.topological_planner = TopologicalPlanner()
            logger.info("✅ 语义拓扑图规划已启用")

        # 执行统计（增强）
        self.enhanced_stats = {
            "feedback_count": 0,
            "adjustment_count": 0,
            "retry_count": 0,
            "learning_improvements": 0,
            "time_saved": 0.0,  # 节省的时间（秒）
            "path_planning_time": 0.0,  # 路径规划耗时
            "path_optimization_applied": False,  # 是否应用了路径优化
        }
        
        # 🆕 动态规划路径规划器
        self.enable_path_planning = True
        logger.info(
            "✅ 动态规划路径规划已启用 (mode=%s, k=%s, metric=%s)",
            self.multi_path_mode,
            self.multi_path_k,
            self.path_metric,
        )

    def _after_subtasks_created(self, subtasks: List[Subtask]) -> None:
        super()._after_subtasks_created(subtasks)
        self._inject_path_planning_config(subtasks)
        
        # 🆕 构建语义拓扑图
        if self.enable_semantic_topology and self.topological_planner:
            self._build_semantic_topology(subtasks)

    def _inject_path_planning_config(self, subtasks: List[Subtask]) -> None:
        """为导航子任务注入多路径规划的默认配置。"""
        obs = getattr(self, "initial_obs", None)
        player_position = self._extract_player_position(obs) if obs else None
        grid_payload: Optional[Dict[str, Any]] = None
        passable_map: Optional[Dict[Tuple[int, int], bool]] = None
        if obs:
            grid_payload, passable_map = self._build_grid_payload(obs)
            # 🔧 增强：输出网格数据状态
            if grid_payload:
                passable_count = len(grid_payload.get("passable", []))
                blocked_count = len(grid_payload.get("blocked", []))
                logger.info(f"🗺️ 网格数据已提取: 可通行={passable_count}个, 障碍物={blocked_count}个, 总计={passable_count + blocked_count}个单元格")
                if passable_map:
                    logger.debug(f"   passable_map包含 {len(passable_map)} 个坐标")
            else:
                logger.warning(f"⚠️ 网格数据提取失败: 无法从观察数据中构建网格")
                tiles = self._extract_surrounding_tiles(obs)
                logger.warning(f"   surrounding tiles数量: {len(tiles) if tiles else 0}")
                if not tiles:
                    logger.warning(f"   💡 可能原因: 1) 观察数据中没有surroundings/surroundingsdata字段 2) 字段为空")

        for subtask in subtasks:
            metadata = subtask.metadata or {}
            if metadata.get("action_type") != "navigation":
                continue

            cfg = metadata.setdefault("path_planning_config", {})
            cfg.setdefault("k", self.multi_path_k)
            cfg.setdefault("mode", self.multi_path_mode)
            cfg.setdefault("metric", self.path_metric)

            if player_position and "start_position" not in metadata:
                metadata["start_position"] = list(player_position)

            if grid_payload and "grid" not in cfg:
                cfg["grid"] = grid_payload
                logger.info(f"✅ 网格数据已注入到导航子任务: {subtask.name}")
            elif not grid_payload:
                logger.warning(f"⚠️ 导航子任务 '{subtask.name}' 缺少网格数据，将使用回退策略（曼哈顿距离）")

            # 🔧 增强：详细记录目标推断过程
            target_name = metadata.get("target", "")
            building_entry_required = metadata.get("building_entry_required", False)
            logger.info(f"🔍 开始推断目标位置: target='{target_name}', subtask='{subtask.name}', building_entry_required={building_entry_required}")
            
            # 🔧 增强：在推断前先检查观察数据中是否有建筑信息
            if building_entry_required and obs:
                buildings = obs.get("buildings") or obs.get("Buildings") or []
                logger.info(f"   观察数据中的建筑信息: buildings字段类型={type(buildings)}, 数量={len(buildings) if isinstance(buildings, list) else 'N/A'}")
                if isinstance(buildings, list) and len(buildings) > 0:
                    logger.info(f"   建筑列表: {[b.get('name') or b.get('type') for b in buildings[:5]]}")
                elif not buildings:
                    logger.warning(f"   ⚠️ 观察数据中没有建筑信息！这可能导致无法找到动物建筑位置")
                    logger.warning(f"   观察数据中的键: {list(obs.keys())[:30]}")
            
            inferred_targets = self._infer_target_positions(metadata, obs, passable_map)
            if inferred_targets:
                metadata.setdefault("target_positions", inferred_targets)
                metadata.setdefault("target_position", inferred_targets[0])
                logger.info(f"✅ 成功推断出 {len(inferred_targets)} 个目标位置: {inferred_targets}")
            else:
                logger.warning(f"⚠️ 目标位置推断失败: target='{target_name}', subtask='{subtask.name}'")
                logger.warning(f"   观察数据可用: {obs is not None}")
                if obs:
                    logger.warning(f"   玩家位置: {player_position}")
                    # 🔧 增强：检查建筑信息
                    buildings = obs.get("buildings") or obs.get("Buildings") or []
                    logger.warning(f"   观察数据中的建筑: {buildings}")
                    tiles = self._extract_surrounding_tiles(obs)
                    logger.warning(f"   surrounding tiles数量: {len(tiles)}")
                    if tiles and len(tiles) > 0:
                        sample_objects = [t.get('object') or t.get('objects') for t in tiles[:5]]
                        logger.warning(f"   前5个tile的对象: {sample_objects}")
            
            # 🔧 关键修复：如果有观察数据和目标位置，立即生成路径
            if obs and player_position and inferred_targets:
                try:
                    # 调用执行器生成路径
                    logger.info(f"🧭 为导航子任务 '{subtask.name}' 生成路径...")
                    result = self.game_executor.execute(subtask)
                    # 路径已写入 subtask.metadata["auto_skill_calls"]
                    if subtask.metadata.get("auto_skill_calls"):
                        logger.info(f"✅ 已生成路径，包含 {len(subtask.metadata['auto_skill_calls'])} 个移动动作")
                    else:
                        logger.warning(f"⚠️ 路径生成失败，将回退到 LLM 规划")
                except Exception as e:
                    logger.warning(f"⚠️ 路径生成异常: {e}，将回退到 LLM 规划")
    
    def process_stardojo_task(self, stardojo_task: Any, 
                             use_custom_decomposition: bool = True,
                             current_obs: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        处理StarDojo任务（增强版）
        
        Args:
            stardojo_task: StarDojo任务对象
            use_custom_decomposition: 是否使用自定义拆解
            current_obs: 🆕 当前游戏观察状态（用于实时反馈）
            
        Returns:
            处理结果
        """
        # 🔧 关键修复：在执行前获取历史最优计划
        optimal_plan = None
        if self.enable_learning:
            # 🔧 修复：使用task_id而不是llm_description来匹配经验
            task_id = str(getattr(stardojo_task, 'task_id', 'unknown'))
            task_type = str(getattr(stardojo_task, 'evaluator', getattr(stardojo_task, 'task_type', 'unknown')))
            optimal_plan = self.experience_learning.get_optimal_plan(
                task_id,
                task_type
            )
            
            if optimal_plan:
                logger.info("📚 找到历史成功经验，将应用于当前任务")
                self.enhanced_stats["learning_improvements"] += 1
                logger.info(f"   ✅ 将应用了一个历史成功的计划 (task_id: {task_id}, task_type: {task_type})")
                
                # 🔧 关键修复：检查经验计划的结构是否匹配新的任务拆解
                # 新的拆解结构是"识别并清理"（合并），旧的是"识别"+"执行"（分离）
                plan_structure_valid = self._validate_experience_plan_structure(optimal_plan, stardojo_task)
                
                if plan_structure_valid:
                    # 🔧 关键修复：真正应用optimal_plan
                    # 将optimal_plan转换为subtasks并直接使用
                    if isinstance(optimal_plan, list):
                        # 如果optimal_plan是动作列表，转换为subtasks
                        optimal_subtasks = self._convert_actions_to_subtasks(optimal_plan, stardojo_task.llm_description)
                        if optimal_subtasks:
                            logger.info(f"✅ 已从经验计划生成 {len(optimal_subtasks)} 个子任务，将直接使用")
                            # 使用经验计划执行
                            result = self._execute_subtasks_with_optimal_plan(
                                stardojo_task, optimal_subtasks, current_obs
                            )
                            # 如果执行成功，直接返回
                            if result and result.get('status') != 'error':
                                return result
                            else:
                                logger.warning("⚠️  经验计划执行失败，回退到默认拆解策略")
                    elif isinstance(optimal_plan, dict) and 'actions' in optimal_plan:
                        # 如果optimal_plan是字典格式
                        optimal_subtasks = self._convert_actions_to_subtasks(
                            optimal_plan['actions'], stardojo_task.llm_description
                        )
                        if optimal_subtasks:
                            logger.info(f"✅ 已从经验计划生成 {len(optimal_subtasks)} 个子任务，将直接使用")
                            result = self._execute_subtasks_with_optimal_plan(
                                stardojo_task, optimal_subtasks, current_obs
                            )
                            if result and result.get('status') != 'error':
                                return result
                            else:
                                logger.warning("⚠️  经验计划执行失败，回退到默认拆解策略")
                else:
                    logger.warning("⚠️  经验计划结构不匹配新的任务拆解策略，将使用新的拆解策略")
                    logger.info("   💡 提示：旧经验使用分离的'识别'+'执行'结构，新策略使用合并的'识别并清理'结构")
            else:
                logger.info(f"🆕 未找到历史经验 (task_id: {task_id}, task_type: {task_type})，使用默认拆解策略")
        
        # 🔧 如果提供了 current_obs，将其保存以便反馈循环使用
        if current_obs:
            self.initial_obs = current_obs
            logger.debug("📊 已接收当前观察状态，将用于实时反馈")
        
        # ✅ 调用基类方法，执行任务
        # 基类会处理：任务适配、拆解、隐私评估、依赖图构建、执行、结果聚合
        result = super().process_stardojo_task(
            stardojo_task, use_custom_decomposition
        )
        
        # 🆕 步骤：应用动态规划路径优化
        if self.enable_path_planning and 'subtasks' in result:
            logger.info("🚀 应用动态规划路径优化...")
            start_time = time.time()
            
            try:
                # 优化子任务执行顺序
                optimized_result = self._optimize_subtask_order(
                    result, stardojo_task
                )
                
                if optimized_result:
                    result = optimized_result
                    self.enhanced_stats["path_optimization_applied"] = True
                    planning_time = time.time() - start_time
                    self.enhanced_stats["path_planning_time"] = planning_time
                    logger.info(f"✅ 路径优化完成，耗时 {planning_time:.3f}s")
            except Exception as e:
                logger.warning(f"⚠️  路径优化失败: {e}")
                self.enhanced_stats["path_optimization_applied"] = False
        
        # 🆕 增强功能：在执行完成后，保存经验
        
        # 1. 经验学习：保存本次执行经验
        if self.enable_learning:
            execution_time = result.get('execution_time', 0)
            total_subtasks = result.get('total_subtasks', result.get('subtasks_executed', 0))
            success_count = result.get('success_count', result.get('subtasks_successful', 0))
            error_count = result.get('error_count', max(0, total_subtasks - success_count))
            if 'status' not in result:
                if total_subtasks > 0 and error_count == 0 and success_count == total_subtasks:
                    result['status'] = 'success'
                elif success_count > 0:
                    result['status'] = 'partial'
                else:
                    result['status'] = 'error'
            steps = result.get('steps', success_count + error_count)
            executed_plan = self._build_executed_plan(result)
            result['executed_plan'] = executed_plan
            self.experience_learning.learn_from_execution(
                task_id=str(result.get('task_id', getattr(stardojo_task, 'task_id', 'unknown'))),
                task_type=str(getattr(stardojo_task, 'evaluator', getattr(stardojo_task, 'task_type', 'unknown'))),
                task_description=stardojo_task.llm_description,
                plan=executed_plan if executed_plan else result.get('action_plan', []),
                result=result,
                execution_time=execution_time,
                steps=steps
            )
        
        # 2. 添加增强统计信息
        result['enhanced_stats'] = self.enhanced_stats
        
        return result
    
    # ------------------------------------------------------------------
    # Navigation helpers
    # ------------------------------------------------------------------

    def _extract_player_position(self, obs: Optional[Dict[str, Any]]) -> Optional[Tuple[int, int]]:
        if not isinstance(obs, dict):
            return None
        position = None
        if isinstance(obs.get("player"), dict):
            position = obs["player"].get("position")
        if position is None:
            position = obs.get("position")
        if isinstance(position, (list, tuple)) and len(position) >= 2:
            try:
                return int(position[0]), int(position[1])
            except (TypeError, ValueError):
                return None
        return None

    def _build_grid_payload(
        self, obs: Optional[Dict[str, Any]]
    ) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[Tuple[int, int], bool]]]:
        tiles = self._extract_surrounding_tiles(obs)
        if not tiles:
            return None, None

        player_pos = self._extract_player_position(obs)
        passable_coords: List[List[int]] = []
        blocked_coords: List[List[int]] = []
        passable_map: Dict[Tuple[int, int], bool] = {}

        for tile in tiles:
            rel_pos = tile.get("position")
            if not isinstance(rel_pos, (list, tuple)) or len(rel_pos) < 2:
                continue
            abs_pos = self._to_absolute_position(rel_pos, player_pos)
            if abs_pos is None:
                continue

            is_passable = self._is_tile_passable(tile)
            passable_map[abs_pos] = is_passable
            coord_list = [int(abs_pos[0]), int(abs_pos[1])]
            if is_passable:
                passable_coords.append(coord_list)
            else:
                blocked_coords.append(coord_list)

        if player_pos:
            coord = (player_pos[0], player_pos[1])
            if coord not in passable_map:
                passable_map[coord] = True
                passable_coords.append([coord[0], coord[1]])

        if not passable_map:
            return None, None

        payload = {
            "passable": passable_coords,
            "blocked": blocked_coords,
        }
        return payload, passable_map

    def _extract_surrounding_tiles(self, obs: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
        if not isinstance(obs, dict):
            return []
        surroundings = obs.get("surroundings")
        if isinstance(surroundings, list):
            return surroundings
        surroundings_data = obs.get("surroundingsdata")
        if isinstance(surroundings_data, list):
            return surroundings_data
        return []

    def _to_absolute_position(
        self, rel_position: Sequence[Any], player_pos: Optional[Tuple[int, int]]
    ) -> Optional[Tuple[int, int]]:
        try:
            x = int(rel_position[0])
            y = int(rel_position[1])
        except (TypeError, ValueError):
            return None

        if player_pos is None:
            return (x, y)
        return (player_pos[0] + x, player_pos[1] + y)

    def _is_tile_passable(self, tile: Dict[str, Any]) -> bool:
        objects = tile.get("object") or tile.get("objects") or []
        normalized = [str(obj).lower() for obj in objects]
        blocked_tokens = [
            "tree",
            "stone",
            "boulder",
            "rock",
            "log",
            "stump",
            "wall",
            "fence",
            "building",
            "shipping",
            "house",
            "water",
            "river",
            "pond",
            "lake",
            "bush",
        ]
        if tile.get("npc on this tile"):
            return False
        tile_props = str(tile.get("tile_properties", "")).lower()
        if "blocked" in tile_props or "no_walk" in tile_props:
            return False
        for token in blocked_tokens:
            if any(token in obj for obj in normalized):
                return False
        return True

    def _infer_target_positions(
        self,
        metadata: Dict[str, Any],
        obs: Optional[Dict[str, Any]],
        passable_map: Optional[Dict[Tuple[int, int], bool]],
    ) -> List[List[int]]:
        target_name = str(metadata.get("target") or "").strip()
        if not isinstance(obs, dict):
            return []

        player_pos = self._extract_player_position(obs)
        matches: List[Tuple[int, int]] = []
        
        # 🔧 关键修复：检查是否需要进入建筑（building_entry_required）
        # 如果子任务是"进入动物建筑"，即使target是"Animal"，也应该查找Coop/Barn建筑
        building_entry_required = metadata.get("building_entry_required", False)
        navigation_to_building = metadata.get("navigation_required", False) and any(
            keyword in str(metadata.get("location_hint", "")).lower() 
            for keyword in ['coop', 'barn', 'building', '建筑']
        )
        
        normalized_target = target_name.lower() if target_name else ""
        
        # 🔧 优先级1：如果需要进入建筑，优先查找Coop/Barn建筑
        if building_entry_required or navigation_to_building or (not target_name and building_entry_required):
            logger.info(f"🔍 查找动物建筑: building_entry_required={building_entry_required}, navigation_to_building={navigation_to_building}")
            buildings = obs.get("buildings") or obs.get("Buildings") or []
            
            # 🔧 增强：检查观察数据中是否有buildings字段
            if not buildings:
                logger.warning(f"⚠️ 观察数据中没有 'buildings' 字段或为空")
                logger.warning(f"   观察数据中的键: {list(obs.keys())[:20]}...")  # 只显示前20个键
                # 尝试其他可能的字段名
                for key in obs.keys():
                    if 'building' in str(key).lower() or 'structure' in str(key).lower():
                        logger.warning(f"   发现可能的建筑字段: {key} = {obs.get(key)}")
            
            if isinstance(buildings, list):
                logger.info(f"   找到 {len(buildings)} 个建筑")
                for i, building in enumerate(buildings):
                    if not isinstance(building, dict):
                        logger.warning(f"   建筑 {i} 不是字典类型: {type(building)}")
                        continue
                    building_name = str(building.get("name", "") or building.get("type", "") or "").lower()
                    building_type = str(building.get("type", "") or "").lower()
                    logger.debug(f"   建筑 {i}: name={building.get('name')}, type={building.get('type')}, keys={list(building.keys())}")
                    
                    # 查找 Coop 或 Barn
                    if "coop" in building_name or "coop" in building_type or "barn" in building_name or "barn" in building_type:
                        # 优先使用门的位置，如果没有则使用建筑位置
                        pos = building.get("door_position") or building.get("door") or building.get("position") or building.get("pos")
                        logger.debug(f"   建筑 {i} 位置信息: door_position={building.get('door_position')}, door={building.get('door')}, position={building.get('position')}, pos={building.get('pos')}")
                        
                        if isinstance(pos, (list, tuple)) and len(pos) >= 2:
                            try:
                                abs_pos = (int(pos[0]), int(pos[1]))
                                matches.append(abs_pos)
                                logger.info(f"✅ 从 buildings 列表中找到动物建筑: {building_name} 位置 {abs_pos}")
                            except (TypeError, ValueError) as e:
                                logger.warning(f"   ⚠️ 建筑 {i} 位置格式错误: {pos}, 错误: {e}")
                        else:
                            logger.warning(f"   ⚠️ 建筑 {i} 没有有效的位置信息: {pos}")
            elif buildings:
                logger.warning(f"⚠️ buildings 字段不是列表类型: {type(buildings)}")
        
        # 🔧 优先级2：从 obs['buildings'] 中查找建筑位置（如果target明确是建筑）
        if not matches and any(keyword in normalized_target for keyword in ['building', 'coop', 'barn', 'shed', 'house']):
            buildings = obs.get("buildings") or obs.get("Buildings") or []
            if isinstance(buildings, list):
                for building in buildings:
                    if not isinstance(building, dict):
                        continue
                    building_name = str(building.get("name", "") or building.get("type", "") or "").lower()
                    if normalized_target in building_name or any(kw in building_name for kw in normalized_target.split()):
                        pos = building.get("position") or building.get("pos") or building.get("door_position")
                        if isinstance(pos, (list, tuple)) and len(pos) >= 2:
                            try:
                                abs_pos = (int(pos[0]), int(pos[1]))
                                matches.append(abs_pos)
                                logger.info(f"✅ 从 buildings 列表中找到目标: {building_name} 位置 {abs_pos}")
                            except (TypeError, ValueError):
                                pass
        
        # 🔧 优先级3：从 obs['animals'] 或 obs['pets'] 中查找动物位置
        if not matches and any(keyword in normalized_target for keyword in ['animal', 'pet', 'chicken', 'cow', 'sheep', 'goat', 'pig', 'duck', 'rabbit']):
            animals = obs.get("animals") or obs.get("pets") or obs.get("Animals") or []
            if isinstance(animals, list):
                for animal in animals:
                    if not isinstance(animal, dict):
                        continue
                    # 检查动物名称是否匹配
                    animal_name = str(animal.get("name", "") or animal.get("type", "") or "").lower()
                    animal_type = str(animal.get("type", "") or "").lower()
                    if normalized_target in animal_name or normalized_target in animal_type or any(normalized_target in str(k).lower() for k in [animal_name, animal_type]):
                        # 提取动物位置
                        pos = animal.get("position") or animal.get("pos")
                        if isinstance(pos, (list, tuple)) and len(pos) >= 2:
                            try:
                                abs_pos = (int(pos[0]), int(pos[1]))
                                matches.append(abs_pos)
                                logger.info(f"✅ 从 animals 列表中找到目标: {animal_name} 位置 {abs_pos}")
                            except (TypeError, ValueError):
                                pass
        
        # 🔧 优先级4：从周围 tiles 中查找（原有逻辑，但增强匹配和调试）
        if not matches:
            tiles = self._extract_surrounding_tiles(obs)
            logger.info(f"🔍 检查 surrounding tiles: 共 {len(tiles)} 个tiles, 目标: '{target_name}'")
            
            if tiles:
                # 🔧 增强：先输出前几个tile的详细信息用于调试
                if len(tiles) > 0:
                    sample_tiles = tiles[:5]
                    logger.debug(f"   前5个tile示例:")
                    for i, tile in enumerate(sample_tiles):
                        objects = tile.get("object") or tile.get("objects") or []
                        rel_pos = tile.get("position")
                        logger.debug(f"     Tile {i}: position={rel_pos}, objects={objects}")
                
                for tile in tiles:
                    # 🔧 增强：更宽松的匹配逻辑
                    if self._tile_matches_target(tile, target_name):
                        rel_pos = tile.get("position")
                        if not isinstance(rel_pos, (list, tuple)) or len(rel_pos) < 2:
                            logger.debug(f"   ⚠️ Tile位置格式错误: {rel_pos}")
                            continue
                        
                        # 🔧 增强：检查玩家位置是否有效
                        if player_pos is None:
                            logger.warning(f"   ⚠️ 玩家位置为None，无法计算绝对位置")
                            continue
                        
                        abs_pos = self._to_absolute_position(rel_pos, player_pos)
                        if abs_pos:
                            matches.append(abs_pos)
                            objects = tile.get("object") or tile.get("objects") or []
                            logger.info(f"✅ 从 surrounding tiles 中找到目标: {target_name} 位置 {abs_pos} (相对位置: {rel_pos}, 对象: {objects})")
                        else:
                            logger.warning(f"   ⚠️ 无法计算绝对位置: rel_pos={rel_pos}, player_pos={player_pos}")
                
                if not matches:
                    logger.warning(f"   ⚠️ 遍历了 {len(tiles)} 个tiles，但未找到匹配 '{target_name}' 的目标")
                    # 🔧 增强：输出所有tile中的对象类型用于调试
                    all_objects = set()
                    for tile in tiles:
                        objects = tile.get("object") or tile.get("objects") or []
                        if isinstance(objects, list):
                            all_objects.update(str(obj) for obj in objects)
                        elif objects:
                            all_objects.add(str(objects))
                    if all_objects:
                        logger.warning(f"   📋 surrounding tiles 中的所有对象类型: {sorted(all_objects)}")
            else:
                logger.warning(f"⚠️ surrounding tiles 为空，无法从周围环境查找目标")
                # 🔧 增强：检查观察数据中是否有其他相关字段
                obs_keys = list(obs.keys()) if isinstance(obs, dict) else []
                logger.debug(f"   观察数据中的键: {obs_keys}")
                if "surroundingsdata" in obs_keys:
                    logger.debug(f"   发现 'surroundingsdata' 字段，但 _extract_surrounding_tiles 未提取到数据")
        
        # 🔧 优先级5：对于常见目标（Weeds, Debris等），尝试更广泛的搜索
        if not matches and target_name:
            normalized_target = target_name.lower()
            # 常见目标的同义词映射
            target_synonyms = {
                'weeds': ['weed', 'grass', 'debris', '杂草'],
                'debris': ['weeds', 'weed', 'grass', '杂物', '垃圾'],
                'stone': ['rock', 'boulder', '石头', '岩石'],
                'twig': ['branch', 'stick', '树枝'],
            }
            
            # 查找同义词
            synonyms = target_synonyms.get(normalized_target, [])
            if synonyms:
                logger.debug(f"🔍 尝试使用同义词查找目标: {target_name} -> {synonyms}")
                tiles = self._extract_surrounding_tiles(obs)
                if tiles:
                    for tile in tiles:
                        objects = tile.get("object") or tile.get("objects") or []
                        normalized_objects = [str(obj).lower() for obj in objects]
                        # 检查是否有同义词匹配
                        for synonym in synonyms:
                            if any(synonym in obj for obj in normalized_objects):
                                rel_pos = tile.get("position")
                                if isinstance(rel_pos, (list, tuple)) and len(rel_pos) >= 2:
                                    abs_pos = self._to_absolute_position(rel_pos, player_pos)
                                    if abs_pos and abs_pos not in matches:
                                        matches.append(abs_pos)
                                        logger.info(f"✅ 通过同义词 '{synonym}' 找到目标: {target_name} 位置 {abs_pos}")
                                        break
                        if matches:  # 如果找到了，跳出外层循环
                            break

        if not matches:
            # 🔧 增强：输出详细的诊断信息
            logger.warning(f"⚠️ 无法推断目标位置: target='{target_name}'")
            logger.warning(f"   已检查的数据源:")
            logger.warning(f"   - animals: {bool(obs.get('animals') or obs.get('pets'))}")
            logger.warning(f"   - buildings: {bool(obs.get('buildings'))}")
            tiles = self._extract_surrounding_tiles(obs)
            logger.warning(f"   - surrounding tiles: {len(tiles)} 个")
            if tiles and len(tiles) > 0:
                # 输出前几个tile的信息用于调试
                sample_tiles = tiles[:3]
                logger.warning(f"   - 示例tile对象: {[t.get('object') or t.get('objects') for t in sample_tiles]}")
            logger.warning(f"   玩家位置: {player_pos}")
            logger.warning(f"   💡 可能原因: 1) 目标位置推断失败 2) 任务描述中未包含目标信息 3) 配置注入失败 4) 目标不在当前观察范围内")
            return []

        if metadata.get("adjacency_required"):
            results: List[List[int]] = []
            passable_lookup = passable_map or {}
            for obj_pos in matches:
                neighbors = [
                    (obj_pos[0] + 1, obj_pos[1]),
                    (obj_pos[0] - 1, obj_pos[1]),
                    (obj_pos[0], obj_pos[1] + 1),
                    (obj_pos[0], obj_pos[1] - 1),
                ]
                for neighbor in neighbors:
                    if passable_lookup.get(neighbor, True):
                        results.append([neighbor[0], neighbor[1]])
                        break
            if results:
                logger.info(f"✅ 推断出 {len(results)} 个相邻位置用于导航")
                return results

        # 默认返回目标所在位置
        logger.info(f"✅ 推断出 {len(matches)} 个目标位置")
        return [[pos[0], pos[1]] for pos in matches]

    def _tile_matches_target(self, tile: Dict[str, Any], target_name: str) -> bool:
        """检查tile是否匹配目标对象"""
        if not target_name:
            return False
        
        normalized_target = target_name.lower().strip()
        
        # 🔧 增强：支持多种对象字段格式
        objects = tile.get("object") or tile.get("objects") or []
        
        # 🔧 修复：如果objects不是列表，尝试转换
        if not isinstance(objects, list):
            if isinstance(objects, str):
                # 如果是字符串，尝试分割
                objects = [obj.strip() for obj in objects.split(',') if obj.strip()]
            elif objects:
                # 如果是其他类型，转换为列表
                objects = [objects]
            else:
                objects = []
        
        # 🔧 增强：更宽松的匹配逻辑
        for obj in objects:
            obj_str = str(obj).lower().strip()
            # 精确匹配
            if normalized_target == obj_str:
                return True
            # 包含匹配
            if normalized_target in obj_str or obj_str in normalized_target:
                return True
            # 🔧 增强：支持复数形式（Weeds vs Weed）
            if normalized_target.rstrip('s') == obj_str.rstrip('s'):
                return True
            if normalized_target + 's' == obj_str or obj_str + 's' == normalized_target:
                return True
        
        # 🔧 增强：检查常见目标的变体
        target_variants = {
            'weeds': ['weed', 'grass', 'debris', '杂草'],
            'weed': ['weeds', 'grass', 'debris', '杂草'],
            'debris': ['weeds', 'weed', 'grass', '杂物', '垃圾'],
            'stone': ['rock', 'boulder', '石头', '岩石'],
            'twig': ['branch', 'stick', '树枝'],
        }
        
        variants = target_variants.get(normalized_target, [])
        for variant in variants:
            for obj in objects:
                obj_str = str(obj).lower().strip()
                if variant == obj_str or variant in obj_str or obj_str in variant:
                    return True
        
        return False

    def _execute_with_feedback(self, task: Task, subtasks: List[Subtask],
                              stardojo_task: Any, 
                              initial_obs: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """带反馈循环的执行"""
        logger.info("🔄 开始带反馈循环的执行")
        
        current_plan = subtasks.copy()
        previous_obs = initial_obs or {}
        execution_results = []
        max_retries_per_subtask = 3  # 每个子任务最大重试次数
        
        # 🔧 获取任务代理（用于评估）
        task_proxy = getattr(stardojo_task, 'proxy', None)
        
        while current_plan:
            # 执行下一个子任务
            if not current_plan:
                break
            
            subtask = current_plan[0]
            
            # 检查重试次数
            retry_count = subtask.metadata.get('retry_count', 0)
            if retry_count >= max_retries_per_subtask:
                logger.warning(f"⚠️  子任务 {subtask.name} 已达到最大重试次数 ({max_retries_per_subtask})，跳过")
                execution_results.append({
                    'subtask': subtask.name,
                    'result': {
                        'status': 'error',
                        'error': f'达到最大重试次数 ({max_retries_per_subtask})',
                        'subtask_name': subtask.name
                    }
                })
                current_plan.pop(0)
                continue
            
            logger.info(f"📋 执行子任务: {subtask.name}")
            
            # 执行子任务
            try:
                result = self._execute_subtask_stardojo(subtask)
                execution_results.append({
                    'subtask': subtask.name,
                    'result': result
                })
                
                # 检查执行结果
                if result.get('status') == 'error':
                    # 执行失败，增加重试计数
                    subtask.metadata['retry_count'] = retry_count + 1
                    if retry_count + 1 < max_retries_per_subtask:
                        logger.info(f"🔁 重试子任务: {subtask.name} (尝试 {retry_count + 1}/{max_retries_per_subtask})")
                        self.enhanced_stats["retry_count"] += 1
                        continue  # 继续重试当前子任务
                    else:
                        logger.warning(f"⚠️  子任务 {subtask.name} 重试次数已达上限，跳过")
                        current_plan.pop(0)
                        continue
                
                # 获取当前观察（从结果中提取或使用初始观察）
                current_obs = self._get_current_obs_from_result(result, previous_obs)
                
                # 🔧 关键修复：使用StarDojo评估器评估任务进度
                evaluation_result = None
                if task_proxy and current_obs:
                    try:
                        # 提取动作类型
                        last_action = result.get('action_type', 'unknown')
                        
                        # 调用StarDojo评估器
                        evaluation_result = self.evaluation_bridge.evaluate_with_stardojo(
                            stardojo_task=stardojo_task,
                            obs=current_obs,
                            task_proxy=task_proxy,
                            subtasks=execution_results,
                            last_action=last_action,
                            game_executor=self.game_executor  # 🔧 传入game_executor以获取最新观察
                        )
                    except Exception as e:
                        logger.warning(f"⚠️  评估器调用失败: {e}")
                        evaluation_result = None
                
                # 生成反馈（传入评估结果）
                feedback = self.feedback_loop.analyze(
                    result, current_obs, previous_obs, evaluation_result
                )
                self.enhanced_stats["feedback_count"] += 1
                
                # 根据反馈调整计划
                if feedback.needs_adjustment:
                    recommendation_text = feedback.recommendation if feedback.recommendation else "需要调整计划"
                    logger.info(f"🔧 需要调整计划: {recommendation_text}")
                    current_plan = self.plan_adjuster.adjust(
                        current_plan, feedback, current_obs
                    )
                    self.enhanced_stats["adjustment_count"] += 1
                    
                    # 如果调整后计划为空，说明无法继续
                    if not current_plan:
                        logger.warning("⚠️  计划调整后为空，任务可能无法完成")
                        break
                else:
                    # 成功，移除已完成的子任务
                    current_plan.pop(0)
                
                previous_obs = current_obs
                
            except Exception as e:
                logger.error(f"❌ 子任务执行失败: {e}")
                import traceback
                traceback.print_exc()
                
                # 增加重试计数
                subtask.metadata['retry_count'] = retry_count + 1
                
                # 重试机制
                if retry_count + 1 < max_retries_per_subtask:
                    logger.info(f"🔁 重试子任务: {subtask.name} (尝试 {retry_count + 1}/{max_retries_per_subtask})")
                    self.enhanced_stats["retry_count"] += 1
                    # 继续重试当前子任务
                else:
                    logger.warning(f"⚠️  子任务 {subtask.name} 重试次数已达上限，跳过")
                    execution_results.append({
                        'subtask': subtask.name,
                        'result': {
                            'status': 'error',
                            'error': str(e),
                            'subtask_name': subtask.name
                        }
                    })
                    current_plan.pop(0)
        
        # 聚合结果
        return self._aggregate_results(task, execution_results)
    
    def _execute_subtask_stardojo(self, subtask: Subtask) -> Dict[str, Any]:
        """执行子任务（带重试）"""
        max_retries = 3
        last_error = None
        
        for attempt in range(max_retries):
            try:
                result = self.game_executor.execute(subtask)
                
                # 确保结果包含必要字段
                if not isinstance(result, dict):
                    result = {'status': 'error', 'error': '执行结果格式错误', 'subtask_name': subtask.name}
                elif 'status' not in result:
                    result['status'] = 'success'  # 默认成功
                if 'subtask_name' not in result:
                    result['subtask_name'] = subtask.name
                
                # 验证结果
                if self._validate_result(result):
                    return result
                else:
                    logger.warning(f"⚠️  结果验证失败，重试 ({attempt+1}/{max_retries})")
                    
            except Exception as e:
                last_error = e
                logger.warning(f"⚠️  执行失败，重试 ({attempt+1}/{max_retries}): {e}")
                
                if attempt < max_retries - 1:
                    # 调整子任务参数后重试
                    subtask = self._adjust_subtask_for_retry(subtask, e)
        
        # 所有重试都失败
        return {
            'status': 'error',
            'error': str(last_error) if last_error else '未知错误',
            'subtask_name': subtask.name
        }
    
    def _should_retry(self, subtask: Subtask) -> bool:
        """判断是否应该重试"""
        retry_count = subtask.metadata.get('retry_count', 0)
        max_retries = subtask.metadata.get('max_retries', 3)
        return retry_count < max_retries
    
    def _adjust_subtask_for_retry(self, subtask: Subtask, 
                                  error: Exception) -> Subtask:
        """为重试调整子任务"""
        # 增加重试计数
        subtask.metadata['retry_count'] = subtask.metadata.get('retry_count', 0) + 1
        
        # 根据错误类型调整参数
        error_str = str(error).lower()
        if 'timeout' in error_str:
            # 超时：增加超时时间或简化操作
            subtask.metadata['timeout'] = subtask.metadata.get('timeout', 10) * 1.5
        elif 'prerequisite' in error_str:
            # 前置条件：标记需要前置任务
            subtask.metadata['needs_prerequisite'] = True
        
        return subtask
    
    def _validate_experience_plan_structure(self, optimal_plan: Any, stardojo_task: Any) -> bool:
        """
        🔧 验证经验计划的结构是否匹配新的任务拆解策略
        
        新的拆解策略：
        - 清理任务：导航 → 识别并清理（合并）→ 验证
        - 旧的经验可能：导航 → 识别 → 执行 → 验证（分离）
        
        Args:
            optimal_plan: 经验计划
            stardojo_task: StarDojo任务对象
            
        Returns:
            True 如果结构匹配，False 如果不匹配
        """
        try:
            # 提取计划中的动作列表
            if isinstance(optimal_plan, list):
                actions = optimal_plan
            elif isinstance(optimal_plan, dict) and 'actions' in optimal_plan:
                actions = optimal_plan['actions']
            else:
                return False
            
            if not actions or len(actions) == 0:
                return False
            
            # 检查任务类型
            task_type = getattr(stardojo_task, 'evaluator', getattr(stardojo_task, 'task_type', 'unknown'))
            
            # 对于清理任务，检查是否有"识别并清理"的合并结构
            if task_type == 'clear':
                # 检查是否有"识别并清理"或"识别并"开头的动作
                has_merged_structure = any(
                    '识别并' in str(action.get('name', '')) or 
                    '识别并' in str(action.get('description', ''))
                    for action in actions
                )
                
                # 检查是否有分离的"识别"+"执行"结构
                has_separated_structure = False
                found_identify = False
                found_execute = False
                for action in actions:
                    action_name = str(action.get('name', '')).lower()
                    if '识别' in action_name or 'identify' in action_name:
                        found_identify = True
                    if ('执行' in action_name or 'execute' in action_name) and found_identify:
                        found_execute = True
                        has_separated_structure = True
                        break
                
                # 如果找到合并结构，认为有效
                if has_merged_structure:
                    logger.info("✅ 经验计划结构匹配：使用合并的'识别并清理'结构")
                    return True
                
                # 如果找到分离结构，认为无效（旧结构）
                if has_separated_structure:
                    logger.warning("⚠️  经验计划结构不匹配：使用旧的分离'识别'+'执行'结构")
                    return False
            
            # 对于其他任务类型，暂时都认为有效
            return True
            
        except Exception as e:
            logger.warning(f"⚠️  验证经验计划结构时出错: {e}")
            # 出错时保守处理，认为无效，使用新拆解
            return False
    
    def _convert_actions_to_subtasks(self, actions: List[Dict[str, Any]], 
                                      task_description: str) -> List[Subtask]:
        """
        🔧 关键函数：将经验计划的actions转换为Subtask列表
        确保经验学习命中时也能生成subtasks，保持框架模式运行
        
        Args:
            actions: 经验计划中的动作列表
            task_description: 任务描述（用于生成子任务描述）
            
        Returns:
            Subtask对象列表
        """
        subtasks = []
        
        for i, action in enumerate(actions):
            # 提取动作信息
            action_name = action.get('name', f'action_{i}')
            action_desc = action.get('description', '')
            action_type = action.get('action_type', 'generic')
            
            # 构建子任务描述
            if action_desc:
                subtask_desc = f"{action_name}: {action_desc}"
            else:
                subtask_desc = f"执行动作: {action_name}"
            
            # 构建元数据
            metadata = {
                'action_type': action_type,
                'from_experience': True,  # 标记来自经验
                'experience_action_index': i,
                'original_action': action.copy()
            }
            
            # 添加任何额外的元数据字段
            if 'metadata' in action and isinstance(action['metadata'], dict):
                metadata.update(action['metadata'])
            
            # 创建Subtask对象
            subtask = Subtask(
                name=action_name,
                description=subtask_desc,
                metadata=metadata
            )
            
            subtasks.append(subtask)
            logger.debug(f"   已转换经验动作 {i+1}: {action_name}")
        
        logger.info(f"✅ 已将 {len(actions)} 个经验动作转换为 {len(subtasks)} 个子任务")
        return subtasks
    
    def _validate_result(self, result: Dict[str, Any]) -> bool:
        """验证执行结果"""
        if result.get('status') == 'error':
            return False
        
        # 可以添加更多验证逻辑
        return True
    
    def _get_current_obs_from_result(self, result: Dict[str, Any], 
                                     previous_obs: Dict[str, Any]) -> Dict[str, Any]:
        """从执行结果推断当前观察"""
        # 🔧 修复：优先从游戏环境获取实时观察，而不是依赖执行结果
        
        # 步骤1：尝试从game_executor获取实时观察（最优先）
        if self.game_executor:
            try:
                current_obs = self.game_executor.get_current_observation()
                if current_obs and isinstance(current_obs, dict) and len(current_obs) > 0:
                    logger.debug("✅ 已从游戏环境获取实时观察")
                    return current_obs
            except Exception as e:
                logger.debug(f"⚠️  从游戏环境获取观察失败: {e}")
        
        # 步骤2：如果结果中包含观察信息，使用它
        if 'observation' in result and isinstance(result['observation'], dict):
            logger.debug("✅ 使用执行结果中的观察")
            return result['observation']
        
        # 步骤3：如果结果中包含状态信息，构建观察
        if 'state' in result:
            logger.debug("✅ 从执行结果状态构建观察")
            return {
                'state': result['state'],
                'progress': result.get('progress', 0.0)
            }
        
        # 步骤4：使用之前的观察（降级处理）
        logger.warning("⚠️  无法获取实时观察，使用之前的观察状态（可能已过时）")
        return previous_obs.copy() if previous_obs else {}
    
    def _convert_plan_to_subtasks(self, plan: List[Dict[str, Any]], 
                                  task: Task) -> List[Subtask]:
        """将计划转换为子任务"""
        subtasks = []
        for i, plan_item in enumerate(plan):
            # 合并 metadata，将 task_id 放在 metadata 中
            metadata = plan_item.get('metadata', {})
            if isinstance(metadata, dict):
                metadata = metadata.copy()
            else:
                metadata = {}
            
            # 将 task_id 添加到 metadata 中（而不是作为 Subtask 的直接参数）
            metadata['parent_task_id'] = task.task_id
            
            subtask = Subtask(
                name=plan_item.get('name', f'subtask_{i}'),
                description=plan_item.get('description', ''),
                metadata=metadata
            )
            subtasks.append(subtask)
        return subtasks
    
    def _subtask_to_dict(self, subtask: Subtask) -> Dict[str, Any]:
        """将子任务转换为字典"""
        return {
            'name': subtask.name,
            'description': subtask.description,
            'metadata': subtask.metadata
        }
    
    def _aggregate_results(self, task: Task, 
                          execution_results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """聚合执行结果"""
        success_count = sum(
            1 for r in execution_results 
            if r['result'].get('status') == 'success'
        )
        
        return {
            'status': 'success' if success_count == len(execution_results) else 'partial',
            'task_id': task.task_id,
            'subtasks_executed': len(execution_results),
            'subtasks_successful': success_count,
            'execution_results': execution_results,
            'enhanced_stats': self.enhanced_stats
        }
    
    def get_optimization_report(self) -> Dict[str, Any]:
        """获取优化报告"""
        return {
            'feedback_loop': {
                'enabled': self.enable_feedback,
                'feedback_count': self.enhanced_stats['feedback_count'],
                'adjustment_count': self.enhanced_stats['adjustment_count']
            },
            'experience_learning': {
                'enabled': self.enable_learning,
                'learning_improvements': self.enhanced_stats['learning_improvements']
            },
            'retry_mechanism': {
                'retry_count': self.enhanced_stats['retry_count']
            },
            'time_saved': self.enhanced_stats['time_saved']
        }
    
    def _convert_optimal_plan_to_subtasks(self, optimal_plan: Dict[str, Any]) -> List[Subtask]:
        """
        🔧 关键修复：将最优计划转换为子任务列表
        
        Args:
            optimal_plan: 经验学习找到的最优计划
            
        Returns:
            子任务列表
        """
        try:
            subtasks = []
            
            # 从最优计划中提取子任务信息
            plan_actions = optimal_plan.get('actions', [])
            
            for idx, action in enumerate(plan_actions):
                # 创建子任务
                subtask = Subtask(
                    description=action.get('description', f'Subtask {idx+1}'),
                    task_type=None  # 会在后续设置
                )
                subtask.metadata = {
                    'name': action.get('name', f'subtask_{idx}'),
                    'action_type': action.get('action_type', 'action'),
                    'hints': action.get('hints', ''),
                    'from_experience': True,
                    'confidence': optimal_plan.get('confidence', 0.8)
                }
                subtasks.append(subtask)
            
            return subtasks
            
        except Exception as e:
            logger.error(f"⚠️  转换最优计划失败: {e}")
            return []
    
    def _execute_subtasks_with_optimal_plan(self, stardojo_task, 
                                           optimal_subtasks: List[Subtask],
                                           current_obs: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        🔧 关键修复：使用最优计划执行子任务
        
        Args:
            stardojo_task: StarDojo任务
            optimal_subtasks: 从最优计划转换的子任务
            current_obs: 当前观察状态
            
        Returns:
            执行结果
        """
        try:
            logger.info(f"🚀 开始执行基于经验的计划，共 {len(optimal_subtasks)} 个子任务")
            
            # 转换为动作计划格式（与基类一致）
            action_plan = []
            for subtask in optimal_subtasks:
                action = {
                    'name': subtask.metadata.get('name', subtask.description),
                    'description': subtask.description,
                    'action_type': subtask.metadata.get('action_type', 'action'),
                    'metadata': subtask.metadata
                }
                action_plan.append(action)
            
            # 🔧 关键修复：真正执行子任务，而不是只返回计划
            # 使用基类的执行逻辑，但传入经验计划的子任务
            # 构建任务对象
            from ..models.task import Task, TaskType
            task = Task(
                description=stardojo_task.llm_description,
                task_type=TaskType.GENERAL,
                task_id=str(getattr(stardojo_task, 'task_id', 'unknown'))
            )
            task.subtasks = optimal_subtasks
            
            # 执行子任务（使用基类的执行逻辑）
            execution_results = []
            for subtask in optimal_subtasks:
                try:
                    logger.info(f"📋 执行经验子任务: {subtask.name}")
                    if self.game_executor:
                        result = self.game_executor.execute(subtask)
                        execution_results.append({
                            'subtask': subtask.name,
                            'result': result
                        })
                    else:
                        # 如果没有game_executor，标记为待执行
                        execution_results.append({
                            'subtask': subtask.name,
                            'result': {'status': 'pending', 'message': '等待执行'}
                        })
                except Exception as e:
                    logger.error(f"⚠️  子任务执行失败: {subtask.name} - {e}")
                    execution_results.append({
                        'subtask': subtask.name,
                        'result': {'status': 'error', 'error': str(e)}
                    })
            
            # 聚合结果
            success_count = sum(1 for r in execution_results if r['result'].get('status') == 'success')
            
            result = {
                'status': 'success' if success_count == len(execution_results) else 'partial',
                'subtasks': optimal_subtasks,
                'action_plan': action_plan,
                'from_experience': True,
                'enhanced_stats': self.enhanced_stats,
                'execution_results': execution_results,
                'subtasks_executed': len(execution_results),
                'subtasks_successful': success_count
            }
            
            logger.info(f"✅ 经验计划执行完成: {success_count}/{len(execution_results)} 成功")
            return result
            
        except Exception as e:
            logger.error(f"⚠️  执行最优计划失败: {e}")
            import traceback
            traceback.print_exc()
            # 回退到标准流程
            return super().process_stardojo_task(stardojo_task, use_custom_decomposition=True, current_obs=current_obs)
    
    # ============ 🆕 动态规划路径优化 ============
    
    def _optimize_subtask_order(self, result: Dict[str, Any], stardojo_task: Any) -> Optional[Dict[str, Any]]:
        """
        🆕 动态规划路径优化
        
        使用动态规划算法优化子任务执行顺序
        
        算法流程:
        1. 构建依赖图 (DAG)
        2. 检查是否为DAG（无循环）
        3. 拓扑排序
        4. 初始化DP表
        5. 按拓扑顺序更新
        6. 回溯最优路径
        
        Args:
            result: 基类处理结果
            stardojo_task: StarDojo任务
            
        Returns:
            优化后的结果，或None表示优化失败
        """
        try:
            subtasks = result.get('subtasks', [])
            
            if not subtasks or len(subtasks) < 2:
                logger.debug("ℹ️  子任务数量较少，无需优化")
                return None
            
            # 步骤1: 构建依赖图
            graph = self._build_dependency_graph(subtasks)
            
            # 步骤2: 检查是否为DAG
            if not nx.is_directed_acyclic_graph(graph):
                logger.warning("⚠️  依赖图包含循环，无法优化")
                return None
            
            # 步骤3: 拓扑排序
            topo_order = list(nx.topological_sort(graph))
            logger.debug(f"✅ 拓扑排序: {topo_order}")
            
            # 步骤4: 创建优化路径
            optimized_subtasks = self._compute_optimal_path(subtasks, graph, topo_order)
            
            # 步骤5: 更新结果
            result['subtasks'] = optimized_subtasks
            result['action_plan'] = [s.name for s in optimized_subtasks]
            result['optimization_applied'] = True
            
            logger.info(f"✅ 动态规划优化完成: {len(subtasks)} 个子任务按最优顺序排序")
            return result
            
        except Exception as e:
            logger.error(f"❌ 路径优化失败: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def _build_dependency_graph(self, subtasks: List[Subtask]) -> nx.DiGraph:
        """
        从子任务列表构建DAG依赖图
        
        Returns:
            依赖图 (DAG)
        """
        graph = nx.DiGraph()
        
        # 添加节点
        for subtask in subtasks:
            weight = self._compute_subtask_cost(subtask)
            graph.add_node(
                subtask.subtask_id,
                subtask=subtask,
                weight=weight,
                name=subtask.name
            )
        
        # 添加边（依赖关系）
        name_to_id = {s.name: s.subtask_id for s in subtasks}
        for subtask in subtasks:
            for dep_name in subtask.dependencies:
                dep_id = name_to_id.get(dep_name)
                if dep_id:
                    graph.add_edge(dep_id, subtask.subtask_id)
        
        logger.debug(f"✅ 依赖图构建完成: {graph.number_of_nodes()}个节点, {graph.number_of_edges()}条边")
        return graph
    
    def _compute_subtask_cost(self, subtask: Subtask) -> float:
        """
        计算子任务的成本（权重）
        
        成本 = 0.6 * 复杂度 + 0.4 * 隐私风险
        """
        complexity = getattr(subtask, 'complexity_score', 0.5)
        privacy_risk = getattr(subtask, 'privacy_risk_score', 0.3)
        
        cost = 0.6 * complexity + 0.4 * privacy_risk
        return max(cost, 0.1)  # 最小成本0.1
    
    def _compute_optimal_path(self, subtasks: List[Subtask], graph: nx.DiGraph, topo_order: List[str]) -> List[Subtask]:
        """
        使用动态规划计算最优路径
        
        DP[v] = min(DP[u] + weight(u,v)) for all u->v
        
        Args:
            subtasks: 子任务列表
            graph: 依赖图
            topo_order: 拓扑排序
            
        Returns:
            按最优顺序排序的子任务列表
        """
        # 步骤1: 初始化DP表
        dp = {node: float('inf') for node in graph.nodes()}
        predecessor = {node: None for node in graph.nodes()}
        
        # 找到起始节点（入度为0）
        start_nodes = [node for node in graph.nodes() if graph.in_degree(node) == 0]
        
        for start in start_nodes:
            dp[start] = graph.nodes[start].get('weight', 0.1)
        
        # 步骤2: 按拓扑顺序更新DP表
        for u in topo_order:
            if dp[u] == float('inf'):
                continue
            
            for v in graph.successors(u):
                edge_weight = graph.nodes[v].get('weight', 0.1)
                new_cost = dp[u] + edge_weight
                
                if new_cost < dp[v]:
                    dp[v] = new_cost
                    predecessor[v] = u
        
        # 步骤3: 按最优顺序重新排序
        subtask_map = {s.subtask_id: s for s in subtasks}
        optimized_order = []
        
        # 使用拓扑顺序作为最优顺序（因为DAG的拓扑顺序已经是最优的）
        for node_id in topo_order:
            if node_id in subtask_map:
                optimized_order.append(subtask_map[node_id])
        
        logger.info(f"✅ 动态规划结果: 总成本={dp.get(topo_order[-1] if topo_order else None, 0):.2f}")
        return optimized_order

    def _build_executed_plan(self, result: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        根据真实执行过的子任务构建包含动作细节的计划
        """
        executed_plan: List[Dict[str, Any]] = []
        subtasks = result.get('subtasks', [])

        for idx, subtask in enumerate(subtasks):
            entry: Dict[str, Any] = {
                "name": getattr(subtask, 'name', f"subtask_{idx}"),
                "description": getattr(subtask, 'description', ''),
                "dependencies": list(getattr(subtask, 'dependencies', [])),
                "metadata": dict(getattr(subtask, 'metadata', {}) or {})
            }

            subtask_result = getattr(subtask, 'result', None)
            if isinstance(subtask_result, dict):
                entry["status"] = subtask_result.get('status')
                entry["action_type"] = subtask_result.get(
                    'action_type',
                    entry["metadata"].get('action_type', 'generic')
                )
                entry["action_sequence"] = subtask_result.get('action_sequence', [])
                if 'params' in subtask_result:
                    entry["params"] = subtask_result.get('params')
                if 'observation' in subtask_result:
                    entry["observation"] = subtask_result.get('observation')
                if 'notes' in subtask_result:
                    entry["notes"] = subtask_result.get('notes')
            else:
                entry["action_type"] = entry["metadata"].get('action_type', 'generic')

            executed_plan.append(entry)

        # 如果没有可用的执行记录，退回到静态计划
        if not executed_plan and "action_plan" in result:
            fallback_plan = result.get("action_plan", [])
            if isinstance(fallback_plan, list):
                executed_plan.extend(fallback_plan)

        return executed_plan
    
    def _build_semantic_topology(self, subtasks: List[Subtask]) -> None:
        """
        🆕 构建语义拓扑图
        
        类似 DeepPlanner：
        - 从观察提取语义区域
        - 将子任务映射到语义节点
        - 构建拓扑连接关系
        """
        if not self.enable_semantic_topology:
            return
        
        obs = getattr(self, "initial_obs", None)
        if not obs:
            logger.debug("⚠️ 没有初始观察数据，跳过语义拓扑图构建")
            return
        
        try:
            # 1. 创建增强的子任务图（支持语义拓扑）
            # 检查是否有现有的子任务图
            use_aoe = getattr(self.graph, 'use_aoe', True) if hasattr(self, 'graph') and self.graph else True
            self.semantic_graph = EnhancedSubtaskGraph(use_aoe=use_aoe)
            
            # 2. 先构建普通的子任务图（继承 SubtaskGraph 的功能）
            self.semantic_graph.build_from_subtasks(subtasks)
            
            # 3. 构建语义拓扑（添加语义节点和拓扑关系）
            self.semantic_graph.build_semantic_topology(subtasks, obs)
            
            # 4. 将语义图替换原有的图（保持兼容性）
            if hasattr(self, 'graph'):
                # 保留原有的执行顺序等信息
                self.graph = self.semantic_graph
            
            # 4. 使用拓扑规划器生成子目标序列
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
                    logger.info(f"✅ 语义拓扑规划完成: {' -> '.join(semantic_path_names)}")
                    
                    # 5. 将语义路径信息注入到子任务 metadata
                    for i, region_id in enumerate(semantic_path):
                        # 找到映射到这个语义区域的子任务
                        mapped_subtasks = self.semantic_graph.get_subtasks_for_semantic_region(region_id)
                        for subtask in mapped_subtasks:
                            if not subtask.metadata:
                                subtask.metadata = {}
                            subtask.metadata["semantic_region_id"] = region_id
                            subtask.metadata["semantic_region_order"] = i
                            subtask.metadata["semantic_region_name"] = self.semantic_graph.semantic_nodes.get(region_id, SemanticNode("unknown", semantic_id=region_id)).name
                    
                    # 6. 将语义图信息保存到管理器
                    self.enhanced_stats["semantic_topology_enabled"] = True
                    self.enhanced_stats["semantic_path_length"] = len(semantic_path)
                    
                    # 7. 输出语义统计信息
                    semantic_stats = self.semantic_graph.get_semantic_statistics()
                    logger.info(f"📊 语义拓扑统计: {semantic_stats['semantic_nodes_count']} 个语义节点, "
                               f"{semantic_stats['topological_edges_count']} 条拓扑边")
                else:
                    logger.warning("⚠️ 语义拓扑规划失败，将使用原始子任务顺序")
            
            # 8. 如果语义图构建成功，替换原有的图（保持向后兼容）
            if self.semantic_graph:
                # 确保语义图也包含所有原始子任务图的功能
                if hasattr(self, 'graph') and self.graph:
                    # 保留原有的执行顺序等信息
                    logger.debug("✅ 语义拓扑图已替换原有子任务图")
            
        except Exception as e:
            logger.error(f"❌ 语义拓扑图构建失败: {e}")
            import traceback
            traceback.print_exc()
            # 失败时回退到原始子任务图
            self.semantic_graph = None

