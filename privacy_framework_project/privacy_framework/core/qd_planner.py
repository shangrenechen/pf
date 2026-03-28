"""
QD (Quality-Diversity) - MAP-Elites 实现（最小可用版）

用途：离线/在线搜索多条“计划”（这里先用子任务序列表示），
在行为空间（behavior descriptor bins）上保存每个格子质量最高的解。

注意：本模块不直接依赖具体环境。评估函数由调用方注入：
    evaluator(plan) -> (quality: float, behavior: Tuple[float,...], info: dict)
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Callable, Dict, Any, List, Optional, Tuple

from ..utils.logger import default_logger as logger


Behavior = Tuple[float, ...]


@dataclass
class QDIndividual:
    plan: List[str]  # subtask_id 序列
    quality: float
    behavior: Behavior
    info: Dict[str, Any]


class MapElites:
    def __init__(
        self,
        behavior_bins: List[int],
        behavior_ranges: List[Tuple[float, float]],
        rng_seed: int = 42,
    ):
        assert len(behavior_bins) == len(behavior_ranges)
        self.behavior_bins = behavior_bins
        self.behavior_ranges = behavior_ranges
        self.rng = random.Random(rng_seed)
        self.repertoire: Dict[Tuple[int, ...], QDIndividual] = {}

    def _bin(self, behavior: Behavior) -> Tuple[int, ...]:
        idxs: List[int] = []
        for i, b in enumerate(behavior):
            lo, hi = self.behavior_ranges[i]
            if hi <= lo:
                idxs.append(0)
                continue
            t = (b - lo) / (hi - lo)
            t = max(0.0, min(0.999999, t))
            idx = int(t * self.behavior_bins[i])
            idxs.append(idx)
        return tuple(idxs)

    def add(self, indiv: QDIndividual):
        key = self._bin(indiv.behavior)
        cur = self.repertoire.get(key)
        if cur is None or indiv.quality > cur.quality:
            self.repertoire[key] = indiv

    def sample_parent(self) -> Optional[QDIndividual]:
        if not self.repertoire:
            return None
        return self.rng.choice(list(self.repertoire.values()))

    def mutate_plan(self, plan: List[str]) -> List[str]:
        """
        最小变异算子：交换/删除/插入（插入从现有元素采样）
        """
        if not plan:
            return plan
        new_plan = list(plan)
        op = self.rng.choice(["swap", "delete", "insert"])
        if op == "swap" and len(new_plan) >= 2:
            i, j = self.rng.sample(range(len(new_plan)), 2)
            new_plan[i], new_plan[j] = new_plan[j], new_plan[i]
        elif op == "delete" and len(new_plan) >= 2:
            i = self.rng.randrange(len(new_plan))
            new_plan.pop(i)
        elif op == "insert":
            x = self.rng.choice(new_plan)
            i = self.rng.randrange(len(new_plan) + 1)
            new_plan.insert(i, x)
        return new_plan

    def run(
        self,
        seed_plans: List[List[str]],
        evaluator: Callable[[List[str]], Tuple[float, Behavior, Dict[str, Any]]],
        iterations: int = 200,
        mutation_prob: float = 1.0,
    ):
        # 初始化
        for p in seed_plans:
            q, b, info = evaluator(p)
            self.add(QDIndividual(plan=list(p), quality=float(q), behavior=b, info=info))

        for it in range(iterations):
            parent = self.sample_parent()
            if parent is None:
                break
            child_plan = list(parent.plan)
            if self.rng.random() < mutation_prob:
                child_plan = self.mutate_plan(child_plan)
            q, b, info = evaluator(child_plan)
            self.add(QDIndividual(plan=child_plan, quality=float(q), behavior=b, info=info))
            if (it + 1) % 50 == 0:
                logger.info(f"MAP-Elites 迭代 {it+1}/{iterations}, repertoire={len(self.repertoire)}")

    def best(self) -> Optional[QDIndividual]:
        if not self.repertoire:
            return None
        return max(self.repertoire.values(), key=lambda x: x.quality)

    def to_json(self) -> Dict[str, Any]:
        return {
            "behavior_bins": self.behavior_bins,
            "behavior_ranges": self.behavior_ranges,
            "repertoire": [
                {"bin": list(k), **asdict(v)} for k, v in self.repertoire.items()
            ],
        }

    @staticmethod
    def from_json(payload: Dict[str, Any]) -> "MapElites":
        me = MapElites(
            behavior_bins=list(payload["behavior_bins"]),
            behavior_ranges=[tuple(x) for x in payload["behavior_ranges"]],
        )
        for item in payload.get("repertoire", []):
            key = tuple(item["bin"])
            indiv = QDIndividual(
                plan=list(item["plan"]),
                quality=float(item["quality"]),
                behavior=tuple(item["behavior"]),
                info=dict(item.get("info") or {}),
            )
            me.repertoire[key] = indiv
        return me

    def save(self, path: Path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_json(), ensure_ascii=False, indent=2), encoding="utf-8")

    @staticmethod
    def load(path: Path) -> "MapElites":
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        return MapElites.from_json(payload)


