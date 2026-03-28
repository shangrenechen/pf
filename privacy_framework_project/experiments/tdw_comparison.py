#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
TDW 环境下 Baseline vs PF 框架 对比实验

这个脚本用于对比:
1. Baseline: 使用原始 lm_agent + 直接 OpenAI 调用
2. PF Mode: 使用任务混合拆解反馈框架的 TaskManager 来管理决策

实验指标:
- Transport Rate (任务完成率)
- Average Steps (平均步数)
- Execution Time (执行时间)
- LLM Tokens (Token 消耗)
- Decision Latency (决策延迟)
"""
import sys
import os
import json
import time
from pathlib import Path
from dataclasses import dataclass, asdict
from typing import Dict, Any, List, Optional

# 添加项目路径
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from privacy_framework.executors.tdw_executor import TdwExecutor, TdwExperimentConfig
from privacy_framework.models.subtask import Subtask
from privacy_framework.utils.logger import default_logger as logger


@dataclass
class ExperimentConfig:
    """实验配置"""
    name: str = "TDW_Baseline_vs_PF"
    eval_episodes: List[int] = None
    lm_id: str = "gpt-4"
    max_frames: int = 3000
    screen_size: int = 256
    port_baseline: int = 10010
    port_pf: int = 10011
    output_dir: str = "experiments/results"
    
    def __post_init__(self):
        if self.eval_episodes is None:
            self.eval_episodes = [0]  # 默认只测试 episode 0


@dataclass
class ComparisonResult:
    """对比结果"""
    baseline: Dict[str, Any]
    pf_mode: Dict[str, Any]
    comparison: Dict[str, Any]
    timestamp: str
    config: Dict[str, Any]


class TdwComparisonExperiment:
    """
    TDW 对比实验类
    
    功能:
    1. 运行 baseline 实验
    2. 运行 PF 模式实验
    3. 对比分析结果
    4. 生成报告
    """
    
    def __init__(self, config: ExperimentConfig = None):
        self.config = config or ExperimentConfig()
        self.executor = TdwExecutor()
        self.results_dir = Path(self.config.output_dir)
        self.results_dir.mkdir(parents=True, exist_ok=True)
        
    def run_baseline(self) -> Dict[str, Any]:
        """运行 Baseline 实验"""
        logger.info("=" * 60)
        logger.info("🎮 运行 Baseline (原始 lm_agent)")
        logger.info("=" * 60)
        
        subtask = Subtask(
            name="TDW-Baseline",
            description="使用原始 lm_agent 在 TDW 环境中执行搬运任务",
            metadata={
                "mode": "baseline",
                "lm_id": self.config.lm_id,
                "eval_episodes": self.config.eval_episodes,
                "port": self.config.port_baseline,
                "screen_size": self.config.screen_size,
                "max_frames": self.config.max_frames,
                "output_dir": str(self.results_dir / "baseline")
            }
        )
        
        result = self.executor.execute(subtask)
        return result
    
    def run_pf_mode(self) -> Dict[str, Any]:
        """运行 PF 框架模式实验"""
        logger.info("=" * 60)
        logger.info("🔒 运行 PF Mode (任务混合拆解反馈框架)")
        logger.info("=" * 60)
        
        subtask = Subtask(
            name="TDW-PF-Mode",
            description="使用任务混合拆解反馈框架在 TDW 环境中执行搬运任务",
            metadata={
                "mode": "pf",
                "lm_id": self.config.lm_id,
                "eval_episodes": self.config.eval_episodes,
                "port": self.config.port_pf,
                "screen_size": self.config.screen_size,
                "max_frames": self.config.max_frames,
                "output_dir": str(self.results_dir / "pf_mode")
            }
        )
        
        result = self.executor.execute(subtask)
        return result
    
    def compare_results(self, baseline: Dict, pf_mode: Dict) -> Dict[str, Any]:
        """对比两种方法的结果"""
        comparison = {}
        
        metrics = [
            ("avg_finish_rate", "任务完成率", True),   # True = 越高越好
            ("avg_steps", "平均步数", False),          # False = 越低越好
            ("total_time", "总耗时(秒)", False),
            ("total_tokens", "Token消耗", False),
        ]
        
        for metric, name, higher_is_better in metrics:
            baseline_val = baseline.get(metric, 0)
            pf_val = pf_mode.get(metric, 0)
            
            if baseline_val > 0:
                if higher_is_better:
                    improvement = (pf_val - baseline_val) / baseline_val * 100
                else:
                    improvement = (baseline_val - pf_val) / baseline_val * 100
            else:
                improvement = 0
            
            comparison[metric] = {
                "name": name,
                "baseline": baseline_val,
                "pf_mode": pf_val,
                "improvement": improvement,
                "winner": "pf" if improvement > 0 else ("baseline" if improvement < 0 else "tie")
            }
        
        return comparison
    
    def print_comparison(self, comparison: Dict[str, Any]):
        """打印对比结果表格"""
        print("\n" + "=" * 70)
        print("                    📊 对比结果")
        print("=" * 70)
        print(f"{'指标':<20} {'Baseline':<15} {'PF Mode':<15} {'提升':<10} {'胜者'}")
        print("-" * 70)
        
        for metric, data in comparison.items():
            name = data["name"]
            baseline_val = data["baseline"]
            pf_val = data["pf_mode"]
            improvement = data["improvement"]
            winner = data["winner"]
            
            # 格式化数值
            if isinstance(baseline_val, float):
                b_str = f"{baseline_val:.2f}"
                p_str = f"{pf_val:.2f}"
            else:
                b_str = str(baseline_val)
                p_str = str(pf_val)
            
            # 胜者标记
            winner_mark = "🏆" if winner == "pf" else ("❌" if winner == "baseline" else "➖")
            
            print(f"{name:<20} {b_str:<15} {p_str:<15} {improvement:+.1f}%{'':<4} {winner_mark} {winner}")
        
        print("=" * 70)
    
    def run_full_comparison(self) -> ComparisonResult:
        """运行完整的对比实验"""
        logger.info("🚀 开始 TDW 对比实验")
        logger.info(f"   实验名称: {self.config.name}")
        logger.info(f"   测试 Episodes: {self.config.eval_episodes}")
        logger.info(f"   模型: {self.config.lm_id}")
        
        start_time = time.time()
        
        # 运行两种模式
        baseline_result = self.run_baseline()
        pf_result = self.run_pf_mode()
        
        # 对比分析
        comparison = self.compare_results(baseline_result, pf_result)
        
        # 打印结果
        self.print_comparison(comparison)
        
        total_time = time.time() - start_time
        logger.info(f"\n⏱️ 实验总耗时: {total_time:.1f}秒")
        
        # 构建完整结果
        result = ComparisonResult(
            baseline=baseline_result,
            pf_mode=pf_result,
            comparison=comparison,
            timestamp=time.strftime("%Y-%m-%d %H:%M:%S"),
            config=asdict(self.config)
        )
        
        # 保存结果
        self.save_results(result)
        
        return result
    
    def save_results(self, result: ComparisonResult):
        """保存实验结果"""
        output_file = self.results_dir / f"comparison_{int(time.time())}.json"
        
        # 转换为可序列化的字典
        result_dict = {
            "baseline": result.baseline,
            "pf_mode": result.pf_mode,
            "comparison": result.comparison,
            "timestamp": result.timestamp,
            "config": result.config
        }
        
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(result_dict, f, indent=2, ensure_ascii=False)
        
        logger.info(f"📄 结果已保存: {output_file}")
    
    def run_quick_test(self):
        """快速测试：只测试连通性，不运行完整实验"""
        logger.info("🧪 运行快速连通性测试")
        
        # 只测试 baseline 的一个 episode
        result = self.executor.run_quick_test(episode=0)
        
        if result.get("status") == "error":
            logger.error(f"❌ 连通性测试失败: {result.get('error')}")
            return False
        else:
            logger.info("✅ 连通性测试通过")
            return True


def run_simple_comparison():
    """
    简化版对比：不实际运行 TDW，只测试框架逻辑
    
    用于验证代码结构正确，不需要启动 TDW 环境
    """
    logger.info("=" * 60)
    logger.info("🧪 运行简化版对比测试（模拟数据）")
    logger.info("=" * 60)
    
    # 模拟 baseline 结果
    baseline_result = {
        "mode": "baseline",
        "avg_finish_rate": 0.50,  # 5/10
        "avg_steps": 500,
        "total_time": 120.5,
        "total_tokens": 5000,
        "episodes": [
            {"episode_id": 0, "finish": 5, "total": 10, "steps": 500}
        ],
        "success": True
    }
    
    # 模拟 PF 模式结果（假设有提升）
    pf_result = {
        "mode": "pf",
        "avg_finish_rate": 0.60,  # 6/10 (提升 20%)
        "avg_steps": 450,         # 减少 10%
        "total_time": 130.0,      # 略有增加（框架开销）
        "total_tokens": 5500,     # 略有增加（多次调用）
        "episodes": [
            {"episode_id": 0, "finish": 6, "total": 10, "steps": 450}
        ],
        "success": True
    }
    
    # 创建实验对象
    experiment = TdwComparisonExperiment()
    
    # 对比分析
    comparison = experiment.compare_results(baseline_result, pf_result)
    
    # 打印结果
    experiment.print_comparison(comparison)
    
    # 保存结果
    result = ComparisonResult(
        baseline=baseline_result,
        pf_mode=pf_result,
        comparison=comparison,
        timestamp=time.strftime("%Y-%m-%d %H:%M:%S"),
        config={"mode": "simulated", "note": "模拟数据，用于测试框架逻辑"}
    )
    experiment.save_results(result)
    
    logger.info("\n✅ 简化版对比测试完成")
    logger.info("   这只是模拟数据，实际运行需要启动 TDW 环境")


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="TDW Baseline vs PF 对比实验")
    parser.add_argument("--mode", choices=["full", "quick", "simple"], default="simple",
                        help="实验模式: full=完整实验, quick=快速测试, simple=模拟测试")
    parser.add_argument("--episodes", nargs="+", type=int, default=[0],
                        help="要测试的 episode ID 列表")
    parser.add_argument("--lm_id", default="gpt-4", help="使用的 LLM 模型")
    parser.add_argument("--max_frames", type=int, default=3000, help="最大帧数")
    parser.add_argument("--screen_size", type=int, default=256, help="屏幕大小")
    
    args = parser.parse_args()
    
    if args.mode == "simple":
        # 模拟测试，不需要 TDW 环境
        run_simple_comparison()
        
    elif args.mode == "quick":
        # 快速连通性测试
        config = ExperimentConfig(
            eval_episodes=args.episodes[:1],  # 只测试第一个
            lm_id=args.lm_id,
            max_frames=500  # 减少帧数
        )
        experiment = TdwComparisonExperiment(config)
        experiment.run_quick_test()
        
    else:
        # 完整对比实验
        config = ExperimentConfig(
            eval_episodes=args.episodes,
            lm_id=args.lm_id,
            max_frames=args.max_frames,
            screen_size=args.screen_size
        )
        experiment = TdwComparisonExperiment(config)
        experiment.run_full_comparison()


if __name__ == "__main__":
    main()

