"""
ALFRED专用任务管理器

基于框架的TaskManager，针对ALFRED环境进行优化
"""

from typing import Dict, Any, Optional, List
from ..core.task_manager import TaskManager
from ..models.task import Task, TaskStatus, TaskType
from ..models.subtask import Subtask, ExecutionMode
from ..core.feedback_loop import FeedbackLoop, FeedbackType
from ..utils.logger import default_logger as logger


class ALFREDTaskManager(TaskManager):
    """
    ALFRED专用任务管理器
    
    在基础TaskManager的基础上，针对ALFRED环境进行优化：
    - 禁用隐私评估（家庭环境低隐私风险）
    - 强制使用CLOUD模式（需要LLM进行规划）
    - 支持视觉-语言多模态任务
    """
    
    def __init__(
        self,
        config=None,
        enable_parallel=True,
        max_workers=4,
        retry_limit=3,
        model: str = None,
        decomposer_mode: str = "llm",  # ALFRED任务适合使用LLM拆解
        enable_semantic_topology: bool = True,
    ):
        """
        初始化ALFRED任务管理器
        
        Args:
            config: PF框架配置
            enable_parallel: 是否启用并行执行
            max_workers: 最大并发数
            retry_limit: 重试次数
            disable_privacy_evaluation: 禁用隐私评估（ALFRED默认禁用）
            model: LLM模型ID
            decomposer_mode: 任务拆解模式（"llm"推荐，因为ALFRED任务描述清晰）
            enable_semantic_topology: 是否启用语义拓扑图
        """
        super().__init__(
            config,
            enable_parallel,
            max_workers,
            retry_limit,
            model=model,
            decomposer_mode=decomposer_mode,
        )
        
        self.decomposer_mode = decomposer_mode
        
        # 语义拓扑图支持（可选）
        self.enable_semantic_topology = enable_semantic_topology
        if self.enable_semantic_topology:
            try:
                from ..core.semantic_topology import EnhancedSubtaskGraph
                from ..core.topological_planner import TopologicalPlanner
                self.topological_planner = TopologicalPlanner()
                self.semantic_graph: Optional[EnhancedSubtaskGraph] = None
                logger.info("✅ 语义拓扑图规划已启用（ALFRED）")
            except ImportError:
                logger.warning("语义拓扑图模块不可用，已禁用")
                self.enable_semantic_topology = False
                self.topological_planner = None
                self.semantic_graph = None
        
        # 🆕 反馈循环支持
        self.feedback_loop = FeedbackLoop(
            stuck_threshold=config.get("stuck_threshold", 10) if isinstance(config, dict) else 10,
            efficiency_threshold=config.get("efficiency_threshold", 0.3) if isinstance(config, dict) else 0.3
        )
        logger.info("✅ 反馈循环已启用（ALFRED）")
        
        logger.info(
            f"ALFRED任务管理器初始化完成 [decomposer_mode={self.decomposer_mode}, "
            f"semantic_topology={'启用' if self.enable_semantic_topology else '禁用'}, "
            f"feedback_loop=启用]"
        )
    
    def process_task(
        self,
        description: str,
        task_type: TaskType = TaskType.GENERAL,
        privacy_level: Optional[str] = None,
        current_observation: Optional[Dict[str, Any]] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        处理ALFRED任务
        
        Args:
            description: 任务描述
            task_type: 任务类型
            privacy_level: 隐私级别（ALFRED中通常忽略）
            current_observation: 当前观察（RGB图像、场景状态等）
            **kwargs: 其他参数
            
        Returns:
            Dict: 处理结果
        """
        logger.info(f"\n{'='*60}")
        logger.info(f"开始处理ALFRED任务: {description[:100]}...")
        logger.info(f"{'='*60}\n")
        
        task = Task(description=description, task_type=task_type)
        task.status = TaskStatus.DECOMPOSING
        
        try:
            # 步骤1: 任务拆解
            logger.info("步骤1: 任务拆解（LLM模式）")
            subtasks = self.decomposer.decompose(task)
            task.subtasks = subtasks
            
            # 构建语义拓扑图（如果启用）
            if self.enable_semantic_topology and self.topological_planner and current_observation:
                self._build_semantic_topology(subtasks, current_observation)
            
            # 步骤2: 模型选择（ALFRED强制使用CLOUD模式）
            logger.info("\n步骤2: 模型选择（强制CLOUD模式）")
            for subtask in subtasks:
                    subtask.privacy_risk_score = 0.0
                
                # 模型选择（但会被强制覆盖为CLOUD）
                self.model_selector.estimate_complexity(subtask)
                self.model_selector.select_execution_mode(subtask)
                
                # 强制使用CLOUD模式（ALFRED任务需要LLM规划）
                if subtask.execution_mode != ExecutionMode.CLOUD:
                    logger.info(f"🔄 强制将子任务 '{subtask.name}' 的执行模式改为 CLOUD（ALFRED需要LLM）")
                    subtask.execution_mode = ExecutionMode.CLOUD
            
            # 步骤3: 执行子任务
            logger.info("\n步骤3: 执行子任务")
            task.status = TaskStatus.EXECUTING
            
            if self.enable_parallel:
                exec_stats = self._execute_parallel(subtasks)
                logger.info(f"\n并行执行统计: {exec_stats}")
            else:
                for subtask in subtasks:
                    self._execute_subtask(subtask)
            
            # 步骤4: 聚合结果
            logger.info("\n步骤4: 聚合结果")
            result = self.result_aggregator.aggregate(task, subtasks)
            task.result = result
            task.status = TaskStatus.COMPLETED
            
            logger.info(f"\n{'='*60}")
            logger.info("ALFRED任务处理完成!")
            logger.info(f"{'='*60}\n")
            
            return result
        except Exception as e:
            error_msg = f"ALFRED任务处理失败: {str(e)}"
            logger.error(error_msg, exc_info=True)
            task.status = TaskStatus.FAILED
            return {"status": "error", "task_id": task.task_id, "error": error_msg}
    
    def _build_semantic_topology(self, subtasks: List[Subtask], current_observation: Dict[str, Any]):
        """构建语义拓扑图"""
        if not self.topological_planner:
            return
        
        try:
            # 从观察中提取语义节点
            objects = current_observation.get("objects", [])
            scene_state = current_observation.get("scene_state", {})
            
            # 构建语义图
            # 这里可以扩展，根据ALFRED的物体信息构建语义节点
            logger.debug("构建语义拓扑图（ALFRED）")
            
        except Exception as e:
            logger.warning(f"构建语义拓扑图失败: {e}")

