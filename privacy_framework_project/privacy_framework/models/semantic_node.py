"""
语义节点数据模型 - DeepPlanner 语义拓扑图的核心组件

语义节点对应 DeepPlanner 的 semantic regions，表示任务空间中的语义区域
（如房间、区域、交互点、库存区等）
"""
from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional
import uuid


@dataclass
class SemanticNode:
    """
    语义节点 - 表示任务空间中的语义区域
    
    对应 DeepPlanner 的 semantic regions：
    - nodes = semantic regions (房间、区域、交互点等)
    - edges = traversable connections (可导航连接)
    """
    semantic_type: str  # 语义类型: "room", "area", "location", "interaction_point", "inventory_zone"
    semantic_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""  # 区域名称，如 "farm_area", "house", "shop"
    properties: Dict[str, Any] = field(default_factory=dict)  # 区域属性
    topological_edges: List[str] = field(default_factory=list)  # 连接的语义节点 ID 列表
    position: Optional[List[float]] = None  # 位置坐标（可选）
    metadata: Dict[str, Any] = field(default_factory=dict)  # 额外元数据
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "semantic_id": self.semantic_id,
            "semantic_type": self.semantic_type,
            "name": self.name,
            "properties": self.properties,
            "topological_edges": self.topological_edges,
            "position": self.position,
            "metadata": self.metadata,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SemanticNode":
        """从字典创建"""
        return cls(
            semantic_type=data["semantic_type"],
            semantic_id=data.get("semantic_id", str(uuid.uuid4())),
            name=data.get("name", ""),
            properties=data.get("properties", {}),
            topological_edges=data.get("topological_edges", []),
            position=data.get("position"),
            metadata=data.get("metadata", {}),
        )

