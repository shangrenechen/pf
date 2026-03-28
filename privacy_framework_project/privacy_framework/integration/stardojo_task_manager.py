"""
StarDojo任务管理器 - 集成智能任务处理框架到StarDojo环境
"""

from typing import Dict, Any, List, Optional
import time
import os
from ..core.task_manager import TaskManager
from ..core.task_decomposer import TaskDecomposer
from ..core.model_selector import ModelSelector
from ..core.result_aggregator import ResultAggregator
from ..core.subtask_graph import SubtaskGraph
from ..models.task import Task, TaskType, TaskStatus
from ..models.subtask import Subtask, ExecutionMode
from ..utils.logger import default_logger as logger
from ..utils.config import default_config
from .stardojo_task_adapter import StardojoTaskAdapter
from .game_action_executor import GameActionExecutor
from .evaluation_bridge import EvaluationBridge


class StardojoTaskManager(TaskManager):
    """
    StarDojo任务管理器
    
    扩展了TaskManager，专门用于处理StarDojo游戏任务
    集成了任务适配、智能拆解、并行调度和游戏执行等功能
    """
    
    def __init__(self, config=None, enable_parallel=True, max_workers=4, 
                 use_rl_decomposition=False, skill_executor=None):
        """
        初始化StarDojo任务管理器
        
        Args:
            config: 配置对象
            enable_parallel: 是否启用并行执行
            max_workers: 最大并发数
            use_rl_decomposition: 是否使用强化学习任务拆解
            skill_executor: StarDojo的SkillExecutor实例
        """
        super().__init__(config, enable_parallel, max_workers)
        
        # StarDojo特定组件
        self.task_adapter = StardojoTaskAdapter()
        self.game_executor = GameActionExecutor(skill_executor)
        self.evaluation_bridge = EvaluationBridge()  # 初始化评估桥接器
        self.use_rl_decomposition = use_rl_decomposition
        
        # 重新初始化decomposer以启用RL（如果需要）
        if use_rl_decomposition:
            from ..core.task_decomposer import TaskDecomposer

            if isinstance(self.config, dict):
                decomposer_mode = self.config.get("decomposer_mode", "rule")
                lm_id = self.config.get("lm_id")
            else:
                decomposer_mode = getattr(self.config, "decomposer_mode", "rule")
                lm_id = getattr(self.config, "lm_id", None)

            self.decomposer = TaskDecomposer(
                enable_rl=True,
                mode=decomposer_mode,
                config=self.config,
                model=lm_id,
            )
        
        # 任务执行统计
        self.task_statistics = {
            "total_tasks": 0,
            "completed_tasks": 0,
            "failed_tasks": 0,
            "total_subtasks": 0,
            "average_subtasks_per_task": 0,
            "execution_times": [],
            # 步数统计
            "total_steps": 0,
            "task_steps": [],  # 每个任务的步数
            # 按难度分类统计
            "easy_tasks": {"count": 0, "completed": 0, "steps": [], "subtasks": []},
            "medium_tasks": {"count": 0, "completed": 0, "steps": [], "subtasks": []},
            "hard_tasks": {"count": 0, "completed": 0, "steps": [], "subtasks": []},
        }
        
        logger.info("=" * 60)
        logger.info("🌾 StarDojo任务管理器已初始化")
        logger.info(f"  - 并行执行: {'启用' if enable_parallel else '禁用'}")
        logger.info(f"  - 最大并发数: {max_workers}")
        logger.info(f"  - 强化学习拆解: {'启用' if use_rl_decomposition else '禁用'}")
        logger.info("=" * 60)
    
    def set_skill_executor(self, skill_executor: Any):
        """设置StarDojo的SkillExecutor"""
        self.game_executor.set_skill_executor(skill_executor)
    
    def _classify_task_difficulty(self, stardojo_task: Any, subtask_count: int) -> str:
        """
        根据任务特征分类任务难度
        
        Args:
            stardojo_task: StarDojo任务对象
            subtask_count: 子任务数量
            
        Returns:
            str: 'easy', 'medium', 或 'hard'
        """
        # 优先使用任务自带的难度标记
        if hasattr(stardojo_task, 'difficulty'):
            difficulty_str = str(stardojo_task.difficulty).lower()
            if 'easy' in difficulty_str or 'simple' in difficulty_str:
                return 'easy'
            elif 'hard' in difficulty_str or 'difficult' in difficulty_str:
                return 'hard'
            elif 'medium' in difficulty_str or 'moderate' in difficulty_str:
                return 'medium'
        
        # 根据子任务数量推断难度
        if subtask_count <= 3:
            return 'easy'
        elif subtask_count <= 6:
            return 'medium'
        else:
            return 'hard'
    
    def process_stardojo_task(self, stardojo_task: Any, 
                             use_custom_decomposition: bool = True,
                             step_count: int = 0) -> Dict[str, Any]:
        """
        处理StarDojo任务
        
        完整流程：
        1. 任务适配 - 转换为框架任务格式
        2. 任务拆解 - 使用智能拆解或规则拆解
        3. 模型选择 - 选择执行模式（已移除隐私评估）
        5. 并行调度 - 构建依赖图并并行执行
        6. 结果聚合 - 整合所有子任务结果
        
        Args:
            stardojo_task: StarDojo的任务对象
            use_custom_decomposition: 是否使用自定义规则拆解
            step_count: 任务执行所用的步数（从StarDojo环境获取）
            
        Returns:
            Dict: 任务执行结果
        """
        import time
        start_time = time.time()
        
        logger.info("\n" + "=" * 70)
        logger.info("🌾 开始处理StarDojo任务")
        logger.info("=" * 70)
        
        # 步骤1: 任务适配
        logger.info("\n📋 步骤1: 任务适配")
        logger.info("-" * 70)
        task = self.task_adapter.adapt_task(stardojo_task)
        logger.info(f"✅ 任务已适配")
        logger.info(f"   描述: {task.description}")
        logger.info(f"   类型: {task.task_type}")
        logger.info(f"   难度: {stardojo_task.difficulty}")
        
        # 步骤2: 任务拆解
        logger.info("\n🔍 步骤2: 任务拆解")
        logger.info("-" * 70)
        
        # 🔧 修复：优先使用游戏特定规则拆解，因为它更了解游戏任务特点
        # 即使启用RL拆解，也应该先尝试使用StardojoTaskAdapter
        if use_custom_decomposition:
            # 使用自定义规则拆解（针对游戏任务优化）
            logger.info("使用游戏特定规则拆解...")
            subtasks = self.task_adapter.decompose_to_subtasks(stardojo_task, task)
        else:
            # 检查是否有游戏特定的拆解方法
            evaluator = getattr(stardojo_task, 'evaluator', None)
            if evaluator and hasattr(self.task_adapter, f'_decompose_{evaluator}_task'):
                # 有游戏特定拆解方法，优先使用
                logger.info(f"使用游戏特定规则拆解（{evaluator}任务）...")
                subtasks = self.task_adapter.decompose_to_subtasks(stardojo_task, task)
            else:
                # 使用框架的智能拆解
                if self.use_rl_decomposition:
                    logger.info("使用强化学习拆解...")
                    # decompose方法会根据enable_rl自动选择是否使用RL
                    subtasks = self.decomposer.decompose(task)
                else:
                    logger.info("使用规则基拆解...")
                    subtasks = self.decomposer.decompose(task)
        
        task.subtasks = subtasks

        # 🆕 子类扩展点：在子任务创建后注入额外信息
        self._after_subtasks_created(subtasks)
        
        logger.info(f"✅ 任务拆解完成，共 {len(subtasks)} 个子任务")
        for i, subtask in enumerate(subtasks, 1):
            logger.info(f"   {i}. {subtask.name}")
            if subtask.dependencies:
                logger.info(f"      依赖: {', '.join(subtask.dependencies)}")
        
        # 步骤3: 模型选择
        logger.info("\n🔧 步骤3: 执行模式选择（已移除隐私评估）")
        logger.info("-" * 70)
        
        for subtask in subtasks:
            # 兼容字段：统一置 0（不再评估隐私）
            subtask.privacy_risk_score = 0.0
            self.model_selector.estimate_complexity(subtask)
            
            # 游戏任务通常使用本地执行
            subtask.execution_mode = ExecutionMode.LOCAL
            
            logger.info(f"   • {subtask.name}")
            logger.info(f"     执行模式: {subtask.execution_mode.value}")
        
        # 步骤4: 构建依赖图
        logger.info("\n📊 步骤4: 构建任务依赖图")
        logger.info("-" * 70)
        
        graph = SubtaskGraph(use_aoe=True)  # 🆕 启用AOE网
        graph.build_from_subtasks(subtasks)
        
        # 🆕 使用AOE网优化执行顺序（关键任务优先）
        try:
            optimized_subtasks = graph.optimize_execution_order(subtasks)
            if optimized_subtasks and len(optimized_subtasks) == len(subtasks):
                subtasks = optimized_subtasks
                logger.info("✅ AOE网优化：已按关键路径重新排序子任务")
                
                # 显示关键路径信息
                critical_path = graph.get_critical_path()
                if critical_path:
                    critical_names = [s.name for s in subtasks if s.subtask_id in critical_path]
                    logger.info(f"   ⭐ 关键路径: {' → '.join(critical_names)}")
        except Exception as e:
            logger.warning(f"⚠️  AOE网优化失败，使用原始顺序: {e}")
        
        try:
            execution_layers = graph.get_execution_order()
            logger.info(f"✅ 依赖图构建完成，共 {len(execution_layers)} 层")
            for i, layer in enumerate(execution_layers, 1):
                # 修复：确保layer中的元素是字符串（子任务名称）
                layer_names = [name if isinstance(name, str) else name.name for name in layer]
                logger.info(f"   第{i}层: {', '.join(layer_names)}")
            
            # 🆕 自动保存AOE网图到 dependency_graphs 文件夹（可通过环境变量控制）
            # 默认行为：如果未设置环境变量，则不保存（避免重复生成）
            save_graph = os.getenv("SAVE_SUBTASK_GRAPH", "false").lower() in ("true", "1", "yes")
            
            if save_graph:
                project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
                graph_output_dir = os.getenv("GRAPH_OUTPUT_DIR", os.path.join(project_root, "dependency_graphs"))
                os.makedirs(graph_output_dir, exist_ok=True)
                
                # 🔧 优化：根据环境变量决定是否覆盖旧文件
                overwrite_mode = os.getenv("GRAPH_OVERWRITE", "false").lower() in ("true", "1", "yes")
                
                if overwrite_mode:
                    # 覆盖模式：相同任务ID只保留一个文件
                    graph_filename = f"aoe_network_{task.task_id}.png"
                else:
                    # 时间戳模式：每次生成新文件
                    graph_filename = f"aoe_network_{task.task_id}_{int(time.time())}.png"
                
                graph_path = os.path.join(graph_output_dir, graph_filename)
                
                try:
                    # 🆕 优先使用AOE网可视化（真正的AOE网）
                    result = graph.visualize_aoe_network(graph_path)
                    if result:
                        logger.info(f"📊 AOE网已保存到: {graph_path}")
                    else:
                        # 如果AOE网可视化失败，改为传统拓扑图
                        logger.warning("⚠️  AOE网可视化失败，改为传统拓扑图")
                        if overwrite_mode:
                            graph_filename_fallback = f"subtask_graph_{task.task_id}.png"
                        else:
                            graph_filename_fallback = f"subtask_graph_{task.task_id}_{int(time.time())}.png"
                        graph_path_fallback = os.path.join(graph_output_dir, graph_filename_fallback)
                        graph.visualize(graph_path_fallback)
                        logger.info(f"📊 拓扑图已保存到: {graph_path_fallback}")
                except Exception as e:
                    logger.warning(f"⚠️  图表保存失败: {e}")
            else:
                logger.debug("📊 依赖图保存已禁用（设置 SAVE_SUBTASK_GRAPH=true 启用）")
        except Exception as e:
            logger.error(f"❌ 依赖图构建失败: {str(e)}")
            return {
                "status": "error",
                "error": "依赖图构建失败",
                "task_id": task.task_id
            }
        
        # 步骤5: 执行子任务
        logger.info("\n⚡ 步骤5: 执行子任务")
        logger.info("-" * 70)
        
        task.status = TaskStatus.EXECUTING
        
        try:
            if self.enable_parallel:
                logger.info("使用并行执行模式...")
                self._execute_parallel_stardojo(subtasks, execution_layers)
            else:
                logger.info("使用顺序执行模式...")
                for subtask in subtasks:
                    self._execute_subtask_stardojo(subtask)
        except Exception as e:
            logger.error(f"❌ 任务执行失败: {str(e)}")
            task.status = TaskStatus.FAILED
            return {
                "status": "error",
                "error": str(e),
                "task_id": task.task_id
            }
        
        # 步骤6: 结果聚合
        logger.info("\n📝 步骤6: 结果聚合")
        logger.info("-" * 70)
        
        result = self.result_aggregator.aggregate(task, subtasks)
        task.result = result
        
        # ===== 修复：在规划阶段不立即判断任务完成状态 =====
        # 因为这是任务规划阶段，任务还没有真正执行，所以不应该此时就判断完成/失败
        # 任务状态应该在任务实际执行完成后，根据最终评估结果来确定
        # 在规划阶段，创建占位评估结果（因为没有obs和task_proxy）
        evaluation_result = {
            "status": "planning",
            "completed": False,
            "current_quantity": 0,
            "target_quantity": getattr(stardojo_task, 'quantity', 0),
            "completion_rate": 0.0,
            "evaluator": getattr(stardojo_task, 'evaluator', 'unknown'),
            "object": getattr(stardojo_task, 'object', 'unknown'),
            "note": "规划阶段评估，实际状态将在执行完成后确定"
        }
        
        logger.info(f"📊 规划阶段评估（仅供参考，非最终状态）:")
        logger.info(f"   目标数量: {evaluation_result['target_quantity']}")
        logger.info(f"   当前数量: {evaluation_result['current_quantity']} (规划阶段)")
        logger.info(f"   完成率: {evaluation_result['completion_rate']:.1f}%")
        logger.info(f"   注意：任务状态将在执行完成后确定")
        
        # 将评估结果添加到result中
        result["evaluation"] = evaluation_result
        # 保存评估结果，供后续使用
        result["planning_evaluation"] = evaluation_result
        
        # 提取动作计划
        action_plan = self.task_adapter.extract_action_plan(subtasks)
        result["action_plan"] = action_plan
        
        # 提取游戏技能序列
        result["game_actions"] = self._extract_game_actions(subtasks)
        
        # 🌾 关键：添加子任务列表到返回结果，供 llm_env.py 逐步执行
        result["subtasks"] = subtasks
        
        # 统计信息
        # 注意：在规划阶段，只记录任务开始，不更新完成状态
        # 完成状态将在任务实际执行完成后通过update_task_completion更新
        execution_time = time.time() - start_time
        self._update_statistics(task, subtasks, execution_time, stardojo_task, step_count, is_planning=True)
        
        logger.info(f"✅ 任务聚合完成")
        logger.info(f"   状态: {result.get('status', 'unknown')}")
        logger.info(f"   执行时间: {execution_time:.2f}秒")
        
        result["execution_time"] = execution_time
        result["stardojo_metadata"] = task.metadata
        
        logger.info("\n" + "=" * 70)
        logger.info("🎉 StarDojo任务处理完成!")
        logger.info("=" * 70 + "\n")
        
        return result

    def _after_subtasks_created(self, subtasks: List[Subtask]) -> None:
        """子类可覆盖该钩子，对新生成的子任务执行额外处理。"""
        return
    
    def _execute_subtask_stardojo(self, subtask: Subtask):
        """使用游戏执行器执行子任务"""
        self.game_executor.execute(subtask)
    
    def _execute_parallel_stardojo(self, subtasks: List[Subtask], 
                                   execution_layers: List[List[str]]):
        """并行执行子任务"""
        from concurrent.futures import ThreadPoolExecutor, as_completed
        
        subtask_dict = {s.name: s for s in subtasks}
        
        for layer_idx, layer in enumerate(execution_layers, 1):
            logger.info(f"⚙️  执行第{layer_idx}层: {len(layer)}个子任务")
            
            with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
                futures = {}
                for item in layer:
                    # 修复：处理可能是Subtask对象或字符串的情况
                    subtask_name = item if isinstance(item, str) else item.name
                    subtask = subtask_dict.get(subtask_name)
                    if subtask:
                        future = executor.submit(self._execute_subtask_stardojo, subtask)
                        futures[future] = subtask_name
                
                for future in as_completed(futures):
                    subtask_name = futures[future]
                    try:
                        future.result()
                        logger.info(f"   ✓ {subtask_name} 完成")
                    except Exception as e:
                        logger.error(f"   ✗ {subtask_name} 失败: {str(e)}")
    
    def _extract_game_actions(self, subtasks: List[Subtask]) -> List[Dict[str, Any]]:
        """从子任务结果中提取游戏动作序列"""
        game_actions = []
        
        for subtask in subtasks:
            if subtask.result and "action_sequence" in subtask.result:
                for action in subtask.result["action_sequence"]:
                    game_actions.append({
                        "subtask": subtask.name,
                        "skill": action.get("skill"),
                        "description": action.get("description"),
                        "params": action.get("params", {})
                    })
        
        return game_actions
    
    def _update_statistics(self, task: Task, subtasks: List[Subtask], execution_time: float,
                          stardojo_task: Any = None, step_count: int = 0, is_planning: bool = False):
        """
        更新任务执行统计
        
        Args:
            task: 框架任务对象
            subtasks: 子任务列表
            execution_time: 执行时间
            stardojo_task: StarDojo任务对象（用于获取难度）
            step_count: 任务执行步数
            is_planning: 是否为规划阶段（规划阶段不更新完成/失败状态）
        """
        self.task_statistics["total_tasks"] += 1
        
        # 在规划阶段，不更新完成/失败状态，状态将在任务完成后通过update_task_completion更新
        if not is_planning:
            if task.status == TaskStatus.COMPLETED:
                self.task_statistics["completed_tasks"] += 1
            elif task.status == TaskStatus.FAILED:
                self.task_statistics["failed_tasks"] += 1
        
        self.task_statistics["total_subtasks"] += len(subtasks)
        self.task_statistics["execution_times"].append(execution_time)
        
        # 记录步数
        self.task_statistics["total_steps"] += step_count
        self.task_statistics["task_steps"].append(step_count)
        
        # 按难度分类统计
        if stardojo_task is not None:
            difficulty = self._classify_task_difficulty(stardojo_task, len(subtasks))
            difficulty_key = f"{difficulty}_tasks"
            
            self.task_statistics[difficulty_key]["count"] += 1
            # 在规划阶段，不更新完成状态
            if not is_planning and task.status == TaskStatus.COMPLETED:
                self.task_statistics[difficulty_key]["completed"] += 1
            self.task_statistics[difficulty_key]["steps"].append(step_count)
            self.task_statistics[difficulty_key]["subtasks"].append(len(subtasks))
        
        # 计算平均值
        total = self.task_statistics["total_tasks"]
        self.task_statistics["average_subtasks_per_task"] = (
            self.task_statistics["total_subtasks"] / total if total > 0 else 0
        )
    
    def get_statistics(self) -> Dict[str, Any]:
        """获取任务执行统计"""
        stats = self.task_statistics.copy()
        
        if stats["execution_times"]:
            stats["average_execution_time"] = (
                sum(stats["execution_times"]) / len(stats["execution_times"])
            )
            stats["total_execution_time"] = sum(stats["execution_times"])
        else:
            stats["average_execution_time"] = 0
            stats["total_execution_time"] = 0
        
        return stats
    
    def print_statistics(self):
        """打印统计信息"""
        stats = self.get_statistics()
        
        logger.info("\n" + "=" * 70)
        logger.info("📊 任务执行统计")
        logger.info("=" * 70)
        logger.info(f"总任务数: {stats['total_tasks']}")
        logger.info(f"完成任务数: {stats['completed_tasks']}")
        logger.info(f"失败任务数: {stats['failed_tasks']}")
        logger.info(f"成功率: {stats['completed_tasks'] / max(stats['total_tasks'], 1) * 100:.1f}%")
        logger.info(f"总子任务数: {stats['total_subtasks']}")
        logger.info(f"平均子任务数/任务: {stats['average_subtasks_per_task']:.1f}")
        logger.info(f"平均执行时间: {stats['average_execution_time']:.2f}秒")
        logger.info(f"总执行时间: {stats['total_execution_time']:.2f}秒")
        
        # 步数统计
        logger.info("-" * 70)
        logger.info(f"总执行步数: {stats['total_steps']}")
        if stats['task_steps']:
            avg_steps = sum(stats['task_steps']) / len(stats['task_steps'])
            logger.info(f"平均步数/任务: {avg_steps:.1f}")
            logger.info(f"最大步数: {max(stats['task_steps'])}")
            logger.info(f"最小步数: {min(stats['task_steps'])}")
        
        # 难度分类统计
        logger.info("-" * 70)
        logger.info("📈 按难度分类统计:")
        
        for difficulty, label in [('easy', '简单'), ('medium', '中等'), ('hard', '困难')]:
            key = f"{difficulty}_tasks"
            diff_stats = stats[key]
            
            if diff_stats['count'] > 0:
                logger.info(f"\n  {label}任务 ({difficulty.upper()}):")
                logger.info(f"    任务数: {diff_stats['count']}")
                logger.info(f"    完成数: {diff_stats['completed']}")
                logger.info(f"    成功率: {diff_stats['completed'] / diff_stats['count'] * 100:.1f}%")
                
                if diff_stats['steps']:
                    avg_steps = sum(diff_stats['steps']) / len(diff_stats['steps'])
                    logger.info(f"    平均步数: {avg_steps:.1f}")
                    logger.info(f"    总步数: {sum(diff_stats['steps'])}")
                
                if diff_stats['subtasks']:
                    avg_subtasks = sum(diff_stats['subtasks']) / len(diff_stats['subtasks'])
                    logger.info(f"    平均子任务数: {avg_subtasks:.1f}")
        
        logger.info("=" * 70 + "\n")
    
    def update_task_steps(self, step_count: int):
        """
        更新最后一个任务的步数统计
        
        此方法应在任务完成后调用，用于记录实际的执行步数
        
        Args:
            step_count: 任务执行的实际步数
        """
        if not self.task_statistics["task_steps"]:
            logger.warning("没有任务可以更新步数")
            return
        
        # 更新最后一个任务的步数
        old_steps = self.task_statistics["task_steps"][-1]
        self.task_statistics["task_steps"][-1] = step_count
        self.task_statistics["total_steps"] += (step_count - old_steps)
        
        # 更新对应难度级别的步数
        for difficulty in ['easy', 'medium', 'hard']:
            key = f"{difficulty}_tasks"
            if self.task_statistics[key]['steps']:
                # 检查是否是最后一个难度任务
                last_diff_steps = self.task_statistics[key]['steps'][-1]
                if last_diff_steps == old_steps:
                    self.task_statistics[key]['steps'][-1] = step_count
                    logger.info(f"✅ 已更新任务步数: {step_count} (难度: {difficulty})")
                    break
    
    def update_task_completion(self, completed: bool, step_count: int = None, stardojo_task: Any = None):
        """
        更新最后一个任务的完成状态和步数
        
        此方法应在任务执行完成后调用，用于更新任务的最终状态
        
        Args:
            completed: 任务是否完成
            step_count: 任务执行的实际步数（可选）
            stardojo_task: StarDojo任务对象（用于获取难度，可选）
        """
        if self.task_statistics["total_tasks"] == 0:
            logger.warning("⚠️  没有任务可以更新完成状态，将创建新任务记录")
            # 如果没有任务记录，先创建一个
            self.task_statistics["total_tasks"] = 1
            self.task_statistics["total_subtasks"] = 0
            self.task_statistics["task_steps"] = [step_count if step_count is not None else 0]
        
        # 确保有足够的历史记录
        if len(self.task_statistics["task_steps"]) == 0:
            self.task_statistics["task_steps"] = [step_count if step_count is not None else 0]
        
        # 记录之前的状态（用于日志）
        prev_completed = self.task_statistics["completed_tasks"]
        prev_failed = self.task_statistics["failed_tasks"]
        
        # 更新完成状态
        # 由于在规划阶段没有更新完成/失败状态，这里直接设置即可
        if completed:
            self.task_statistics["completed_tasks"] += 1
            logger.info(f"✅ 任务标记为完成 (总数: {self.task_statistics['completed_tasks']}/{self.task_statistics['total_tasks']})")
        else:
            self.task_statistics["failed_tasks"] += 1
            logger.info(f"❌ 任务标记为失败 (总数: {self.task_statistics['failed_tasks']}/{self.task_statistics['total_tasks']})")
        
        # 更新步数（如果提供）
        if step_count is not None:
            old_steps = self.task_statistics["task_steps"][-1] if self.task_statistics["task_steps"] else 0
            if len(self.task_statistics["task_steps"]) == 0:
                self.task_statistics["task_steps"].append(step_count)
            else:
                self.task_statistics["task_steps"][-1] = step_count
            self.task_statistics["total_steps"] += (step_count - old_steps)
            logger.info(f"📊 更新任务步数: {old_steps} → {step_count}")
        
        # 更新按难度分类的完成状态
        if stardojo_task is not None:
            difficulty = self._classify_task_difficulty(stardojo_task, 0)
            difficulty_key = f"{difficulty}_tasks"
            
            if difficulty_key in self.task_statistics:
                # 确保有任务记录
                if self.task_statistics[difficulty_key]["count"] == 0:
                    self.task_statistics[difficulty_key]["count"] = 1
                    self.task_statistics[difficulty_key]["steps"] = [step_count if step_count is not None else 0]
                    self.task_statistics[difficulty_key]["subtasks"] = [0]
                
                if completed:
                    # 确保完成数不超过任务数
                    if self.task_statistics[difficulty_key]["completed"] < self.task_statistics[difficulty_key]["count"]:
                        self.task_statistics[difficulty_key]["completed"] += 1
                else:
                    # 如果之前标记为完成，需要调整
                    if self.task_statistics[difficulty_key]["completed"] > 0:
                        self.task_statistics[difficulty_key]["completed"] -= 1
                
                # 更新步数
                if step_count is not None:
                    if len(self.task_statistics[difficulty_key]["steps"]) == 0:
                        self.task_statistics[difficulty_key]["steps"].append(step_count)
                    else:
                        self.task_statistics[difficulty_key]["steps"][-1] = step_count
                
                logger.info(f"✅ 已更新{difficulty}难度任务完成状态: {'完成' if completed else '失败'} "
                          f"({self.task_statistics[difficulty_key]['completed']}/{self.task_statistics[difficulty_key]['count']})")
    
    def reset_statistics(self):
        """重置统计信息"""
        self.task_statistics = {
            "total_tasks": 0,
            "completed_tasks": 0,
            "failed_tasks": 0,
            "total_subtasks": 0,
            "average_subtasks_per_task": 0,
            "execution_times": [],
            # 步数统计
            "total_steps": 0,
            "task_steps": [],
            # 按难度分类统计
            "easy_tasks": {"count": 0, "completed": 0, "steps": [], "subtasks": []},
            "medium_tasks": {"count": 0, "completed": 0, "steps": [], "subtasks": []},
            "hard_tasks": {"count": 0, "completed": 0, "steps": [], "subtasks": []},
        }
        logger.info("统计信息已重置")
    
    def batch_process_tasks(self, stardojo_tasks: List[Any], 
                           use_custom_decomposition: bool = True) -> List[Dict[str, Any]]:
        """
        批量处理StarDojo任务
        
        Args:
            stardojo_tasks: StarDojo任务列表
            use_custom_decomposition: 是否使用自定义拆解
            
        Returns:
            List[Dict]: 任务执行结果列表
        """
        logger.info(f"\n🚀 开始批量处理 {len(stardojo_tasks)} 个任务\n")
        
        results = []
        for i, task in enumerate(stardojo_tasks, 1):
            logger.info(f"处理任务 {i}/{len(stardojo_tasks)}")
            result = self.process_stardojo_task(task, use_custom_decomposition)
            results.append(result)
        
        logger.info(f"\n✅ 批量处理完成\n")
        self.print_statistics()
        
        return results

