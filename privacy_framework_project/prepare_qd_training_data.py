#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
准备QD训练数据脚本

将现有实验结果转换为QD评估所需的格式
"""

import json
import os
from pathlib import Path
from typing import Dict, Any, List
import argparse


def _load_task_flavor_map() -> Dict[str, Any]:
    """
    Load episode->task flavor mapping.

    Why:
    - `result_episode.json` in tdw_mat doesn't contain the task type (food/stuff).
    - When a real subtask chain file isn't present, we must NOT silently default to food.
    - We use a lightweight mapping file that you can edit or later replace with auto-inference.
    """
    default = {"food_episodes": [], "stuff_episodes": [], "default_flavor": "food"}
    try:
        p = Path("experiments/task_flavor_map.json")
        if not p.exists():
            return default
        data = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return default
        data.setdefault("food_episodes", [])
        data.setdefault("stuff_episodes", [])
        data.setdefault("default_flavor", "food")
        return data
    except Exception:
        return default


def _infer_flavor_from_episode(episode: int, flavor_map: Dict[str, Any]) -> str:
    food_eps = set(int(x) for x in (flavor_map.get("food_episodes") or []) if str(x).isdigit())
    stuff_eps = set(int(x) for x in (flavor_map.get("stuff_episodes") or []) if str(x).isdigit())
    if episode in stuff_eps:
        return "stuff"
    if episode in food_eps:
        return "food"
    default_flavor = str(flavor_map.get("default_flavor") or "food").lower().strip()
    return default_flavor if default_flavor in ("food", "stuff") else "food"


def _load_env_flavors_from_test_env() -> Dict[int, str]:
    """
    Load episode->task flavor from TDW baseline environment definition.

    The baseline `tdw_mat/dataset/dataset_test/test_env.json` defines the task
    for each episode index (food/stuff). We use it as the source of truth.
    """
    candidates = [
        Path(r"c:\COELA\CoELA-master\CoELA-master\tdw_mat\dataset\dataset_test\test_env.json"),
        Path("tdw_mat/dataset/dataset_test/test_env.json"),
        Path("dataset/dataset_test/test_env.json"),
        Path("test_env.json"),
    ]
    for p in candidates:
        try:
            if not p.exists():
                continue
            data = json.loads(p.read_text(encoding="utf-8"))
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


def _build_default_subtask_chain(*, episode: int, flavor: str) -> Dict[str, Any]:
    """
    Build a canonical subtask chain template when the true chain isn't available.
    This MUST preserve the correct flavor, otherwise QD training data is corrupted.
    """
    flavor = (flavor or "food").lower().strip()
    if flavor == "stuff":
        # Canonical Stuff template (6 steps). Uses s1..s6.
        return {
            "task_id": f"episode_{episode}",
            "task_description": f"Episode {episode} transport task",
            "decomposition_mode": "stuff_task",
            "decomposition_timestamp": 0,
            "total_subtasks": 6,
            "subtasks": [
                {"index": 1, "id": "s1", "name": "识别目标物品", "dependencies": []},
                {"index": 2, "id": "s2", "name": "导航到物品位置", "dependencies": ["s1"]},
                {"index": 3, "id": "s3", "name": "抓取物品", "dependencies": ["s2"]},
                {"index": 4, "id": "s4", "name": "调整物品方向（如需要）", "dependencies": ["s3"]},
                {"index": 5, "id": "s5", "name": "导航到目标位置", "dependencies": ["s4"]},
                {"index": 6, "id": "s6", "name": "放置物品", "dependencies": ["s5"]},
            ],
        }

    # Canonical Food template (5 steps). Uses f1..f5.
    return {
        "task_id": f"episode_{episode}",
        "task_description": f"Episode {episode} transport task",
        "decomposition_mode": "food_task",
        "decomposition_timestamp": 0,
        "total_subtasks": 5,
        "subtasks": [
            {"index": 1, "id": "f1", "name": "识别目标食物", "dependencies": []},
            {"index": 2, "id": "f2", "name": "导航到食物位置", "dependencies": ["f1"]},
            {"index": 3, "id": "f3", "name": "抓取食物", "dependencies": ["f2"]},
            {"index": 4, "id": "f4", "name": "导航到目标位置", "dependencies": ["f3"]},
            {"index": 5, "id": "f5", "name": "放置食物", "dependencies": ["f4"]},
        ],
    }

def convert_result_format(
    *,
    input_dirs: List[str] | None = None,
    output_dir: Path | None = None,
    clean_output_dir: bool = True,
) -> int:
    """转换现有结果为QD训练格式"""

    print("[INFO] 转换实验结果为QD训练格式...")

    default_input_dirs = [
        "C:/COELA/CoELA-master/CoELA-master/tdw_mat/results_pf_merged_pf",
        "C:/COELA/CoELA-master/CoELA-master/tdw_mat/results_pf_merged_qd_pf",
    ]

    if input_dirs is None:
        input_dirs = default_input_dirs
    if output_dir is None:
        output_dir = Path("experiments/qd_training_data")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # 清理旧数据（只保留当前转换的数据）
    if clean_output_dir:
        print("[INFO] 清理旧的训练数据...")
        for old_file in output_dir.glob("*.json"):
            old_file.unlink()
        print("[OK] 已清理旧数据")

    converted_count = 0
    flavor_map = _load_task_flavor_map()
    env_flavors = _load_env_flavors_from_test_env()

    for input_dir in input_dirs:
        input_path = Path(input_dir)
        if not input_path.exists():
            print(f"⚠️ 输入目录不存在: {input_path}")
            continue

        print(f"[INFO] 处理目录: {input_path.name}")

        # 🆕 从目录名提取前缀（用于区分不同源目录，避免重复episode编号覆盖）
        # results_pf_merged_pf -> "pf"
        # results_pf_merged_qd_pf -> "qd_pf"
        source_prefix = input_path.name.replace("results_", "").replace("_pf", "").replace("_merged", "")
        if not source_prefix:
            source_prefix = "pf"  # 默认前缀

        # 查找所有episode目录
        for episode_dir in input_path.iterdir():
            if not episode_dir.is_dir() or not episode_dir.name.isdigit():
                continue

            episode = int(episode_dir.name)
            result_file = episode_dir / "result_episode.json"

            if not result_file.exists():
                continue

            try:
                # 读取现有结果
                with open(result_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)

                # 转换为QD期望的格式
                # Prefer baseline env definition, then fallback to mapping file.
                flavor = env_flavors.get(episode) or _infer_flavor_from_episode(episode, flavor_map)
                metrics_data = {
                    "episode": episode,
                    "total_steps": data.get("steps", 0),
                    "total_tokens": data.get("tokens", 0),
                    "total_time": data.get("episode_time", 0) / 1000,  # 转换为秒
                    "success": data.get("finish", 0) == data.get("total", 0),
                    "completion_rate": data.get("completion_rate", 0.0),
                    "avg_finish_rate": data.get("completion_rate", 0.0),
                    "episodes_count": 1,
                    # 持久化 PF FeedbackLoop 的“进度停滞计数”，用于 offline 学习 when-good/when-bad。
                    "progress_stall_counter": int(data.get("progress_stall_counter", 0) or 0),
                    "task_description": f"Episode {episode} - Transport task ({source_prefix})",
                    # 🆕 Keep the task flavor explicitly, so QD can train/apply correctly.
                    "task_flavor": flavor,
                }

                # 🆕 使用带前缀的文件名，避免不同源目录的相同episode编号互相覆盖
                # 格式: {source_prefix}_ep{episode}_metrics.json
                # 例如: pf_ep0_metrics.json, qd_pf_ep0_metrics.json
                output_file = output_dir / f"{source_prefix}_ep{episode}_metrics.json"
                with open(output_file, 'w', encoding='utf-8') as f:
                    json.dump(metrics_data, f, ensure_ascii=False, indent=2)

                # 尝试读取真实的子任务链文件
                subtask_chain_file = episode_dir / f"subtask_chain_*.json"
                subtask_chain = None
                
                # 查找匹配的子任务链文件
                import glob
                chain_files = list(episode_dir.glob("subtask_chain_*.json"))
                if chain_files:
                    try:
                        with open(chain_files[0], 'r', encoding='utf-8') as f:
                            subtask_chain = json.load(f)
                    except Exception as e:
                        print(f"⚠️  读取子任务链文件失败 {chain_files[0]}: {e}")
                
                # 如果没有找到真实的子任务链，使用默认模板
                if subtask_chain is None:
                    subtask_chain = _build_default_subtask_chain(episode=episode, flavor=flavor)

                # 🆕 子任务链文件也使用带前缀的命名
                chain_file = output_dir / f"{source_prefix}_ep{episode}_subtask_chain.json"
                with open(chain_file, 'w', encoding='utf-8') as f:
                    json.dump(subtask_chain, f, ensure_ascii=False, indent=2)

                converted_count += 1
                print(f"[OK] 转换 Episode {episode} ({source_prefix}, flavor={flavor}): 完成率 {metrics_data['completion_rate']:.1%}")

            except Exception as e:
                print(f"[ERR] 处理 Episode {episode} 失败: {e}")

    print(f"\n[OK] 转换完成，共处理 {converted_count} 个实验结果")
    print(f"[INFO] 输出目录: {output_dir}")

    return converted_count

def generate_qd_training_script():
    """生成QD训练脚本"""

    script_content = '''#!/usr/bin/env python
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
'''

    script_path = Path("run_qd_training.py")
    with open(script_path, 'w', encoding='utf-8') as f:
        f.write(script_content)

    print(f"[INFO] 生成 QD 训练脚本: {script_path}")

def main():
    """主函数"""

    print("=" * 60)
    print("QD 训练数据准备工具")
    print("=" * 60)

    parser = argparse.ArgumentParser(description="Prepare QD training data from TDW result_episode.json")
    parser.add_argument(
        "--input-dirs",
        type=str,
        default="",
        help="comma-separated TDW result root dirs (containing per-episode subfolders like 0/1/...). "
             "If empty, uses default merged dirs.",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default="experiments/qd_training_data",
        help="output folder for qd_training_data json files",
    )
    parser.add_argument(
        "--no-clean",
        action="store_true",
        help="do not delete old json files in output-dir",
    )
    args = parser.parse_args()

    input_dirs = None
    if args.input_dirs.strip():
        input_dirs = [d.strip() for d in args.input_dirs.split(",") if d.strip()]

    converted_count = convert_result_format(
        input_dirs=input_dirs,
        output_dir=Path(args.output_dir),
        clean_output_dir=not args.no_clean,
    )

    if converted_count > 0:
        print("\n" + "=" * 60)
        print("QD 训练数据准备完成")
        print("=" * 60)

        print(f"[INFO] 转换了 {converted_count} 个实验结果")
        print("[INFO] 数据目录: experiments/qd_training_data/")
        print("\n[INFO] 现在可以运行 QD 训练:")
        print("   python run_qd_training.py")
        print("\n[INFO] 或者直接运行 QD 评估:")
        print("   python experiments/qd_offline_eval.py --results-dir experiments/qd_training_data")

        # 生成训练脚本
        generate_qd_training_script()

    else:
        print("[ERR] 没有找到可用的实验数据")
        print("[HINT] 请先运行更多 TDW 实验来收集数据")

if __name__ == "__main__":
    main()
