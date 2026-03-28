"""
基于任务混合拆解反馈框架的 TDW Agent

通过替换 tdw_mat 原始 lm_agent 的 LLM.run()，把 TaskManager 的
分解/隐私评估/模型选择能力注入 TDW 决策流程，同时复用官方的
导航、抓取、放置等低层逻辑。
"""

import os
import random
import re
import sys
import time
import json
import hashlib
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple, Set

TDW_MAT_PATH = r"C:\COELA\CoELA-master\CoELA-master\tdw_mat"
TDW_GYM_PATH = os.path.join(TDW_MAT_PATH, "tdw-gym")

if TDW_MAT_PATH not in sys.path:
    sys.path.insert(0, TDW_MAT_PATH)
if TDW_GYM_PATH not in sys.path:
    sys.path.insert(0, TDW_GYM_PATH)

from ..core.task_manager import TaskManager
from ..core.qd_policy import (
    canonical_remaining_subtask_ids,
    derive_state_conditioned_suffix_plan,
)
from ..core.feedback_loop import FeedbackLoop, FeedbackType, PlanAdjuster, Feedback
from ..models.task import TaskType
from ..utils.logger import default_logger as logger
from .path_planner import PathPlanner, PathCandidate, Coordinate
from .path_planner import PathVisualizer  # 🆕 添加路径可视化器
from .tdw_coordinate_mapper import TdwCoordinateMapper
from .tdw_task_decomposer import TdwTaskDecomposer  # 🆕 TDW专用拆解器
from .tdw_task_manager import TdwTaskManager  # 🆕 TDW专用管理器
from pathlib import Path

from lm_agent import lm_agent as BaseLMAgent

# 🆕 导入LLM类用于重用prompt生成方法
try:
    from LLM.LLM import LLM
    LLM_AVAILABLE = True
except ImportError:
    LLM_AVAILABLE = False
    logger.warning("LLM.LLM 未导入，将使用简化版prompt生成")


@dataclass
class PlanStep:
    """PF 版 Plan 元素，兼容 PlanAdjuster 接口。"""
    name: str
    raw_text: str
    metadata: Dict[str, Any] = field(default_factory=dict)


class PFDecisionMaker:
    """任务混合拆解反馈框架驱动的决策器，替代原始 LLM 类。"""

    def __init__(self, agent_id: int, lm_id: str, config: Optional[Dict[str, Any]] = None, 
                 llm_helper_args: Optional[Any] = None, max_frames: int = 3000):
        """
        初始化PF决策器
        
        Args:
            agent_id: Agent ID
            lm_id: LLM模型ID
            config: PF框架配置
            llm_helper_args: LLM辅助实例的参数（用于重用LLM.py的方法）
            max_frames: 最大步数（用于状态描述中的步数显示）
        """
        self.agent_id = agent_id
        self.agent_name = "Alice" if agent_id == 0 else "Bob"
        self.oppo_name = "Alice" if agent_id == 1 else "Bob"
        self.lm_id = lm_id
        self.max_frames = max_frames  # 🆕 保存最大步数
        
        # 🆕 创建LLM辅助实例（仅用于生成prompt，不用于推理）
        self.llm_helper = None
        if LLM_AVAILABLE and llm_helper_args is not None:
            try:
                self.llm_helper = LLM(
                    source=llm_helper_args.source,
                    lm_id=lm_id,
                    prompt_template_path=llm_helper_args.prompt_template_path,
                    communication=llm_helper_args.communication,
                    cot=llm_helper_args.cot,
                    sampling_parameters=llm_helper_args,
                    agent_id=agent_id
                )
                logger.info("✅ LLM辅助实例已创建（用于prompt对齐）")
            except Exception as e:
                logger.warning(f"⚠️ 创建LLM辅助实例失败: {e}，将使用简化版prompt")
                self.llm_helper = None
        else:
            if not LLM_AVAILABLE:
                logger.warning("⚠️ LLM.LLM不可用，将使用简化版prompt生成")
            if llm_helper_args is None:
                logger.warning("⚠️ 未提供llm_helper_args，将使用简化版prompt生成")
        
        # 🆕 从 config 中获取模型ID和拆解模式（如果配置了）
        model = config.get("lm_id") if config else None
        decomposer_mode = config.get("decomposer_mode", "llm") if config else "llm"
        
        # 🆕 使用TDW专用任务管理器（集成路径规划 + 性能优化）
        # 🚀 启用快速模式：跳过不必要的步骤，提升执行速度
        # 🆕 启用合并执行模式：4个子任务合并为1次LLM调用
        enable_merged_execution = config.get("enable_merged_execution", False) if config else False
        compress_prompt = config.get("compress_prompt", True) if config else True  # 默认启用压缩
        
        self.task_manager = TdwTaskManager(
            config=config,
            enable_parallel=True,  # 保留并行执行
            max_workers=2,
            fast_mode=True,  # 🆕 启用快速模式
            model=model,
            decomposer_mode=decomposer_mode,  # 🆕 使用配置的拆解模式
            enable_merged_execution=enable_merged_execution,  # 🆕 启用合并执行模式
            compress_prompt=compress_prompt,  # 🆕 启用prompt压缩
        )
        
        # 🆕 替换拆解器为TDW专用拆解器（能识别导航需求），使用相同的拆解模式
        self.task_manager.decomposer = TdwTaskDecomposer(
            mode=decomposer_mode,
            config=config,
            model=self.lm_id,
        )
        
        # 🆕 路径规划组件
        # 🚀 轻量模式：只保留1条候选路径
        path_k = config.get("path_candidates", 1) if config else 1
        self.path_planner = PathPlanner(default_k=path_k)
        self.coordinate_mapper = TdwCoordinateMapper()
        # 🆕 路径可视化器（用于保存路径可视化文件）
        # 🚀 轻量模式：可视化通过配置显式打开
        enable_path_visualization = config.get("enable_path_visualization", False) if config else False
        if enable_path_visualization:
            self.path_visualizer = PathVisualizer(output_dir=Path("path_visualizations"))
            logger.info("✅ 路径可视化已启用（通过配置）")
        else:
            self.path_visualizer = None
            logger.info("⚡ 轻量模式：路径可视化已禁用（通过配置）")
        
        # 🚀 轻量模式：限制为导航动作生成路径的数量
        self.max_navigation_actions_for_paths = config.get("max_navigation_actions_for_paths", 2) if config else 2
        
        # 存储当前路径候选（用于LLM选择）
        self.current_path_candidates: Dict[str, List[PathCandidate]] = {}
        
        # 🚀 性能优化：决策模式缓存
        # ⚠️ 注意：任务拆解是框架核心功能，必须保留（提高任务成功率）
        # 轻量优化只针对路径、可视化、反馈阈值等部分
        self.use_lightweight_mode = config.get("use_lightweight_mode", False) if config else False  # 默认关闭（保留任务拆解）
        self._last_task_hash = None  # 缓存任务描述hash，避免重复拆解
        self._graph_generated = False  # 标记是否已生成可视化图
        self._decision_cache: Dict[str, Any] = {}  # 决策缓存

        self.total_decisions = 0
        self.total_tokens = 0
        self.decision_times: List[float] = []
        self.goal_desc = ""
        self.goal_objects: Dict[str, int] = {}  # 🆕 保存目标物体（用于进度评估）
        self.rooms: List[str] = []
        
        # 🆕 指标收集（用于计算推理时间）
        self.inference_times: List[float] = []

        # 🆕 反馈与计划调整组件
        # 🚀 轻量模式：放宽进度停滞反馈阈值（避免频繁重新规划）
        progress_stall_threshold = config.get("progress_stall_threshold", 10) if config else 10  # 默认10次（原来是3-5次）
        # 进度停滞时「清空计划强制重新规划」的阈值，默认 10，避免 3 次就清空导致 LLM_plan 调用过于频繁
        self.progress_stall_clear_plan_threshold = config.get("progress_stall_clear_plan_threshold", 10) if config else 10
        self.feedback_loop = FeedbackLoop(stuck_threshold=progress_stall_threshold, efficiency_threshold=0.4)
        self.plan_adjuster = PlanAdjuster()
        self.current_plan_steps: List[PlanStep] = []
        self.last_feedback: Optional[Feedback] = None
        
        # 🆕 徘徊检测相关
        self._oscillation_history: List[Tuple[str, str]] = []  # 记录已检测到的徘徊
        self._action_history_for_oscillation: List[str] = []  # 用于徘徊检测的动作历史
        self._last_room: Optional[str] = None  # 上次的房间（用于探索停滞检测）
        self._last_rooms_explored: Dict = {}  # 上次的探索状态（用于探索停滞检测）

        # 🆕 QD 在线偏好（用于影响动作选择/导航候选/plan adjust）
        self.qd_enabled = bool(config.get("enable_qd_online", False)) if config else False
        self.qd_repertoire_path = (config.get("qd_repertoire_path") if config else None)
        self.qd_task_flavor = str(config.get("qd_task_flavor", "food")) if config else "food"
        self.qd_prompt_template_top_n = int(config.get("qd_prompt_template_top_n", 3)) if config else 3
        # max_overlap：与规范剩余子任务链算 LCS；hash：旧版确定性槽位
        self.qd_prompt_template_selection = str(
            config.get("qd_prompt_template_selection", "max_overlap")
        ) if config else "max_overlap"
        # 进度停滞时排除「上一模板」，从池中换一条（与 FeedbackLoop.progress_stall_counter 联动）
        self.qd_prompt_switch_on_stall = bool(config.get("qd_prompt_switch_on_stall", True)) if config else True
        self.qd_prompt_stall_switch_threshold = int(
            config.get("qd_prompt_stall_switch_threshold", 2)
        ) if config else 2
        self.qd_best_plan_ids: List[str] = []
        self.qd_action_type_priority: List[str] = []
        # QD 提示词模板池：从 repertoire 中抽取若干高质量 plan，在线按状态选择注入 prompt
        self.qd_prompt_template_plans: List[List[str]] = []
        self.qd_prompt_template_qualities: List[float] = []
        self.qd_prompt_template_behaviors: List[Tuple[float, float]] = []
        # 路线B：若 repertoire 里包含 prompt 文本模板，则优先走文本模板注入
        self.qd_prompt_template_texts: List[str] = []
        self.qd_prompt_template_mode: str = "plan_ids"  # plan_ids | prompt_text
        # avoid spamming "QD在线排序生效(按状态)" logs
        self._qd_last_logged_key: Optional[Tuple[str, str, str]] = None
        # avoid spamming "QD提示词模板注入" logs
        self._qd_last_prompt_logged_key: Optional[Tuple[str, str, str, int, str]] = None
        self._qd_prompt_last_template_idx: Optional[int] = None
        # capture last run context for QD state inference
        self._qd_last_holding_objects: List = []
        if self.qd_enabled and self.qd_repertoire_path:
            self._load_qd_best_plan()

    # ------------------------------------------------------------------ #
    # 接口：与原始 LLM 类保持一致 (reset / run)
    # ------------------------------------------------------------------ #
    def reset(self, rooms_name: List[str], goal_objects: Dict[str, int]):
        self.rooms = rooms_name
        self.goal_desc = self._goal_to_description(goal_objects)
        self.goal_objects = goal_objects.copy()  # 🆕 保存目标物体
        self.total_decisions = 0
        self.total_tokens = 0
        self.decision_times.clear()
        # 🆕 重置反馈 / 计划状态
        self.feedback_loop.reset()
        self.current_plan_steps.clear()
        self.last_feedback = None
        # 🆕 重置徘徊检测状态
        self._oscillation_history.clear()
        self._action_history_for_oscillation.clear()
        self._last_room = None
        self._last_rooms_explored = {}
        self._qd_prompt_last_template_idx = None

        # 🆕 同步LLM辅助实例的状态
        if self.llm_helper is not None:
            self.llm_helper.rooms = rooms_name
            self.llm_helper.goal_desc = self.llm_helper.goal2description(goal_objects)
            logger.debug("✅ LLM辅助实例状态已同步（reset）")
        
        # 🆕 注册所有房间到坐标映射器（如果尚未注册）
        for room in rooms_name:
            if not self.coordinate_mapper.get_room_coordinate(room):
                # 尝试推断坐标
                inferred = self.coordinate_mapper.infer_room_coordinate(room, rooms_name)
                if inferred:
                    self.coordinate_mapper.register_room(room, inferred)
                    logger.info(f"注册房间: {room} -> {inferred}")
                else:
                    # 使用默认布局或顺序分配
                    room_index = rooms_name.index(room)
                    default_coord = (room_index * 10, 0)  # 水平排列
                    self.coordinate_mapper.register_room(room, default_coord)
                    logger.info(f"使用默认坐标注册房间: {room} -> {default_coord}")

    def run(
        self,
        current_step: int,
        current_room: str,
        rooms_explored: Dict,
        holding_objects: List,
        satisfied: List,
        object_list: List,
        obj_per_room: Dict,
        action_history: List,
        dialogue_history: List,
        opponent_grabbed_objects: List = None,
        opponent_last_room: str = None,
    ) -> Tuple[Optional[str], Dict[str, Any]]:
        logger.info(f"🔄 PFDecisionMaker.run() 被调用 - Step {current_step}, Room: {current_room}")
        start_time = time.time()

        # cache last obs bits for QD policy-state inference/logging
        self._qd_last_holding_objects = list(holding_objects or [])
        
        # 🆕 同步LLM辅助实例的状态（在调用方法前）
        if self.llm_helper is not None:
            self.llm_helper.current_room = current_room
            self.llm_helper.rooms_explored = rooms_explored
            self.llm_helper.holding_objects = holding_objects
            self.llm_helper.object_list = object_list
            self.llm_helper.obj_per_room = obj_per_room
        
        # 🆕 更新动作历史（用于徘徊检测）
        if action_history:
            self._action_history_for_oscillation = action_history[-15:]  # 保留最近15个动作
        
        plans_text, num_actions, action_list = self._get_available_actions(
            holding_objects=holding_objects,
            object_list=object_list,
            current_room=current_room,
            rooms_explored=rooms_explored,
            satisfied=satisfied,
            obj_per_room=obj_per_room,
            message=None,
        )

        if num_actions == 0:
            logger.warning("PFDecisionMaker: 没有可用动作")
            return None, {"num_available_actions": 0}

        # 🆕 构建当前观测，供计划调整 / 提示
        current_obs = {
            "current_room": current_room,
            "rooms_explored": rooms_explored,
            "holding_objects": holding_objects,
            "satisfied": satisfied,
            "object_list": object_list,
            "action_history": action_history[-10:],
            "goal_objects": self.goal_objects,
        }

        # 🆕 维护 PlanStep 序列，便于 PlanAdjuster 操作
        self.current_plan_steps = self._actions_to_plan_steps(action_list)
        adjusted_plan_steps = list(self.current_plan_steps)
        plan_guidance_text = ""

        if self.last_feedback and self.last_feedback.needs_adjustment:
            # loguru logger 不支持标准 logging 的 %s 参数占位
            logger.info(
                f"🧠 PlanAdjuster 触发: {self.last_feedback.message} "
                f"(needs_adjustment={self.last_feedback.needs_adjustment})"
            )
            adjusted_plan_steps = self.plan_adjuster.adjust(
                adjusted_plan_steps, self.last_feedback, current_obs,
                progress_stall_clear_threshold=getattr(self, "progress_stall_clear_plan_threshold", 10),
            )
            adjusted_plan_steps = self._promote_navigation_steps(
                adjusted_plan_steps, self.last_feedback, action_history
            )

            if not adjusted_plan_steps:
                logger.warning("⚠️ PlanAdjuster 调整后计划为空，回退到原始动作列表")
                adjusted_plan_steps = self._actions_to_plan_steps(action_list)

            action_list = self._plan_steps_to_actions(adjusted_plan_steps)
            if not action_list:
                logger.warning("⚠️ 调整后的动作列表为空，添加等待动作作为兜底")
                action_list = ["wait and reassess"]

            # 🆕 QD：在 PlanAdjuster 调整后再应用一次动作优先级（更直接地影响动作选择）
            action_list = self._apply_qd_action_priority(action_list)

            self.current_plan_steps = adjusted_plan_steps
            plan_guidance_text = self._format_plan_guidance(
                plan_steps=adjusted_plan_steps,
                feedback=self.last_feedback,
                action_history=action_history,
            )
        else:
            # 无需调整时也保持最新引用
            self.current_plan_steps = adjusted_plan_steps

        # 🆕 QD：在进入 TaskManager 之前排序动作列表（影响LLM对选项字母的选择空间）
        action_list = self._apply_qd_action_priority(action_list)

        # 🆕 构建路径信息文本（路径在_get_available_actions中直接生成）
        path_info_text = self._build_path_info_text(action_list)
        num_actions = len(action_list)
        
        # 🆕 检测是否正在导航（通过动作历史）
        is_navigating = False
        navigation_target = None
        if action_history:
            # 检查最近3个动作中是否有"go to"动作
            recent_actions = action_history[-3:]
            for action in recent_actions:
                if action and action.startswith("go to"):
                    is_navigating = True
                    # 提取目标房间
                    room_match = self._extract_room_from_action(action)
                    if room_match:
                        navigation_target = room_match
                    break
        
        # 🆕 构建导航优先级提示
        navigation_priority_hint = ""
        if is_navigating and navigation_target:
            navigation_priority_hint = f"""
⚠️ 导航优先级提示：
- 你正在前往 {navigation_target}，导航尚未完成
- 如果发现新物体，建议先完成当前导航任务，到达目标房间后再处理新物体
- 频繁中断导航会导致效率降低和任务失败
- 优先选择继续导航动作（"go to {navigation_target}"），除非有紧急情况
"""

        # 🆕 QD提示词模板注入：按 QD 的模板选择（只切换模板 ID），把“模板对应的执行建议”
        # 渲染为自然语言指导插入 prompt（不在 prompt 内暴露子任务 ID 序列）。
        qd_prompt_guidance_text = ""
        try:
            has_text_templates = (
                self.qd_prompt_template_mode == "prompt_text"
                and bool(self.qd_prompt_template_texts)
            )
            has_plan_templates = bool(self.qd_prompt_template_plans)
            if self.qd_enabled and (has_text_templates or has_plan_templates):
                policy_state_label = self._infer_qd_policy_state_label(action_list)

                # max_overlap +（可选）停滞时排除上一模板：与 FeedbackLoop 实时反馈联动
                idx, select_reason = self._select_qd_prompt_template_idx(policy_state_label)
                chosen_template = self.qd_prompt_template_plans[idx] if has_plan_templates else []
                self._qd_prompt_last_template_idx = idx

                if has_text_templates:
                    chosen_q = None
                    if self.qd_prompt_template_qualities and idx < len(self.qd_prompt_template_qualities):
                        chosen_q = self.qd_prompt_template_qualities[idx]
                    q_suffix = f", template_quality={chosen_q:.3f}" if chosen_q is not None else ""
                    template_text = self.qd_prompt_template_texts[idx]
                    rendered_text = self._render_qd_prompt_template_text(
                        template_text=template_text,
                        policy_state_label=policy_state_label,
                        action_list=action_list,
                        action_history=action_history,
                    )
                    qd_prompt_guidance_text = (
                        f"\n🧬 QD提示词模板（id={idx}, state={policy_state_label}{q_suffix}）：\n"
                        f"{rendered_text}\n"
                    )
                    rp = str(self.qd_repertoire_path or "")
                    prompt_key = (policy_state_label, self.qd_task_flavor, rp, idx, select_reason)
                    if prompt_key != self._qd_last_prompt_logged_key:
                        self._qd_last_prompt_logged_key = prompt_key
                        excerpt = rendered_text.replace("\n", " ")[:120]
                        logger.info(
                            f"🧬 QD提示词模板注入: state='{policy_state_label}', "
                            f"flavor='{self.qd_task_flavor}', template_idx={idx}, "
                            f"select={select_reason}, mode=prompt_text, "
                            f"repertoire='{rp}', text='{excerpt}...'"
                        )
                else:
                    suffix_ids = derive_state_conditioned_suffix_plan(
                        best_plan=list(chosen_template),
                        current_state_label=policy_state_label,
                        task_flavor=self.qd_task_flavor,
                    )
                    if suffix_ids:
                        # 将 suffix ids 映射为自然语言步骤建议（prompt 中不展示 ids 本身）
                        if self.qd_task_flavor == "food":
                            sid2text = {
                                "f1": "先确认目标食物",
                                "f2": "再导航到食物位置",
                                "f3": "接着抓取食物",
                                "f4": "然后导航到放置目标位置",
                                "f5": "最后放置食物",
                            }
                        else:
                            sid2text = {
                                "s1": "先确认目标物品",
                                "s2": "再导航到物品位置",
                                "s3": "接着抓取物品",
                                "s4": "需要时调整物品朝向",
                                "s5": "然后导航到放置位置",
                                "s6": "最后放置物品",
                            }

                        rendered_steps: List[str] = []
                        for sid in suffix_ids:
                            t = sid2text.get(str(sid))
                            if t:
                                rendered_steps.append(t)

                        if not rendered_steps:
                            rendered_steps = ["（未能渲染模板步骤）"]

                        chosen_q = None
                        if self.qd_prompt_template_qualities and idx < len(self.qd_prompt_template_qualities):
                            chosen_q = self.qd_prompt_template_qualities[idx]
                        q_suffix = f", template_quality={chosen_q:.3f}" if chosen_q is not None else ""

                        steps_text = "\n".join([f"- {t}" for t in rendered_steps])
                        stall_count = 0
                        try:
                            stall_count = int(self.last_feedback.metrics.get("progress_stall_counter", 0) or 0)
                        except Exception:
                            stall_count = 0

                        stall_hint = (
                            f"停滞计数={stall_count}（阈值={self.qd_prompt_stall_switch_threshold}）"
                            if stall_count > 0
                            else "停滞计数未触发"
                        )

                        qd_prompt_guidance_text = (
                            f"\n🧬 QD提示词模板（id={idx}, state={policy_state_label}{q_suffix}）：\n"
                            f"- 目标: {self.goal_desc}\n"
                            f"- {stall_hint}\n"
                            f"{steps_text}\n"
                        )
                        rp = str(self.qd_repertoire_path or "")
                        prompt_key = (policy_state_label, self.qd_task_flavor, rp, idx, select_reason)
                        if prompt_key != self._qd_last_prompt_logged_key:
                            self._qd_last_prompt_logged_key = prompt_key
                            suffix_str = "; ".join(rendered_steps)
                            logger.info(
                                f"🧬 QD提示词模板注入: state='{policy_state_label}', "
                                f"flavor='{self.qd_task_flavor}', template_idx={idx}, "
                                f"select={select_reason}, mode=plan_ids, "
                                f"repertoire='{rp}', suffix='{suffix_str}'"
                            )
        except Exception as e:
            logger.debug(f"QD 提示词注入失败(忽略): {e}")
        
        # 🆕 压缩动作历史（只保留最近3步）
        compressed_history = action_history[-3:] if action_history else []
        
        task_description = f"""
TDW 搬运任务决策:

目标: {self.goal_desc}

当前状态:
{self._build_state_description(current_step, current_room, rooms_explored, holding_objects, satisfied, obj_per_room, opponent_grabbed_objects, opponent_last_room)}

最近动作历史: {', '.join(compressed_history) if compressed_history else '无'}

可用动作:
{plans_text}

{path_info_text}

{navigation_priority_hint}
{qd_prompt_guidance_text}

{plan_guidance_text}

请分析当前状态，选择最优的下一步动作。如果动作包含多条路径候选，请选择最优路径（考虑步数、转弯次数等因素）。
"""
        try:
            # ✅ 保留任务拆解流程（框架核心功能，提高任务成功率）
            # 🚀 轻量优化：在其他部分优化（路径、可视化、反馈阈值）
            logger.info(f"📤 调用 TaskManager.process_task()...")
            
            # 🆕 传递当前状态信息给TaskManager（用于路径规划）
            current_state = {
                "current_room": current_room,
                "rooms": self.rooms,
                "rooms_explored": rooms_explored,
                "holding_objects": holding_objects,
                "object_list": object_list,
                "obj_per_room": obj_per_room
            }

            # 🆕 生成 observed_state_label（离散化/哈希风格，便于 StateCache 命中）
            observed_state_label = self._compute_observed_state_label(
                current_room=current_room,
                holding_objects=holding_objects,
                satisfied=satisfied,
                obj_per_room=obj_per_room,
            )
            # 任务级别 start/goal label（先给一个稳定的粗粒度标签，后续可更语义化）
            start_state_label = "start"
            goal_state_label = "goal"
            task_signature = f"tdw::{self.goal_desc}".strip()
            
            result = self.task_manager.process_task(
                description=task_description, 
                task_type=TaskType.PLANNING,
                current_state=current_state,  # 🆕 传递状态信息
                task_signature=task_signature,
                start_state_label=start_state_label,
                goal_state_label=goal_state_label,
                observed_state_label=observed_state_label,
            )
            logger.info(f"✅ TaskManager.process_task() 完成")
            
            # 🆕 评估任务进度（类似StarDojo的评估功能）
            progress_info = self._evaluate_task_progress(satisfied)
            if progress_info:
                logger.info(f"📊 任务进度评估:")
                logger.info(f"   状态: {'已完成' if progress_info['completed'] else '进行中'}")
                logger.info(f"   进度: {progress_info['current_quantity']}/{progress_info['target_quantity']} ({progress_info['completion_rate']:.1f}%)")
            
            selected_action = self._extract_action_from_result(
                result, action_list, action_history, holding_objects
            )

            decision_time = time.time() - start_time
            self.decision_times.append(decision_time)
            self.inference_times.append(decision_time)  # 🆕 记录推理时间
            self.total_decisions += 1

            # 🆕 累计 token（添加调试日志）
            total_tokens_before = self.total_tokens
            if isinstance(result, dict):
                # 方法1：从 total_tokens 字段累计（包含拆解时的 token）
                if "total_tokens" in result and result["total_tokens"]:
                    token_count = result["total_tokens"]
                    self.total_tokens += token_count
                    logger.info(f"📊 从 result['total_tokens'] 累计 token: {token_count}, 总计 = {self.total_tokens}")
                # 方法2：从 subtask_results 中逐个累计（兼容旧逻辑）
                elif "subtask_results" in result:
                    for sr in result["subtask_results"]:
                        if isinstance(sr, dict) and "tokens" in sr:
                            token_count = sr["tokens"]
                            self.total_tokens += token_count
                            logger.debug(f"📊 累计 token: {sr.get('name', 'unknown')} = {token_count}, 总计 = {self.total_tokens}")
            
            if self.total_tokens == total_tokens_before:
                logger.warning(f"⚠️ 本次决策没有累计任何 token！检查 result: {list(result.keys()) if isinstance(result, dict) else 'not a dict'}")

            logger.info(f"PF 决策: {selected_action} (耗时 {decision_time:.2f}s)")
            
            # 🆕 确保返回的 plan 不为 None 且格式正确
            if selected_action is None:
                logger.warning(f"⚠️  PFDecisionMaker 返回 None，使用第一个可用动作")
                selected_action = action_list[0] if action_list else "[wait]"
            
            # 🆕 验证 plan 格式（必须是以特定关键词开头）
            valid_prefixes = ['go to', 'explore', 'go grasp', 'put', 'transport', 'send a message:', 'wait']
            if not any(selected_action.startswith(prefix) for prefix in valid_prefixes):
                logger.warning(f"⚠️  Plan 格式不正确: {selected_action}，添加 [wait] 前缀")
                if not selected_action.startswith('['):
                    selected_action = f"[wait] {selected_action}"
                else:
                    selected_action = "[wait]"

            # 🆕 FeedbackLoop：生成实时反馈日志（进度、卡住、低效等，仅日志）
            self._emit_feedback_logs(
                selected_action=selected_action,
                progress_info=progress_info,
                current_room=current_room,
                current_step=current_step,
                holding_objects=holding_objects,
                rooms_explored=rooms_explored  # 🆕 传递探索状态
            )
            
            return selected_action, {
                "num_available_actions": num_actions,
                "plan": selected_action,
                "decision_time": decision_time,
                "total_decisions": self.total_decisions,
                "framework_result": result,
            }
        except Exception as exc:
            logger.error(f"PFDecisionMaker 失败，使用降级策略: {exc}")
            import traceback
            traceback.print_exc()
            fallback = random.choice(action_list) if action_list else None
            return fallback, {"error": str(exc), "fallback": True}

    def _compute_observed_state_label(
        self,
        *,
        current_room: str,
        holding_objects: List,
        satisfied: List,
        obj_per_room: Dict,
    ) -> str:
        """
        🆕 将 TDW 观测压缩成离散 state_label，供 StateCache/状态复用使用。
        设计目标：稳定、可复用、低维、对 minor 变化不敏感。
        """
        room = self._extract_room_name(current_room or "").lower()

        # 进度 bucket（0/1/2/3/4）
        progress = self._evaluate_task_progress(satisfied) or {}
        completion_rate = float(progress.get("completion_rate", 0.0))
        progress_bucket = int(min(4, max(0, completion_rate // 25)))

        # 手上状态：0=空，1=有 container，2=有 target，3=两者都有
        has_container = any(obj.get("type") == 1 for obj in (holding_objects or []))
        has_target = any(obj.get("type") == 0 for obj in (holding_objects or []))
        held_code = (1 if has_container else 0) + (2 if has_target else 0)

        # 关键房间特征：是否当前房间有目标物体（粗粒度）
        has_goal_here = 0
        try:
            key = current_room
            items = obj_per_room.get(key)
            target_list = items[0] if isinstance(items, (list, tuple)) and items else []
            has_goal_here = 1 if len(target_list) > 0 else 0
        except Exception:
            has_goal_here = 0

        return f"room={room}|p={progress_bucket}|held={held_code}|goal_here={has_goal_here}"

    # ------------------------------------------------------------------ #
    # 内部工具方法
    # ------------------------------------------------------------------ #
    def _goal_to_description(self, goals: Dict[str, int]) -> str:
        fragments = [f"{count} {name}{'s' if count > 1 else ''}" for name, count in goals.items()]
        return "Transport " + ", ".join(fragments) + " to the bed."

    def _build_state_description(
        self,
        current_step: int,
        current_room: str,
        rooms_explored: Dict,
        holding_objects: List,
        satisfied: List,
        obj_per_room: Dict,
        opponent_grabbed_objects: List = None,
        opponent_last_room: str = None,
    ) -> str:
        """
        🆕 优化：重用LLM.progress2text()生成状态描述，确保与baseline一致
        🚀 支持压缩模式：使用StateCompressor压缩状态描述
        """
        # 🆕 检查是否启用压缩模式
        compress_prompt = getattr(self.task_manager, 'compress_prompt', False) if self.task_manager else False

        if compress_prompt:
            # 使用压缩模式
            from ..utils.state_compressor import StateCompressor
            if not hasattr(self, '_state_compressor'):
                self._state_compressor = StateCompressor(max_history_steps=3, use_ids=True, max_frames=self.max_frames)
            
            compressed_desc = self._state_compressor.compress_state_description(
                current_step=current_step,
                current_room=current_room,
                rooms_explored=rooms_explored,
                holding_objects=holding_objects,
                satisfied=satisfied,
                obj_per_room=obj_per_room,
                action_history=getattr(self, '_action_history_for_oscillation', [])[-3:],
                goal_objects=self.goal_objects,
                opponent_grabbed_objects=opponent_grabbed_objects,
                opponent_last_room=opponent_last_room,
            )
            logger.debug("✅ 使用压缩状态描述（减少token消耗）")
            return compressed_desc
        
        # 🆕 如果LLM辅助实例可用，使用原始方法
        if self.llm_helper is not None:
            try:
                # 同步状态变量
                self.llm_helper.current_room = current_room
                self.llm_helper.rooms_explored = rooms_explored
                self.llm_helper.holding_objects = holding_objects
                self.llm_helper.object_list = None  # 会在get_available_plans中设置
                self.llm_helper.obj_per_room = obj_per_room
                
                # 调用原始方法生成状态描述
                progress_desc = self.llm_helper.progress2text(
                    current_step, satisfied, 
                    opponent_grabbed_objects or [], 
                    opponent_last_room
                )
                # 🆕 替换硬编码的3000为实际的max_frames
                progress_desc = progress_desc.replace("/3000", f"/{self.max_frames}")
                logger.debug("✅ 使用LLM.progress2text()生成状态描述（与baseline一致）")
                return progress_desc
            except Exception as e:
                logger.warning(f"⚠️ 调用LLM.progress2text()失败: {e}，使用简化版")
        
        # 降级：使用简化版状态描述
        lines = [
            f"- 当前步数: {current_step}/{self.max_frames}",
            f"- 当前房间: {current_room}",
        ]
        held = [
            f"<{obj.get('name', '未知')}> ({obj.get('id', '?')})"
            for obj in holding_objects
            if obj.get('type') is not None
        ]
        lines.append(f"- 持有物体: {', '.join(held) if held else '无'}")

        finished = [f"<{obj.get('name', '?')}>" for obj in satisfied if obj.get('type') == 0]
        lines.append(f"- 已运输: {', '.join(finished) if finished else '无'}")

        found_objs = []
        for room, items in obj_per_room.items():
            for obj in items[0]:
                found_objs.append(f"<{obj['name']}> 在 {room}")
        if found_objs:
            lines.append(f"- 发现的目标物体: {', '.join(found_objs[:5])}")

        explored = [f"{room}({status})" for room, status in rooms_explored.items()]
        lines.append(f"- 房间探索: {', '.join(explored) if explored else '无'}")
        
        # 🆕 添加任务进度信息（类似StarDojo的评估显示）
        progress_info = self._evaluate_task_progress(satisfied)
        if progress_info:
            lines.append(f"- 任务进度: {progress_info['current_quantity']}/{progress_info['target_quantity']} ({progress_info['completion_rate']:.1f}%)")
        
        return "\n".join(lines)

    def _classify_action_type(self, plan: Optional[str]) -> str:
        """
        🆕 根据 plan 文本判断动作类型，用于反馈日志
        """
        if not plan:
            return "wait"
        plan_lower = plan.lower()
        if plan_lower.startswith("go grasp"):
            return "grasp"
        if plan_lower.startswith("go to"):
            return "navigate"
        if plan_lower.startswith("explore"):
            return "explore"
        if plan_lower.startswith("put"):
            return "put"
        if plan_lower.startswith("transport"):
            return "transport"
        if plan_lower.startswith("send a message"):
            return "communicate"
        if plan_lower.startswith("wait"):
            return "wait"
        return "other"

    def _emit_feedback_logs(
        self,
        selected_action: Optional[str],
        progress_info: Optional[Dict[str, Any]],
        current_room: str,
        current_step: int,
        holding_objects: List,
        rooms_explored: Optional[Dict] = None  # 🆕 添加探索状态参数
    ) -> None:
        """
        🆕 调用 FeedbackLoop.analyze() 并根据结果输出日志
        """
        if self.feedback_loop is None:
            return

        try:
            subtask_result = {
                "status": "success",
                "subtask_name": selected_action or "plan",
                "action_type": self._classify_action_type(selected_action),
            }
            # 🆕 添加探索状态到current_obs（用于探索停滞检测）
            rooms_explored_dict = rooms_explored or getattr(self, '_last_rooms_explored', {})
            current_obs = {
                "room": current_room,
                "step": current_step,
                "holding": [obj.get("name") for obj in holding_objects if obj.get("name")],
                "rooms_explored": rooms_explored_dict,  # 🆕 使用传入的探索状态
            }
            # 保存当前rooms_explored供下次使用
            if hasattr(self, '_last_rooms_explored'):
                previous_obs = {
                    "room": getattr(self, '_last_room', None),
                    "rooms_explored": self._last_rooms_explored,
                }
            else:
                previous_obs = None
            
            # 更新状态
            self._last_room = current_room
            self._last_rooms_explored = rooms_explored_dict
            feedback = self.feedback_loop.analyze(
                subtask_result=subtask_result,
                current_obs=current_obs,
                previous_obs=previous_obs,  # 🆕 传递previous_obs用于探索停滞检测
                evaluation_result=progress_info,
            )
            if feedback:
                # 仅在需要调整时保留反馈，避免重复触发
                self.last_feedback = feedback if feedback.needs_adjustment else None
                icon = {
                    FeedbackType.PROGRESS_STALLED: "🛑",
                    FeedbackType.EXPLORATION_STALLED: "🔍",  # 🆕
                    FeedbackType.STUCK: "⛔",
                    FeedbackType.INEFFICIENT: "⚠️",
                    FeedbackType.FAILURE: "❌",
                    FeedbackType.PREREQUISITE_MISSING: "🚧",
                }.get(feedback.type, "ℹ️")
                msg = f"{icon} [Feedback] {feedback.message}"
                if feedback.progress is not None:
                    msg += f" | progress={feedback.progress * 100:.1f}%"

                if feedback.type in {
                    FeedbackType.PROGRESS_STALLED,
                    FeedbackType.EXPLORATION_STALLED,  # 🆕
                    FeedbackType.STUCK,
                    FeedbackType.INEFFICIENT,
                    FeedbackType.FAILURE,
                }:
                    logger.warning(msg)
                else:
                    logger.info(msg)
            else:
                self.last_feedback = None
        except Exception as exc:
            logger.warning(f"⚠️ FeedbackLoop 记录失败: {exc}")

    def _get_available_actions(
        self,
        holding_objects: List,
        object_list: List,
        current_room: str,
        rooms_explored: Dict,
        satisfied: List,
        obj_per_room: Dict,
        message: Optional[str] = None,
    ) -> Tuple[str, int, List[str]]:
        """
        🆕 优化：重用LLM.get_available_plans()生成动作列表，确保与baseline一致
        """
        self.current_path_candidates.clear()  # 清空之前的路径候选
        
        # 🆕 如果LLM辅助实例可用，使用原始方法
        if self.llm_helper is not None:
            try:
                # 同步状态变量
                self.llm_helper.current_room = current_room
                self.llm_helper.rooms_explored = rooms_explored
                self.llm_helper.holding_objects = holding_objects
                self.llm_helper.object_list = object_list
                
                # 调用原始方法生成动作列表
                plans_text, num_actions, action_list = self.llm_helper.get_available_plans(message)
                
                # 🆕 在生成动作列表后，检测徘徊并过滤
                oscillation = self._detect_oscillation_between_rooms(
                    self._action_history_for_oscillation
                )
                oscillation_rooms = set(oscillation) if oscillation else set()
                
                # 🆕 过滤掉徘徊房间的导航动作
                if oscillation_rooms:
                    filtered_actions = []
                    for action in action_list:
                        if action.startswith("go to "):
                            room = action.replace("go to ", "").strip()
                            room_name = self._extract_room_name(room)
                            if room_name in oscillation_rooms:
                                logger.info(f"   🚫 过滤徘徊房间的导航动作: {action}")
                                continue
                        filtered_actions.append(action)
                    action_list = filtered_actions
                    num_actions = len(action_list)
                    plans_text = "".join(f"{chr(ord('A') + idx)}. {plan}\n" for idx, plan in enumerate(action_list))
                
                # 🆕 基于剩余目标物体，优先保留「有目标的房间」的导航动作
                remaining_goal_rooms = self._get_remaining_goal_rooms(
                    obj_per_room=obj_per_room,
                    satisfied=satisfied,
                )
                if remaining_goal_rooms:
                    prioritized_actions: List[str] = []
                    other_actions: List[str] = []
                    for action in action_list:
                        if action.startswith("go to "):
                            room = action.replace("go to ", "").strip()
                            room_name = self._extract_room_name(room)
                            if room_name in remaining_goal_rooms:
                                prioritized_actions.append(action)
                            else:
                                other_actions.append(action)
                        else:
                            other_actions.append(action)
                    if prioritized_actions:
                        action_list = prioritized_actions + other_actions
                        num_actions = len(action_list)
                        plans_text = "".join(
                            f"{chr(ord('A') + idx)}. {plan}\n"
                            for idx, plan in enumerate(action_list)
                        )

                # 🆕 为导航动作生成路径（在原始动作列表基础上增强）
                # 🚀 轻量模式：只为前2个导航动作生成路径，且只生成1条路径
                current_room_name = self._extract_room_name(current_room)
                navigation_actions = [a for a in action_list if a.startswith("go to ")]
                
                # 🚀 轻量模式：限制导航动作数量和路径数量
                max_navigation_actions_for_paths = getattr(self, 'max_navigation_actions_for_paths', 2)
                for action in navigation_actions[:max_navigation_actions_for_paths]:
                    room = action.replace("go to ", "").strip()
                    # 生成路径候选（轻量模式：只生成1条）
                    path_candidates = self._generate_path_candidates(current_room_name, room)
                    if path_candidates:
                        self.current_path_candidates[action] = path_candidates
                        logger.debug(f"✅ 为动作 '{action}' 生成了 {len(path_candidates)} 条路径候选")
                
                # 🆕 终结动作兜底：仅当真正抓到目标物体(type==0)时，才注入“将手上物体搬到床边”的动作
                # 这样即使 LLM 没有显式给出该选项，也不会完全缺失终结动作
                try:
                    has_goal_in_hand = any(
                        isinstance(obj, dict) and obj.get("type") == 0
                        for obj in (holding_objects or [])
                    )
                    bed_slots = []
                    if isinstance(object_list, (list, tuple)) and len(object_list) > 2:
                        # 与降级分支保持一致：object_list[2] 通常是与 bed 相关的槽位信息
                        bed_slots = object_list[2] or []
                    if has_goal_in_hand and bed_slots:
                        transport_action = "transport objects I'm holding to the bed"
                        if transport_action not in action_list:
                            logger.info("🧲 注入终结动作: %s", transport_action)
                            # 插入到列表前部，避免被长导航/探索动作淹没
                            action_list.insert(0, transport_action)
                except Exception as e:
                    logger.warning(f"⚠️ 注入终结动作时出错(忽略): {e}")

                # 🆕 状态机 gating：在未抓到目标物体时，过滤掉 LLM 给出的 put/transport 等终结动作
                action_list = self._apply_state_machine_gating(
                    action_list=action_list,
                    holding_objects=holding_objects,
                    object_list=object_list,
                )

                logger.debug("✅ 使用LLM.get_available_plans()生成动作列表（与baseline一致）")
                # 🆕 QD：对动作列表应用偏好排序（在合法动作集合上排序）
                action_list = self._apply_qd_action_priority(action_list)
                num_actions = len(action_list)
                plans_text = "".join(
                    f"{chr(ord('A') + idx)}. {plan}\n" for idx, plan in enumerate(action_list)
                )
                return plans_text, num_actions, action_list
            except Exception as e:
                logger.warning(f"⚠️ 调用LLM.get_available_plans()失败: {e}，使用简化版")
        
        # 降级：使用简化版动作生成
        plans = []
        
        if holding_objects[0].get('type') is None or holding_objects[1].get('type') is None:
            for obj in object_list[0]:
                plans.append(f"go grasp target object <{obj['name']}> ({obj['id']})")
            if not any(obj.get('type') == 1 for obj in holding_objects):
                for obj in object_list[1]:
                    plans.append(f"go grasp container <{obj['name']}> ({obj['id']})")

        if holding_objects[0].get('type') == 1 and holding_objects[1].get('type') == 0:
            plans.append(
                f"put <{holding_objects[1]['name']}> ({holding_objects[1]['id']}) into container <{holding_objects[0]['name']}> ({holding_objects[0]['id']})"
            )
        elif holding_objects[1].get('type') == 1 and holding_objects[0].get('type') == 0:
            plans.append(
                f"put <{holding_objects[0]['name']}> ({holding_objects[0]['id']}) into container <{holding_objects[1]['name']}> ({holding_objects[1]['id']})"
            )

        # 仅当真正抓到目标物体(type==0)时，才允许生成 transport 终结动作
        if any(obj.get('type') == 0 for obj in holding_objects) and len(object_list[2]) > 0:
            plans.append("transport objects I'm holding to the bed")

        # 🆕 为导航动作生成路径
        current_room_name = self._extract_room_name(current_room)
        
        # 🚀 轻量模式：只为前2个房间生成路径（减少计算）
        max_nav_actions = getattr(self, 'max_navigation_actions_for_paths', 2)
        # 🆕 优先选择仍有剩余目标物体的房间
        remaining_goal_rooms = self._get_remaining_goal_rooms(
            obj_per_room=obj_per_room,
            satisfied=satisfied,
        )
        all_candidate_rooms = [room for room in self.rooms if room and room != current_room_name]
        rooms_to_plan: List[str] = []
        if remaining_goal_rooms:
            rooms_to_plan = [
                room for room in all_candidate_rooms
                if room in remaining_goal_rooms
            ][:max_nav_actions]
            # 如果按目标房间筛选后为空，退回原逻辑，避免没有导航动作
            if not rooms_to_plan:
                rooms_to_plan = all_candidate_rooms[:max_nav_actions]
        else:
            rooms_to_plan = all_candidate_rooms[:max_nav_actions]
        
        for room in rooms_to_plan:
            action = f"go to {room}"
            plans.append(action)
            
            # 生成路径候选（轻量模式：只生成1条）
            path_candidates = self._generate_path_candidates(current_room_name, room)
            if path_candidates:
                self.current_path_candidates[action] = path_candidates
                logger.debug(f"✅ 为动作 '{action}' 生成了 {len(path_candidates)} 条路径候选")

        if current_room_name not in rooms_explored or rooms_explored.get(current_room_name) != 'all':
            plans.append(f"explore current room {current_room}")

        plans_text = "".join(f"{chr(ord('A') + idx)}. {plan}\n" for idx, plan in enumerate(plans))
        # 🆕 状态机 gating：先过滤不合法的终结动作，再做 QD 排序
        plans = self._apply_state_machine_gating(
            action_list=plans,
            holding_objects=holding_objects,
            object_list=object_list,
        )
        # 🆕 QD：对动作列表应用偏好排序（在合法动作集合上排序）
        plans = self._apply_qd_action_priority(plans)
        plans_text = "".join(f"{chr(ord('A') + idx)}. {plan}\n" for idx, plan in enumerate(plans))
        return plans_text, len(plans), plans

    def _load_qd_best_plan(self) -> None:
        """加载 QD best plan，并构建动作类型优先级。

        QD 策略用于生成动作类型优先级，以及在 prompt 中注入 QD 指导。
        """
        try:
            rp = Path(str(self.qd_repertoire_path))
            if not rp.exists():
                logger.info(f"🧬 QD在线已启用，但找不到 repertoire 文件：{rp.as_posix()}")
                return

            # 兼容两种：best_qd_plan.json 或 qd_repertoire.json
            if rp.name == "best_qd_plan.json":
                payload = json.loads(rp.read_text(encoding="utf-8"))
                plan = payload.get("plan") or []
                self.qd_best_plan_ids = [str(x) for x in plan]
                q = payload.get("quality")
                self.qd_prompt_template_plans = [list(self.qd_best_plan_ids)]
                self.qd_prompt_template_qualities = [float(q) if q is not None else 0.0]
                logger.info(
                    f"🧬 QD在线加载 best plan: path='{rp.as_posix()}', quality={q}, plan={self.qd_best_plan_ids}"
                )
            else:
                # 从 repertoire 中取 best
                from ..core.qd_planner import MapElites

                me = MapElites.load(rp)
                best = me.best()
                if best and best.plan:
                    inferred_ids = list((best.info or {}).get("inferred_plan_ids") or [])
                    if inferred_ids:
                        self.qd_best_plan_ids = [str(x) for x in inferred_ids]
                    else:
                        self.qd_best_plan_ids = [str(x) for x in best.plan]
                    # 从 repertoire 抽取一组 top-N plan 作为“提示词模板库”
                    inds = list(me.repertoire.values())
                    inds.sort(key=lambda x: getattr(x, "quality", 0.0), reverse=True)
                    topn = max(1, int(self.qd_prompt_template_top_n))
                    chosen = inds[:topn]
                    self.qd_prompt_template_plans = [list(map(str, c.plan)) for c in chosen if c and getattr(c, "plan", None)]
                    self.qd_prompt_template_qualities = [float(getattr(c, "quality", 0.0)) for c in chosen if c]
                    self.qd_prompt_template_behaviors = [
                        tuple(getattr(c, "behavior", (0.0, 0.0)) or (0.0, 0.0))  # type: ignore
                        for c in chosen
                        if c
                    ]
                    # 路线B：若 repertoire 个体包含 prompt_template_text，则启用文本模板模式
                    self.qd_prompt_template_texts = []
                    for c in chosen:
                        info = dict(getattr(c, "info", {}) or {})
                        txt = str(info.get("prompt_template_text") or "").strip()
                        self.qd_prompt_template_texts.append(txt)
                    has_text = any(bool(x) for x in self.qd_prompt_template_texts)
                    self.qd_prompt_template_mode = "prompt_text" if has_text else "plan_ids"
                    logger.info(
                        f"🧬 QD在线加载 repertoire best: path='{rp.as_posix()}', "
                        f"best_quality={best.quality:.3f}, plan={self.qd_best_plan_ids}, "
                        f"template_mode={self.qd_prompt_template_mode}"
                    )

            # 只针对 TDW food 的 f* id 做一个最小映射：
            mapping = {
                "f2": "navigate",
                "f3": "grasp",
                "f4": "navigate",
                "f5": "transport",
            }
            prio: List[str] = []
            for sid in self.qd_best_plan_ids:
                t = mapping.get(sid)
                if t and t not in prio:
                    prio.append(t)
            self.qd_action_type_priority = prio
            if self.qd_action_type_priority:
                logger.info(f"🧬 QD动作类型优先级: {self.qd_action_type_priority}")
        except Exception as e:
            logger.warning(f"🧬 QD在线加载 best plan 失败(忽略): {e}")

    def _action_to_type(self, action: str) -> str:
        try:
            return self._classify_action_type(action)
        except Exception:
            return "other"

    def _infer_qd_policy_state_label(self, action_list: List[str]) -> str:
        """
        Best-effort infer a TDW milestone-like state label for QD logging.

        This is used to align online QD action-priority application with the
        existing "state-conditioned suffix" terminology/log format.
        """
        # If we are holding a goal object (type==0), we are typically past grasping.
        has_goal_in_hand = any(
            isinstance(obj, dict) and obj.get("type") == 0 for obj in (self._qd_last_holding_objects or [])
        )

        types = {self._action_to_type(a) for a in (action_list or [])}

        # TDW-specific terminal action appears as "transport objects I'm holding to the bed"
        if "transport" in types or "put" in types:
            return "place_object" if has_goal_in_hand else "navigate_to_goal"
        if "grasp" in types:
            return "grasp_object"
        if "navigate" in types:
            # Before grasping, navigation candidates are mostly "navigate_to_object"
            return "navigate_to_object" if not has_goal_in_hand else "navigate_to_goal"
        return "identify_target"

    @staticmethod
    def _lcs_len(a: List[str], b: List[str]) -> int:
        """最长公共子序列长度，用于模板 suffix 与规范剩余子任务链的 overlap。"""
        if not a or not b:
            return 0
        na, nb = len(a), len(b)
        dp = [[0] * (nb + 1) for _ in range(na + 1)]
        for i in range(1, na + 1):
            for j in range(1, nb + 1):
                if a[i - 1] == b[j - 1]:
                    dp[i][j] = dp[i - 1][j - 1] + 1
                else:
                    dp[i][j] = max(dp[i - 1][j], dp[i][j - 1])
        return dp[na][nb]

    def _qd_template_overlap_score(
        self,
        suffix_ids: List[str],
        ref_ids: List[str],
        quality: float,
    ) -> float:
        if not ref_ids:
            return 0.001 * max(quality, 0.0)
        lcs = self._lcs_len(suffix_ids, ref_ids)
        return (lcs / max(len(ref_ids), 1)) + 0.0001 * max(quality, 0.0)

    def _render_qd_prompt_template_text(
        self,
        *,
        template_text: str,
        policy_state_label: str,
        action_list: List[str],
        action_history: List[str],
    ) -> str:
        stall_count = 0
        try:
            if self.last_feedback and getattr(self.last_feedback, "metrics", None):
                stall_count = int(self.last_feedback.metrics.get("progress_stall_counter", 0) or 0)
        except Exception:
            stall_count = 0
        stall_hint = (
            f"检测到连续停滞({stall_count})，请优先选择可推进进度的交互动作。"
            if stall_count >= max(1, int(self.qd_prompt_stall_switch_threshold))
            else "未检测到明显停滞，请保持策略连贯。"
        )
        recent_actions = ", ".join(action_history[-3:]) if action_history else "无"
        avail_actions = "; ".join(action_list[:6]) if action_list else "无"

        txt = str(template_text or "").strip()
        if not txt:
            return "- （空模板）"
        txt = txt.replace("{goal}", str(self.goal_desc))
        txt = txt.replace("{state}", str(policy_state_label))
        txt = txt.replace("{stall_hint}", stall_hint)
        txt = txt.replace("{recent_actions}", recent_actions)
        txt = txt.replace("{available_actions}", avail_actions)
        return txt

    def _score_qd_text_template(
        self,
        template_text: str,
        policy_state_label: str,
        quality: float,
    ) -> float:
        """
        文本模板评分（用于 template_id 选择）：
        - 与状态标签关键词匹配；
        - 停滞时偏好“纠错/交互”措辞；
        - 质量微调打破平手。
        """
        t = (template_text or "").lower()
        score = 0.0
        state_kws = {
            "identify_target": ["确认", "识别", "目标", "check target"],
            "navigate_to_object": ["导航", "前往", "路径", "navigate"],
            "grasp_object": ["抓取", "拾取", "grasp", "pick"],
            "navigate_to_goal": ["运输", "送到", "目标位置", "deliver"],
            "place_object": ["放置", "放下", "place", "put"],
        }
        for kw in state_kws.get(policy_state_label, []):
            if kw in t:
                score += 0.2

        stall = 0
        try:
            stall_fb = int(getattr(self.feedback_loop, "progress_stall_counter", 0) or 0)
            stall_m = int((self.last_feedback.metrics or {}).get("progress_stall_counter", 0) or 0) if self.last_feedback else 0
            stall = max(stall_fb, stall_m)
        except Exception:
            stall = 0
        if stall >= max(1, int(self.qd_prompt_stall_switch_threshold)):
            if any(x in t for x in ["纠错", "重估", "交互", "避免往返", "fallback"]):
                score += 0.3

        score += 0.0001 * max(float(quality), 0.0)
        return score

    def _select_qd_prompt_template_idx(self, policy_state_label: str) -> Tuple[int, str]:
        """
        从 QD 模板池中选择下标。

        - max_overlap：与「当前里程碑对应的规范剩余子任务 ID 序列」做 LCS overlap，取最大。
        - hash：旧版确定性槽位（可消融对照）。
        - 当 progress_stall_counter >= 阈值时，可排除上一模板，实现「策略受阻 → 换一条模板」。
        """
        use_text_mode = (
            self.qd_prompt_template_mode == "prompt_text"
            and bool(self.qd_prompt_template_texts)
        )
        plans = self.qd_prompt_template_plans
        n = len(self.qd_prompt_template_texts) if use_text_mode else len(plans)
        if n == 0:
            return 0, "empty"
        if n == 1:
            return 0, "single_template"

        stall_fb = int(getattr(self.feedback_loop, "progress_stall_counter", 0) or 0)
        stall_m = 0
        if self.last_feedback and getattr(self.last_feedback, "metrics", None):
            stall_m = int(self.last_feedback.metrics.get("progress_stall_counter", 0) or 0)
        stall = max(stall_fb, stall_m)

        threshold = max(1, int(self.qd_prompt_stall_switch_threshold))
        candidates = list(range(n))
        if (
            self.qd_prompt_switch_on_stall
            and stall >= threshold
            and self._qd_prompt_last_template_idx is not None
            and len(candidates) > 1
        ):
            ex = self._qd_prompt_last_template_idx
            candidates = [i for i in candidates if i != ex]
            if not candidates:
                candidates = list(range(n))

        mode = (self.qd_prompt_template_selection or "max_overlap").strip().lower()
        if mode == "hash":
            key_str = f"{self.qd_task_flavor}::{policy_state_label}"
            md5v = hashlib.md5(key_str.encode("utf-8")).hexdigest()
            idx = int(md5v, 16) % n
            if idx not in candidates:
                idx = candidates[0]
            return idx, f"hash(stall={stall})"

        if use_text_mode:
            best_i = candidates[0]
            best_s = -1.0
            for i in candidates:
                txt = self.qd_prompt_template_texts[i]
                q = self.qd_prompt_template_qualities[i] if i < len(self.qd_prompt_template_qualities) else 0.0
                sc = self._score_qd_text_template(txt, policy_state_label, q)
                # If we are switching due to stall, prefer templates with different behavior
                # (interaction_intensity, goal_directedness) to escape low-value loops.
                if (
                    self.qd_prompt_switch_on_stall
                    and stall >= threshold
                    and self._qd_prompt_last_template_idx is not None
                    and self.qd_prompt_template_behaviors
                ):
                    try:
                        prev = self._qd_prompt_last_template_idx
                        if prev < len(self.qd_prompt_template_behaviors) and i < len(self.qd_prompt_template_behaviors):
                            bx, by = self.qd_prompt_template_behaviors[i]
                            px, py = self.qd_prompt_template_behaviors[prev]
                            dist = ((float(bx) - float(px)) ** 2 + (float(by) - float(py)) ** 2) ** 0.5
                            sc += 0.15 * dist
                    except Exception:
                        pass
                if sc > best_s:
                    best_s = sc
                    best_i = i
            reason = f"text_score(score={best_s:.4f},stall={stall}"
            if (
                self.qd_prompt_switch_on_stall
                and stall >= threshold
                and self._qd_prompt_last_template_idx is not None
            ):
                reason += ",excluded_prev"
            reason += ")"
            return best_i, reason

        ref_ids = canonical_remaining_subtask_ids(policy_state_label, self.qd_task_flavor)
        best_i = candidates[0]
        best_s = -1.0
        for i in candidates:
            plan = plans[i]
            suffix = derive_state_conditioned_suffix_plan(
                best_plan=list(plan),
                current_state_label=policy_state_label,
                task_flavor=self.qd_task_flavor,
            )
            q = self.qd_prompt_template_qualities[i] if i < len(self.qd_prompt_template_qualities) else 0.0
            sc = self._qd_template_overlap_score(suffix, ref_ids, q)
            if sc > best_s:
                best_s = sc
                best_i = i
        reason = f"max_overlap(score={best_s:.4f},ref_len={len(ref_ids)},stall={stall}"
        if (
            self.qd_prompt_switch_on_stall
            and stall >= threshold
            and self._qd_prompt_last_template_idx is not None
        ):
            reason += ",excluded_prev"
        reason += ")"
        return best_i, reason

    def _apply_qd_action_priority(self, action_list: List[str]) -> List[str]:
        """
        按 QD best plan 推断的动作类型优先级对候选动作排序。
        当检测到进度停滞时，优先 grasp/put/transport，避免持续选择 navigate 导致任务无法推进。
        """
        if not action_list:
            return action_list
        if not self.qd_enabled or not self.qd_action_type_priority:
            return action_list

        # 检测进度停滞：若连续停滞 2+ 次且有可抓取/放置动作，则优先交互动作
        stall_count = 0
        if self.last_feedback and getattr(self.last_feedback, "metrics", None):
            stall_count = self.last_feedback.metrics.get("progress_stall_counter", 0)
        has_grasp_or_put = any(
            self._action_to_type(a) in ("grasp", "put", "transport")
            for a in action_list
        )

        if stall_count >= 2 and has_grasp_or_put:
            # 进度停滞时：grasp/put/transport 优先于 navigate，避免无限导航
            stall_override = {"grasp": 0, "put": 1, "transport": 2, "navigate": 3, "explore": 4}
            priority_rank = {t: stall_override.get(t, 5) for t in ("grasp", "put", "transport", "navigate", "explore")}
            priority_rank["other"] = 10**6

            def key_fn(a: str) -> Tuple[int, int]:
                t = self._action_to_type(a)
                return (priority_rank.get(t, 10**6), 0)

            sorted_list = sorted(action_list, key=key_fn)
            if sorted_list != action_list:
                head = ", ".join(sorted_list[:3])
                logger.info(f"🧬 进度停滞，优先交互动作(Top3): {head}")
                # Align with the expected "QD在线排序生效(按状态)" log signature.
                policy_state_label = self._infer_qd_policy_state_label(sorted_list)
                rp = str(self.qd_repertoire_path or "")
                key = (policy_state_label, self.qd_task_flavor, rp)
                if key != self._qd_last_logged_key:
                    self._qd_last_logged_key = key
                    # loguru logger 不支持标准 logging 的 %s 参数占位
                    # 这里用 f-string 直接拼接，保证打印真实值
                    logger.info(
                        f"🧬 QD在线排序生效(按状态): state='{policy_state_label}', "
                        f"flavor='{self.qd_task_flavor}', repertoire='{rp}'"
                    )
            return sorted_list
        priority_rank = {t: i for i, t in enumerate(self.qd_action_type_priority)}

        def key_fn(a: str) -> Tuple[int, int]:
            t = self._action_to_type(a)
            return (priority_rank.get(t, 10**6), 0)

        sorted_list = sorted(action_list, key=key_fn)
        if sorted_list != action_list:
            head = ", ".join(sorted_list[:3])
            logger.info(f"🧬 QD对动作列表排序生效(Top3): {head}")
            policy_state_label = self._infer_qd_policy_state_label(sorted_list)
            rp = str(self.qd_repertoire_path or "")
            key = (policy_state_label, self.qd_task_flavor, rp)
            if key != self._qd_last_logged_key:
                self._qd_last_logged_key = key
                # loguru logger 不支持标准 logging 的 %s 参数占位
                # 这里用 f-string 直接拼接，保证打印真实值
                logger.info(
                    f"🧬 QD在线排序生效(按状态): state='{policy_state_label}', "
                    f"flavor='{self.qd_task_flavor}', repertoire='{rp}'"
                )
        return sorted_list

    def _apply_state_machine_gating(
        self,
        action_list: List[str],
        holding_objects: List,
        object_list: List,
    ) -> List[str]:
        """
        🆕 状态机式 gating：在未满足前置条件时，禁止终结类动作（put/transport）。

        语义对应需求中的「没抓到就不允许 put/transport」：
        - 这里用「是否持有目标物体 (type == 0)」来表示已经抓到真正要运输的东西，
          而不是“手里随便有东西”。
        - 即使 LLM 产出了 put/transport 候选，也会在这里被过滤。
        """
        if not action_list:
            return action_list

        # 是否已经真正「抓到目标物体」：holding 中存在 type == 0 的物体
        has_goal_in_hand = any(
            isinstance(obj, dict) and obj.get("type") == 0
            for obj in (holding_objects or [])
        )

        gated_actions: List[str] = []
        for action in action_list:
            a_type = self._action_to_type(action)

            # 对 put/transport 应用 gating
            if a_type in ("put", "transport") and not has_goal_in_hand:
                logger.info(
                    f"🚫 状态机 gating: 未持有目标物体(type==0)，过滤终结动作: {action}"
                )
                continue

            gated_actions.append(action)

        # 如果全部被过滤，回退到原列表，避免极端情况下无动作可选
        return gated_actions or action_list

    def _generate_path_candidates(self, start_room: str, goal_room: str) -> List[PathCandidate]:
        """
        🆕 为房间导航生成多条路径候选
        
        Args:
            start_room: 起始房间名称
            goal_room: 目标房间名称
            
        Returns:
            路径候选列表
        """
        # 获取房间坐标
        start_coord = self.coordinate_mapper.get_room_coordinate(start_room)
        goal_coord = self.coordinate_mapper.get_room_coordinate(goal_room)
        
        if not start_coord or not goal_coord:
            # 如果无法获取坐标，尝试推断
            if not start_coord:
                start_coord = self.coordinate_mapper.infer_room_coordinate(start_room, self.rooms)
            if not goal_coord:
                goal_coord = self.coordinate_mapper.infer_room_coordinate(goal_room, self.rooms)
            
            if not start_coord or not goal_coord:
                logger.warning(f"⚠️ 无法获取房间坐标: {start_room} -> {goal_room}")
                return []
        
        logger.info(f"🧭 生成路径: {start_room} ({start_coord}) -> {goal_room} ({goal_coord})")
        
        # 🚀 轻量模式：只生成1条路径候选
        path_k = getattr(self.path_planner, 'default_k', 1)
        candidates = self.path_planner.generate_candidates(
            start=start_coord,
            goals=[goal_coord],
            k=path_k,  # 🚀 使用配置的路径数量（默认1条）
            strategy="axis_combo",  # 使用轴优先组合策略
            grid=None  # TDW没有精确网格，使用回退策略
        )
        
        if candidates:
            logger.info(f"✅ 成功生成 {len(candidates)} 条路径候选")
            # 🆕 详细输出每条路径信息
            logger.info(f"📊 路径详情 ({start_room} -> {goal_room}):")
            for i, cand in enumerate(candidates):
                steps = len(cand.moves)
                cost_info = cand.cost
                total_cost = cost_info.get('total', steps)
                turns = cost_info.get('turns', 0)
                strategy = cand.meta.get('strategy', 'unknown')
                
                # 显示路径方向
                if cand.moves:
                    first_move = cand.moves[0]
                    direction = self._move_to_direction(first_move)
                else:
                    direction = "无移动"
                
                logger.info(f"   路径{i+1}: {steps}步, {turns}次转弯, 总代价={total_cost:.2f}, 策略={strategy}, 起始方向={direction}")
                logger.debug(f"      移动序列: {cand.moves[:5]}{'...' if len(cand.moves) > 5 else ''}")
            
            # 🚀 轻量模式：路径可视化通过配置显式打开
            if self.path_visualizer is not None:
                try:
                    task_tag = f"tdw_{start_room}_{goal_room}"
                    viz_files = self.path_visualizer.render_ascii(
                        start_coord, goal_coord, candidates, task_tag=task_tag
                    )
                    if viz_files:
                        logger.info(f"🗺️ 路径可视化文件已保存: {', '.join(viz_files)}")
                        # 将可视化文件路径添加到路径候选的元数据中
                        for i, viz_file in enumerate(viz_files):
                            if i < len(candidates):
                                candidates[i].viz_file = viz_file
                except Exception as e:
                    logger.warning(f"⚠️ 路径可视化保存失败: {e}")
            else:
                logger.debug("⚡ 路径可视化已禁用（轻量模式）")
        else:
            logger.warning(f"⚠️ 路径生成失败: {start_room} -> {goal_room}")
        
        return candidates

    def _extract_action_from_result(
        self,
        result: Dict[str, Any],
        action_list: List[str],
        action_history: Optional[List[str]] = None,
        holding_objects: Optional[List[Any]] = None,
    ) -> str:
        """
        🆕 优化：智能子任务选择，优先使用动作相关子任务的结果
        
        策略：
        1. 优先查找名字包含"动作序列生成"、"最优动作选择"等关键词的子任务
        2. 倒序扫描，查找包含A/B/C或关键动词的结果
        3. 降级：使用第一个子任务（当前行为）
        4. 最后降级：使用第一个可用动作
        """
        # 辅助函数：从子任务中提取文本
        def extract_text_from_subtask(subtask: Dict[str, Any]) -> str:
            if isinstance(subtask, dict):
                return str(subtask.get("result", "") or subtask.get("content", "") or "")
            return ""
        
        # 辅助函数：若传送动作且手上为空，则回退到抓取目标
        def fallback_transport_if_empty(action: Optional[str]) -> Optional[str]:
            if action == "transport objects I'm holding to the bed" and (not holding_objects):
                for candidate in action_list:
                    if candidate.startswith("go grasp target object"):
                        logger.info(
                            f"⚠️ 选择了运输但手上没有物体，改为优先抓取目标: {candidate}"
                        )
                        return candidate
                # 如果没有抓取目标动作，保持原动作
                logger.info("⚠️ 选择运输但手上没有物体，且无抓取目标可选，保持原动作")
            return action

        # 辅助函数：从文本中解析动作
        def parse_action_from_text(text: str, action_list: List[str]) -> Optional[str]:
            if not text:
                return None
            
            text_lower = text.lower()
            
            # 优先匹配选项字母 (A, B, C...)
            for i, action in enumerate(action_list):
                option = chr(ord('A') + i).lower()
                if f"option {option}" in text_lower or f"{option}." in text_lower or f"选择{option}" in text_lower:
                    logger.info(f"✅ 匹配到选项 {option.upper()}: {action}")
                    return fallback_transport_if_empty(action)
            
            # 尝试直接匹配动作文本
            for action in action_list:
                keywords = action.lower().split()[:3]
                if all(kw in text_lower for kw in keywords if len(kw) > 2):
                    logger.info(f"✅ 关键词匹配: {action}")
                    return fallback_transport_if_empty(action)
            
            # 尝试部分匹配（核心动词）
            for action in action_list:
                core_verbs = [w for w in action.lower().split() if w in ['go', 'grasp', 'put', 'transport', 'explore', 'wait']]
                if core_verbs and any(verb in text_lower for verb in core_verbs):
                    logger.info(f"✅ 核心动词匹配: {action}")
                    return fallback_transport_if_empty(action)
            
            return None
        
        # 🆕 策略0：如果正在导航，优先选择继续导航的动作
        is_navigating = False
        navigation_target = None
        if action_history:
            recent_actions = action_history[-3:]
            for action in recent_actions:
                if action and action.startswith("go to"):
                    is_navigating = True
                    room_match = self._extract_room_from_action(action)
                    if room_match:
                        navigation_target = room_match
                    break
        
        if is_navigating and navigation_target:
            # 查找匹配的导航动作
            for action in action_list:
                if action.startswith("go to"):
                    room = self._extract_room_name(action.replace("go to ", "").strip())
                    if room == navigation_target:
                        logger.info(f"✅ 优先选择继续导航动作: {action}（正在前往 {navigation_target}）")
                        return fallback_transport_if_empty(action)
        
        # 策略1：优先查找动作相关子任务
        if isinstance(result, dict) and "subtask_results" in result:
            subtasks = result["subtask_results"]
            if subtasks:
                action_keywords = ["动作序列生成", "最优动作选择", "动作选择", "动作生成", "动作序列"]
                for subtask in subtasks:
                    if isinstance(subtask, dict):
                        name = subtask.get("name", "")
                        if any(kw in name for kw in action_keywords):
                            text = extract_text_from_subtask(subtask)
                            if text:
                                action = parse_action_from_text(text, action_list)
                                if action:
                                    action = fallback_transport_if_empty(action)
                                    logger.info(f"✅ 从动作相关子任务 '{name}' 解析动作: {action}")
                                    # 🆕 如果动作有路径候选，检查是否选择了特定路径
                                    selected_path = self._extract_path_selection(text, action)
                                    if selected_path is not None:
                                        logger.info(f"✅ LLM选择了路径: {selected_path}")
                                    return action
                
                # 策略2：倒序扫描，查找包含动作标识的结果
                action_indicators = ["A.", "B.", "C.", "go grasp", "go to", "put", "transport", "explore"]
                for subtask in reversed(subtasks):
                    if isinstance(subtask, dict):
                        text = extract_text_from_subtask(subtask)
                        if text:
                            # 检查是否包含动作标识
                            text_lower = text.lower()
                            if any(indicator.lower() in text_lower for indicator in action_indicators):
                                action = parse_action_from_text(text, action_list)
                                if action:
                                    action = fallback_transport_if_empty(action)
                                    subtask_name = subtask.get("name", "未知")
                                    logger.info(f"✅ 从子任务 '{subtask_name}'（倒序扫描）解析动作: {action}")
                                    selected_path = self._extract_path_selection(text, action)
                                    if selected_path is not None:
                                        logger.info(f"✅ LLM选择了路径: {selected_path}")
                                    return action
                
                # 策略3：降级 - 使用第一个子任务（当前行为）
                first_subtask = subtasks[0]
                text = extract_text_from_subtask(first_subtask)
                if text:
                    action = parse_action_from_text(text, action_list)
                    if action:
                        action = fallback_transport_if_empty(action)
                        first_name = first_subtask.get("name", "未知") if isinstance(first_subtask, dict) else "未知"
                        logger.info(f"✅ 从第一个子任务 '{first_name}' 解析动作: {action}")
                        return action
        
        # 策略4：尝试从final_result或aggregated_content提取
        text = ""
        if isinstance(result, dict):
            if "final_result" in result:
                text = str(result["final_result"])
            elif "aggregated_content" in result:
                text = str(result["aggregated_content"])
        
        if text:
            action = parse_action_from_text(text, action_list)
            if action:
                action = fallback_transport_if_empty(action)
                logger.info(f"✅ 从final_result/aggregated_content解析动作: {action}")
                return action

        # 最后降级：在候选列表内部做一次“终结动作优先”的启发式选择
        if not action_list:
            logger.warning("⚠️  无法解析动作且动作列表为空，返回 [wait]")
            return "[wait]"

        # 关键修复：不要在解析失败时强行覆盖 QD/PlanAdjuster 已排序的结果。
        # 解析失败 -> 直接用 action_list 的第一个动作（它通常已经是 QD/调整后的优先动作）。
        last_action = action_history[-1] if action_history else None
        for a in action_list:
            if a != last_action:
                logger.warning(f"⚠️ 无法解析动作，使用已排序候选动作: {a}")
                return fallback_transport_if_empty(a)

        # 如果全部和 last_action 一样，退回第一个
        logger.warning(f"⚠️ 无法解析动作，且候选都与上一动作重复，使用第一个: {action_list[0]}")
        return fallback_transport_if_empty(action_list[0])
    
    def _build_path_info_text(self, action_list: List[str]) -> str:
        """
        🆕 构建路径信息文本，供LLM选择
        
        Args:
            action_list: 动作列表
            
        Returns:
            路径信息文本
        """
        if not self.current_path_candidates:
            return ""
        
        lines = ["\n📊 路径规划信息（部分动作包含多条路径候选）:"]
        
        for action in action_list:
            if action in self.current_path_candidates:
                candidates = self.current_path_candidates[action]
                lines.append(f"\n动作: {action}")
                lines.append(f"  共有 {len(candidates)} 条路径候选:")
                
                for i, cand in enumerate(candidates):
                    # 提取路径信息
                    steps = len(cand.moves)
                    cost_info = cand.cost
                    total_cost = cost_info.get('total', steps)
                    turns = cost_info.get('turns', 0)
                    
                lines.append(f"  路径{i+1}:")
                lines.append(f"    - 步数: {steps}")
                lines.append(f"    - 转弯次数: {turns}")
                lines.append(f"    - 总代价: {total_cost:.2f}")
                
                # 显示路径方向（简化）
                if cand.moves:
                    first_move = cand.moves[0]
                    direction = self._move_to_direction(first_move)
                    lines.append(f"    - 起始方向: {direction}")
                
                # 🆕 显示可视化文件路径（如果有）
                if cand.viz_file:
                    lines.append(f"    - 可视化文件: {cand.viz_file}")
                
                lines.append(f"  请选择最优路径（推荐：步数少、转弯少的路径）")
        
        return "\n".join(lines)

    def _actions_to_plan_steps(self, action_list: List[str]) -> List[PlanStep]:
        """将动作字符串转换为 PlanStep 列表。"""
        steps: List[PlanStep] = []
        for action in action_list:
            steps.append(self._create_plan_step(action))
        return steps

    def _plan_steps_to_actions(self, plan_steps: List[PlanStep]) -> List[str]:
        return [step.raw_text for step in plan_steps]

    def _create_plan_step(self, action: str) -> PlanStep:
        action_type = self._classify_action_type(action)
        metadata = {
            "type": action_type,
            "raw": action,
            "target_room": self._extract_room_from_action(action),
            "target_object": self._extract_object_from_action(action),
            "retry": False,
            "retry_count": 0,
        }
        name = action.split(" (")[0].strip() or action
        return PlanStep(name=name, raw_text=action, metadata=metadata)

    def _format_plan_guidance(
        self,
        plan_steps: List[PlanStep],
        feedback: Feedback,
        action_history: List[str],
    ) -> str:
        if not plan_steps or not feedback:
            return ""

        lines = ["🧭 PlanAdjuster 建议（自动调整）:"]
        lines.append(f"- 触发原因: {feedback.message}")
        if feedback.recommendation:
            lines.append(f"- 反馈建议: {feedback.recommendation}")

        # 🆕 优先检测两个房间之间的徘徊
        oscillation = self._detect_oscillation_between_rooms(action_history)
        if oscillation:
            room_a, room_b = oscillation
            lines.append(f"- ⚠️ 检测到在 {room_a} 和 {room_b} 之间来回徘徊")
            lines.append(f"- 🚫 请避免选择这两个房间，优先选择其他未探索的房间")
        
        # 检测单个房间的循环
        loop_room = self._detect_looping_room(action_history)
        if loop_room:
            lines.append(f"- 请避免重复进入 {loop_room}")

        lines.append("- 调整后优先顺序（前5项）:")
        for idx, step in enumerate(plan_steps[:5], start=1):
            lines.append(f"  {idx}. {step.raw_text}")

        return "\n".join(lines)

    def _promote_navigation_steps(
        self, plan_steps: List[PlanStep], feedback: Optional[Feedback], action_history: Optional[List[str]] = None
    ) -> List[PlanStep]:
        """
        在停滞/卡住时，将导航类动作提前。
        
        🆕 增强：如果检测到两个房间之间徘徊，会过滤掉这两个房间的导航动作。
        """
        if not plan_steps:
            return plan_steps
        trigger_types = {FeedbackType.PROGRESS_STALLED, FeedbackType.EXPLORATION_STALLED, FeedbackType.STUCK}  # 🆕 添加探索停滞
        if feedback is None or feedback.type not in trigger_types:
            return plan_steps

        # 🆕 检测两个房间之间的徘徊
        oscillation_rooms = None
        if action_history:
            oscillation = self._detect_oscillation_between_rooms(action_history)
            if oscillation:
                oscillation_rooms = set(oscillation)
                logger.warning(f"🚫 过滤徘徊房间的导航动作: {oscillation_rooms}")

        prioritized: List[PlanStep] = []
        remaining: List[PlanStep] = []
        promoted_count = 0

        for step in plan_steps:
            # 🆕 如果是徘徊的房间，跳过
            if oscillation_rooms:
                step_room = step.metadata.get("target_room")
                if step_room and step_room in oscillation_rooms:
                    logger.info(f"   ⏭️ 跳过徘徊房间的导航动作: {step.raw_text}")
                    continue
            
            if (
                step.metadata.get("type") in {"navigate", "explore"}
                and promoted_count < 2
            ):
                prioritized.append(step)
                promoted_count += 1
            else:
                remaining.append(step)

        # 如果没有可提升的导航动作，保持原计划
        if not prioritized:
            return plan_steps

        prioritized.extend(remaining)
        return prioritized

    def _detect_looping_room(self, action_history: List[str]) -> Optional[str]:
        """检测最近是否重复进入同一个房间。"""
        recent_rooms: List[str] = []
        for action in reversed(action_history[-6:]):
            room = self._extract_room_from_action(action)
            if room:
                recent_rooms.append(room)
            if len(recent_rooms) >= 3:
                break

        if len(recent_rooms) >= 3 and len(set(r for r in recent_rooms if r)) == 1:
            return recent_rooms[0]
        return None
    
    def _detect_oscillation_between_rooms(self, action_history: List[str]) -> Optional[Tuple[str, str]]:
        """
        🆕 增强：检测是否在两个房间之间来回徘徊
        
        Args:
            action_history: 动作历史列表
            
        Returns:
            如果检测到徘徊，返回(房间A, 房间B)的元组；否则返回None
            
        检测逻辑（增强）：
        1. 检查最近12个动作中的房间序列
        2. 检测多种徘徊模式：
           - 严格交替：A -> B -> A -> B
           - 近似交替：A -> B -> A -> B -> A（允许一次重复）
           - 频繁切换：在最近6个动作中，两个房间各出现3次以上
        3. 记录徘徊历史，避免重复触发
        """
        # 🆕 初始化徘徊历史（如果不存在）
        if not hasattr(self, '_oscillation_history'):
            self._oscillation_history = []
        
        recent_rooms: List[str] = []
        for action in reversed(action_history[-12:]):  # 🆕 检查最近12个动作
            room = self._extract_room_from_action(action)
            if room:
                recent_rooms.append(room)
            if len(recent_rooms) >= 8:  # 🆕 至少需要8个房间动作才能判断徘徊
                break
        
        if len(recent_rooms) < 4:
            return None
        
        # 检查是否只有两个不同的房间
        unique_rooms = list(set(recent_rooms))
        if len(unique_rooms) != 2:
            return None
        
        room_a, room_b = unique_rooms[0], unique_rooms[1]
        
        # 🆕 策略1：检测严格交替模式（A -> B -> A -> B 或 B -> A -> B -> A）
        last_4_rooms = recent_rooms[:4]
        if len(set(last_4_rooms)) == 2:
            pattern_ab = [room_a, room_b, room_a, room_b]
            pattern_ba = [room_b, room_a, room_b, room_a]
            
            if last_4_rooms == pattern_ab or last_4_rooms == pattern_ba:
                # 🆕 检查是否已经在徘徊历史中（避免重复触发）
                oscillation_key = tuple(sorted([room_a, room_b]))
                if oscillation_key not in self._oscillation_history:
                    self._oscillation_history.append(oscillation_key)
                    logger.warning(f"🔄 检测到在两个房间之间徘徊（严格交替）: {room_a} <-> {room_b}")
                    return (room_a, room_b)
                else:
                    logger.debug(f"🔄 徘徊已记录，跳过重复触发: {room_a} <-> {room_b}")
                    return (room_a, room_b)  # 仍然返回，但不再记录
        
        # 🆕 策略2：检测近似交替模式（允许一次重复）
        last_6_rooms = recent_rooms[:6]
        if len(set(last_6_rooms)) == 2:
            # 统计每个房间的出现次数
            count_a = last_6_rooms.count(room_a)
            count_b = last_6_rooms.count(room_b)
            
            # 如果两个房间都出现3次以上，且最近4个动作中有交替
            if count_a >= 3 and count_b >= 3:
                # 检查最近4个是否基本交替
                last_4 = last_6_rooms[:4]
                if len(set(last_4)) == 2:
                    oscillation_key = tuple(sorted([room_a, room_b]))
                    if oscillation_key not in self._oscillation_history:
                        self._oscillation_history.append(oscillation_key)
                        logger.warning(f"🔄 检测到在两个房间之间徘徊（近似交替）: {room_a} <-> {room_b}")
                        return (room_a, room_b)
        
        # 🆕 策略3：检测频繁切换（在最近8个动作中，两个房间频繁出现）
        if len(recent_rooms) >= 8:
            last_8_rooms = recent_rooms[:8]
            count_a = last_8_rooms.count(room_a)
            count_b = last_8_rooms.count(room_b)
            
            # 如果两个房间都出现4次以上，认为是在频繁切换
            if count_a >= 4 and count_b >= 4:
                oscillation_key = tuple(sorted([room_a, room_b]))
                if oscillation_key not in self._oscillation_history:
                    self._oscillation_history.append(oscillation_key)
                    logger.warning(f"🔄 检测到在两个房间之间频繁切换: {room_a} <-> {room_b}")
                    return (room_a, room_b)
        
        return None

    def _extract_room_from_action(self, action: Optional[str]) -> Optional[str]:
        if not action:
            return None
        match = re.search(r"(?:go to|explore)\s+([a-z0-9_\-\s]+)", action, re.IGNORECASE)
        if not match:
            return None
        room = match.group(1).strip()
        for splitter in [" and", ",", ".", " to ", " for "]:
            if splitter in room:
                room = room.split(splitter)[0].strip()
        return room or None

    def _extract_object_from_action(self, action: Optional[str]) -> Optional[str]:
        if not action:
            return None
        match = re.search(r"go grasp\s+([a-z0-9_\-\s]+)", action, re.IGNORECASE)
        if not match:
            return None
        obj = match.group(1).strip()
        for splitter in [" in ", " at ", ",", "."]:
            if splitter in obj:
                obj = obj.split(splitter)[0].strip()
        return obj or None
    
    def _evaluate_task_progress(self, satisfied: List) -> Optional[Dict[str, Any]]:
        """
        🆕 评估任务完成进度（类似StarDojo的EvaluationBridge）
        
        Args:
            satisfied: 已运输的物体列表
            
        Returns:
            评估结果字典，包含：
            - completed: 是否完成
            - current_quantity: 当前完成数量
            - target_quantity: 目标数量
            - completion_rate: 完成率（0-100）
        """
        if not self.goal_objects:
            return None
        
        # 计算目标总数量
        target_quantity = sum(self.goal_objects.values())
        
        # 统计已运输的物体（只统计目标物体，type==0）
        transported_objects = {}
        for obj in satisfied:
            if obj.get('type') == 0:  # 目标物体
                obj_name = obj.get('name', '').lower()
                if obj_name:
                    transported_objects[obj_name] = transported_objects.get(obj_name, 0) + 1
        
        # 计算当前完成数量（按目标物体统计）
        current_quantity = 0
        for obj_name, target_count in self.goal_objects.items():
            obj_name_lower = obj_name.lower()
            transported_count = transported_objects.get(obj_name_lower, 0)
            # 取已运输数量和目标数量的较小值（避免超额计算）
            current_quantity += min(transported_count, target_count)
        
        # 计算完成率
        completion_rate = (current_quantity / target_quantity * 100) if target_quantity > 0 else 0.0
        
        # 判断是否完成
        completed = current_quantity >= target_quantity
        
        return {
            "status": "completed" if completed else "in_progress",
            "completed": completed,
            "current_quantity": current_quantity,
            "target_quantity": target_quantity,
            "completion_rate": completion_rate,
            "transported_objects": transported_objects,
        }

    def _get_remaining_goal_rooms(
        self,
        obj_per_room: Dict,
        satisfied: List,
    ) -> Set[str]:
        """
        🆕 计算仍然存在未完成目标物体的房间集合。

        逻辑：
        - 使用 self.goal_objects 作为目标物体及数量
        - 使用 satisfied 统计已经运输完成的数量
        - 使用 obj_per_room 判定每个房间中有哪些目标物体
        - 如果某个房间中存在“仍未达到目标数量”的物体，则该房间被视为优先房间
        """
        remaining_rooms: Set[str] = set()

        if not self.goal_objects or not obj_per_room:
            return remaining_rooms

        progress = self._evaluate_task_progress(satisfied) or {}
        transported_objects: Dict[str, int] = progress.get("transported_objects", {})

        for room, items in obj_per_room.items():
            # items[0] 通常是目标物体列表（与 _build_state_description 中保持一致）
            target_list = items[0] if isinstance(items, (list, tuple)) and items else []
            for obj in target_list:
                obj_name = str(obj.get("name", "")).lower()
                if not obj_name:
                    continue
                target_total = self.goal_objects.get(obj_name, 0)
                if target_total <= 0:
                    continue
                transported_count = transported_objects.get(obj_name, 0)
                if transported_count < target_total:
                    remaining_rooms.add(room)
                    break

        if remaining_rooms:
            logger.info(f"🎯 剩余目标房间: {sorted(list(remaining_rooms))}")
        return remaining_rooms
    
    def _extract_room_name(self, room_str: str) -> str:
        """
        🆕 从房间字符串中提取房间名称
        
        Args:
            room_str: 房间字符串，可能是 "<Office> (3000)" 或 "Office"
            
        Returns:
            房间名称，如 "Office"
        """
        if not room_str:
            return ""
        
        # 如果包含 "<" 和 ">"，提取中间的名称
        if "<" in room_str and ">" in room_str:
            start = room_str.find("<") + 1
            end = room_str.find(">")
            if start > 0 and end > start:
                return room_str[start:end]
        
        # 如果包含括号，提取括号前的部分
        if "(" in room_str:
            return room_str.split("(")[0].strip()
        
        # 否则直接返回
        return room_str.strip()
    
    def _move_to_direction(self, move: Tuple[int, int]) -> str:
        """将移动向量转换为方向描述"""
        dx, dy = move
        if dx > 0:
            return "向右"
        elif dx < 0:
            return "向左"
        elif dy > 0:
            return "向上"
        elif dy < 0:
            return "向下"
        else:
            return "原地"
    
    def _extract_path_selection(self, text: str, action: str) -> Optional[int]:
        """
        🆕 从LLM响应中提取路径选择
        
        Args:
            text: LLM响应文本
            action: 选中的动作
            
        Returns:
            选中的路径索引（0-based），如果未选择则返回None
        """
        if action not in self.current_path_candidates:
            return None
        
        text_lower = text.lower()
        
        # 尝试匹配路径编号（路径1、路径2、路径3等）
        for i in range(len(self.current_path_candidates[action])):
            path_keywords = [
                f"路径{i+1}",
                f"path {i+1}",
                f"路径 {i+1}",
                f"route {i+1}",
                f"第{i+1}条",
                f"第 {i+1} 条",
            ]
            for keyword in path_keywords:
                if keyword in text_lower:
                    logger.info(f"✅ 检测到路径选择: {keyword} (索引 {i})")
                    return i
        
        # 尝试匹配路径特征（最短、最少转弯等）
        if "最短" in text_lower or "最少步数" in text_lower or "min steps" in text_lower:
            # 选择步数最少的路径
            candidates = self.current_path_candidates[action]
            min_steps = min(len(c.moves) for c in candidates)
            for i, cand in enumerate(candidates):
                if len(cand.moves) == min_steps:
                    logger.info(f"✅ 根据步数选择路径: {i} ({min_steps} 步)")
                    return i
        
        if "最少转弯" in text_lower or "min turns" in text_lower:
            # 选择转弯最少的路径
            candidates = self.current_path_candidates[action]
            min_turns = min(c.cost.get('turns', 0) for c in candidates)
            for i, cand in enumerate(candidates):
                if cand.cost.get('turns', 0) == min_turns:
                    logger.info(f"✅ 根据转弯数选择路径: {i} ({min_turns} 次转弯)")
                    return i
        
        return None
    
    def _lightweight_decision(
        self,
        task_description: str,
        action_list: List[str],
    ) -> Dict[str, Any]:
        """
        🚀 TDW专用轻量决策：每步只调用一次LLM，不再用4子任务
        
        Args:
            task_description: 任务描述
            action_list: 可用动作列表
            
        Returns:
            决策结果字典（兼容完整模式格式）
        """
        from ..executors.cloud_executor import CloudExecutor
        
        logger.info("⚡ 轻量模式：直接调用LLM进行决策（跳过任务拆解）")
        
        # 创建简化的子任务（仅用于调用LLM）
        from ..models.subtask import Subtask
        from ..models.execution_mode import ExecutionMode
        
        lightweight_subtask = Subtask(
            name="动作选择",
            description=task_description,
            execution_mode=ExecutionMode.CLOUD,
        )
        
        # 使用CloudExecutor直接执行
        executor = CloudExecutor(config=self.task_manager.config, model=self.lm_id)
        
        try:
            # 直接调用LLM（只调用一次）
            result = executor.execute(lightweight_subtask)
            
            # 构造兼容格式的结果
            if isinstance(result, dict):
                # CloudExecutor返回字典格式：{"result": "...", "usage": {"total_tokens": ...}, ...}
                result_text = result.get("result", "")
                usage = result.get("usage", {})
                total_tokens = usage.get("total_tokens", 0) if isinstance(usage, dict) else 0
                
                return {
                    "subtask_results": [
                        {
                            "name": "动作选择",
                            "result": result_text,
                            "status": result.get("status", "success"),
                            "tokens": total_tokens,
                        }
                    ],
                    "total_tokens": total_tokens,
                    "status": result.get("status", "success"),
                }
            else:
                # 如果executor返回的是字符串（降级情况）
                return {
                    "subtask_results": [
                        {
                            "name": "动作选择",
                            "result": str(result),
                            "status": "success",
                            "tokens": 0,  # 无法获取token信息
                        }
                    ],
                    "total_tokens": 0,
                    "status": "success",
                }
        except Exception as e:
            logger.error(f"⚠️ 轻量模式LLM调用失败: {e}")
            import traceback
            logger.debug(traceback.format_exc())
            # 降级：返回空结果
            return {
                "subtask_results": [
                    {
                        "name": "动作选择",
                        "result": "",
                        "status": "failed",
                        "tokens": 0,
                    }
                ],
                "total_tokens": 0,
                "status": "failed",
            }


class TdwPFAgent(BaseLMAgent):
    """复用官方动作逻辑、由 TaskManager 提供策略的 TDW Agent。"""

    def __init__(self, agent_id: int, logger, max_frames: int, args, output_dir: str = 'results'):
        super().__init__(agent_id, logger, max_frames, args, output_dir)
        self.agent_type = 'lm_agent'
        pf_config = getattr(args, "pf_config", None)
        # 🆕 传递args给PFDecisionMaker，用于创建LLM辅助实例
        self.decision_maker = PFDecisionMaker(
            agent_id=agent_id, 
            lm_id=args.lm_id, 
            config=pf_config,
            llm_helper_args=args,  # 🆕 传递args用于创建LLM辅助实例
            max_frames=max_frames  # 🆕 传递max_frames用于状态描述
        )
        self.LLM = self.decision_maker
        self.logger.info(f"PF Agent {agent_id} 初始化完成 - 使用 TaskManager 决策（prompt对齐，max_frames={max_frames}）")
        self._llm_plan_retry_count = 0  # 🆕 跟踪重试次数

    def LLM_plan(self):
        """
        🆕 重写 LLM_plan 方法，添加日志和错误处理
        """
        try:
            self._llm_plan_retry_count += 1
            logger.info(f"🔄 LLM_plan() 调用 #{self._llm_plan_retry_count}")
            
            plan, info = self.LLM.run(
                self.num_frames, 
                self.current_room, 
                self.rooms_explored, 
                self.obs['held_objects'],
                [self.object_info[x] for x in self.satisfied if x in self.object_info], 
                self.object_list, 
                self.object_per_room, 
                self.action_history, 
                self.dialogue_history, 
                self.obs['oppo_held_objects'], 
                self.oppo_last_room
            )
            
            if plan is None:
                logger.warning("⚠️  LLM_plan() 返回 None，使用 [wait]")
                plan = "[wait]"
            
            logger.info(f"✅ LLM_plan() 返回: {plan[:100]}...")  # 只显示前100字符
            return plan, info
            
        except Exception as e:
            logger.error(f"❌ LLM_plan() 异常: {e}")
            import traceback
            traceback.print_exc()
            # 返回一个安全的默认 plan
            return "[wait]", {"error": str(e)}
    
    def get_statistics(self) -> Dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "agent_type": self.agent_type,
            "total_steps": getattr(self, "steps", 0),
            "total_decisions": self.decision_maker.total_decisions,
            "total_tokens": self.decision_maker.total_tokens,
            "avg_decision_time": (
                sum(self.decision_maker.decision_times) / len(self.decision_maker.decision_times)
                if self.decision_maker.decision_times else 0
            ),
        }

