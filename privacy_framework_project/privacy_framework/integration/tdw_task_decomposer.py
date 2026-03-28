"""
TDW 专用任务拆解器

简化版：不创建导航规划子任务，路径生成在决策层直接进行。
增强版：针对Stuff任务添加专门的拆解规则，提高成功率。
"""

from typing import List, Dict, Any, Optional
import re
from ..core.task_decomposer import TaskDecomposer
from ..models.task import Task, TaskType
from ..models.subtask import Subtask, ExecutionMode
from ..utils.logger import default_logger as logger


class TdwTaskDecomposer(TaskDecomposer):
    """
    TDW 专用任务拆解器
    
    简化版：直接使用父类的拆解逻辑，不创建导航规划子任务。
    路径生成在 PFDecisionMaker 中直接进行，不需要通过子任务。
    
    增强版：
    - 针对Stuff任务添加专门的拆解规则
    - 识别任务类型（food/stuff）并应用相应策略
    - 限制旋转操作次数
    """
    
    def __init__(
        self,
        enable_rl: bool = False,
        q_table_file: str = "q_table.json",
        mode: str = "llm",
        config: Any = None,
        model: str = None,
    ):
        super().__init__(
            enable_rl=enable_rl,
            q_table_file=q_table_file,
            mode=mode,
            config=config,
            model=model,
        )
        # 🆕 初始化Stuff任务拆解规则
        self.stuff_task_rules = self._init_stuff_rules()
        logger.info("TDW 专用任务拆解器初始化完成（增强版：支持Stuff任务专门拆解）")
    
    def _init_stuff_rules(self) -> List[Dict[str, Any]]:
        """
        🆕 初始化Stuff任务的专门拆解规则
        
        Stuff任务特点：
        - 需要抓取物品
        - 可能需要旋转调整方向
        - 需要放置到目标位置
        - 操作序列更复杂
        """
        return [
            {"name": "识别目标物品", "complexity": 0.3, "dependencies": [], "keywords": ["stuff", "object", "item"]},
            {"name": "导航到物品位置", "complexity": 0.4, "dependencies": [0], "keywords": ["go to", "navigate", "move"]},
            {"name": "抓取物品", "complexity": 0.5, "dependencies": [1], "keywords": ["grasp", "pick", "grab"], "max_rotation_attempts": 3},  # 🆕 限制旋转次数
            {"name": "调整物品方向（如需要）", "complexity": 0.6, "dependencies": [2], "keywords": ["rotate", "adjust"], "max_attempts": 2, "optional": True},  # 🆕 可选，限制尝试次数
            {"name": "导航到目标位置", "complexity": 0.4, "dependencies": [3], "keywords": ["go to", "transport", "move"]},
            {"name": "放置物品", "complexity": 0.5, "dependencies": [4], "keywords": ["put", "place", "drop"]}
        ]
    
    def _identify_task_type(self, task_description: str) -> str:
        """
        🆕 识别任务类型（food/stuff）
        
        Args:
            task_description: 任务描述
            
        Returns:
            "food" 或 "stuff" 或 "unknown"
        """
        desc_lower = task_description.lower()
        
        # 检查是否包含food相关关键词（优先检查，因为食物更常见）
        food_keywords = [
            # 通用食物关键词
            "food", "meal", "dish", "eat", "食物", "餐",
            # 具体食物名称
            "apple", "orange", "banana", "bread", "burger", "cheese", "lettuce", "tomato",
            "orange", "apple", "banana", "bread", "burger", "cheese", "lettuce", "tomato",
            "potato", "carrot", "onion", "garlic", "chicken", "beef", "pork", "fish",
            "rice", "pasta", "soup", "salad", "pizza", "sandwich", "cake", "cookie"
        ]
        if any(keyword in desc_lower for keyword in food_keywords):
            return "food"
        
        # 检查是否包含stuff相关关键词
        stuff_keywords = ["stuff", "object", "item", "thing", "搬运物品", "物品"]
        if any(keyword in desc_lower for keyword in stuff_keywords):
                return "stuff"
        
        return "unknown"
    
    def decompose(self, task: Task) -> List[Subtask]:
        """
        增强的任务拆解：
        1. 识别任务类型（food/stuff）
        2. 对Stuff任务应用专门拆解规则
        3. 限制旋转操作次数
        4. 其他任务使用父类逻辑
        """
        # 🆕 识别任务类型
        task_type = self._identify_task_type(task.description)
        logger.info(f"📋 识别任务类型: {task_type}")
        
        # 🆕 如果是Stuff任务，使用专门拆解规则
        if task_type == "stuff":
            logger.info("🔧 使用Stuff任务专门拆解规则")
            subtasks = self._decompose_stuff_task(task)
        elif task_type == "food":
            # 🆕 如果是食物任务，使用专门规则并添加状态标签
            logger.info("🍎 使用Food任务专门拆解规则并添加状态标签")
            subtasks = self._decompose_food_task(task)
        else:
            # 其他任务使用父类逻辑
            subtasks = super().decompose(task)
        
        # 🆕 为子任务添加旋转限制元数据
        for subtask in subtasks:
            if "rotate" in subtask.name.lower() or "调整" in subtask.name:
                if not hasattr(subtask, 'metadata') or subtask.metadata is None:
                    subtask.metadata = {}
                subtask.metadata["max_rotation_attempts"] = 3  # 默认最多3次旋转尝试
                subtask.metadata["rotation_count"] = 0  # 当前旋转次数
                logger.debug(f"✅ 为子任务 '{subtask.name}' 添加旋转限制（最多3次）")
        
        # 🆕 不再创建导航规划子任务，路径生成在决策层直接进行
        logger.debug("路径生成将在决策层（PFDecisionMaker）直接进行，不通过子任务")
        
        return subtasks
    
    def _decompose_food_task(self, task: Task) -> List[Subtask]:
        """
        🆕 Food任务的专门拆解方法

        为食物搬运任务创建标准化的子任务序列，并添加状态标签用于StateCache。
        """
        subtasks = []

        # 食物任务的标准里程碑状态
        phases = [
            "identify_target",      # 识别目标食物
            "navigate_to_object",   # 导航到食物位置
            "grasp_object",         # 抓取食物
            "adjust_orientation",   # 调整方向（如需要）
            "navigate_to_goal",     # 导航到目标位置
            "place_object",         # 放置食物
            "verify",               # 验证完成
        ]

        # 食物任务的子任务规则（简化版，专注于核心操作）
        food_task_rules = [
            {
                "name": "识别目标食物",
                "description": "分析当前状态，识别需要搬运的食物物品及其位置",
                "depends_on": [],
                "complexity_hint": 0.3,
                "preferred_mode": "cloud"
            },
            {
                "name": "导航到食物位置",
                "description": "移动到第一个需要搬运的食物物品所在位置",
                "depends_on": ["识别目标食物"],
                "complexity_hint": 0.4,
                "preferred_mode": "cloud"
            },
            {
                "name": "抓取食物",
                "description": "抓取目标食物物品",
                "depends_on": ["导航到食物位置"],
                "complexity_hint": 0.5,
                "preferred_mode": "cloud"
            },
            {
                "name": "导航到目标位置",
                "description": "携带食物移动到目标位置（床边）",
                "depends_on": ["抓取食物"],
                "complexity_hint": 0.4,
                "preferred_mode": "cloud"
            },
            {
                "name": "放置食物",
                "description": "将食物放置在目标位置",
                "depends_on": ["导航到目标位置"],
                "complexity_hint": 0.3,
                "preferred_mode": "cloud"
            },
        ]

        for i, rule in enumerate(food_task_rules):
            # 构建子任务描述
            description = f"{rule['name']}: {task.description}"

            subtask = Subtask(
                name=rule['name'],
                description=description,
                subtask_id=f"f{i+1}",
                dependencies=list(rule['depends_on']) if rule['depends_on'] else [],
                execution_mode=ExecutionMode.CLOUD,
                complexity_score=rule['complexity_hint'],
                preferred_mode=rule['preferred_mode'],
                metadata={
                    "task_type": "food",
                    "rule_index": i,
                    **rule,
                }
            )

            # 🆕 为食物任务添加里程碑状态标签
            pre_idx = min(i, len(phases) - 2)
            post_idx = min(i + 1, len(phases) - 1)
            subtask.pre_state_label = phases[pre_idx]
            subtask.post_state_label = phases[post_idx]

            subtasks.append(subtask)
            logger.debug(f"✅ 创建食物子任务 '{subtask.name}' 状态: {subtask.pre_state_label} -> {subtask.post_state_label}")

        logger.info(f"🍎 食物任务拆解完成，生成 {len(subtasks)} 个子任务")
        return subtasks
    
    def _decompose_stuff_task(self, task: Task) -> List[Subtask]:
        """
        🆕 Stuff任务的专门拆解方法
        
        使用预定义的Stuff任务拆解规则，确保操作序列完整且合理。
        """
        subtasks = []
        
        for i, rule in enumerate(self.stuff_task_rules):
            # 构建子任务描述
            description = f"{rule['name']}: {task.description}"
            if rule.get('optional', False):
                description += " (可选，如需要)"
            
            subtask = Subtask(
                name=rule['name'],
                description=description,
                subtask_id=f"s{i+1}",
                metadata={
                    "parent_task_id": task.task_id,
                    "complexity": rule['complexity'],
                    "dependencies": rule['dependencies'],
                    "task_type": "stuff",
                    "keywords": rule.get('keywords', []),
                }
            )
            
            # 🆕 里程碑阶段（TDW-Stuff）：让状态链可复用/可跳转
            phases = [
                "identify_target",
                "navigate_to_object",
                "grasp_object",
                "adjust_orientation",
                "navigate_to_goal",
                "place_object",
                "verify",
            ]
            pre_idx = min(i, len(phases) - 2)
            post_idx = min(i + 1, len(phases) - 1)
            subtask.pre_state_label = phases[pre_idx]
            subtask.post_state_label = phases[post_idx]
            
            # 🆕 添加旋转限制
            if "rotate" in rule['name'].lower() or "调整" in rule['name']:
                subtask.metadata["max_rotation_attempts"] = rule.get("max_attempts", 3)
                subtask.metadata["rotation_count"] = 0
            
            # 🆕 添加抓取操作的旋转限制
            if "grasp" in rule['name'].lower() or "抓取" in rule['name']:
                subtask.metadata["max_rotation_attempts"] = rule.get("max_rotation_attempts", 3)
                subtask.metadata["rotation_count"] = 0
            
            subtasks.append(subtask)
        
        logger.info(f"✅ Stuff任务拆解完成，生成 {len(subtasks)} 个子任务")
        return subtasks

