"""
子任务数据模型
"""
from dataclasses import dataclass, field
from typing import Dict, Any, Optional, List
from enum import Enum
import uuid


class ExecutionMode(Enum):
    """执行模式枚举"""
    LOCAL = "local"  # 本地执行
    CLOUD = "cloud"  # 云端执行
    SANITIZED_CLOUD = "sanitized_cloud"  # 脱敏后云端执行
    SECURE_CONTAINER = "secure_container"  # 安全容器执行


class PrivacyLevel(Enum):
    """隐私级别枚举"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


@dataclass
class Subtask:
    """子任务数据模型"""
    name: str
    description: str
    subtask_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    execution_mode: Optional[ExecutionMode] = None
    complexity_score: float = 0.0
    preferred_mode: Optional[str] = None  # 偏好执行模式 ("cloud", "local", "secure")
    # ------------------------------
    # 里程碑状态（用于"状态可转化/可复用"）
    # ------------------------------
    pre_state_label: Optional[str] = None
    post_state_label: Optional[str] = None

    # 兼容字段：历史代码里可能仍会读这些字段，但框架不再执行"隐私评估"
    privacy_level: Optional[PrivacyLevel] = None
    privacy_risk_score: float = 0.0
    dependencies: List[str] = field(default_factory=list)  # 依赖的其他子任务ID
    result: Optional[Any] = None
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "subtask_id": self.subtask_id,
            "name": self.name,
            "description": self.description,
            "execution_mode": self.execution_mode.value if self.execution_mode else None,
            "complexity_score": self.complexity_score,
            "preferred_mode": self.preferred_mode,
            "pre_state_label": self.pre_state_label,
            "post_state_label": self.post_state_label,
            "privacy_level": self.privacy_level.value if self.privacy_level else None,
            "privacy_risk_score": self.privacy_risk_score,
            "dependencies": self.dependencies,
            "result": self.result,
            "error": self.error,
            "metadata": self.metadata,
        }
