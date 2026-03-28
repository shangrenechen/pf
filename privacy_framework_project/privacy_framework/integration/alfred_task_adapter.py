"""
ALFRED任务适配器 - 将ALFRED任务格式转换为框架的任务格式
"""

from typing import Dict, Any, List, Optional
from ..models.task import Task, TaskType
from ..models.subtask import Subtask, ExecutionMode, PrivacyLevel
from ..utils.logger import default_logger as logger


class ALFREDTaskAdapter:
    """
    将ALFRED的任务格式转换为privacy_framework的任务格式
    
    ALFRED任务格式（JSON）:
    {
        "task_id": "...",
        "task_type": "pick_and_place_simple",
        "pddl_params": {...},
        "instructions": [
            {"instruction": "Go to the microwave", "idx": 0},
            {"instruction": "Open the microwave", "idx": 1},
            ...
        ],
        "turk_annotations": {
            "anns": [
                {
                    "high_descs": ["Put a clean rag on the top shelf..."],
                    "task_desc": "Put a clean rag on the top shelf of a barred rack."
                }
            ]
        }
    }
    
    框架任务格式:
    - description: 任务描述（goal + step-by-step instructions）
    - task_type: 任务类型 (TaskType枚举)
    - subtasks: 子任务列表（由TaskManager拆解生成）
    """
    
    # ALFRED任务类型到框架任务类型的映射
    TASK_TYPE_MAPPING = {
        "pick_and_place_simple": TaskType.GENERAL,
        "pick_clean_then_place_in_recep": TaskType.GENERAL,
        "pick_heat_then_place_in_recep": TaskType.GENERAL,
        "pick_cool_then_place_in_recep": TaskType.GENERAL,
        "pick_two_obj_and_place": TaskType.GENERAL,
        "look_at_obj_in_light": TaskType.GENERAL,
        "pick_and_place_with_movable_recep": TaskType.GENERAL,
    }
    
    def __init__(self):
        logger.info("ALFRED任务适配器已初始化")
    
    def adapt_task(self, alfred_task: Dict[str, Any]) -> Task:
        """
        将ALFRED任务转换为框架任务
        
        Args:
            alfred_task: ALFRED任务字典（JSON格式）
            
        Returns:
            Task: 框架的任务对象
        """
        # 提取任务ID
        task_id = alfred_task.get("task_id", "unknown")
        
        # 提取任务类型
        alfred_task_type = alfred_task.get("task_type", "pick_and_place_simple")
        task_type = self.TASK_TYPE_MAPPING.get(alfred_task_type, TaskType.GENERAL)
        
        # 构建任务描述（goal + step-by-step instructions）
        description = self._build_task_description(alfred_task)
        
        # 创建任务对象
        task = Task(description=description, task_type=task_type)
        task.task_id = task_id
        
        # 保存原始ALFRED任务信息到metadata
        task.metadata = {
            "source": "alfred",
            "alfred_task_id": task_id,
            "alfred_task_type": alfred_task_type,
            "pddl_params": alfred_task.get("pddl_params", {}),
            "instructions": alfred_task.get("instructions", []),
            "scene": alfred_task.get("scene", {}),
            "traj_data": {
                "dataset": alfred_task.get("dataset", ""),
                "split": alfred_task.get("split", ""),
            }
        }
        
        logger.info(f"✅ 已适配ALFRED任务: {task_id} ({alfred_task_type})")
        logger.debug(f"任务描述: {description[:100]}...")
        
        return task
    
    def _build_task_description(self, alfred_task: Dict[str, Any]) -> str:
        """
        构建任务描述，包含high-level goal和step-by-step instructions
        
        Args:
            alfred_task: ALFRED任务字典
            
        Returns:
            str: 完整的任务描述
        """
        parts = []
        
        # 1. High-level goal（如果有）
        turk_annotations = alfred_task.get("turk_annotations", {})
        if turk_annotations and "anns" in turk_annotations and len(turk_annotations["anns"]) > 0:
            task_desc = turk_annotations["anns"][0].get("task_desc", "")
            if task_desc:
                parts.append(f"Goal: {task_desc}")
        
        # 2. Step-by-step instructions
        instructions = alfred_task.get("instructions", [])
        if instructions:
            parts.append("\nStep-by-step instructions:")
            # 按idx排序
            sorted_instructions = sorted(instructions, key=lambda x: x.get("idx", 0))
            for inst in sorted_instructions:
                instruction_text = inst.get("instruction", "")
                if instruction_text:
                    parts.append(f"- {instruction_text}")
        
        # 如果没有找到描述，使用task_type作为fallback
        if not parts:
            task_type = alfred_task.get("task_type", "unknown_task")
            parts.append(f"Complete the task: {task_type}")
        
        return "\n".join(parts)
    
    def extract_goal_description(self, alfred_task: Dict[str, Any]) -> str:
        """
        提取high-level goal描述（用于LLM规划）
        
        Args:
            alfred_task: ALFRED任务字典
            
        Returns:
            str: Goal描述
        """
        turk_annotations = alfred_task.get("turk_annotations", {})
        if turk_annotations and "anns" in turk_annotations and len(turk_annotations["anns"]) > 0:
            return turk_annotations["anns"][0].get("task_desc", "")
        return ""
    
    def extract_step_instructions(self, alfred_task: Dict[str, Any]) -> List[str]:
        """
        提取step-by-step instructions列表
        
        Args:
            alfred_task: ALFRED任务字典
            
        Returns:
            List[str]: 指令列表
        """
        instructions = alfred_task.get("instructions", [])
        sorted_instructions = sorted(instructions, key=lambda x: x.get("idx", 0))
        return [inst.get("instruction", "") for inst in sorted_instructions if inst.get("instruction")]

