"""
里程碑状态转移图（StateTransitionGraph）

目标：让“起点/终点固定，但中间状态可复用/可跳转/可随机探索”。

设计要点：
- 节点：抽象里程碑状态（用 state_label 唯一标识）
- 边：子任务（Subtask）作为“转移算子”，携带 subtask_id/name 等信息

说明：这里保持实现克制，先把数据结构与基础构建能力落地；
真正的“环境->state_label 匹配器”由具体环境适配器（TDW/TaskBench/StarDojo）提供。
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Dict, List, Optional, Any, Tuple

from ..models.subtask import Subtask
from ..utils.logger import default_logger as logger


@dataclass(frozen=True)
class MilestoneState:
    """里程碑状态节点"""

    label: str


@dataclass
class TransitionEdge:
    """状态转移边（由子任务触发）"""

    from_state: str
    to_state: str
    subtask_id: str
    subtask_name: str
    metadata: Dict[str, Any]


class StateTransitionGraph:
    """
    轻量状态转移图：用 dict 存 adjacency，避免引入额外依赖。
    """

    def __init__(self):
        self.states: Dict[str, MilestoneState] = {}
        self.out_edges: Dict[str, List[TransitionEdge]] = {}
        self.in_edges: Dict[str, List[TransitionEdge]] = {}

    def _get_or_create_state(self, label: str) -> MilestoneState:
        if label not in self.states:
            self.states[label] = MilestoneState(label=label)
            self.out_edges[label] = []
            self.in_edges[label] = []
        return self.states[label]

    def add_transition(self, subtask: Subtask):
        """
        从 Subtask 上的 pre_state_label/post_state_label 构建边。
        若标签缺失则跳过（不强制要求每个子任务都有状态标签，便于渐进迁移）。
        """

        pre = (subtask.pre_state_label or "").strip() if subtask.pre_state_label else None
        post = (subtask.post_state_label or "").strip() if subtask.post_state_label else None
        if not pre or not post:
            return

        self._get_or_create_state(pre)
        self._get_or_create_state(post)

        edge = TransitionEdge(
            from_state=pre,
            to_state=post,
            subtask_id=subtask.subtask_id,
            subtask_name=subtask.name,
            metadata={
                # 保持轻量：只存一小部分信息用于检索/调试
                "execution_mode": subtask.execution_mode.value if subtask.execution_mode else None,
                "complexity_score": subtask.complexity_score,
                "deps": list(subtask.dependencies),
                **(subtask.metadata or {}),
            },
        )
        self.out_edges[pre].append(edge)
        self.in_edges[post].append(edge)

    def build_from_subtasks(self, subtasks: List[Subtask]):
        for st in subtasks:
            self.add_transition(st)
        logger.info(f"里程碑状态图构建完成: states={len(self.states)}")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "states": list(self.states.keys()),
            "out_edges": {
                k: [asdict(e) for e in v] for k, v in self.out_edges.items()
            },
        }

    def get_outgoing(self, state_label: str) -> List[TransitionEdge]:
        return list(self.out_edges.get(state_label, []))

    def get_incoming(self, state_label: str) -> List[TransitionEdge]:
        return list(self.in_edges.get(state_label, []))


