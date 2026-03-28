"""
StarDojo任务适配器 - 将星露谷任务映射到框架的任务格式
"""

from typing import Dict, Any, List, Optional
from ..models.task import Task, TaskType
from ..models.subtask import Subtask, ExecutionMode, PrivacyLevel
from ..utils.logger import default_logger as logger


class StardojoTaskAdapter:
    """
    将StarDojo的任务格式转换为privacy_framework的任务格式
    
    StarDojo任务格式:
    - llm_description: 任务的自然语言描述
    - object: 目标物体
    - quantity: 目标数量
    - tool: 使用的工具
    - evaluator: 评估器类型 (clear/till/sow/water/harvest等)
    - difficulty: 难度 (easy/medium/hard)
    
    框架任务格式:
    - description: 任务描述
    - task_type: 任务类型 (TaskType枚举)
    - subtasks: 子任务列表
    """
    
    # StarDojo评估器到子任务类型的映射
    EVALUATOR_MAPPING = {
        "clear": "环境清理",
        "till": "土地耕作",
        "sow": "种子播种",
        "water": "作物浇水",
        "fertilize": "土地施肥",
        "harvest": "作物收获",
        "skill": "技能提升",
        "open": "建筑开门",
        "close": "建筑关门",
        "pet": "抚摸动物",
        "fill": "填充容器",
        "incubate": "孵化动物",
        "friendship": "提升友谊",
        "mood": "提升心情",
        "profession": "选择职业",
    }
    
    # 任务难度到复杂度的映射
    DIFFICULTY_TO_COMPLEXITY = {
        "easy": 0.3,
        "medium": 0.6,
        "hard": 0.9,
    }
    
    def __init__(self):
        logger.info("StarDojo任务适配器已初始化")
    
    def adapt_task(self, stardojo_task: Any) -> Task:
        """
        将StarDojo任务转换为框架任务
        
        Args:
            stardojo_task: StarDojo的任务对象
            
        Returns:
            Task: 框架的任务对象
        """
        # 获取任务描述
        description = stardojo_task.llm_description
        
        # 确定任务类型（星露谷任务主要是生产模拟类型）
        task_type = self._determine_task_type(stardojo_task.evaluator)
        
        # 创建任务对象
        task = Task(description=description, task_type=task_type)
        
        # 保存原始StarDojo任务信息
        task.metadata = {
            "source": "stardojo",
            "object": stardojo_task.object,
            "quantity": stardojo_task.quantity,
            "tool": stardojo_task.tool,
            "evaluator": stardojo_task.evaluator,
            "difficulty": stardojo_task.difficulty,
        }
        
        logger.info(f"✅ 已适配任务: {description} (难度: {stardojo_task.difficulty})")
        
        return task
    
    def _determine_task_type(self, evaluator: str) -> TaskType:
        """根据评估器类型确定任务类型"""
        # 星露谷任务主要是通用类型，可以根据评估器进一步细分
        if evaluator in ["clear", "till", "sow", "water", "fertilize", "harvest"]:
            return TaskType.GENERAL  # 农业生产
        elif evaluator in ["pet", "friendship", "mood"]:
            return TaskType.GENERAL  # 社交互动
        elif evaluator in ["skill", "profession"]:
            return TaskType.GENERAL  # 技能发展
        else:
            return TaskType.GENERAL
    
    def decompose_to_subtasks(self, stardojo_task: Any, task: Task) -> List[Subtask]:
        """
        将StarDojo任务分解为子任务
        
        这个方法提供基于规则的任务拆解，作为TaskDecomposer的补充
        
        Args:
            stardojo_task: 原始StarDojo任务
            task: 已转换的框架任务
            
        Returns:
            List[Subtask]: 子任务列表
        """
        subtasks = []
        evaluator = stardojo_task.evaluator
        quantity = stardojo_task.quantity
        
        logger.info(f"🔍 开始拆解任务: {evaluator} (数量: {quantity})")
        
        # 根据评估器类型进行任务拆解
        if evaluator == "clear":
            # 清理任务：定位 -> 清理 -> 验证
            subtasks = self._decompose_clear_task(stardojo_task)
        
        elif evaluator == "till":
            # 耕作任务：找空地 -> 耕作 -> 验证
            subtasks = self._decompose_till_task(stardojo_task)
        
        elif evaluator == "sow":
            # 播种任务：检查种子 -> 找耕地 -> 播种 -> 验证
            subtasks = self._decompose_sow_task(stardojo_task)
        
        elif evaluator == "water":
            # 浇水任务：找作物 -> 浇水 -> 验证
            subtasks = self._decompose_water_task(stardojo_task)
        
        elif evaluator == "fertilize":
            # 施肥任务：检查肥料 -> 找耕地 -> 施肥 -> 验证
            subtasks = self._decompose_fertilize_task(stardojo_task)
        
        elif evaluator == "harvest":
            # 收获任务：找成熟作物 -> 收获 -> 验证
            subtasks = self._decompose_harvest_task(stardojo_task)
        
        elif evaluator == "pet":
            # 抚摸动物：找动物 -> 抚摸 -> 验证
            subtasks = self._decompose_pet_task(stardojo_task)
        
        elif evaluator == "open":
            # 打开建筑：寻找建筑 -> 移动到门前 -> 交互打开 -> 验证
            subtasks = self._decompose_open_task(stardojo_task)
        
        elif evaluator == "fill":
            # 填充任务：检查物品 -> 寻找目标 -> 填充 -> 验证
            subtasks = self._decompose_fill_task(stardojo_task)
        
        elif evaluator in ["build", "move_building"]:
            # 建造/移动建筑：检查资源 -> 选择位置 -> 执行操作 -> 验证
            subtasks = self._decompose_build_task(stardojo_task)
        
        else:
            # 其他任务使用通用拆解
            logger.warning(f"⚠️  未找到 '{evaluator}' 类型的专用拆解方法，使用通用拆解")
            subtasks = self._decompose_generic_task(stardojo_task)
        
        logger.info(f"✅ 任务拆解完成，共 {len(subtasks)} 个子任务")
        return subtasks
    
    def _decompose_clear_task(self, stardojo_task: Any) -> List[Subtask]:
        """
        拆解清理任务
        
        🔧 方案1优化：合并"识别"和"清理"为一个循环子任务
        实现"识别一个清理一个"的模式，避免卡在识别阶段
        """
        subtasks = []
        
        # 子任务1：导航到目标区域
        subtasks.append(Subtask(
            name="导航到清理区域",
            description=f"移动到包含{stardojo_task.object}的区域",
            privacy_level=PrivacyLevel.LOW,
            execution_mode=ExecutionMode.LOCAL,
            dependencies=[],
            metadata={"action_type": "navigation", "target": stardojo_task.object}
        ))
        
        # 🔧 方案1：合并识别和清理为一个循环子任务
        # 子任务2：识别并清理目标（循环执行：识别一个 → 清理一个 → 检查进度 → 继续）
        tool_str = stardojo_task.tool if isinstance(stardojo_task.tool, str) else ', '.join(stardojo_task.tool) if isinstance(stardojo_task.tool, list) else str(stardojo_task.tool)
        subtasks.append(Subtask(
            name="识别并清理目标",
            description=f"循环识别并清理{stardojo_task.quantity}个{stardojo_task.object}。每次识别一个目标，移动到旁边，选择正确工具({tool_str})，执行清理，然后继续下一个。",
            privacy_level=PrivacyLevel.LOW,
            execution_mode=ExecutionMode.LOCAL,
            dependencies=["导航到清理区域"],
            metadata={
                "action_type": "action",
                "tool": stardojo_task.tool,
                "quantity": stardojo_task.quantity,
                "loop_until_complete": True,
                "mode": "identify_and_clear_one_by_one",  # 🆕 新增模式标识
                "execution_pattern": "循环执行：识别一个 → 移动到旁边 → 选择工具 → 清理 → 检查进度 → 继续"
            }
        ))
        
        # 子任务3：验证完成情况
        subtasks.append(Subtask(
            name="验证清理结果",
            description=f"检查是否已清理足够数量的{stardojo_task.object}",
            privacy_level=PrivacyLevel.LOW,
            execution_mode=ExecutionMode.LOCAL,
            dependencies=["识别并清理目标"],
            metadata={"action_type": "verification", "evaluator": "clear"}
        ))
        
        return subtasks
    
    def _decompose_till_task(self, stardojo_task: Any) -> List[Subtask]:
        """
        拆解耕作任务
        
        🔧 方案1优化：合并识别和耕作为一个循环子任务
        """
        return [
            Subtask(
                name="识别并耕作土地",
                description=f"循环识别并耕作{stardojo_task.quantity}块可以耕作的土地。每次识别一块空地，移动到旁边，使用{stardojo_task.tool}耕作，然后继续下一个。",
                privacy_level=PrivacyLevel.LOW,
                execution_mode=ExecutionMode.LOCAL,
                dependencies=[],
                metadata={
                    "action_type": "action",
                    "tool": stardojo_task.tool,
                    "quantity": stardojo_task.quantity,
                    "loop_until_complete": True,
                    "mode": "identify_and_clear_one_by_one",
                    "execution_pattern": "循环执行：识别可耕作土地 → 移动到旁边 → 选择工具 → 耕作 → 检查进度 → 继续"
                }
            ),
            Subtask(
                name="验证耕作结果",
                description="检查耕作数量是否达标",
                privacy_level=PrivacyLevel.LOW,
                execution_mode=ExecutionMode.LOCAL,
                dependencies=["识别并耕作土地"],
                metadata={"action_type": "verification"}
            ),
        ]
    
    def _decompose_sow_task(self, stardojo_task: Any) -> List[Subtask]:
        """
        拆解播种任务
        
        🔧 方案1优化：合并识别和播种为一个循环子任务
        """
        return [
            Subtask(
                name="检查种子库存",
                description=f"确认拥有足够的{stardojo_task.tool}",
                privacy_level=PrivacyLevel.LOW,
                execution_mode=ExecutionMode.LOCAL,
                dependencies=[],
                metadata={"action_type": "inventory_check", "item": stardojo_task.tool}
            ),
            Subtask(
                name="准备可播种土地",
                description="准备至少一块可播种的HoeDirt土地。若附近没有已耕作土地，先使用Hoe翻地；若已有HoeDirt，则可以跳过继续下一步。",
                privacy_level=PrivacyLevel.LOW,
                execution_mode=ExecutionMode.LOCAL,
                dependencies=["检查种子库存"],
                metadata={
                    "action_type": "action",
                    "tool": "Hoe",
                    "quantity": stardojo_task.quantity,
                    "loop_until_complete": True,
                    "mode": "prepare_till_land",
                    "execution_pattern": "循环执行：识别可耕地 → 移动到旁边 → 选择Hoe → 翻地 → 检查是否出现HoeDirt → 继续",
                    "optional_if_ready": True
                }
            ),
            Subtask(
                name="识别并播种作物",
                description=f"循环识别并播种{stardojo_task.quantity}个{stardojo_task.tool}。每次识别一块已耕作的土地，移动到旁边，选择种子({stardojo_task.tool})，执行播种，然后继续下一个。若目标不是HoeDirt，先返回上一子任务继续耕地。",
                privacy_level=PrivacyLevel.LOW,
                execution_mode=ExecutionMode.LOCAL,
                dependencies=["准备可播种土地"],
                metadata={
                    "action_type": "action",
                    "tool": stardojo_task.tool,
                    "quantity": stardojo_task.quantity,
                    "loop_until_complete": True,
                    "mode": "identify_and_clear_one_by_one",
                    "execution_pattern": "循环执行：识别已耕作土地 → 移动到旁边 → 选择种子 → 播种 → 检查进度 → 继续",
                    "requires_tilled_land": True
                }
            ),
            Subtask(
                name="验证播种结果",
                description="检查播种数量是否达标",
                privacy_level=PrivacyLevel.LOW,
                execution_mode=ExecutionMode.LOCAL,
                dependencies=["识别并播种作物"],
                metadata={"action_type": "verification"}
            ),
        ]
    
    def _decompose_water_task(self, stardojo_task: Any) -> List[Subtask]:
        """
        拆解浇水任务
        
        🔧 优化：添加导航子任务，实现"导航→识别并浇水（循环）→验证"的模式
        与清理任务保持一致的结构
        """
        subtasks = []
        
        # 子任务1：导航到目标区域
        subtasks.append(Subtask(
            name="导航到作物区域",
            description=f"移动到包含需要浇水的作物的区域",
            privacy_level=PrivacyLevel.LOW,
            execution_mode=ExecutionMode.LOCAL,
            dependencies=[],
            metadata={"action_type": "navigation", "target": "未浇水的作物"}
        ))
        
        # 子任务2：识别并浇水作物（循环执行：识别一个 → 移动到旁边 → 浇水 → 检查进度 → 继续）
        subtasks.append(Subtask(
            name="识别并浇水作物",
            description=f"循环识别并浇水{stardojo_task.quantity}个未浇水的作物。每次识别一个未浇水的作物（state=0或unwatered），移动到旁边，使用{stardojo_task.tool}浇水，然后继续下一个。",
            privacy_level=PrivacyLevel.LOW,
            execution_mode=ExecutionMode.LOCAL,
            dependencies=["导航到作物区域"],
            metadata={
                "action_type": "action",
                "tool": stardojo_task.tool,
                "quantity": stardojo_task.quantity,
                "loop_until_complete": True,
                "mode": "identify_and_clear_one_by_one",  # 使用相同的循环模式
                "execution_pattern": "循环执行：识别未浇水作物 → 移动到旁边 → 选择工具 → 浇水 → 检查进度 → 继续",
                "target_state": "unwatered",  # 目标状态：未浇水
                "avoid_repeat": True
            }
        ))
        
        # 子任务3：验证浇水进度
        subtasks.append(Subtask(
            name="验证浇水进度",
            description=f"检查浇水进度。当前目标：浇水{stardojo_task.quantity}个未浇水的作物。",
            privacy_level=PrivacyLevel.LOW,
            execution_mode=ExecutionMode.LOCAL,
            dependencies=["识别并浇水作物"],
            metadata={
                "action_type": "verification",
                "target_quantity": stardojo_task.quantity,
                "check_repeat": True
            }
        ))
        
        return subtasks
    
    def _decompose_fertilize_task(self, stardojo_task: Any) -> List[Subtask]:
        """
        拆解施肥任务
        
        🔧 方案1优化：合并识别、导航和施肥为一个循环子任务
        """
        return [
            Subtask(
                name="检查肥料库存",
                description=f"确认拥有足够的{stardojo_task.tool}。重要：当前任务是【施肥】，不是收获。不要收取任何作物。",
                privacy_level=PrivacyLevel.LOW,
                execution_mode=ExecutionMode.LOCAL,
                dependencies=[],
                metadata={"action_type": "inventory_check", "item": stardojo_task.tool}
            ),
            # 🔧 方案1：合并为循环子任务
            Subtask(
                name="识别并施肥土地",
                description=f"【施肥任务】循环识别并施肥{stardojo_task.quantity}块未施肥的土地。每次识别一块未施肥的土地（已耕作但未施肥），移动到旁边，使用{stardojo_task.tool}施肥，然后继续下一个。重要：不要收取任何作物。",
                privacy_level=PrivacyLevel.LOW,
                execution_mode=ExecutionMode.LOCAL,
                dependencies=["检查肥料库存"],
                metadata={
                    "action_type": "action",
                    "tool": stardojo_task.tool,
                    "quantity": stardojo_task.quantity,
                    "loop_until_complete": True,
                    "mode": "identify_and_clear_one_by_one",
                    "execution_pattern": "循环执行：识别未施肥土地 → 移动到旁边 → 选择肥料 → 施肥 → 检查进度 → 继续",
                    "task_type": "fertilize",
                    "do_not_harvest": True
                }
            ),
            Subtask(
                name="验证施肥结果",
                description=f"【施肥任务】检查施肥进度。当前目标：施肥{stardojo_task.quantity}块未施肥的土地。",
                privacy_level=PrivacyLevel.LOW,
                execution_mode=ExecutionMode.LOCAL,
                dependencies=["识别并施肥土地"],
                metadata={
                    "action_type": "verification",
                    "target_quantity": stardojo_task.quantity,
                    "check_repeat": True,
                    "task_type": "fertilize",
                    "do_not_harvest": True
                }
            ),
        ]
    
    def _decompose_harvest_task(self, stardojo_task: Any) -> List[Subtask]:
        """拆解收获任务"""
        is_animal_product = stardojo_task.object.lower() in ['egg', 'milk', 'wool', 'mayo', 'cheese']
        subtasks = []
        if is_animal_product:
            subtasks.extend([
                Subtask(name="进入Coop或Barn建筑", description=f"【关键】{stardojo_task.object}是动物产品，位于Coop或Barn内部。 1.寻找Coop或Barn建筑。 2.移动到建筑门前相邻位置（正下或正侧，不是对角）。 3.面向门方向，使用interact(direction=...)打开门。 4.进入建筑内部。 5.确认已在建筑内。", privacy_level=PrivacyLevel.LOW, execution_mode=ExecutionMode.LOCAL, dependencies=[], metadata={"action_type": "navigation", "target": "building_interior", "building": "Coop_or_Barn", "critical_action": "enter_building", "use_interact": True}),
                Subtask(name=f"寻找{stardojo_task.object}", description=f"【关键】在建筑内部寻找{stardojo_task.quantity}个{stardojo_task.object}。 1.仔细观察建筑内部。 2.查看游戏观察数据中的对象列表。 3.{'蛋通常在鸡巢或地上' if 'egg' in stardojo_task.object.lower() else f'{stardojo_task.object}通常在动物附近'}。 4.记住每个{stardojo_task.object}的位置坐标。", privacy_level=PrivacyLevel.LOW, execution_mode=ExecutionMode.LOCAL, dependencies=["进入Coop或Barn建筑"], metadata={"action_type": "perception", "target": stardojo_task.object, "quantity": stardojo_task.quantity, "perception_required": True}),
                Subtask(name=f"逐个移动到{stardojo_task.object}相邻位置", description=f"【关键】对每个找到的{stardojo_task.object}，移动到其相邻位置（距离为1格）。 1.从观察数据确认{stardojo_task.object}的位置。 2.计算相邻位置（上下左右任意一个）。 3.移动到该相邻位置。 4.确认已站在{stardojo_task.object}相邻格。 5.重复此过程直到所有{stardojo_task.quantity}个都已相邻。", privacy_level=PrivacyLevel.LOW, execution_mode=ExecutionMode.LOCAL, dependencies=[f"寻找{stardojo_task.object}"], metadata={"action_type": "navigation", "target": stardojo_task.object, "adjacency_required": True, "quantity": stardojo_task.quantity, "loop_required": True}),
                Subtask(name=f"执行拾取{stardojo_task.object}", description=f"【关键】对每个相邻的{stardojo_task.object}执行interact交互来拾取。 1.确认当前位置与{stardojo_task.object}相邻（距离为1格）。 2.确定{stardojo_task.object}的相对方向（上/下/左/右）。 3.面向{stardojo_task.object}方向，使用interact(direction='上/下/左/右')执行拾取。 4.观察游戏反馈，确认拾取成功（检查背包中{stardojo_task.object}数量增加）。 5.移动到下一个{stardojo_task.object}，重复步骤1-4直到完成{stardojo_task.quantity}个。", privacy_level=PrivacyLevel.LOW, execution_mode=ExecutionMode.LOCAL, dependencies=[f"逐个移动到{stardojo_task.object}相邻位置"], metadata={"action_type": "action", "tool": "interact", "quantity": stardojo_task.quantity, "loop_until_complete": True, "direction_required": True, "face_target": True})
            ])
        else:
            subtasks.extend([
                Subtask(name="寻找成熟作物", description=f"【关键】寻找{stardojo_task.quantity}个成熟的{stardojo_task.object}。 1.仔细观察农场中的作物。 2.查看游戏观察数据中的作物列表，找到成熟的{stardojo_task.object}。 3.不要收获未成熟的作物。", privacy_level=PrivacyLevel.LOW, execution_mode=ExecutionMode.LOCAL, dependencies=[], metadata={"action_type": "perception", "target": stardojo_task.object, "quantity": stardojo_task.quantity, "perception_required": True}),
                Subtask(name="逐个移动到作物相邻位置", description=f"【关键】对每个成熟的{stardojo_task.object}，移动到其相邻位置。 1.从观察数据确认作物的位置。 2.计算相邻位置。 3.移动到该相邻位置。 4.重复此过程直到所有{stardojo_task.quantity}个都已相邻。", privacy_level=PrivacyLevel.LOW, execution_mode=ExecutionMode.LOCAL, dependencies=["寻找成熟作物"], metadata={"action_type": "navigation", "target": stardojo_task.object, "adjacency_required": True, "quantity": stardojo_task.quantity, "loop_required": True}),
                Subtask(name=f"执行收获{stardojo_task.object}", description=f"【关键】对每个相邻的成熟作物执行interact交互来收获。 1.确认当前位置与作物相邻。 2.确定作物的相对方向。 3.使用interact(direction=...)执行收获。 4.观察游戏反馈。 5.重复步骤直到完成{stardojo_task.quantity}个。", privacy_level=PrivacyLevel.LOW, execution_mode=ExecutionMode.LOCAL, dependencies=["逐个移动到作物相邻位置"], metadata={"action_type": "action", "tool": "interact", "quantity": stardojo_task.quantity, "loop_until_complete": True, "direction_required": True})
            ])
        subtasks.append(Subtask(name="验证收获结果", description=f"【验证】检查是否成功收获了{stardojo_task.quantity}个{stardojo_task.object}。 1.查看背包中{stardojo_task.object}的数量是否增加了{stardojo_task.quantity}个。 2.查看游戏观察数据中的收获进度。", privacy_level=PrivacyLevel.LOW, execution_mode=ExecutionMode.LOCAL, dependencies=[f"执行拾取{stardojo_task.object}" if is_animal_product else f"执行收获{stardojo_task.object}"], metadata={"action_type": "verification", "target_quantity": stardojo_task.quantity}))
        return subtasks
    
    def _decompose_pet_task(self, stardojo_task: Any) -> List[Subtask]:
        """拆解抚摸动物任务"""
        return [
            Subtask(
                name="进入动物建筑",
                description=f"【关键步骤】动物在建筑内部，必须先进入建筑才能找到。执行步骤：1. 观察周围建筑，识别Coop（鸡舍）或Barn（谷仓）的位置。2. 移动到建筑的门前（门通常在建筑下方或侧面）。3. 靠近门后，使用interact()与门交互，打开建筑。4. 进入建筑内部。【重要】不要尝试在建筑外面寻找动物，动物一定在建筑内部。",
                privacy_level=PrivacyLevel.LOW,
                execution_mode=ExecutionMode.LOCAL,
                dependencies=[],
                metadata={
                    "action_type": "navigation",
                    "target": stardojo_task.object,
                    "location_hint": "必须进入Coop或Barn建筑内部",
                    "critical_action": "进入建筑",
                    "navigation_required": True,
                    "building_entry_required": True
                }
            ),
            Subtask(
                name="寻找建筑内的动物",
                description=f"在建筑内部仔细观察，寻找{stardojo_task.quantity}个{stardojo_task.object}。【观察方法】查看游戏观察数据中的'animals'或'pets'列表，确认动物的具体位置坐标。【重要】记住每个动物的位置，以便逐个抚摸。如果建筑内没有足够的动物，可能需要进入其他建筑（如果有多个Coop或Barn）。",
                privacy_level=PrivacyLevel.LOW,
                execution_mode=ExecutionMode.LOCAL,
                dependencies=["进入动物建筑"],
                metadata={
                    "action_type": "perception",
                    "target": stardojo_task.object,
                    "quantity": stardojo_task.quantity,
                    "location_hint": "查看观察数据中的animals/pets列表",
                    "perception_required": True
                }
            ),
            Subtask(
                name="逐个移动到动物相邻位置",
                description=f"对每个找到的动物，执行以下步骤：1. 确定动物的当前位置（从观察数据获取）。2. 计算相邻位置（上下左右任意一个）。3. 移动到该相邻位置。【重要】确保移动到的位置与动物相邻（距离为1格），这样才能进行interact交互。4. 重复此过程，直到所有{stardojo_task.quantity}个动物都已移动到相邻位置。",
                privacy_level=PrivacyLevel.LOW,
                execution_mode=ExecutionMode.LOCAL,
                dependencies=["寻找建筑内的动物"],
                metadata={
                    "action_type": "navigation",
                    "target": stardojo_task.object,
                    "adjacency_required": True,
                    "quantity": stardojo_task.quantity,
                    "loop_required": True
                }
            ),
            Subtask(
                name="执行抚摸动物",
                description=f"【关键】对每个相邻的动物执行interact交互来抚摸它。【执行步骤】1. 确认当前位置与动物相邻（距离为1格）。2. 确定动物的相对方向（上/下/左/右）。3. 【重要】面向动物方向，使用interact(direction='上/下/左/右')与动物交互。4. 观察游戏反馈，确认抚摸成功（通常会看到touched_animal事件或友谊值增加）。5. 移动到下一个动物，重复步骤1-4。【重要】必须使用interact()而不是use()，必须面向正确的方向。需要完成{stardojo_task.quantity}个不同动物的抚摸。",
                privacy_level=PrivacyLevel.LOW,
                execution_mode=ExecutionMode.LOCAL,
                dependencies=["逐个移动到动物相邻位置"],
                metadata={
                    "action_type": "action",
                    "tool": "interact",
                    "quantity": stardojo_task.quantity,
                    "loop_until_complete": True,
                    "direction_required": True,
                    "face_animal": True,
                    "use_interact_not_use": True
                }
            ),
            Subtask(
                name="验证抚摸结果",
                description=f"检查是否成功抚摸了{stardojo_task.quantity}个动物。【验证方法】查看游戏观察数据中动物的'touched_animal'事件或友谊值变化。如果进度未达到目标数量，继续寻找其他动物并抚摸。【完成条件】当抚摸数量达到{stardojo_task.quantity}个时，任务完成。",
                privacy_level=PrivacyLevel.LOW,
                execution_mode=ExecutionMode.LOCAL,
                dependencies=["执行抚摸动物"],
                metadata={
                    "action_type": "verification",
                    "target_quantity": stardojo_task.quantity,
                    "check_event": "touched_animal"
                }
            ),
        ]
    
    def _decompose_open_task(self, stardojo_task: Any) -> List[Subtask]:
        """拆解打开建筑任务"""
        building_name = stardojo_task.object  # 如 "Deluxe Coop"
        return [
            Subtask(
                name="寻找目标建筑",
                description=f"【关键】在农场中寻找{building_name}建筑。执行步骤：1. 从农舍（Farmhouse）附近开始搜索。 2. 查看游戏观察数据中的'buildings'列表，找到{building_name}的位置坐标。 3. 【重要】建筑物通常位于农舍周围，不在地图边缘、河边或森林区域。 4. 避免移动到地图边界（可能导致卡住或无法交互）。 【观察方法】从观察数据中确认{building_name}的确切位置。",
                privacy_level=PrivacyLevel.LOW,
                execution_mode=ExecutionMode.LOCAL,
                dependencies=[],
                metadata={
                    "action_type": "perception",
                    "target": building_name,
                    "search_hint": "near_farmhouse",
                    "avoid_areas": ["river", "forest_edge", "map_boundary"],
                    "perception_required": True
                }
            ),
            Subtask(
                name="移动到建筑门前相邻位置",
                description=f"【关键】移动到{building_name}的门前，并站在门的相邻位置（距离为1格）。 执行步骤： 1. 从观察数据确认{building_name}的位置。 2. 确定门的位置（通常在建筑下方或侧面）。 3. 计算门前的相邻位置（上下左右任意一个）。 4. 移动到该相邻位置。 【重要】必须站在门前相邻的位置才能成功交互。 5. 如果当前位置在地图边缘或河边，先返回农舍附近再重新寻找。 6. 确认已站在门的正下或正侧相邻一格（不是对角）。",
                privacy_level=PrivacyLevel.LOW,
                execution_mode=ExecutionMode.LOCAL,
                dependencies=["寻找目标建筑"],
                metadata={
                    "action_type": "navigation",
                    "target": building_name,
                    "adjacency_required": True,
                    "door_location_hint": "bottom_or_side",
                    "critical_action": "stand_adjacent_to_door",
                    "avoid_boundary": True,
                    "exact_position": "door_adjacent_not_diagonal"
                }
            ),
            Subtask(
                name="面向门执行交互",
                description=f"【关键】对{building_name}的门执行交互操作。 执行步骤： 1. 确认当前位置与门相邻（正下或正侧，不是对角）。 2. 确定门的相对方向（上/下/左/右）。 3. 【重要】面向门的方向，使用interact(direction='上/下/左/右')与门交互。 4. 观察游戏反馈，确认门已打开（检查opening_building状态）。 【重要】必须面向正确的方向才能成功打开门。 如果交互失败，检查是否真的站在门前相邻位置（不是对角）。",
                privacy_level=PrivacyLevel.LOW,
                execution_mode=ExecutionMode.LOCAL,
                dependencies=["移动到建筑门前相邻位置"],
                metadata={
                    "action_type": "interaction",
                    "action": "interact",
                    "direction_required": True,
                    "critical_action": "open_door",
                    "face_door": True,
                    "check_diagonal": False
                }
            ),
            Subtask(
                name="验证建筑打开状态",
                description=f"检查是否成功打开了{building_name}。 【验证方法】查看游戏观察数据中{building_name}的'opening_building'状态，或观察游戏画面中建筑是否已打开。 如果打开失败，返回上一步重新尝试交互。",
                privacy_level=PrivacyLevel.LOW,
                execution_mode=ExecutionMode.LOCAL,
                dependencies=["面向门执行交互"],
                metadata={
                    "action_type": "verification",
                    "check_status": "opening_building"
                }
            ),
        ]
    
    def _decompose_fill_task(self, stardojo_task: Any) -> List[Subtask]:
        """拆解填充任务（如填充宠物碗、填充饮水槽）"""
        target_object = stardojo_task.object
        tool = stardojo_task.tool
        subtasks = []
        if "Pet" in target_object or "pet" in target_object.lower():
            subtasks.extend([
                Subtask(name="装备浇水壶", description=f"【关键】装备{tool}到手中。 1.打开背包。 2.找到{tool}（通常在工具栏中）。 3.使用choose_item(slot_index)切换到{tool}的槽位。 4.确认{tool}已装备（检查Item in your hand显示{tool}）。 【重要】必须装备{tool}才能给宠物碗加水。", privacy_level=PrivacyLevel.LOW, execution_mode=ExecutionMode.LOCAL, dependencies=[], metadata={"action_type": "inventory", "item": tool, "critical_action": "equip_tool", "use_choose_item": True}),
                Subtask(name="检查浇水壶是否有水", description=f"检查{tool}中是否有水。 如果壶是空的，需要先到水源装水。 如果壶已有水，可以跳过下一步直接去找宠物碗。", privacy_level=PrivacyLevel.LOW, execution_mode=ExecutionMode.LOCAL, dependencies=["装备浇水壶"], metadata={"action_type": "perception", "check": "tool_status", "item": tool}),
                Subtask(name="若壶空则到水源装水", description=f"【关键】如果{tool}是空的，需要先到水源装水。 1.寻找水源（通常在农场附近）。 2.移动到水源相邻位置。 3.面向水源方向，使用{tool}对水源执行use(direction=...)动作装水。 4.确认{tool}已装满水。", privacy_level=PrivacyLevel.LOW, execution_mode=ExecutionMode.LOCAL, dependencies=["检查浇水壶是否有水"], metadata={"action_type": "action", "action": "fill_tool", "item": tool, "conditional": True, "direction_required": True}),
                Subtask(name="离开农舍到农场", description="【关键】离开农舍内部，到农场外面。 宠物碗位于农舍门外的农场区域。 1.找到农舍门。 2.移动到门前相邻位置。 3.面向门方向，使用interact(direction=...)打开门。 4.走出农舍到农场外。 5.确认已在农舍门外的农场区域。", privacy_level=PrivacyLevel.LOW, execution_mode=ExecutionMode.LOCAL, dependencies=["若壶空则到水源装水"], metadata={"action_type": "navigation", "target": "farm_outdoor", "hint": "exit_farmhouse", "use_interact": True})
            ])
        if "Feeding" in target_object or "Bench" in target_object:
            subtasks.extend([
                Subtask(name="装备饲料", description=f"【关键】装备{tool}到手中。 1.打开背包。 2.找到{tool}（通常在库存中）。 3.使用choose_item(slot_index)切换到{tool}的槽位。 4.确认{tool}已装备（检查Item in your hand显示{tool}）。 【重要】必须装备{tool}才能填充Feeding Bench。", privacy_level=PrivacyLevel.LOW, execution_mode=ExecutionMode.LOCAL, dependencies=[], metadata={"action_type": "inventory", "item": tool, "critical_action": "equip_tool", "use_choose_item": True}),
                Subtask(name="进入Coop或Barn建筑", description=f"【关键】Feeding Bench位于Coop或Barn内部，必须先进入建筑。 1.寻找Coop或Barn建筑。 2.移动到建筑门前相邻位置（正下或正侧，不是对角）。 3.面向门方向，使用interact(direction=...)打开门。 4.进入建筑内部。 5.确认已在建筑内。", privacy_level=PrivacyLevel.LOW, execution_mode=ExecutionMode.LOCAL, dependencies=["装备饲料"], metadata={"action_type": "navigation", "target": "building_interior", "building": "Coop_or_Barn", "critical_action": "enter_building", "use_interact": True})
            ])
        subtasks.extend([
            Subtask(name=f"寻找{target_object}", description=f"【关键】在相应位置寻找{target_object}。 1.仔细观察周围环境。 2.查看游戏观察数据中的对象列表。 3.确定{target_object}的具体位置坐标。 4.记住位置以便移动到相邻格。 【位置提示】{'宠物碗通常在农舍门外的农场区域' if 'Pet' in target_object else 'Feeding Bench通常在Coop或Barn内部'}", privacy_level=PrivacyLevel.LOW, execution_mode=ExecutionMode.LOCAL, dependencies=["离开农舍到农场" if "Pet" in target_object else "进入Coop或Barn建筑"], metadata={"action_type": "perception", "target": target_object, "perception_required": True}),
            Subtask(name=f"移动到{target_object}相邻位置", description=f"【关键】移动到{target_object}的相邻位置（距离为1格）。 1.从观察数据确认{target_object}的位置。 2.计算相邻位置。 3.移动到该相邻位置。 4.确认已站在{target_object}相邻格。 【重要】必须相邻才能成功使用物品。", privacy_level=PrivacyLevel.LOW, execution_mode=ExecutionMode.LOCAL, dependencies=[f"寻找{target_object}"], metadata={"action_type": "navigation", "target": target_object, "adjacency_required": True}),
        ])
        fill_desc = f"【关键】对{target_object}执行填充操作。 1.确认已装备{tool}。 2.确认已站在{target_object}相邻位置（距离为1格）。 3.确定{target_object}的相对方向。 4.面向{target_object}方向，使用use(direction=...)执行填充。 5.观察游戏反馈确认填充成功。 【重要】" + ("对Feeding Bench需要连续多次use()直到显示满状态，不要只执行一次就离开" if 'Feeding' in target_object or 'Bench' in target_object else "对Pet Bowl执行一次use()即可") + "。"
        subtasks.extend([
            Subtask(name="执行填充操作", description=fill_desc, privacy_level=PrivacyLevel.LOW, execution_mode=ExecutionMode.LOCAL, dependencies=[f"移动到{target_object}相邻位置"], metadata={"action_type": "action", "action": "use", "item": tool, "direction_required": True, "loop_if_needed": "Feeding" in target_object or "Bench" in target_object, "continuous_use": "Feeding" in target_object or "Bench" in target_object}),
            Subtask(name="验证填充结果", description=f"【验证】检查{target_object}是否已成功填充。 1.查看游戏观察数据中{target_object}的状态。 2.观察游戏画面中{target_object}的视觉变化。 3.如果未成功，返回上一步重新尝试。 【完成条件】当{target_object}显示为满状态时，任务完成。", privacy_level=PrivacyLevel.LOW, execution_mode=ExecutionMode.LOCAL, dependencies=["执行填充操作"], metadata={"action_type": "verification", "check_status": "full"})
        ])
        return subtasks
    
    def _decompose_build_task(self, stardojo_task: Any) -> List[Subtask]:
        """拆解建造/移动建筑任务"""
        building_type = stardojo_task.object
        return [
            Subtask(
                name="检查资源",
                description=f"检查建造{building_type}所需的资源和金币",
                privacy_level=PrivacyLevel.LOW,
                execution_mode=ExecutionMode.LOCAL,
                dependencies=[],
                metadata={"action_type": "perception", "check": "resources"}
            ),
            Subtask(
                name="打开建造菜单",
                description="打开建造菜单或移动建筑菜单",
                privacy_level=PrivacyLevel.LOW,
                execution_mode=ExecutionMode.LOCAL,
                dependencies=["检查资源"],
                metadata={"action_type": "interaction", "action": "open_menu"}
            ),
            Subtask(
                name="选择建筑位置",
                description=f"选择一个合适的位置建造或移动{building_type}",
                privacy_level=PrivacyLevel.LOW,
                execution_mode=ExecutionMode.LOCAL,
                dependencies=["打开建造菜单"],
                metadata={"action_type": "interaction", "action": "select_position"}
            ),
            Subtask(
                name="确认建造",
                description="确认并执行建造或移动操作",
                privacy_level=PrivacyLevel.LOW,
                execution_mode=ExecutionMode.LOCAL,
                dependencies=["选择建筑位置"],
                metadata={"action_type": "interaction", "action": "confirm"}
            ),
            Subtask(
                name="验证建造结果",
                description="检查建筑是否成功完成",
                privacy_level=PrivacyLevel.LOW,
                execution_mode=ExecutionMode.LOCAL,
                dependencies=["确认建造"],
                metadata={"action_type": "verification"}
            ),
        ]
    
    def _decompose_generic_task(self, stardojo_task: Any) -> List[Subtask]:
        """通用任务拆解"""
        return [
            Subtask(
                name="任务分析",
                description=f"分析任务要求: {stardojo_task.llm_description}",
                privacy_level=PrivacyLevel.LOW,
                execution_mode=ExecutionMode.LOCAL,
                dependencies=[],
                metadata={"action_type": "analysis"}
            ),
            Subtask(
                name="执行任务",
                description=f"执行{stardojo_task.evaluator}类型的任务",
                privacy_level=PrivacyLevel.LOW,
                execution_mode=ExecutionMode.LOCAL,
                dependencies=["任务分析"],
                metadata={"action_type": "action", "evaluator": stardojo_task.evaluator}
            ),
            Subtask(
                name="验证结果",
                description="验证任务完成情况",
                privacy_level=PrivacyLevel.LOW,
                execution_mode=ExecutionMode.LOCAL,
                dependencies=["执行任务"],
                metadata={"action_type": "verification"}
            ),
        ]
    
    def extract_action_plan(self, subtasks: List[Subtask]) -> List[Dict[str, Any]]:
        """
        从子任务中提取可执行的动作计划
        
        Args:
            subtasks: 子任务列表
            
        Returns:
            List[Dict]: 动作计划列表
        """
        action_plan = []
        
        for subtask in subtasks:
            action = {
                "name": subtask.name,
                "description": subtask.description,
                "action_type": subtask.metadata.get("action_type", "generic"),
                "dependencies": subtask.dependencies,
                "metadata": subtask.metadata,
            }
            action_plan.append(action)
        
        logger.info(f"📋 已提取 {len(action_plan)} 个动作")
        return action_plan

