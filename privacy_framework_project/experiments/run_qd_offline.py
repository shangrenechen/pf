"""
离线 QD (MAP-Elites) 脚本（第一阶段：offline search + online lookup）

输入：
- experiments/state_cache/state_cache.json（由 TaskManager 自动写入）

输出：
- experiments/qd_repertoire/repertoire.json

说明：
- 这是一个“先跑通闭环”的版本：seed_plans 来自 StateCache
- evaluator 先用缓存统计近似（success_rate/steps/tokens），不做真实环境 rollout
  后续你可以替换 evaluator 为：执行计划 -> 统计真实 steps/tokens/success
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Any, List, Tuple

from privacy_framework.core.qd_planner import MapElites


def load_state_cache(path: Path) -> Dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(str(path))
    return json.loads(path.read_text(encoding="utf-8"))


def extract_seed_plans(cache_payload: Dict[str, Any]) -> List[List[str]]:
    plans: List[List[str]] = []
    for _, v in cache_payload.items():
        if isinstance(v, dict) and v.get("plan_subtask_ids"):
            plans.append(list(v["plan_subtask_ids"]))
    # 去重
    uniq = []
    seen = set()
    for p in plans:
        key = tuple(p)
        if key not in seen:
            seen.add(key)
            uniq.append(p)
    return uniq


def evaluator_from_cache(cache_payload: Dict[str, Any]):
    """
    evaluator(plan) -> (quality, behavior, info)
    """

    def eval_plan(plan: List[str]) -> Tuple[float, Tuple[float, float], Dict[str, Any]]:
        # 近似行为：长度归一化（相对 seed 最大长度）
        max_len = 1
        for _, v in cache_payload.items():
            if isinstance(v, dict) and v.get("plan_subtask_ids"):
                max_len = max(max_len, len(v["plan_subtask_ids"]))
        norm_len = min(1.0, len(plan) / max_len) if max_len > 0 else 0.0

        # 近似质量：success_rate - steps - tokens（若缺失则回退）
        # 这里的 stats 来自缓存项的均值字段；没有就按启发式默认
        avg_steps = float(len(plan))
        avg_tokens = 0.0
        success_rate = 1.0

        # 尝试从 payload 中找到同 plan 的统计（最简单：线性扫描）
        for _, v in cache_payload.items():
            if not isinstance(v, dict):
                continue
            if list(v.get("plan_subtask_ids") or []) == plan:
                avg_steps = float(v.get("avg_steps") or avg_steps)
                avg_tokens = float(v.get("avg_tokens") or 0.0)
                sc = int(v.get("success_count") or 0)
                fc = int(v.get("fail_count") or 0)
                total = sc + fc
                success_rate = (sc / total) if total > 0 else success_rate
                break

        # 质量函数（可按论文写成加权多目标）
        quality = 10.0 * success_rate - 0.5 * avg_steps - 0.0005 * avg_tokens

        # 行为描述（可扩展维度）：(normalized_length, token_bucket)
        token_bucket = min(1.0, avg_tokens / 2000.0) if avg_tokens > 0 else 0.0
        behavior = (norm_len, token_bucket)
        info = {
            "success_rate": success_rate,
            "avg_steps": avg_steps,
            "avg_tokens": avg_tokens,
        }
        return quality, behavior, info

    return eval_plan


def main():
    project_root = Path(__file__).resolve().parents[1]
    cache_path = project_root / "experiments" / "state_cache" / "state_cache.json"
    out_path = project_root / "experiments" / "qd_repertoire" / "repertoire.json"

    cache_payload = load_state_cache(cache_path)
    seed_plans = extract_seed_plans(cache_payload)
    if not seed_plans:
        raise RuntimeError("StateCache 为空：请先跑几次任务让框架产生缓存")

    # 2维行为空间：(normalized_length, token_bucket)
    me = MapElites(
        behavior_bins=[10, 10],
        behavior_ranges=[(0.0, 1.0), (0.0, 1.0)],
        rng_seed=42,
    )
    me.run(
        seed_plans=seed_plans,
        evaluator=evaluator_from_cache(cache_payload),
        iterations=300,
        mutation_prob=1.0,
    )
    me.save(out_path)
    best = me.best()
    print(f"saved: {out_path}")
    print(f"repertoire_size: {len(me.repertoire)}")
    if best:
        print("best_quality:", best.quality)
        print("best_behavior:", best.behavior)
        print("best_plan_len:", len(best.plan))


if __name__ == "__main__":
    main()


