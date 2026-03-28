"""
游戏动作执行器 - 将框架的执行模式映射到StarDojo游戏技能
"""

import ast
from typing import Dict, Any, List, Optional, Tuple
from ..models.subtask import Subtask, ExecutionMode
from ..executors.base_executor import BaseExecutor
from ..utils.logger import default_logger as logger
from .path_planner import PathPlanner, PathVisualizer, PathCandidate, Coordinate


class GameActionExecutor(BaseExecutor):
    """
    游戏动作执行器
    
    将框架的子任务转换为StarDojo游戏中的具体技能调用
    支持与SkillExecutor的桥接
    """
    
    def __init__(self, skill_executor: Optional[Any] = None):
        """
        初始化游戏动作执行器
        
        Args:
            skill_executor: StarDojo的SkillExecutor实例（可选）
        """
        super().__init__()
        self.skill_executor = skill_executor
        self.action_history = []
        logger.info("游戏动作执行器已初始化")

        # 🆕 多路径规划组件
        self.path_planner = PathPlanner()
        # 默认使用 PNG 渲染（如果 matplotlib 可用）
        self.path_visualizer = PathVisualizer(prefer_png=True)
        self.path_planning_config = {
            "k": self.path_planner.default_k,
            "mode": "select_best",
            "metric": "steps",
        }

    def configure_path_planning(self, k: int = 3, mode: str = "select_best", metric: str = "steps"):
        """外部配置多路径规划参数。"""
        self.path_planner.default_k = max(1, k)
        self.path_planning_config = {
            "k": max(1, k),
            "mode": mode or "select_best",
            "metric": metric or "steps",
        }
        logger.info(
            "🧭 PathPlanner 配置: k=%s, mode=%s, metric=%s",
            self.path_planning_config["k"],
            self.path_planning_config["mode"],
            self.path_planning_config["metric"],
        )
    
    def set_skill_executor(self, skill_executor: Any):
        """设置SkillExecutor实例"""
        self.skill_executor = skill_executor
        logger.info("✅ SkillExecutor已绑定到游戏动作执行器")
    
    def execute(self, subtask: Subtask) -> Dict[str, Any]:
        """
        执行子任务
        
        Args:
            subtask: 要执行的子任务
            
        Returns:
            Dict: 执行结果
        """
        logger.info(f"🎮 执行游戏动作: {subtask.name}")
        
        try:
            # 根据子任务的元数据生成游戏技能调用
            action_type = subtask.metadata.get("action_type", "generic")
            
            if action_type == "navigation":
                result = self._execute_navigation(subtask)
            elif action_type == "perception":
                result = self._execute_perception(subtask)
            elif action_type == "action":
                result = self._execute_action(subtask)
            elif action_type == "inventory_check":
                result = self._execute_inventory_check(subtask)
            elif action_type == "verification":
                result = self._execute_verification(subtask)
            else:
                result = self._execute_generic(subtask)
            
            # 记录执行历史
            self.action_history.append({
                "subtask_name": subtask.name,
                "action_type": action_type,
                "result": result,
            })
            
            subtask.result = result
            logger.info(f"✅ 游戏动作执行完成: {subtask.name}")
            return result
            
        except Exception as e:
            error_msg = f"游戏动作执行失败: {str(e)}"
            logger.error(error_msg)
            subtask.result = {"status": "error", "error": error_msg}
            return subtask.result
    
    def _execute_navigation(self, subtask: Subtask) -> Dict[str, Any]:
        """
        执行导航动作
        
        对应StarDojo技能：
        - move_to_tile(x, y)
        - explore_location(location_name)
        """
        target = subtask.metadata.get("target", "未知目标")
        logger.info(f"🧭 导航动作: 前往 {target} 区域")

        navigation_plan = self._build_navigation_plan(subtask)
        if navigation_plan:
            selected_candidate = navigation_plan["selected_candidate"]
            candidates = navigation_plan["candidates"]
            viz_files = subtask.metadata.get("path_visualizations", [])
            if viz_files:
                logger.info("🗺️ 路径可视化输出: %s", ", ".join(viz_files))
            
            # 显示所有候选路径的摘要
            logger.info(f"📋 生成了 {len(candidates)} 条候选路径，已选择路径 {selected_candidate.path_index}")
            
            action_sequence = [
                {
                    "skill": "movement",
                    "description": f"沿候选路径 {selected_candidate.path_index} 前往目标",
                    "params": {
                        "path_index": selected_candidate.path_index,
                        "path_cost": selected_candidate.cost,
                    },
                }
            ]
            return {
                "status": "success",
                "action_type": "navigation",
                "action_sequence": action_sequence,
                "skill_calls": selected_candidate.skill_calls,
                "path_candidates": [
                    cand.to_dict() for cand in candidates
                ],
                "selected_path_index": selected_candidate.path_index,
                "total_paths": len(candidates),
                "message": f"导航计划（{len(candidates)} 条路径）已生成，默认选择第 {selected_candidate.path_index} 条",
            }

        # 回退：无法生成路径时继续使用通用占位计划
        logger.warning("⚠️ 导航子任务缺少坐标信息，使用占位动作")
        action_sequence = [
            {
                "skill": "perception",
                "description": f"观察周围环境，寻找{target}",
                "params": {"target_object": target},
            },
            {
                "skill": "movement",
                "description": f"移动到{target}附近",
                "params": {"target": target},
            },
        ]
        return {
            "status": "success",
            "action_type": "navigation",
            "action_sequence": action_sequence,
            "message": f"导航计划已生成，目标：{target}",
        }

    def _build_navigation_plan(self, subtask: Subtask) -> Optional[Dict[str, Any]]:
        """生成多路径计划，包含可视化与候选信息。"""
        metadata = subtask.metadata or {}
        config = metadata.get("path_planning_config", self.path_planning_config)

        logger.info(f"🧭 开始生成导航路径: {subtask.name}")
        logger.debug(f"   子任务 metadata 键: {list(metadata.keys())}")
        
        # 🔍 增强诊断：详细记录坐标提取过程
        start_pos_raw = metadata.get("start_position") or metadata.get("player_position")
        start = self._extract_coordinate(start_pos_raw)
        
        if start is None:
            logger.error(f"❌ 路径生成失败：缺少起点坐标 (subtask: {subtask.name})")
            logger.error(f"   📍 起点原始值: {start_pos_raw}")
            logger.error(f"   📍 metadata.start_position: {metadata.get('start_position')}")
            logger.error(f"   📍 metadata.player_position: {metadata.get('player_position')}")
            logger.error(f"   💡 可能原因: 1) 观察数据未包含玩家位置 2) 坐标格式错误 3) 配置注入失败")
            return None
        
        goals = self._extract_goal_coordinates(metadata)
        if not goals:
            logger.error(f"❌ 路径生成失败：缺少目标坐标 (subtask: {subtask.name})")
            logger.error(f"   🎯 metadata.target_position: {metadata.get('target_position')}")
            logger.error(f"   🎯 metadata.target_positions: {metadata.get('target_positions')}")
            logger.error(f"   💡 可能原因: 1) 目标位置推断失败 2) 任务描述中未包含目标信息 3) 配置注入失败")
            return None

        k = config.get("k") or self.path_planning_config["k"]
        grid_payload = config.get("grid")
        grid_map = self._deserialize_grid(grid_payload) if grid_payload else None
        strategy = "grid_astar" if grid_map else "axis_combo"
        
        logger.info(f"   📍 起点: {start}, 🎯 目标: {goals}, 📐 策略: {strategy}, 🔢 生成 {k} 条路径")
        if grid_map:
            # 🔧 增强：输出网格数据详细信息
            passable_count = sum(1 for v in grid_map.values() if v)
            blocked_count = sum(1 for v in grid_map.values() if not v)
            logger.info(f"   🗺️ 网格数据: {len(grid_map)} 个单元格 (可通行={passable_count}, 障碍物={blocked_count})")
            logger.debug(f"   网格数据来源: 从游戏观察数据中提取的真实障碍物地图")
        else:
            logger.warning(f"   ⚠️ 无网格数据，使用回退策略（曼哈顿距离）")
            if grid_payload:
                logger.warning(f"   💡 grid_payload存在但反序列化失败，grid_payload类型: {type(grid_payload)}")
            else:
                logger.warning(f"   💡 子任务metadata中缺少grid字段，可能未注入网格数据")

        candidates = self.path_planner.generate_candidates(
            start,
            goals,
            k=k,
            strategy=strategy,
            grid=grid_map,
        )
        if not candidates:
            logger.error(f"❌ 路径生成失败：PathPlanner未生成任何候选路径")
            logger.error(f"   💡 可能原因: 1) A* 算法无法找到路径 2) 起点和目标相同 3) 网格数据错误")
            logger.error(f"   🔍 诊断信息: 起点={start}, 目标={goals}, 策略={strategy}, 网格={grid_map is not None}")
            return None

        logger.info(f"✅ 成功生成 {len(candidates)} 条候选路径")

        goal_for_viz = goals[0]
        task_tag = metadata.get("task_tag") or "nav"
        grid_for_viz = grid_map if grid_map else None
        # 🆕 使用 render() 方法，自动选择 PNG 或 ASCII
        viz_files = self.path_visualizer.render(start, goal_for_viz, candidates, task_tag=task_tag, grid=grid_for_viz)
        metadata["path_visualizations"] = viz_files
        
        if viz_files:
            png_count = sum(1 for f in viz_files if f.endswith('.png'))
            txt_count = sum(1 for f in viz_files if f.endswith('.txt'))
            logger.info(f"🗺️ 路径可视化文件 ({png_count} PNG, {txt_count} ASCII): {', '.join(viz_files)}")

        selected_index = metadata.get("selected_path_index")
        metric = (config.get("metric") or self.path_planning_config["metric"])
        candidate = self._select_candidate(candidates, selected_index, metric)
        metadata["selected_path_index"] = candidate.path_index
        metadata["path_candidates"] = [cand.to_dict() for cand in candidates]
        metadata["auto_skill_calls"] = list(candidate.skill_calls)
        
        # 显示所有生成的路径信息
        logger.info(f"📊 候选路径详情:")
        for i, cand in enumerate(candidates):
            is_selected = "✅ 已选择" if i == candidate.path_index else ""
            logger.info(f"   路径 {i}: {len(cand.skill_calls)} 步, "
                       f"cost={cand.cost} {is_selected}")
        
        logger.info(f"✅ 导航路径规划完成，已选择路径 {candidate.path_index}，"
                   f"共 {len(candidate.skill_calls)} 个移动动作")

        return {
            "candidates": candidates,
            "selected_candidate": candidate,
        }

    def _extract_coordinate(self, value: Any) -> Optional[Tuple[int, int]]:
        if value is None:
            return None
        if isinstance(value, (list, tuple)) and len(value) >= 2:
            try:
                return int(value[0]), int(value[1])
            except (TypeError, ValueError):
                return None
        return None

    def _extract_goal_coordinates(self, metadata: Dict[str, Any]) -> List[Tuple[int, int]]:
        goals: List[Tuple[int, int]] = []
        primary = metadata.get("target_position")
        if primary is not None:
            coord = self._extract_coordinate(primary)
            if coord is not None:
                goals.append(coord)

        extra = metadata.get("target_positions") or []
        for entry in extra:
            coord = self._extract_coordinate(entry)
            if coord and coord not in goals:
                goals.append(coord)
        return goals

    def _deserialize_grid(self, payload: Dict[str, Any]) -> Dict[Coordinate, bool]:
        grid: Dict[Coordinate, bool] = {}
        if not payload:
            return grid

        for coord in payload.get("passable", []):
            try:
                key = (int(coord[0]), int(coord[1]))
                grid[key] = True
            except (TypeError, ValueError, IndexError):
                continue

        for coord in payload.get("blocked", []):
            try:
                key = (int(coord[0]), int(coord[1]))
                grid[key] = False
            except (TypeError, ValueError, IndexError):
                continue

        return grid

    def _select_candidate(
        self,
        candidates: List[PathCandidate],
        preferred_index: Optional[int],
        metric: str,
    ) -> PathCandidate:
        if preferred_index is not None:
            for cand in candidates:
                if cand.path_index == preferred_index:
                    return cand

        def sort_key(cand: PathCandidate):
            return (
                cand.cost.get(metric, cand.cost.get("steps", len(cand.moves))),
                cand.cost.get("turns", 0),
                cand.path_index,
            )

        selected = sorted(candidates, key=sort_key)[0]
        logger.info(
            "🔍 自动选择路径 %s (metric=%s cost=%s)",
            selected.path_index,
            metric,
            selected.cost,
        )
        return selected
    
    def _execute_perception(self, subtask: Subtask) -> Dict[str, Any]:
        """
        执行感知动作
        
        对应StarDojo技能：
        - observe_surroundings()
        - identify_object(object_name)
        """
        target = subtask.metadata.get("target", "周围环境")
        
        logger.info(f"👀 感知动作: 观察 {target}")
        
        action_sequence = [
            {
                "skill": "perception",
                "description": f"观察并识别{target}",
                "params": {"target_object": target}
            }
        ]
        
        return {
            "status": "success",
            "action_type": "perception",
            "action_sequence": action_sequence,
            "message": f"感知计划已生成，观察目标：{target}"
        }
    
    def _execute_action(self, subtask: Subtask) -> Dict[str, Any]:
        """
        执行操作动作
        
        对应StarDojo技能：
        - use_tool(tool_name, target)
        - interact_with_object(object_name)
        - harvest_crop(crop_name)
        """
        tool = subtask.metadata.get("tool")
        quantity = subtask.metadata.get("quantity", 1)
        evaluator = subtask.metadata.get("evaluator", "generic")
        
        logger.info(f"⚡ 操作动作: {subtask.description}")
        
        # 根据评估器类型生成特定的游戏技能
        action_sequence = []
        
        if tool:
            # 使用工具的动作
            action_sequence.append({
                "skill": "use_tool",
                "description": f"使用{tool}执行操作（共{quantity}次）",
                "params": {
                    "tool_name": tool,
                    "quantity": quantity,
                    "repeat": quantity
                }
            })
        else:
            # 直接交互的动作
            action_sequence.append({
                "skill": "interact",
                "description": f"执行交互操作（共{quantity}次）",
                "params": {
                    "quantity": quantity,
                    "repeat": quantity
                }
            })
        
        return {
            "status": "success",
            "action_type": "action",
            "action_sequence": action_sequence,
            "tool": tool,
            "quantity": quantity,
            "message": f"操作计划已生成"
        }
    
    def _execute_inventory_check(self, subtask: Subtask) -> Dict[str, Any]:
        """
        执行库存检查动作
        
        对应StarDojo技能：
        - check_inventory()
        - has_item(item_name, quantity)
        """
        item = subtask.metadata.get("item", "未知物品")
        
        logger.info(f"📦 库存检查: {item}")
        
        action_sequence = [
            {
                "skill": "check_inventory",
                "description": f"检查是否拥有{item}",
                "params": {"item_name": item}
            }
        ]
        
        return {
            "status": "success",
            "action_type": "inventory_check",
            "action_sequence": action_sequence,
            "item": item,
            "message": f"库存检查计划已生成"
        }
    
    def _execute_verification(self, subtask: Subtask) -> Dict[str, Any]:
        """
        执行验证动作
        
        对应StarDojo技能：
        - get_observation()
        - check_task_progress()
        """
        evaluator = subtask.metadata.get("evaluator", "generic")
        
        logger.info(f"✓ 验证动作: 检查任务进度")
        
        action_sequence = [
            {
                "skill": "observation",
                "description": "获取当前游戏状态",
                "params": {}
            },
            {
                "skill": "evaluation",
                "description": f"评估任务完成情况（评估器：{evaluator}）",
                "params": {"evaluator": evaluator}
            }
        ]
        
        return {
            "status": "success",
            "action_type": "verification",
            "action_sequence": action_sequence,
            "evaluator": evaluator,
            "message": "验证计划已生成"
        }
    
    def _execute_generic(self, subtask: Subtask) -> Dict[str, Any]:
        """执行通用动作"""
        logger.info(f"🔧 通用动作: {subtask.description}")
        
        action_sequence = [
            {
                "skill": "generic",
                "description": subtask.description,
                "params": subtask.metadata
            }
        ]
        
        return {
            "status": "success",
            "action_type": "generic",
            "action_sequence": action_sequence,
            "message": "通用操作计划已生成"
        }
    
    def get_action_history(self) -> List[Dict[str, Any]]:
        """获取动作执行历史"""
        return self.action_history
    
    def clear_history(self):
        """清除动作历史"""
        self.action_history = []
        logger.info("动作历史已清除")
    
    def get_current_observation(self) -> Optional[Dict[str, Any]]:
        """
        🔧 从游戏环境获取当前观察状态
        
        修复：优先从游戏的actionproxy直接获取，这是最实时的方式
        
        Returns:
            Dict: 当前游戏观察状态，如果无法获取则返回None
        """
        if not self.skill_executor:
            logger.debug("SkillExecutor未设置，无法获取观察")
            return None
        
        try:
            # 步骤1：优先从游戏的actionproxy直接获取（最实时）
            if hasattr(self.skill_executor, 'actionproxy'):
                actionproxy = self.skill_executor.actionproxy
                if hasattr(actionproxy, 'observe'):
                    try:
                        obs_json = actionproxy.observe()  # 这是JSON字符串
                        if obs_json:
                            import json
                            obs_dict = json.loads(obs_json)
                            logger.debug("✅ 已今actionproxy直接获取实时观察")
                            return obs_dict
                    except Exception as e:
                        logger.debug(f"⚠️  actionproxy.observe()失败: {e}")
            
            # 步骤2：尝试从skill_executor的get_observation方法
            if hasattr(self.skill_executor, 'get_observation'):
                obs = self.skill_executor.get_observation()
                if obs:
                    logger.debug("✅ 已从skill_executor.get_observation()获取观察")
                    return obs
            
            # 步骤3：尝试从skill_executor的环境获取
            if hasattr(self.skill_executor, 'env'):
                env = self.skill_executor.env
                if hasattr(env, 'get_observation'):
                    obs = env.get_observation()
                    if obs:
                        logger.debug("✅ 已从环境获取观察")
                        return obs
            
            # 步骤4：尝试从skill_executor的proxy获取
            if hasattr(self.skill_executor, 'proxy'):
                proxy = self.skill_executor.proxy
                if hasattr(proxy, 'get_observation'):
                    obs = proxy.get_observation()
                    if obs:
                        logger.debug("✅ 已今proxy获取观察")
                        return obs
            
            logger.warning("⚠️  无法从任何游戏接口获取观察")
            return None
            
        except Exception as e:
            logger.warning(f"⚠️  获取观察失败: {e}")
            return None
    
    def convert_to_stardojo_skills(self, action_sequence: List[Dict[str, Any]]) -> List[str]:
        """
        将动作序列转换为StarDojo技能调用字符串
        
        Args:
            action_sequence: 动作序列
            
        Returns:
            List[str]: 技能调用字符串列表
        """
        skill_calls = []
        
        for action in action_sequence:
            skill = action.get("skill", "generic")
            params = action.get("params", {})
            description = action.get("description", "")
            
            # 根据技能类型生成调用字符串
            if skill == "use_tool":
                tool_name = params.get("tool_name", "")
                skill_call = f"use_tool('{tool_name}')"
            elif skill == "move_to_tile":
                x = params.get("x", 0)
                y = params.get("y", 0)
                skill_call = f"move_to_tile({x}, {y})"
            elif skill == "interact":
                skill_call = "interact_with_target()"
            elif skill == "perception":
                target = params.get("target_object", "")
                skill_call = f"observe_and_identify('{target}')"
            elif skill == "check_inventory":
                item = params.get("item_name", "")
                skill_call = f"check_inventory('{item}')"
            else:
                skill_call = f"{skill}({params})"
            
            skill_calls.append(skill_call)
        
        logger.info(f"📝 已生成 {len(skill_calls)} 个技能调用")
        return skill_calls
    
    def execute_with_stardojo(self, subtask: Subtask) -> Dict[str, Any]:
        """
        使用真实的StarDojo SkillExecutor执行子任务（真实下发技能）
        """
        if not self.skill_executor:
            logger.warning("⚠️ SkillExecutor未设置，使用模拟执行")
            return self.execute(subtask)

        logger.info(f"🎮 使用StarDojo执行: {subtask.name}")

        # 先生成动作计划
        result = self.execute(subtask)
        if result.get("status") != "success":
            return result

        # 生成技能字符串并直接执行
        action_sequence = result.get("action_sequence", [])
        skill_calls = self.convert_to_stardojo_skills(action_sequence)
        exec_result = self.execute_skill_calls(skill_calls)

        return {
            "status": exec_result.get("status", "partial"),
            "subtask": subtask.name,
            "execution_results": exec_result.get("execution_results", []),
            "message": f"已执行 {len(exec_result.get('execution_results', []))} 个游戏技能"
        }

    def _parse_skill_call(self, skill_call: str) -> tuple[str, list, dict]:
        """
        解析技能调用表达式，例如：
          - move(1, 0)
          - interact(up)
          - use(direction="left")
        返回 (函数名, 位置参数列表, 关键字参数字典)
        """
        try:
            tree = ast.parse(skill_call, mode='eval')
            if not isinstance(tree.body, ast.Call):
                raise ValueError("不是函数调用表达式")

            func_node = tree.body.func
            if isinstance(func_node, ast.Name):
                func_name = func_node.id
            else:
                raise ValueError("不支持的函数调用形式")

            args = []
            kwargs = {}

            def _eval_arg(node):
                if isinstance(node, ast.Constant):
                    return node.value
                if isinstance(node, ast.Name):
                    # 将未加引号的标识符（如 up/right/down/left）当作字符串
                    return node.id
                if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub) and isinstance(node.operand, ast.Constant):
                    # 处理负数
                    return -node.operand.value
                raise ValueError(f"不支持的参数类型: {ast.dump(node)}")

            for a in tree.body.args:
                args.append(_eval_arg(a))
            for kw in tree.body.keywords:
                kwargs[kw.arg] = _eval_arg(kw.value)

            return func_name, args, kwargs
        except Exception as e:
            raise ValueError(f"解析技能调用失败: {skill_call} -> {e}")

    def execute_skill_calls(self, skill_calls: List[str]) -> Dict[str, Any]:
        """
        直接使用 SkillExecutor 回放技能调用列表
        """
        execution_results: List[Dict[str, Any]] = []
        errors = 0

        if not self.skill_executor:
            logger.warning("⚠️ SkillExecutor未设置，无法回放技能")
            return {"status": "error", "execution_results": [], "error": "no_skill_executor"}

        for call in skill_calls:
            try:
                func_name, args, kwargs = self._parse_skill_call(call)
                if not hasattr(self.skill_executor, func_name):
                    raise AttributeError(f"SkillExecutor 不支持技能: {func_name}")

                logger.info(f"执行技能: {func_name}({args}, {kwargs})")
                getattr(self.skill_executor, func_name)(*args, **kwargs)
                execution_results.append({"skill": call, "status": "success"})
            except Exception as e:
                errors += 1
                logger.error(f"技能执行失败: {call} -> {e}")
                execution_results.append({"skill": call, "status": "error", "error": str(e)})

        status = "success" if errors == 0 else ("partial" if len(execution_results) > errors else "error")
        return {
            "status": status,
            "execution_results": execution_results
        }

