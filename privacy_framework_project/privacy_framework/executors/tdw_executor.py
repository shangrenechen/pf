"""
TDW 环境执行器 - 用于在 TDW Multi-Agent Transport 环境中执行任务

这个执行器将 tdw_mat 环境包装成一个可被任务混合拆解反馈框架调用的执行单元，
支持两种模式：
1. baseline: 使用原始的 lm_agent
2. pf: 使用任务混合拆解反馈框架的 TaskManager 来管理决策
"""
import sys
import os
import time
import json
from pathlib import Path
from typing import Dict, Any, Optional, List
from dataclasses import dataclass

from .base_executor import BaseExecutor
from ..models.subtask import Subtask
from ..utils.logger import default_logger as logger
from ..integration.tdw_metrics_collector import TdwMetricsCollector, TdwMetrics  # 🆕 指标收集器

# TDW_MAT 路径配置
TDW_MAT_PATH = r"C:\COELA\CoELA-master\CoELA-master\tdw_mat"
TDW_GYM_PATH = os.path.join(TDW_MAT_PATH, "tdw-gym")


@dataclass
class TdwExperimentConfig:
    """TDW 实验配置"""
    mode: str = "baseline"  # baseline 或 pf
    lm_id: str = "gpt-4"
    # 🆕 任务拆解模式：rule / llm / hybrid（目前TDW主要对比 rule vs llm）
    decomposer_mode: str = "llm"
    eval_episodes: List[int] = None
    port: int = 10010
    screen_size: int = 256
    max_frames: int = 3000
    output_dir: str = "results"
    prompt_template_path: str = "LLM/prompt_single.csv"
    cot: bool = True
    communication: bool = False
    source: str = "openai"
    data_path: str = "test_env.json"
    # 🆕 额外透传字段（用于 PF 配置，如路径/可视化/停滞阈值等）
    extra: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.eval_episodes is None:
            self.eval_episodes = [0]


@dataclass
class TdwExperimentResult:
    """TDW 实验结果"""
    mode: str
    episodes: List[Dict[str, Any]]
    avg_finish_rate: float
    avg_steps: int
    total_time: float
    total_tokens: int
    success: bool
    error: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "mode": self.mode,
            "episodes": self.episodes,
            "avg_finish_rate": self.avg_finish_rate,
            "avg_steps": self.avg_steps,
            "total_time": self.total_time,
            "total_tokens": self.total_tokens,
            "success": self.success,
            "error": self.error
        }


class TdwExecutor(BaseExecutor):
    """
    TDW 环境执行器
    
    将 tdw_mat 的 Challenge 包装成任务混合拆解反馈框架的执行器接口，
    支持 baseline 和 pf 两种执行模式的对比。
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.tdw_path = TDW_MAT_PATH
        self.tdw_gym_path = TDW_GYM_PATH
        self._setup_paths()
        
        # 🆕 指标收集器
        self.metrics_collector = TdwMetricsCollector()
        
    def _setup_paths(self):
        """设置 Python 路径以导入 tdw_mat 模块"""
        if self.tdw_path not in sys.path:
            sys.path.insert(0, self.tdw_path)
        if self.tdw_gym_path not in sys.path:
            sys.path.insert(0, self.tdw_gym_path)

    def _load_episode_flavors_from_data_path(self, data_path: str) -> Dict[int, str]:
        """
        Load episode index -> task flavor (food/stuff) from TDW dataset json.

        TDW baseline dataset files define each episode as:
          { "scene": "...", "layout": "...", "seed": ..., "task": "food"|"stuff" }
        """
        candidates: List[Path] = []
        try:
            dp = str(data_path or "").strip()
            if dp:
                candidates.append(Path(dp))
                # within tdw_mat: dataset/dataset_test/<data_path>
                candidates.append(Path(self.tdw_path) / "dataset" / "dataset_test" / dp)
                # direct dataset path under tdw_mat
                candidates.append(Path(self.tdw_path) / dp)
        except Exception:
            pass

        for p in candidates:
            try:
                if not p.exists():
                    continue
                raw = p.read_text(encoding="utf-8")
                data = json.loads(raw)
                if not isinstance(data, list):
                    continue
                out: Dict[int, str] = {}
                for i, row in enumerate(data):
                    if not isinstance(row, dict):
                        continue
                    t = str(row.get("task") or "").lower().strip()
                    if t in ("food", "stuff"):
                        out[i] = t
                if out:
                    return out
            except Exception:
                continue
        return {}

    def _apply_qd_flavor_for_episode(self, *, episode: int, config: TdwExperimentConfig) -> None:
        """
        Mutate `config.extra` so PF side can choose correct QD repertoire per episode.
        """
        try:
            if not isinstance(config.extra, dict):
                return
            if not config.extra.get("enable_qd_online", False):
                return

            flavors = self._load_episode_flavors_from_data_path(config.data_path)
            flavor = flavors.get(int(episode))
            if flavor not in ("food", "stuff"):
                return

            config.extra["qd_task_flavor"] = flavor
            if flavor == "stuff":
                # allow separate repertoire file for stuff
                rp_stuff = config.extra.get("qd_repertoire_path_stuff")
                if rp_stuff:
                    config.extra["qd_repertoire_path"] = rp_stuff
            logger.info(f"🧬 QD flavor auto-set: episode={episode}, qd_task_flavor={flavor}")
        except Exception as e:
            logger.debug(f"⚠️ QD flavor auto-set failed(ignored): {e}")
            
    def execute(self, subtask: Subtask) -> Dict[str, Any]:
        """
        执行 TDW 环境任务
        
        Args:
            subtask: 包含 TDW 任务配置的子任务
            
        Returns:
            实验结果字典
        """
        logger.info(f"🎮 TDW 执行器: 开始执行 '{subtask.name}'")
        
        # 解析配置
        config = self._parse_config(subtask.metadata)
        logger.info(f"   配置: mode={config.mode}, lm_id={config.lm_id}, episodes={config.eval_episodes}")
        
        start_time = time.time()
        
        # 🆕 开始收集指标
        self.metrics_collector.start_collection()
        
        try:
            if config.mode == "baseline":
                result = self._run_baseline(config)
            elif config.mode == "pf":
                result = self._run_pf_mode(config, subtask)
            else:
                raise ValueError(f"未知的执行模式: {config.mode}")
            
            result.total_time = time.time() - start_time
            
            # 🆕 记录episode结果到指标收集器
            for episode in result.episodes:
                self.metrics_collector.record_episode(episode)
            
            # 🆕 计算并输出指标
            metrics = self.metrics_collector.calculate_metrics()
            
            # 🆕 将指标添加到结果中
            result_dict = result.to_dict()
            result_dict["metrics"] = metrics.to_dict()
            
            subtask.result = result_dict
            
            # 🆕 输出指标报告
            logger.info(f"\n{'='*60}")
            logger.info(f"📊 TDW 任务执行指标报告")
            logger.info(f"{'='*60}")
            logger.info(f"  TR↑ (任务成功率): {metrics.task_success_rate:.2f}%")
            logger.info(f"  MD↓ (移动距离): {metrics.movement_distance:.2f}")
            logger.info(f"  TC↓ (计算成本): {metrics.computation_cost_k:.2f}K")
            logger.info(f"  IT↓ (推理时间): {metrics.inference_time_s:.2f}s")
            logger.info(f"{'='*60}")
            logger.info(f"  总步数: {metrics.total_steps}")
            logger.info(f"  总Token: {metrics.total_tokens}")
            logger.info(f"  总耗时: {metrics.total_time:.2f}s")
            logger.info(f"  Episode数: {metrics.episodes_count}")
            logger.info(f"{'='*60}\n")
            
            # 🆕 导出指标到JSON文件
            output_dir = Path(config.output_dir + "_pf")
            metrics_file = output_dir / "metrics.json"
            self.metrics_collector.export_to_json(str(metrics_file))
            
            return subtask.result
            
        except Exception as e:
            import traceback
            error_msg = f"TDW 执行失败: {str(e)}\n{traceback.format_exc()}"
            logger.error(error_msg)
            subtask.error = error_msg
            return {
                "status": "error", 
                "error": str(e),
                "mode": config.mode
            }
    
    def _parse_config(self, metadata: Dict[str, Any]) -> TdwExperimentConfig:
        """从 metadata 解析实验配置"""
        return TdwExperimentConfig(
            mode=metadata.get("mode", "baseline"),
            lm_id=metadata.get("lm_id", "gpt-4"),
            decomposer_mode=metadata.get("decomposer_mode", "llm"),
            eval_episodes=metadata.get("eval_episodes", [0]),
            port=metadata.get("port", 10010),
            screen_size=metadata.get("screen_size", 256),
            max_frames=metadata.get("max_frames", 3000),
            output_dir=metadata.get("output_dir", "results"),
            prompt_template_path=metadata.get("prompt_template_path", "LLM/prompt_single.csv"),
            cot=metadata.get("cot", True),
            communication=metadata.get("communication", False),
            source=metadata.get("source", "openai"),
            data_path=metadata.get("data_path", "test_env.json"),
            extra=metadata,  # 🆕 保留所有原始配置，便于 PF 透传
        )
    
    def _run_baseline(self, config: TdwExperimentConfig) -> TdwExperimentResult:
        """
        运行原始 baseline 方法
        
        使用 tdw_mat 原始的 lm_agent + LLM.py 直接调用 OpenAI
        """
        logger.info("📌 运行 Baseline 模式 (原始 lm_agent)")
        
        # 切换工作目录到 tdw_mat
        original_cwd = os.getcwd()
        os.chdir(self.tdw_path)
        
        try:
            # 动态导入 tdw_mat 模块
            from challenge import Challenge
            from lm_agent import lm_agent
            import argparse
            import logging
            
            # 创建 logger
            exp_logger = logging.getLogger("tdw_baseline")
            exp_logger.setLevel(logging.INFO)
            
            # 构建参数
            args = self._build_args(config)
            
            # 创建 agents
            agents = []
            for i in range(1):  # 单智能体
                agent = lm_agent(i, exp_logger, config.max_frames, args, config.output_dir)
                agents.append(agent)
            
            # 创建 Challenge
            challenge = Challenge(
                logger=exp_logger,
                port=config.port,
                data_path=config.data_path,
                output_dir=config.output_dir,
                number_of_agents=len(agents),
                max_frames=config.max_frames,
                screen_size=config.screen_size,
                data_prefix=args.data_prefix
            )
            
            # 运行实验
            results = challenge.submit(agents, exp_logger, config.eval_episodes)
            
            # 解析结果
            result = self._parse_results(results, config.mode, Path(config.output_dir))
            
            # 🆕 记录推理时间（baseline模式从episode结果中获取）
            for episode in result.episodes:
                # baseline模式可能没有单独的推理时间，使用episode_time作为近似
                episode_time = episode.get("episode_time", 0.0)
                if episode_time > 0:
                    # 假设推理时间占episode时间的30%（可根据实际情况调整）
                    estimated_inference_time = episode_time * 0.3
                    self.metrics_collector.record_inference(estimated_inference_time)
            
            return result
            
        finally:
            os.chdir(original_cwd)
    
    def _run_pf_mode(self, config: TdwExperimentConfig, subtask: Subtask) -> TdwExperimentResult:
        """
        运行 PF 框架模式
        
        使用任务混合拆解反馈框架的 TaskManager 来管理 LLM 决策，
        替代原始的直接 OpenAI 调用
        """
        logger.info("📌 运行 PF 模式 (任务混合拆解反馈框架)")
        
        # 切换工作目录到 tdw_mat
        original_cwd = os.getcwd()
        os.chdir(self.tdw_path)
        
        try:
            # 动态导入
            from challenge import Challenge
            import argparse
            import logging
            
            # 导入 PF Agent（我们稍后创建）
            from privacy_framework.integration.tdw_pf_agent import TdwPFAgent
            
            # 创建 logger
            exp_logger = logging.getLogger("tdw_pf")
            exp_logger.setLevel(logging.INFO)
            
            # 构建参数
            args = self._build_args(config)
            
            # 创建 Challenge（每个 episode 单独 submit，便于按 episode 切换 QD flavor）
            results = {"episodes": []}
            for ep in (config.eval_episodes or []):
                # 为本 episode 注入 qd_task_flavor / repertoire 路径
                self._apply_qd_flavor_for_episode(episode=int(ep), config=config)
                # args 每次重建，确保 pf_config 是最新的
                args = self._build_args(config)

                agents = []
                for i in range(1):
                    agent = TdwPFAgent(i, exp_logger, config.max_frames, args, config.output_dir + "_pf")
                    agents.append(agent)

                challenge = Challenge(
                    logger=exp_logger,
                    port=config.port,
                    data_path=config.data_path,
                    output_dir=config.output_dir + "_pf",
                    number_of_agents=len(agents),
                    max_frames=config.max_frames,
                    screen_size=config.screen_size,
                    data_prefix=args.data_prefix
                )

                one = challenge.submit(agents, exp_logger, [int(ep)])
                # normalize episode results shape
                eps = []
                if isinstance(one, dict):
                    eps = one.get("episodes", []) or one.get("episode_results", [])
                if isinstance(eps, dict):
                    eps = [{"episode": int(k), **v} for k, v in eps.items()]
                if isinstance(eps, list):
                    results["episodes"].extend(eps)
            
            # 解析结果
            result = self._parse_results(results, config.mode, Path(config.output_dir + "_pf"))
            
            # 🆕 从PF Agent中获取推理时间和token信息
            if agents and hasattr(agents[0], 'decision_maker'):
                decision_maker = agents[0].decision_maker
                if hasattr(decision_maker, 'inference_times'):
                    # 记录所有推理时间
                    for inf_time in decision_maker.inference_times:
                        self.metrics_collector.record_inference(inf_time)
                if hasattr(decision_maker, 'total_tokens'):
                    # 记录token数（会在calculate_metrics中使用）
                    self.metrics_collector.total_tokens = decision_maker.total_tokens
            
            # 🆕 记录步数（从episode结果中）
            for episode in result.episodes:
                steps = episode.get("steps", 0)
                if steps > 0:
                    # 每步记录一次移动（1单位距离）
                    for _ in range(steps):
                        self.metrics_collector.record_step(1.0)
            
            return result
            
        finally:
            os.chdir(original_cwd)
    
    def _build_args(self, config: TdwExperimentConfig):
        """构建 argparse 风格的参数对象"""
        import argparse
        # 🆕 为 PF 决策器准备配置（包括 decomposer_mode），通过 args.pf_config 传入
        base_pf_config = {
            "lm_id": config.lm_id,
            "decomposer_mode": config.decomposer_mode,
            "disable_privacy_evaluation": True,
            "output_dir": config.output_dir + "_pf",
        }
        # 🆕 透传 run_pf.py 中的额外配置（路径候选、可视化、阈值等）
        extra_pf_config = {}
        if config.extra:
            extra_pf_config.update(config.extra)
        # 以显式参数为优先，extra 作为补充
        pf_config = {**extra_pf_config, **base_pf_config}
        args = argparse.Namespace(
            source=config.source,
            lm_id=config.lm_id,
            prompt_template_path=config.prompt_template_path,
            communication=config.communication,
            cot=config.cot,
            max_tokens=256,
            t=0.7,
            top_p=1.0,
            n=1,
            logprobs=1,
            echo=False,
            debug=False,
            data_prefix="dataset/dataset_test/",
            max_frames=config.max_frames,
            pf_config=pf_config,  # 🆕 传递给 TdwPFAgent / PFDecisionMaker
        )
        return args
    
    def _parse_results(self, results: Any, mode: str, output_dir: Path) -> TdwExperimentResult:
        """解析实验结果"""
        if not isinstance(results, dict):
            eval_result_file = output_dir / "eval_result.json"
            if eval_result_file.exists():
                try:
                    results = json.loads(eval_result_file.read_text(encoding="utf-8"))
                except Exception as exc:
                    logger.warning(f"⚠️ 无法解析 {eval_result_file}: {exc}")
                    avg_finish = float(results) if isinstance(results, (int, float)) else 0.0
                    results = {"episodes": [], "avg_finish": avg_finish}
            else:
                avg_finish = float(results) if isinstance(results, (int, float)) else 0.0
                results = {"episodes": [], "avg_finish": avg_finish}
        
        episodes = results.get("episodes", []) or results.get("episode_results", [])
        # 如果 episodes 是 dict（旧格式），转换为列表
        if isinstance(episodes, dict):
            episodes = [
                {"episode": int(ep), **data} for ep, data in episodes.items()
            ]
        
        if not episodes:
            return TdwExperimentResult(
                mode=mode,
                episodes=[],
                avg_finish_rate=0.0,
                avg_steps=0,
                total_time=0.0,
                total_tokens=0,
                success=False,
                error="No episodes completed"
            )
        
        total_finish = sum(ep.get("finish", 0) for ep in episodes)
        total_objects = sum(ep.get("total", 10) for ep in episodes)
        total_steps = sum(ep.get("steps", 0) for ep in episodes)
        total_time = sum(ep.get("episode_time", 0.0) for ep in episodes)
        total_tokens = sum(ep.get("tokens", 0) for ep in episodes)
        
        return TdwExperimentResult(
            mode=mode,
            episodes=episodes,
            avg_finish_rate=total_finish / total_objects if total_objects > 0 else 0,
            avg_steps=total_steps // len(episodes) if episodes else 0,
            total_time=total_time,
            total_tokens=total_tokens,
            success=True
        )
    
    def run_quick_test(self, episode: int = 0) -> Dict[str, Any]:
        """
        快速测试：只运行一个 episode 验证连通性
        
        Args:
            episode: 要测试的 episode ID
            
        Returns:
            测试结果
        """
        logger.info(f"🧪 快速测试: episode={episode}")
        
        subtask = Subtask(
            name="TDW-QuickTest",
            description="TDW 环境连通性测试",
            metadata={
                "mode": "baseline",
                "lm_id": "gpt-4",
                "eval_episodes": [episode],
                "port": 10010,
                "screen_size": 256,
                "max_frames": 500  # 减少帧数加快测试
            }
        )
        
        return self.execute(subtask)

