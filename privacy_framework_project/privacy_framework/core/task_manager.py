"""
任务管理器
"""
import os
import time
from typing import Dict, Any, Optional, List
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import defaultdict
from pathlib import Path
import re
from ..models.task import Task, TaskType, TaskStatus
from ..models.subtask import ExecutionMode, Subtask
from .subtask_graph import SubtaskGraph
from .task_decomposer import TaskDecomposer
from .model_selector import ModelSelector
from .result_aggregator import ResultAggregator
from .state_transition_graph import StateTransitionGraph
from .state_cache import StateCache, CachedPlanInfo
from .qd_planner import MapElites
from .qd_policy import derive_state_conditioned_suffix_plan
from ..executors.local_executor import LocalExecutor
from ..executors.cloud_executor import CloudExecutor
from ..utils.logger import default_logger as logger
from ..utils.config import default_config


class TaskManager:
    def __init__(
        self,
        config=None,
        enable_parallel: bool = True,
        max_workers: int = 4,
        retry_limit: int = 3,
        model: str = None,
        decomposer_mode: str = None,
    ):
        self.config = config or default_config

        # 任务拆解模式：rule / llm / hybrid
        if decomposer_mode is None:
            if isinstance(self.config, dict):
                decomposer_mode = self.config.get("decomposer_mode", "rule")
            else:
                decomposer_mode = getattr(self.config, "decomposer_mode", "rule")

        self.decomposer = TaskDecomposer(
            mode=decomposer_mode,
            config=self.config,
            model=model,
        )
        self.model_selector = ModelSelector(self.config)
        self.result_aggregator = ResultAggregator()
        self.local_executor = LocalExecutor()
        # 传递模型参数到 CloudExecutor
        self.cloud_executor = CloudExecutor(self.config, model=model)
        
        self.enable_parallel = enable_parallel
        self.max_workers = max_workers
        self.retry_limit = retry_limit
        self.execution_stats = defaultdict(dict)


        # ------------------------------
        # 状态复用/跳转：缓存与里程碑状态图
        # ------------------------------
        try:
            project_root = Path(__file__).parent.parent.parent
            cache_path = project_root / "experiments" / "state_cache" / "state_cache.json"
            self.state_cache = StateCache(cache_path)
        except Exception as e:
            logger.warning(f"StateCache 初始化失败，将禁用状态缓存: {e}")
            self.state_cache = None
        
        if enable_parallel:
            logger.info(f"任务管理器初始化完成 [并行模式: max_workers={max_workers}]")
        else:
            logger.info("任务管理器初始化完成 [顺序模式]")
    
    def process_task(
        self,
        description: str,
        task_type: TaskType = TaskType.GENERAL,
        privacy_level: Optional[str] = None,
        *,
        # 状态复用相关参数（均为可选，保持向后兼容）
        task_signature: Optional[str] = None,
        start_state_label: Optional[str] = None,
        goal_state_label: Optional[str] = None,
        observed_state_label: Optional[str] = None,
    ) -> Dict[str, Any]:
        logger.info(f"\n{'='*60}")
        logger.info(f"开始处理任务: {description[:100]}...")  # 只显示前100字符
        logger.info(f"{'='*60}\n")
        
        task = Task(description=description, task_type=task_type)
        task.status = TaskStatus.DECOMPOSING
        
        try:
            logger.info("步骤1: 任务拆解")
            subtasks = self.decomposer.decompose(task)
            task.subtasks = subtasks
            
            logger.info("\n步骤2: 模型选择（已移除隐私评估）")
            for subtask in subtasks:
                # 兼容字段：不再做隐私评估，统一置 0
                subtask.privacy_risk_score = 0.0
                self.model_selector.estimate_complexity(subtask)
                self.model_selector.select_execution_mode(subtask)
            
            logger.info("\n步骤3: 执行子任务")
            task.status = TaskStatus.EXECUTING
            
            # 保留依赖图构建、拓扑排序、并行执行
            if self.enable_parallel:
                exec_stats = self._execute_parallel(
                    subtasks,
                    task_signature=task_signature or description[:120],
                    start_state_label=start_state_label,
                    goal_state_label=goal_state_label,
                    observed_state_label=observed_state_label,
                )
                logger.info(f"\n并行执行统计: {exec_stats}")
            else:
                for subtask in subtasks:
                    self._execute_subtask(subtask)
            
            logger.info("\n步骤4: 聚合结果")
            result = self.result_aggregator.aggregate(task, subtasks)
            task.result = result
            task.status = TaskStatus.COMPLETED
            
            logger.info(f"\n{'='*60}")
            logger.info("任务处理完成!")
            logger.info(f"{'='*60}\n")
            return result
        except Exception as e:
            error_msg = f"任务处理失败: {str(e)}"
            logger.error(error_msg)
            task.status = TaskStatus.FAILED
            return {"status": "error", "task_id": task.task_id, "error": error_msg}
    
    def _execute_subtask(self, subtask):
        if subtask.execution_mode == ExecutionMode.LOCAL:
            self.local_executor.execute(subtask)
        elif subtask.execution_mode in [ExecutionMode.CLOUD, ExecutionMode.SANITIZED_CLOUD]:
            self.cloud_executor.execute(subtask)
        else:
            logger.warning(f"子任务 '{subtask.name}' 需要安全容器，当前使用本地执行")
            self.local_executor.execute(subtask)

    # ------------------------------------------------------------------ #
    # 状态缓存 + QD 在线：统一的排序偏好注入逻辑
    # ------------------------------------------------------------------ #
    def _apply_state_cache_and_qd_priorities(
        self,
        subtasks: List[Subtask],
        *,
        task_signature: str,
        current_state_label: Optional[str],
    ) -> None:
        """
        根据 StateCache / QD repertoire 为当前子任务集合注入 `preferred_order` 排序偏好。

        说明：
        - 不改变依赖结构，只影响同层内的执行顺序。
        - 若 StateCache 命中且通过门控，则优先生效；
        - 若未命中缓存且启用了 enable_qd_online，则使用 QD 的 best plan 作为排序依据。
        """

        def _extract_qd_phase_label(raw_label: Optional[str], *, task_flavor: str) -> Optional[str]:
            """Best-effort map current_state_label into a QD policy phase label.

            QD state-conditioned suffix policy expects milestone-like labels
            (e.g. identify_target/navigate_to_object/grasp_object/...).
            TDW integration may instead pass a hashed observation label
            like "room=...|p=...|held=...".
            """
            if not raw_label:
                return None
            s = str(raw_label).strip()
            if not s:
                return None

            # Allow explicit phase embedding:
            # - "phase=navigate_to_goal|..."
            # - "navigate_to_goal"
            m = re.search(r"(?:^|\|)phase=([^|]+)", s)
            if m:
                return m.group(1).strip() or None
            if s in {
                "identify_target",
                "navigate_to_object",
                "grasp_object",
                "adjust_orientation",
                "navigate_to_goal",
                "place_object",
                "verify",
            }:
                return s

            # Heuristic for TDW observed labels: "room=...|p=0..4|held=...|goal_here=..."
            if task_flavor == "food":
                m2 = re.search(r"(?:^|\|)p=(\d+)", s)
                if m2:
                    try:
                        p = int(m2.group(1))
                    except Exception:
                        p = None
                    if p is not None:
                        # Approximate milestone by progress bucket.
                        # p=0: early exploration/target finding
                        # p=1: navigation/search
                        # p=2: grasping
                        # p=3: navigating to goal
                        # p=4: placing/finishing
                        if p <= 0:
                            return "identify_target"
                        if p == 1:
                            return "navigate_to_object"
                        if p == 2:
                            return "grasp_object"
                        if p == 3:
                            return "navigate_to_goal"
                        return "place_object"
            return None

        # 命中门控阈值（可通过 config 覆盖）
        cache_min_success_rate = 0.6
        cache_max_avg_steps = None
        cache_max_avg_tokens = None
        try:
            if isinstance(self.config, dict):
                cache_min_success_rate = float(self.config.get("cache_min_success_rate", cache_min_success_rate))
                cache_max_avg_steps = self.config.get("cache_max_avg_steps", cache_max_avg_steps)
                cache_max_avg_tokens = self.config.get("cache_max_avg_tokens", cache_max_avg_tokens)
        except Exception:
            pass

        cached_plan = None
        # ---------------- StateCache 优先 ----------------
        if self.state_cache and current_state_label:
            cached_plan = self.state_cache.get(task_signature, current_state_label)
            if cached_plan and cached_plan.plan_subtask_ids:
                # 命中门控：成功率 / 平均步数 / 平均 token
                total_trials = (cached_plan.success_count or 0) + (cached_plan.fail_count or 0)
                success_rate = (cached_plan.success_count / total_trials) if total_trials > 0 else 1.0
                if success_rate < cache_min_success_rate:
                    logger.info(
                        f"🧠 StateCache 命中但未通过门控(success_rate={success_rate:.2f}<{cache_min_success_rate}): 不使用"
                    )
                    cached_plan = None
                if cached_plan and cache_max_avg_steps is not None and cached_plan.avg_steps is not None:
                    if cached_plan.avg_steps > float(cache_max_avg_steps):
                        logger.info("🧠 StateCache 命中但 avg_steps 超阈值：不使用")
                        cached_plan = None
                if cached_plan and cache_max_avg_tokens is not None and cached_plan.avg_tokens is not None:
                    if cached_plan.avg_tokens > float(cache_max_avg_tokens):
                        logger.info("🧠 StateCache 命中但 avg_tokens 超阈值：不使用")
                        cached_plan = None

            if cached_plan and cached_plan.plan_subtask_ids:
                # 记录一个偏好序（不强制执行顺序，以免破坏依赖图）
                pref = {sid: i for i, sid in enumerate(cached_plan.plan_subtask_ids)}
                for st in subtasks:
                    st.metadata["preferred_order"] = pref.get(st.subtask_id, 10**9)
                    # 标记来源（便于后续调试）
                    if st.subtask_id in pref:
                        st.metadata["state_cache_preferred"] = True
                logger.info(
                    f"🧠 命中 StateCache: state='{current_state_label}', plan_len={len(cached_plan.plan_subtask_ids)}"
                )
                return  # 命中缓存后，不再使用 QD 覆盖

        # ---------------- QD 在线排序（MAP-Elites best plan） ----------------
        try:
            enable_qd_online = False
            qd_repertoire_path = None
            qd_task_flavor = "food"
            if isinstance(self.config, dict):
                enable_qd_online = bool(self.config.get("enable_qd_online", False))
                qd_repertoire_path = self.config.get("qd_repertoire_path")
                qd_task_flavor = str(self.config.get("qd_task_flavor", qd_task_flavor))
            else:
                enable_qd_online = bool(getattr(self.config, "enable_qd_online", False))
                qd_repertoire_path = getattr(self.config, "qd_repertoire_path", None)
                qd_task_flavor = str(getattr(self.config, "qd_task_flavor", qd_task_flavor))

            if enable_qd_online and qd_repertoire_path:
                rp = Path(str(qd_repertoire_path))
                if not rp.exists():
                    logger.info(f"🧬 QD在线已启用，但找不到 repertoire 文件：{rp.as_posix()}")
                    return

                raw_state_label = current_state_label
                policy_state_label = _extract_qd_phase_label(
                    raw_state_label,
                    task_flavor=qd_task_flavor,
                )

                me = MapElites.load(rp)
                best = me.best()
                if not (best and best.plan):
                    logger.info(f"🧬 QD在线已启用，但 repertoire best 为空：{rp.as_posix()}")
                    return

                # --- Policy upgrade ---
                # Instead of applying a single global plan, derive a suffix plan
                # conditioned on the current abstract milestone state label.
                conditioned = derive_state_conditioned_suffix_plan(
                    best_plan=list(best.plan),
                    current_state_label=policy_state_label,
                    task_flavor=qd_task_flavor,
                )

                # 只保留当前任务中存在的 subtask_id（避免旧 plan / 不同任务的 id 污染）
                valid_ids = {st.subtask_id for st in subtasks}
                qd_plan = [sid for sid in conditioned if sid in valid_ids]
                if qd_plan:
                    pref = {sid: i for i, sid in enumerate(qd_plan)}
                    for st in subtasks:
                        st.metadata.setdefault("preferred_order", pref.get(st.subtask_id, 10**9))
                        st.metadata["qd_preferred"] = True if st.subtask_id in pref else False
                    logger.info(
                        f"🧬 QD在线排序生效(按状态): state='{policy_state_label}', raw_state='{raw_state_label}', "
                        f"flavor='{qd_task_flavor}', repertoire='{rp.as_posix()}', best_quality={best.quality:.3f}, plan_len={len(qd_plan)}"
                    )
                else:
                    logger.info("🧬 QD在线已启用，但 best plan 与当前子任务集合无交集：跳过")
        except Exception as e:
            logger.warning(f"🧬 QD在线加载/应用失败(忽略): {e}")
    
    def _execute_parallel(
        self,
        subtasks: List[Subtask],
        *,
        # 🆕 允许外部不传这些参数（兼容旧调用）
        task_signature: str = "",
        start_state_label: Optional[str] = None,
        goal_state_label: Optional[str] = None,
        observed_state_label: Optional[str] = None,
    ) -> Dict[str, Any]:
        start_time = time.time()
        logger.info("⚙️  构建任务依赖图...")
        graph = SubtaskGraph()
        graph.build_from_subtasks(subtasks)

        # 🆕 构建里程碑状态图（用于调试/后续QD接入）
        stg = StateTransitionGraph()
        stg.build_from_subtasks(subtasks)

        # 当前抽象状态（由环境适配器提供 observed_state_label，或由已完成子任务推进）
        current_state_label = observed_state_label or start_state_label

        # 🆕 修复 StateCache key 语义：写入/读取都用“起始里程碑状态”作为 key
        start_label_for_cache = current_state_label

        # 🧠/🧬 统一应用 StateCache + QD 排序偏好
        self._apply_state_cache_and_qd_priorities(
            subtasks=subtasks,
            task_signature=task_signature,
            current_state_label=current_state_label,
        )

        layers = graph.get_execution_order()
        logger.info(f"📊 分为 {len(layers)} 层")
        
        # 🆕 保存任务依赖图可视化
        try:
            project_root = Path(__file__).parent.parent.parent
            graph_output_dir = project_root / "dependency_graphs"
            graph_output_dir.mkdir(exist_ok=True)
            timestamp = int(time.time())
            graph_path = graph_output_dir / f"dependency_graph_{timestamp}.png"
            graph.visualize(str(graph_path))
            logger.info(f"📊 任务依赖图已保存到: {graph_path}")
            
            # 如果启用了 AOE 网，也保存 AOE 网图
            if graph.use_aoe and graph.aoe_network:
                aoe_path = graph_output_dir / f"aoe_network_{timestamp}.png"
                graph.visualize_aoe_network(str(aoe_path))
                logger.info(f"📊 AOE网图已保存到: {aoe_path}")
        except Exception as e:
            logger.warning(f"⚠️  保存依赖图时出错: {e}")
        
        total_executed = 0
        total_failed = 0

        # 🆕 收集执行序列（用于写回后缀计划与统计）
        executed_sequence: List[str] = []
        total_tokens = 0.0
        
        for layer_idx, layer_subtasks in enumerate(layers):
            # 🆕 同层内按缓存偏好顺序做一次排序（保持并行层不变）
            layer_subtasks = sorted(
                layer_subtasks,
                key=lambda s: s.metadata.get("preferred_order", 10**9),
            )
            logger.info(f"\n🚀 执行第 {layer_idx + 1}/{len(layers)} 层: {len(layer_subtasks)} 个并行任务")
            results = self._execute_layer_parallel(layer_subtasks)
            for subtask_id, success in results.items():
                if success:
                    total_executed += 1
                    graph.mark_completed(subtask_id)
                    executed_sequence.append(subtask_id)
                    # 更新抽象状态：优先使用 post_state_label
                    st = next((x for x in layer_subtasks if x.subtask_id == subtask_id), None)
                    if st and st.post_state_label:
                        current_state_label = st.post_state_label

                    # 🆕 token 累计（兼容多种 result 格式）
                    if st and isinstance(st.result, dict):
                        usage = st.result.get("usage")
                        if isinstance(usage, dict) and usage.get("total_tokens") is not None:
                            total_tokens += float(usage.get("total_tokens") or 0)
                        elif st.result.get("tokens") is not None:
                            total_tokens += float(st.result.get("tokens") or 0)
                else:
                    total_failed += 1
                    graph.mark_failed(subtask_id)
        
        elapsed_time = time.time() - start_time

        # 🆕 写回缓存（修复 key + 只缓存“从里程碑到目标”的后缀路径）
        try:
            if self.state_cache and start_label_for_cache and goal_state_label:
                # 后缀路径：找到第一次到达 start_label_for_cache 的子任务位置 k（用 pre/post 标签近似）
                # 如果找不到，就回退到 executed_sequence 全序
                suffix = list(executed_sequence)
                if executed_sequence:
                    # 建立 subtask_id -> subtask 的索引
                    id_to_st = {st.subtask_id: st for st in subtasks}
                    k = None
                    for idx, sid in enumerate(executed_sequence):
                        st = id_to_st.get(sid)
                        if not st:
                            continue
                        if (st.pre_state_label == start_label_for_cache) or (st.post_state_label == start_label_for_cache):
                            k = idx
                            break
                    if k is not None and k + 1 < len(executed_sequence):
                        suffix = executed_sequence[k + 1 :]

                if suffix:
                    # 🆕 使用真实的执行统计数据（如果提供）
                    if execution_stats:
                        avg_steps = execution_stats.get("total_steps", float(len(suffix)))
                        avg_time = execution_stats.get("total_time", float(elapsed_time))
                        avg_tokens = execution_stats.get("total_tokens", float(total_tokens))
                        success_count = 1 if execution_stats.get("success", total_failed == 0) else 0
                        fail_count = 1 if not execution_stats.get("success", total_failed == 0) else 0
                    else:
                        # 回退到原有逻辑
                        avg_steps = float(len(suffix))
                        avg_time = float(elapsed_time)
                        avg_tokens = float(total_tokens)
                        success_count = 1 if total_failed == 0 else 0
                        fail_count = 1 if total_failed > 0 else 0

                    self.state_cache.put(
                        CachedPlanInfo(
                            task_signature=task_signature,
                            state_label=start_label_for_cache,
                            plan_subtask_ids=suffix,
                            avg_steps=avg_steps,
                            avg_time=avg_time,
                            avg_tokens=avg_tokens,
                            success_count=success_count,
                            fail_count=fail_count,
                            extra={
                                "goal_state_label": goal_state_label,
                                "execution_stats": execution_stats,
                            },
                        )
                    )
        except Exception as e:
            logger.debug(f"StateCache 写入失败(忽略): {e}")

        return {
            "total_subtasks": len(subtasks),
            "executed": total_executed,
            "failed": total_failed,
            "layers": len(layers),
            "elapsed_time": elapsed_time,
            "parallelism_factor": len(subtasks) / len(layers) if layers else 1,
        }
    
    def _execute_layer_parallel(self, layer_subtasks: List[Subtask]) -> Dict[str, bool]:
        results = {}
        if len(layer_subtasks) == 1:
            subtask = layer_subtasks[0]
            success = self._execute_with_retry(subtask)
            results[subtask.subtask_id] = success
            return results
        
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            future_to_subtask = {
                executor.submit(self._execute_with_retry, subtask): subtask
                for subtask in layer_subtasks
            }
            for future in as_completed(future_to_subtask):
                subtask = future_to_subtask[future]
                try:
                    success = future.result()
                    results[subtask.subtask_id] = success
                    status = "✅" if success else "❌"
                    logger.info(f"  {status} {subtask.name}")
                except Exception as e:
                    logger.error(f"  ❌ {subtask.name}: {e}")
                    results[subtask.subtask_id] = False
        return results
    
    def _execute_with_retry(self, subtask: Subtask) -> bool:
        for attempt in range(self.retry_limit):
            try:
                self._execute_subtask(subtask)
                return True
            except Exception as e:
                logger.warning(f"  尝试 {attempt + 1}/{self.retry_limit} 失败: {e}")
                if attempt < self.retry_limit - 1:
                    time.sleep(2 ** attempt)
        return False
