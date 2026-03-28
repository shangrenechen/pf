"""
临时脚本：使用任务混合拆解反馈框架运行 ALFRED 基准测试环境（PF 模式）

运行方式：
1. 打开 Anaconda Prompt（或 PowerShell/CMD）
cd C:\ALFRED\alfred
conda create -n alfred_env python=3.8 --yes
conda activate alfred_env

cd C:\ALFRED\alfred
virtualenv -p python alfred_env --system-site-packages
alfred_env\Scripts\activate
2. （可选）激活环境：conda activate <your_env>
3. 设置环境变量：set ALFRED_ROOT=C:\ALFRED\alfred （Windows CMD）
   或 $env:ALFRED_ROOT = "C:\ALFRED\alfred" （PowerShell）
4. cd C:\cursor测试\privacy_framework_project
5. python run_alfred_pf.py --mode pf --eval_split valid_seen --model gpt-4

示例命令：
    # 基本用法（运行验证集seen场景，使用GPT-4）
    python run_alfred_pf.py --mode pf --eval_split valid_seen --model gpt-4
    
    # 运行验证集unseen场景
    python run_alfred_pf.py --mode pf --eval_split valid_unseen --model gpt-4
    
    # 指定其他参数
    python run_alfred_pf.py --mode pf --eval_split valid_seen --model gpt-4 --decomposer_mode llm --max_steps 1000
"""

import argparse
import sys
import os
from pathlib import Path

# 添加项目路径
project_root = Path(__file__).parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from privacy_framework.executors.base_executor import BaseExecutor
from privacy_framework.models.subtask import Subtask
from privacy_framework.integration.alfred_executor import ALFREDExecutor
from privacy_framework.utils.logger import default_logger as logger


def main():
    parser = argparse.ArgumentParser(description="运行ALFRED实验（使用任务混合拆解反馈框架）")
    
    # 基本参数
    parser.add_argument("--mode", type=str, default="pf", choices=["pf", "baseline"],
                        help="执行模式: pf=使用框架, baseline=使用基线模型")
    parser.add_argument("--eval_split", type=str, default="valid_seen",
                        choices=["train", "valid_seen", "valid_unseen", "tests_seen", "tests_unseen"],
                        help="评估数据集分割")
    parser.add_argument("--data_path", type=str, default="data/json_2.1.0",
                        help="数据路径（相对于ALFRED_ROOT）")
    
    # 模型参数
    parser.add_argument("--model", type=str, default="gpt-4",
                        help="LLM模型ID")
    parser.add_argument("--decomposer_mode", type=str, default="llm",
                        choices=["rule", "llm", "hybrid"],
                        help="任务拆解模式")
    
    # 执行参数
    parser.add_argument("--max_steps", type=int, default=1000,
                        help="最大步数")
    parser.add_argument("--max_fails", type=int, default=10,
                        help="最大失败次数")
    parser.add_argument("--num_threads", type=int, default=1,
                        help="并行线程数")
    
    # 框架参数
    parser.add_argument("--enable_parallel", action="store_true", default=True,
                        help="启用并行执行")
    parser.add_argument("--max_workers", type=int, default=2,
                        help="最大并发数")
    parser.add_argument("--disable_privacy_evaluation", action="store_true", default=True,
                        help="禁用隐私评估（ALFRED默认禁用）")
    
    # 输出参数
    parser.add_argument("--output_dir", type=str, default="results_alfred_pf",
                        help="输出目录")
    
    # 测试参数
    parser.add_argument("--test_single_task", type=str, default=None,
                        help="测试单个任务（JSON文件路径）")
    
    args = parser.parse_args()
    
    # 检查ALFRED_ROOT环境变量
    alfred_root = os.environ.get('ALFRED_ROOT', '')
    if not alfred_root:
        logger.warning("ALFRED_ROOT环境变量未设置，某些功能可能不可用")
        logger.info("提示: 设置 ALFRED_ROOT 环境变量指向ALFRED安装目录")
    
    # 创建执行器
    executor = ALFREDExecutor()
    
    # 构建配置
    metadata = {
        "mode": args.mode,
        "model": args.model,
        "decomposer_mode": args.decomposer_mode,
        "eval_split": args.eval_split,
        "data_path": args.data_path,
        "max_steps": args.max_steps,
        "max_fails": args.max_fails,
        "num_threads": args.num_threads,
        "output_dir": args.output_dir,
        "enable_parallel": args.enable_parallel,
        "max_workers": args.max_workers,
        "disable_privacy_evaluation": args.disable_privacy_evaluation,
    }
    
    # 创建子任务
    subtask = Subtask(
        name="ALFRED实验",
        description=f"运行ALFRED实验: {args.eval_split}",
        metadata=metadata,
    )
    
    # 执行实验
    logger.info("="*60)
    logger.info("开始运行ALFRED实验（使用任务混合拆解反馈框架）")
    logger.info("="*60)
    logger.info(f"模式: {args.mode}")
    logger.info(f"数据集: {args.eval_split}")
    logger.info(f"模型: {args.model}")
    logger.info(f"拆解模式: {args.decomposer_mode}")
    logger.info(f"最大步数: {args.max_steps}")
    logger.info(f"输出目录: {args.output_dir}")
    logger.info("="*60)
    
    try:
        result = executor.execute(subtask)
        
        # 输出结果
        logger.info("\n" + "="*60)
        logger.info("实验完成!")
        logger.info("="*60)
        
        if result.get("status") == "success":
            stats = result.get("statistics", {})
            logger.info(f"总任务数: {stats.get('total_tasks', 0)}")
            logger.info(f"成功任务数: {stats.get('num_successes', 0)}")
            logger.info(f"成功率: {stats.get('success_rate', 0.0):.3f}")
            logger.info(f"Goal Condition Success Rate: {stats.get('goal_condition_success_rate', 0.0):.3f}")
            logger.info(f"Path Length Weighted Success Rate: {stats.get('path_length_weighted_success_rate', 0.0):.3f}")
            logger.info(f"\n结果文件: {result.get('output_path', 'unknown')}")
        else:
            logger.error(f"实验失败: {result.get('message', 'unknown error')}")
        
        return 0
    except Exception as e:
        logger.error(f"实验执行失败: {e}", exc_info=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())

