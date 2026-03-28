"""
ALFRED执行器 - 用于在ALFRED环境中运行实验和评估
"""

import os
import sys
import json
import time
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass

# ALFRED路径配置
ALFRED_ROOT = os.environ.get('ALFRED_ROOT', '')
if ALFRED_ROOT and ALFRED_ROOT not in sys.path:
    sys.path.insert(0, ALFRED_ROOT)

from ..executors.base_executor import BaseExecutor
from ..models.subtask import Subtask
from ..core.feedback_loop import FeedbackType
from ..utils.logger import default_logger as logger
from .alfred_agent import ALFREDAgent, ALFREDAgentConfig
from .alfred_task_adapter import ALFREDTaskAdapter

ALFRED_AVAILABLE = False
try:
    from env.thor_env import ThorEnv
    from env.tasks import get_task
    ALFRED_AVAILABLE = True
except ImportError:
    # 静默失败，只在真正使用时才警告
    pass


@dataclass
class ALFREDExperimentConfig:
    """ALFRED实验配置"""
    mode: str = "pf"  # "pf" 使用框架, "baseline" 使用基线模型
    model: str = "gpt-4"
    decomposer_mode: str = "llm"
    eval_split: str = "valid_seen"  # valid_seen, valid_unseen, tests_seen, tests_unseen
    data_path: str = "data/json_2.1.0"
    max_steps: int = 1000
    max_fails: int = 10
    num_threads: int = 1
    output_dir: str = "results_alfred_pf"
    enable_parallel: bool = True
    max_workers: int = 2
    disable_privacy_evaluation: bool = True
    # 额外配置
    extra: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.extra is None:
            self.extra = {}


@dataclass
class ALFREDExperimentResult:
    """ALFRED实验结果"""
    task_id: str
    success: bool
    goal_condition_success: bool
    goal_condition_success_rate: float
    path_length: int
    expert_path_length: int
    success_spl: float
    goal_condition_spl: float
    path_length_weighted_success_spl: float
    path_length_weighted_goal_condition_spl: float
    reward: float
    task_type: str
    repeat_idx: int


class ALFREDExecutor(BaseExecutor):
    """
    ALFRED执行器
    
    用于运行ALFRED任务的实验和评估
    """
    
    def __init__(self):
        super().__init__()
        self.agent: Optional[ALFREDAgent] = None
        self.task_adapter = ALFREDTaskAdapter()
        logger.info("ALFRED执行器已初始化")
    
    def execute(self, subtask: Subtask) -> Dict[str, Any]:
        """
        执行ALFRED实验
        
        Args:
            subtask: 包含实验配置的子任务
            
        Returns:
            Dict: 实验结果
        """
        # 解析配置
        config = self._parse_config(subtask.metadata)
        
        # 根据模式选择执行路径
        if config.mode == "pf":
            return self._run_pf_mode(config)
        elif config.mode == "baseline":
            return self._run_baseline_mode(config)
        else:
            raise ValueError(f"未知的执行模式: {config.mode}")
    
    def _parse_config(self, metadata: Dict[str, Any]) -> ALFREDExperimentConfig:
        """解析配置"""
        return ALFREDExperimentConfig(
            mode=metadata.get("mode", "pf"),
            model=metadata.get("model", "gpt-4"),
            decomposer_mode=metadata.get("decomposer_mode", "llm"),
            eval_split=metadata.get("eval_split", "valid_seen"),
            data_path=metadata.get("data_path", "data/json_2.1.0"),
            max_steps=metadata.get("max_steps", 1000),
            max_fails=metadata.get("max_fails", 10),
            num_threads=metadata.get("num_threads", 1),
            output_dir=metadata.get("output_dir", "results_alfred_pf"),
            enable_parallel=metadata.get("enable_parallel", True),
            max_workers=metadata.get("max_workers", 2),
            disable_privacy_evaluation=metadata.get("disable_privacy_evaluation", True),
            extra=metadata.get("extra", {}),
        )
    
    def _run_pf_mode(self, config: ALFREDExperimentConfig) -> Dict[str, Any]:
        """
        使用框架模式运行实验
        
        Args:
            config: 实验配置
            
        Returns:
            Dict: 实验结果
        """
        logger.info("📌 运行 PF 模式（使用任务混合拆解反馈框架）")
        
        # 切换到ALFRED目录（如果需要）
        original_cwd = os.getcwd()
        if ALFRED_ROOT:
            try:
                os.chdir(ALFRED_ROOT)
                logger.info(f"✅ 切换到ALFRED目录: {ALFRED_ROOT}")
            except Exception as e:
                logger.warning(f"切换目录失败: {e}")
        
        try:
            # 初始化Agent
            agent_config = {
                "model": config.model,
                "decomposer_mode": config.decomposer_mode,
                "enable_parallel": config.enable_parallel,
                "max_workers": config.max_workers,
                "disable_privacy_evaluation": config.disable_privacy_evaluation,
                "max_steps": config.max_steps,
                "max_fails": config.max_fails,
            }
            self.agent = ALFREDAgent(agent_config)
            
            # 加载任务列表
            tasks = self._load_tasks(config.eval_split, config.data_path)
            
            # 运行实验
            results = []
            for i, task_data in enumerate(tasks):
                logger.info(f"\n{'='*60}")
                logger.info(f"执行任务 {i+1}/{len(tasks)}: {task_data.get('task_id', 'unknown')}")
                logger.info(f"{'='*60}")
                
                try:
                    result = self._run_single_task(task_data, config)
                    results.append(result)
                except Exception as e:
                    logger.error(f"任务执行失败: {e}", exc_info=True)
                    results.append({
                        "task_id": task_data.get("task_id", "unknown"),
                        "success": False,
                        "error": str(e),
                    })
            
            # 保存结果
            output_path = self._save_results(results, config.output_dir)
            
            # 计算统计信息
            stats = self._compute_statistics(results)
            
            return {
                "status": "success",
                "mode": "pf",
                "results": results,
                "statistics": stats,
                "output_path": str(output_path),
                "num_tasks": len(tasks),
                "num_successful": len([r for r in results if r.get("success", False)]),
            }
        finally:
            # 恢复工作目录
            os.chdir(original_cwd)
            # 停止Agent
            if self.agent:
                self.agent.stop()
    
    def _run_baseline_mode(self, config: ALFREDExperimentConfig) -> Dict[str, Any]:
        """
        运行基线模式（使用原始seq2seq模型）
        
        注意：这需要下载训练数据和预训练模型
        """
        logger.warning("基线模式需要ALFRED的预训练模型，当前未实现")
        logger.info("请使用ALFRED官方的eval_seq2seq.py脚本运行基线")
        return {
            "status": "not_implemented",
            "message": "基线模式需要使用ALFRED官方的评估脚本",
        }
    
    def _load_tasks(self, eval_split: str, data_path: str) -> List[Dict[str, Any]]:
        """
        加载任务列表
        
        Args:
            eval_split: 评估数据集分割
            data_path: 数据路径
            
        Returns:
            List[Dict]: 任务列表
        """
        # 构建任务JSON文件路径
        split_path = os.path.join(data_path, eval_split)
        
        if not os.path.exists(split_path):
            logger.error(f"数据路径不存在: {split_path}")
            logger.info("提示：如果只需要测试框架功能，可以使用单个任务JSON文件")
            return []
        
        # 加载所有任务JSON文件
        # ALFRED任务文件结构: valid_seen/task_type-object-receptacle-sceneNum/trial_ID/traj_data.json
        tasks = []
        
        # 递归查找所有 traj_data.json 文件
        json_files = list(Path(split_path).rglob("traj_data.json"))
        
        logger.info(f"找到 {len(json_files)} 个任务文件")
        
        if len(json_files) == 0:
            logger.warning(f"未找到任务文件，路径: {split_path}")
            logger.info("提示：ALFRED任务文件应该在子目录中，如: valid_seen/task_type-.../trial_.../traj_data.json")
            return []
        
        # 限制任务数量（用于测试）
        max_tasks = 10  # 可以配置
        json_files = json_files[:max_tasks]
        
        for json_file in json_files:
            try:
                with open(json_file, 'r', encoding='utf-8') as f:
                    task_data = json.load(f)
                    tasks.append(task_data)
            except Exception as e:
                logger.warning(f"加载任务文件失败 {json_file}: {e}")
        
        logger.info(f"成功加载 {len(tasks)} 个任务")
        return tasks
    
    def _run_single_task(
        self,
        task_data: Dict[str, Any],
        config: ALFREDExperimentConfig
    ) -> Dict[str, Any]:
        """
        运行单个任务
        
        Args:
            task_data: ALFRED任务数据（JSON格式）
            config: 实验配置
            
        Returns:
            Dict: 任务执行结果
        """
        if not self.agent:
            raise RuntimeError("Agent未初始化")
        
        task_id = task_data.get("task_id", "unknown")
        scene = task_data.get("scene", {})
        scene_num = scene.get("scene_num", 1)
        scene_name = f"FloorPlan{scene_num}"
        
        # 设置任务（必须在reset之前）
        self.agent.set_task(task_data)
        
        # 重置环境（reset不会清空任务）
        self.agent.reset(scene_name_or_num=scene_name)
        
        # 验证任务是否还在
        if self.agent.current_task is None:
            logger.error("⚠️  任务在reset后丢失，重新设置任务")
            self.agent.set_task(task_data)
        
        # 执行循环
        done = False
        step = 0
        fails = 0
        action_history = []
        previous_observation = None  # 🆕 用于反馈循环
        
        while not done and step < config.max_steps:
            # 获取观察
            observation = self.agent.env_bridge.get_observation()
            
            # 🆕 评估任务进度（用于进度监控）
            evaluation_result = self._evaluate_task_progress(task_data, observation)
            
            # 🆕 调用反馈循环分析（如果有的话）
            if hasattr(self.agent, 'feedback_loop') and self.agent.feedback_loop:
                feedback = self.agent.feedback_loop.analyze(
                    subtask_result={
                        "status": "success" if (previous_observation and observation != previous_observation) else "partial_success",
                        "subtask_name": f"Step {step}",
                        "action_type": action_history[-1].get("action", "unknown") if action_history else "unknown"
                    },
                    current_obs=observation,
                    previous_obs=previous_observation,
                    evaluation_result=evaluation_result
                )
                
                # 🆕 根据反馈调整策略
                if feedback.type == FeedbackType.STUCK:
                    logger.warning(f"⚠️ 反馈循环检测到卡住: {feedback.message}")
                    if feedback.recommendation:
                        logger.info(f"   💡 建议: {feedback.recommendation}")
                elif feedback.type == FeedbackType.PROGRESS_STALLED:
                    logger.warning(f"⚠️ 反馈循环检测到进度停滞: {feedback.message}")
                    if feedback.recommendation:
                        logger.info(f"   💡 建议: {feedback.recommendation}")
                elif feedback.type == FeedbackType.EXPLORATION_STALLED:
                    logger.warning(f"⚠️ 反馈循环检测到探索停滞: {feedback.message}")
                    if feedback.recommendation:
                        logger.info(f"   💡 建议: {feedback.recommendation}")
            
            # 生成动作
            action = self.agent.act(observation)
            
            # 检查停止条件
            if action.get("action") == "Stop":
                reason = action.get("reason", "unknown")
                logger.info(f"任务停止: {reason}")
                break
            
            # 执行动作
            observation, done, info = self.agent.step(action)
            
            # 记录动作
            action_history.append(action)
            
            # 🆕 更新观察历史（用于反馈循环）
            previous_observation = observation
            
            # 检查失败
            if not info.get("success", False):
                fails += 1
                if fails >= config.max_fails:
                    logger.warning(f"达到最大失败次数: {config.max_fails}")
                    break
            
            step += 1
        
        # 评估任务完成情况
        # TODO: 调用ALFRED的任务评估器
        goal_satisfied = self._check_goal_satisfied(task_data, observation)
        goal_conditions_met = self._check_goal_conditions(task_data, observation)
        
        # 计算指标
        expert_path_length = len(task_data.get("plan", {}).get("low_actions", []))
        path_length = step
        
        success_spl = (1 if goal_satisfied else 0) * min(1.0, expert_path_length / max(path_length, 1))
        goal_condition_success_rate = goal_conditions_met[0] / max(goal_conditions_met[1], 1)
        goal_condition_spl = goal_condition_success_rate * min(1.0, expert_path_length / max(path_length, 1))
        
        result = {
            "task_id": task_id,
            "task_type": task_data.get("task_type", "unknown"),
            "success": goal_satisfied,
            "goal_condition_success": goal_condition_success_rate == 1.0,
            "goal_condition_success_rate": goal_condition_success_rate,
            "completed_goal_conditions": goal_conditions_met[0],
            "total_goal_conditions": goal_conditions_met[1],
            "path_length": path_length,
            "expert_path_length": expert_path_length,
            "success_spl": success_spl,
            "goal_condition_spl": goal_condition_spl,
            "path_length_weighted_success_spl": success_spl * expert_path_length,
            "path_length_weighted_goal_condition_spl": goal_condition_spl * expert_path_length,
            "reward": 0.0,  # TODO: 计算reward
            "action_history": action_history,
            "num_steps": step,
            "num_fails": fails,
        }
        
        logger.info(f"任务完成: success={goal_satisfied}, steps={step}, fails={fails}")
        
        return result
    
    def _check_goal_satisfied(self, task_data: Dict[str, Any], observation: Dict[str, Any]) -> bool:
        """
        检查任务目标是否满足
        
        TODO: 实现完整的任务评估逻辑
        这需要根据ALFRED的任务类型和goal conditions来判断
        """
        # 简化实现：返回False（由外部评估器判断）
        # 实际应该调用ALFRED的任务评估器
        return False
    
    def _check_goal_conditions(
        self,
        task_data: Dict[str, Any],
        observation: Dict[str, Any]
    ) -> Tuple[int, int]:
        """
        检查目标条件满足情况
        
        Returns:
            Tuple[completed_count, total_count]
        """
        # TODO: 实现完整的goal condition检查
        # 返回 (0, 1) 作为占位符
        return (0, 1)
    
    def _evaluate_task_progress(
        self,
        task_data: Dict[str, Any],
        observation: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        🆕 评估任务进度（用于进度监控）
        
        Args:
            task_data: ALFRED任务数据
            observation: 当前观察
            
        Returns:
            Dict: 包含进度信息的评估结果
        """
        # 提取goal conditions
        pddl_params = task_data.get("pddl_params", {})
        goal_conditions = pddl_params.get("goal_conditions", [])
        
        # 如果没有goal conditions，尝试从turk_annotations中获取
        if not goal_conditions:
            turk_annotations = task_data.get("turk_annotations", {})
            if turk_annotations and "anns" in turk_annotations and len(turk_annotations["anns"]) > 0:
                goal_conditions = turk_annotations["anns"][0].get("goal_conditions", [])
        
        total_conditions = len(goal_conditions) if goal_conditions else 1
        
        # 🆕 改进：基于步骤数估算进度（启发式方法）
        # 注意：真正的进度评估需要检查每个goal condition的满足情况
        # 但由于ALFRED的goal condition检查很复杂，这里使用步骤数作为代理指标
        
        # 获取expert路径长度作为参考
        plan = task_data.get("plan", {})
        expert_path_length = len(plan.get("low_actions", []))
        
        # 尝试从执行历史中获取当前步数（如果可用）
        # 这里我们使用一个保守的估算方法
        # 实际使用时，应该从agent的执行状态中获取
        
        # 简化实现：基于是否有expert路径来估算
        if expert_path_length > 0:
            # 如果有expert路径，假设需要完成大部分步骤才能完成任务
            # 这里使用一个保守的估计：至少需要80%的步骤
            estimated_progress = 0.0  # 默认0，实际应该从agent状态获取
        else:
            estimated_progress = 0.0
        
        current_quantity = int(estimated_progress * total_conditions)
        target_quantity = max(total_conditions, 1)  # 至少为1，避免除零
        
        return {
            "current_quantity": current_quantity,
            "target_quantity": target_quantity,
            "progress": float(current_quantity) / float(target_quantity),
            "is_suspicious": False,
            "estimated": True,  # 标记这是估算值，不是真实检查
        }
    
    def _save_results(
        self,
        results: List[Dict[str, Any]],
        output_dir: str
    ) -> Path:
        """保存实验结果"""
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        
        # 生成文件名
        timestamp = int(time.time())
        result_file = output_path / f"task_results_{timestamp}.json"
        
        # 保存结果
        with open(result_file, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        
        logger.info(f"✅ 结果已保存到: {result_file}")
        
        return result_file
    
    def _compute_statistics(self, results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """计算统计信息"""
        if not results:
            return {}
        
        total = len(results)
        successes = [r for r in results if r.get("success", False)]
        num_successes = len(successes)
        
        # 成功率
        success_rate = num_successes / total if total > 0 else 0.0
        
        # Goal Condition Success Rate
        total_goal_conditions = sum(r.get("total_goal_conditions", 0) for r in results)
        completed_goal_conditions = sum(r.get("completed_goal_conditions", 0) for r in results)
        goal_condition_success_rate = completed_goal_conditions / total_goal_conditions if total_goal_conditions > 0 else 0.0
        
        # SPL
        total_path_len_weight = sum(r.get("expert_path_length", 0) for r in results)
        path_length_weighted_success = sum(
            r.get("path_length_weighted_success_spl", 0) for r in results
        )
        path_length_weighted_goal_condition = sum(
            r.get("path_length_weighted_goal_condition_spl", 0) for r in results
        )
        
        plw_success_rate = path_length_weighted_success / total_path_len_weight if total_path_len_weight > 0 else 0.0
        plw_goal_condition_rate = path_length_weighted_goal_condition / total_path_len_weight if total_path_len_weight > 0 else 0.0
        
        # 平均路径长度
        avg_path_length = sum(r.get("path_length", 0) for r in results) / total if total > 0 else 0.0
        
        return {
            "total_tasks": total,
            "num_successes": num_successes,
            "success_rate": success_rate,
            "goal_condition_success_rate": goal_condition_success_rate,
            "completed_goal_conditions": completed_goal_conditions,
            "total_goal_conditions": total_goal_conditions,
            "path_length_weighted_success_rate": plw_success_rate,
            "path_length_weighted_goal_condition_rate": plw_goal_condition_rate,
            "average_path_length": avg_path_length,
        }

