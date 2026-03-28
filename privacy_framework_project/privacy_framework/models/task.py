"""
任务数据模型
"""
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from enum import Enum
import uuid
from datetime import datetime


class TaskType(Enum):
    """任务类型枚举"""
    DIALOGUE = "dialogue"  # 对话系统
    DOCUMENT_SUMMARY = "document_summary"  # 文档摘要
    IMAGE_UNDERSTANDING = "image_understanding"  # 图像理解
    PLANNING = "planning"  # 规划任务
    GENERAL = "general"  # 通用任务


class TaskStatus(Enum):
    """任务状态枚举"""
    PENDING = "pending"
    DECOMPOSING = "decomposing"
    EXECUTING = "executing"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class Task:
    """主任务数据模型"""
    description: str
    task_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    task_type: TaskType = TaskType.GENERAL
    status: TaskStatus = TaskStatus.PENDING
    created_at: datetime = field(default_factory=datetime.now)
    metadata: Dict[str, Any] = field(default_factory=dict)
    subtasks: List['Subtask'] = field(default_factory=list)
    result: Optional[Any] = None
    
    def add_subtask(self, subtask: 'Subtask'):
        """添加子任务"""
        self.subtasks.append(subtask)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "task_id": self.task_id,
            "description": self.description,
            "task_type": self.task_type.value,
            "status": self.status.value,
            "created_at": self.created_at.isoformat(),
            "metadata": self.metadata,
            "subtasks": [st.to_dict() for st in self.subtasks],
            "result": self.result,
        }
