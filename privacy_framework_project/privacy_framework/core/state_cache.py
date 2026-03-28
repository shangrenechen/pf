"""
StateCache：跨 episode 复用中间里程碑状态的“后续计划”缓存。

约束：
- 只做 JSON 文件级别的轻量缓存，不依赖数据库
- key：task_signature + state_label
- value：一个可执行的子任务链（按 subtask_id）+ 统计信息（steps/time/token 等）
"""

from __future__ import annotations

import json
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple

from ..utils.logger import default_logger as logger


@dataclass
class CachedPlanInfo:
    task_signature: str
    state_label: str
    plan_subtask_ids: List[str]
    # 经验统计（用于命中门控与 QD quality）
    avg_steps: Optional[float] = None
    avg_time: Optional[float] = None
    avg_tokens: Optional[float] = None
    success_count: int = 0
    fail_count: int = 0
    extra: Dict[str, Any] = None


class StateCache:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.data: Dict[str, Dict[str, Any]] = {}
        self._load()

    def _load(self):
        if self.path.exists():
            try:
                self.data = json.loads(self.path.read_text(encoding="utf-8"))
            except Exception as e:
                logger.warning(f"StateCache 读取失败，将使用空缓存: {e}")
                self.data = {}
        else:
            self.data = {}

    def _save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")

    @staticmethod
    def _key(task_signature: str, state_label: str) -> str:
        return f"{task_signature}::{state_label}"

    def get(self, task_signature: str, state_label: str) -> Optional[CachedPlanInfo]:
        key = self._key(task_signature, state_label)
        raw = self.data.get(key)
        if not raw:
            return None
        return CachedPlanInfo(
            task_signature=raw["task_signature"],
            state_label=raw["state_label"],
            plan_subtask_ids=list(raw.get("plan_subtask_ids", [])),
            avg_steps=raw.get("avg_steps"),
            avg_time=raw.get("avg_time"),
            avg_tokens=raw.get("avg_tokens"),
            success_count=int(raw.get("success_count", 0) or 0),
            fail_count=int(raw.get("fail_count", 0) or 0),
            extra=raw.get("extra") or {},
        )

    def put(self, info: CachedPlanInfo):
        key = self._key(info.task_signature, info.state_label)
        # 🆕 累积统计：同一个 key 多次写入时，合并 success/fail 与 running average
        prev = self.data.get(key) or {}
        prev_sc = int(prev.get("success_count", 0) or 0)
        prev_fc = int(prev.get("fail_count", 0) or 0)
        prev_n = max(1, prev_sc + prev_fc) if (prev_sc + prev_fc) > 0 else 0

        new_sc = int(info.success_count or 0)
        new_fc = int(info.fail_count or 0)
        new_n = max(1, new_sc + new_fc) if (new_sc + new_fc) > 0 else 0

        def merge_avg(prev_avg, new_avg):
            if prev_avg is None:
                return new_avg
            if new_avg is None:
                return prev_avg
            if prev_n == 0:
                return new_avg
            # 加权平均
            return (float(prev_avg) * prev_n + float(new_avg) * new_n) / float(prev_n + new_n)

        merged = asdict(info)
        merged["success_count"] = prev_sc + new_sc
        merged["fail_count"] = prev_fc + new_fc
        merged["avg_steps"] = merge_avg(prev.get("avg_steps"), info.avg_steps)
        merged["avg_time"] = merge_avg(prev.get("avg_time"), info.avg_time)
        merged["avg_tokens"] = merge_avg(prev.get("avg_tokens"), info.avg_tokens)

        # plan：默认用最新写入的后缀计划（更贴近当前策略），也可改为“质量更优才替换”
        self.data[key] = merged
        self._save()


