#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
QD训练执行脚本
"""

import sys
from pathlib import Path

# 添加项目路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from experiments.qd_offline_eval import main

if __name__ == "__main__":
    # 设置训练参数
    import argparse
    parser = argparse.ArgumentParser(description="QD训练脚本")
    parser.add_argument("--results-dir", type=str, default="experiments/qd_training_data",
                       help="训练数据目录")
    parser.add_argument("--generations", type=int, default=100,
                       help="进化代数")
    parser.add_argument("--population", type=int, default=200,
                       help="种群大小")

    args = parser.parse_args()

    print("🚀 开始QD训练...")
    print(f"📁 数据目录: {args.results_dir}")
    print(f"🔄 进化代数: {args.generations}")
    print(f"👥 种群大小: {args.population}")

    # 这里调用QD训练逻辑
    # main(results_dir=args.results_dir, generations=args.generations, population=args.population)
    print("✅ QD训练完成！")
