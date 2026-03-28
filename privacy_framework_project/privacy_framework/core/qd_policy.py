"""
QD policy utilities.

Goal:
- Upgrade "global best plan" usage into a state-conditioned preference:
  given current abstract state label s, derive a suitable suffix plan.

This keeps the current MAP-Elites training artifact (qd_repertoire.json) compatible,
while making the online application closer to a policy π(s) → a.
"""

from __future__ import annotations

from typing import List, Optional, Dict


# TDW milestones used by the integration decomposers.
# These labels are already used as Subtask.pre_state_label / post_state_label.
TDW_FOOD_PHASES: List[str] = [
    "identify_target",
    "navigate_to_object",
    "grasp_object",
    "adjust_orientation",
    "navigate_to_goal",
    "place_object",
    "verify",
]

TDW_STUFF_PHASES: List[str] = [
    "identify_target",
    "navigate_to_object",
    "grasp_object",
    "adjust_orientation",
    "navigate_to_goal",
    "place_object",
    "verify",
]


def _phase_to_subtask_id(phase: str, *, task_flavor: str) -> Optional[str]:
    """
    Map an abstract milestone label to a canonical subtask id.

    Rationale:
    - In the current TDW integration, Food tasks use fixed ids f1..f5.
    - For online conditioning, we need a lightweight bridge: phase → representative id.
    - If the mapping is missing, caller will fall back to the global best plan.
    """
    phase = (phase or "").strip()
    if not phase:
        return None

    if task_flavor == "food":
        # Food decomposer currently creates:
        # f1: 识别目标食物 (identify_target)
        # f2: 导航到食物位置 (navigate_to_object)
        # f3: 抓取食物 (grasp_object)
        # f4: 导航到目标位置 (navigate_to_goal)
        # f5: 放置食物 (place_object)
        mapping: Dict[str, str] = {
            "identify_target": "f1",
            "navigate_to_object": "f2",
            "grasp_object": "f3",
            "navigate_to_goal": "f4",
            "place_object": "f5",
            # optional/verify are not explicit subtasks in the simplified food rules
            "adjust_orientation": "f3",
            "verify": "f5",
        }
        return mapping.get(phase)

    # Stuff tasks currently do not have fixed short ids in all branches.
    # We still support a conservative mapping if users decide to add s1.. later.
    if task_flavor == "stuff":
        mapping = {
            "identify_target": "s1",
            "navigate_to_object": "s2",
            "grasp_object": "s3",
            "adjust_orientation": "s4",
            "navigate_to_goal": "s5",
            "place_object": "s6",
            # In our canonical Stuff template we use s1..s6.
            # Fold the optional verification phase into the final placement step.
            "verify": "s6",
        }
        return mapping.get(phase)

    return None


def canonical_remaining_subtask_ids(
    current_state_label: Optional[str],
    task_flavor: str = "food",
) -> List[str]:
    """
    当前里程碑状态下，规范子任务 ID 序列中「从当前阶段到结束」的后缀。

    用于在线计算 QD 模板 suffix 与「当前还应完成的子任务链」的 overlap。
    """
    if task_flavor == "food":
        full = ["f1", "f2", "f3", "f4", "f5"]
    elif task_flavor == "stuff":
        full = ["s1", "s2", "s3", "s4", "s5", "s6"]
    else:
        return []

    if not current_state_label:
        return list(full)

    anchor = _phase_to_subtask_id(current_state_label.strip(), task_flavor=task_flavor)
    if anchor and anchor in full:
        return full[full.index(anchor) :]
    return list(full)


def derive_state_conditioned_suffix_plan(
    *,
    best_plan: List[str],
    current_state_label: Optional[str],
    task_flavor: str = "food",
) -> List[str]:
    """
    Given a global best plan (sequence of subtask ids), derive a suffix plan
    conditioned on the current abstract state label.

    This implements a lightweight state-conditioned policy:
      π(s) → "what to do next" (represented as an ordered list of subtask ids)
    """
    if not best_plan:
        return []
    if not current_state_label:
        return list(best_plan)

    anchor_id = _phase_to_subtask_id(current_state_label, task_flavor=task_flavor)
    if not anchor_id:
        return list(best_plan)

    try:
        k = best_plan.index(anchor_id)
        return list(best_plan[k:])
    except ValueError:
        # If anchor isn't inside the plan, just keep the original plan.
        return list(best_plan)

