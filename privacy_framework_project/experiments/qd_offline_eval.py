#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
QD (Quality-Diversity) 离线评估脚本

基于历史实验数据，使用 MAP-Elites 算法在子任务序列空间中搜索高质量、多样性的计划。

使用方法：
1. 运行 TDW 实验收集历史数据
2. 执行此脚本进行 QD 搜索
3. 分析结果并应用到后续实验
"""

import json
import argparse
import sys
import re
import os
import random
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional
from dataclasses import dataclass

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from privacy_framework.core.qd_planner import MapElites, QDIndividual, Behavior
from privacy_framework.utils.logger import default_logger as logger


@dataclass
class HistoricalResult:
    """历史实验结果"""
    episode: int
    task_signature: str
    task_flavor: str
    subtask_sequence: List[str]
    total_steps: int
    total_tokens: int
    total_time: float
    success: bool
    completion_rate: float
    progress_stall_counter: int
    task_description: str


class TDWQualityEvaluator:
    """TDW 任务的质量评估器"""

    def __init__(self, historical_results: List[HistoricalResult]):
        self.historical_results = historical_results
        self.baseline_stats = self._compute_baseline_stats()

    def _compute_baseline_stats(self) -> Dict[str, float]:
        """计算基准统计数据"""
        if not self.historical_results:
            return {"avg_steps": 1000, "avg_tokens": 10000, "avg_time": 10.0, "success_rate": 0.5}

        successful = [r for r in self.historical_results if r.success]
        return {
            "avg_steps": sum(r.total_steps for r in self.historical_results) / len(self.historical_results),
            "avg_tokens": sum(r.total_tokens for r in self.historical_results) / len(self.historical_results),
            "avg_time": sum(r.total_time for r in self.historical_results) / len(self.historical_results),
            "success_rate": len(successful) / len(self.historical_results) if successful else 0.0,
        }

    def evaluate_plan(self, plan: List[str]) -> Tuple[float, Behavior, Dict[str, Any]]:
        """
        评估计划的质量和行为特征

        Args:
            plan: 子任务ID序列

        Returns:
            quality: 综合质量分数 (越高越好)
            behavior: 行为特征向量 (interactivity, planning)；不直接使用 success/finish 等性能信号
            info: 额外信息
        """
        # 方案B：真实统计回放评估（不做启发式模拟）
        # 思路：在历史数据中找到与候选 plan 相似的子任务序列，用其真实 steps/tokens/time/completion
        # 做加权估计，从而让 QD 学到的 repertoire / policy 更贴近真实 TDW 表现。

        plan_length = len(plan)
        unique_tasks = len(set(plan))
        diversity_score = unique_tasks / plan_length if plan_length > 0 else 0.0

        # ------------------------------
        # 相似度：使用 LCS(最长公共子序列) 的长度归一化，范围 [0,1]
        # - TDW 的 plan 通常很短（如 f1..f5 / s1..s6），DP 成本可接受
        # ------------------------------
        def lcs_len(a: List[str], b: List[str]) -> int:
            if not a or not b:
                return 0
            n, m = len(a), len(b)
            dp = [0] * (m + 1)
            for i in range(1, n + 1):
                prev = 0
                for j in range(1, m + 1):
                    tmp = dp[j]
                    if a[i - 1] == b[j - 1]:
                        dp[j] = prev + 1
                    else:
                        dp[j] = max(dp[j], dp[j - 1])
                    prev = tmp
            return dp[m]

        scored = []
        for r in self.historical_results:
            if not r.subtask_sequence:
                continue
            l = lcs_len(plan, r.subtask_sequence)
            denom = max(len(plan), len(r.subtask_sequence), 1)
            sim = l / denom
            if sim <= 0:
                continue
            scored.append((sim, r))

        scored.sort(key=lambda x: x[0], reverse=True)
        top_k = scored[:8]

        # 若没有任何相似历史记录：退化为“基准”估计（仍然是真实基准统计，不做模拟）
        if not top_k:
            steps = float(self.baseline_stats["avg_steps"])
            tokens = float(self.baseline_stats["avg_tokens"])
            t = float(self.baseline_stats["avg_time"])
            completion = float(self.baseline_stats["success_rate"])  # 这里用历史 success_rate 作为弱信号
            match_info = {"matched": 0, "note": "no similar historical sequences; fallback to baseline stats"}
        else:
            # 相似度加权平均（越相似权重越大）
            w_sum = sum(sim for sim, _ in top_k)
            steps = sum(sim * float(r.total_steps) for sim, r in top_k) / w_sum
            tokens = sum(sim * float(r.total_tokens) for sim, r in top_k) / w_sum
            t = sum(sim * float(r.total_time) for sim, r in top_k) / w_sum
            completion = sum(sim * float(r.completion_rate) for sim, r in top_k) / w_sum
            match_info = {
                "matched": len(top_k),
                "top_similarity": float(top_k[0][0]),
                "examples": [
                    {"task_signature": rr.task_signature, "sim": float(ss), "completion": float(rr.completion_rate)}
                    for ss, rr in top_k[:3]
                ],
            }

        # 标准化指标 (相对于基准)
        steps_norm = steps / float(self.baseline_stats["avg_steps"] or 1.0)
        tokens_norm = tokens / float(self.baseline_stats["avg_tokens"] or 1.0)
        time_norm = t / float(self.baseline_stats["avg_time"] or 1.0)

        # 质量：用真实 completion_rate 作为“成功倾向”，再加效率项
        # 注：TDW 很难 100% 完成，所以用 completion 更稳定
        success_score = max(0.0, min(1.0, float(completion)))
        efficiency_score = 1.0 / max(1e-9, (steps_norm + tokens_norm + time_norm))
        quality = 0.7 * success_score + 0.3 * efficiency_score

        # ------------------------------
        # 行为空间（2D）：只由“policy 产生的计划形态/行为形态”决定，不与 performance 直接绑定
        # interaction_intensity: 物理交互子任务占比（抓取/调整/放置）
        # goal_directedness: 与规范序列的相似度（LCS / canonical_len）
        # ------------------------------
        def infer_flavor_from_plan(ids: List[str]) -> str:
            if any(str(x).startswith("s") for x in ids):
                return "stuff"
            return "food"

        flavor = infer_flavor_from_plan(plan)
        if flavor == "food":
            canonical = ["f1", "f2", "f3", "f4", "f5"]
            interaction_ids = {"f3", "f5"}  # grasp / place
        else:
            canonical = ["s1", "s2", "s3", "s4", "s5", "s6"]
            interaction_ids = {"s3", "s4", "s6"}  # grasp / adjust / place

        plan_len = max(len(plan), 1)
        interaction_intensity = sum(1 for x in plan if str(x) in interaction_ids) / float(plan_len)

        # LCS(plan, canonical) 作为“计划性”
        lcs_pc = lcs_len(list(plan), list(canonical))
        goal_directedness = lcs_pc / float(max(len(canonical), 1))

        behavior = (float(interaction_intensity), float(goal_directedness))
        info = {
            "replay_steps": float(steps),
            "replay_tokens": float(tokens),
            "replay_time": float(t),
            "replay_completion": float(completion),
            "plan_length": int(plan_length),
            "diversity_score": float(diversity_score),
            "success_score": float(success_score),
            "efficiency_score": float(efficiency_score),
            "match_info": match_info,
            # Preferred names (paper terminology)
            "interaction_intensity": float(interaction_intensity),
            "goal_directedness": float(goal_directedness),
            # Backward-compatible aliases
            "interactivity": float(interaction_intensity),
            "planning": float(goal_directedness),
        }
        return float(quality), behavior, info


class PromptTemplateMutator:
    """
    提示词模板变异器（路线B：把 prompt 文本当作基因）。

    说明：
    - 优先尝试使用 OpenAI 做句子改写（若环境可用）；
    - 若不可用，回退为本地轻量改写/重排，保证离线流程可运行。
    """

    def __init__(self, *, model: Optional[str] = None):
        self.model = model or os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        self._client = None
        try:
            from openai import OpenAI  # type: ignore
            api_key = os.getenv("OPENAI_API_KEY")
            # openai SDK 默认读取 OPENAI_BASE_URL；为了兼容你项目里使用的 OPENAI_API_BASE，这里显式传入。
            base_url = os.getenv("OPENAI_BASE_URL") or os.getenv("OPENAI_API_BASE")
            if api_key and base_url:
                self._client = OpenAI(api_key=api_key, base_url=base_url)
            elif api_key:
                self._client = OpenAI(api_key=api_key)
            else:
                self._client = OpenAI()
        except Exception:
            self._client = None

    def _llm_rewrite_sentence(self, sentence: str, style_hint: str) -> Optional[str]:
        if not self._client:
            return None
        try:
            prompt = (
                "请将下面这句用于机器人任务决策的指令改写成同语义但不同表达，"
                "保持策略方向不变，输出单句，不要解释：\n"
                f"策略方向: {style_hint}\n"
                f"原句: {sentence}\n"
            )
            resp = self._client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "你是任务规划提示词改写助手。"},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.7,
                max_tokens=120,
            )
            text = (resp.choices[0].message.content or "").strip()
            return text or None
        except Exception:
            return None

    @staticmethod
    def _heuristic_rewrite(sentence: str) -> str:
        repl = [
            ("优先", "先考虑"),
            ("然后", "随后"),
            ("最后", "最终"),
            ("尽量", "尽可能"),
            ("避免", "不要"),
            ("先", "首先"),
        ]
        out = sentence
        for a, b in repl:
            if a in out:
                out = out.replace(a, b, 1)
                break
        if out == sentence:
            out = f"请注意：{sentence}"
        return out

    def rewrite_sentence(self, sentence: str, style_hint: str) -> str:
        x = self._llm_rewrite_sentence(sentence, style_hint)
        if x:
            return x
        return self._heuristic_rewrite(sentence)

    @staticmethod
    def _dedup_preserve_order(sentences: List[str]) -> List[str]:
        seen: set[str] = set()
        out: List[str] = []
        for s in sentences:
            k = (s or "").strip()
            if not k:
                continue
            if k in seen:
                continue
            seen.add(k)
            out.append(k)
        return out

    def _parse_llm_lines(self, text: str) -> List[str]:
        # Expect final prompt inside <prompt>...</prompt> if provided by EvoPrompt-style template.
        t = str(text or "")
        m = re.search(r"<prompt>(.*?)</prompt>", t, flags=re.DOTALL | re.IGNORECASE)
        if m:
            t = m.group(1)

        # Parse newline-separated "one sentence per line".
        # Filter out EvoPrompt-DE instruction artifacts if the model outputs them.
        remove_substrings = [
            "Identify the different parts",
            "Randomly mutate",
            "Cross over",
            "Step 1",
            "Step 2",
            "Step 3",
            "Step 4",
            "PromptA",
            "PromptB",
            "PromptC",
            "Basic Prompt",
            "Please follow",
            "Treat each Prompt",
            "Output the",
            "Output only",
        ]

        lines: List[str] = []
        for raw in t.splitlines():
            ln = raw.strip()
            if not ln:
                continue
            # Remove common prefixes in case the model still outputs metadata.
            ln = re.sub(r"^(final prompt|new prompt|response|basic prompt)\s*[:\-]?\s*",
                        "", ln, flags=re.IGNORECASE)
            # remove bullets/numbering
            ln = re.sub(r"^[\-\*\u2022]\s*", "", ln)
            ln = re.sub(r"^\d+[\.\)]\s*", "", ln)

            # drop known artifacts
            low = ln.lower()
            if any(s.lower() in low for s in remove_substrings):
                continue

            if ln:
                lines.append(ln)
        return self._dedup_preserve_order(lines)

    def _llm_de_evolve(
        self,
        *,
        basic: List[str],
        b_plan: List[str],
        c_plan: List[str],
        style_hint: str,
    ) -> Optional[List[str]]:
        if not self._client:
            return None

        basic_txt = "\n".join(basic)
        b_txt = "\n".join(b_plan)
        c_txt = "\n".join(c_plan)

        # EvoPrompt paper 图2（DE process implemented by LLMs）对应到我们的 setting：
        # PromptA: current best / a
        # PromptB: b
        # PromptC: c
        # Basic Prompt: 这里取 PromptA（保持形式一致，cross 仍然是“在 basic 与生成结果间选择句子”）。
        prompt = (
            "Please follow the EvoPrompt-DE process implemented by LLMs to evolve a new prompt.\n"
            "Treat each Prompt as a list of instruction sentences (one sentence per line).\n"
            "\n"
            "1) Identify the different parts between PromptB and PromptC.\n"
            "   Output a list of the different sentences in PromptB (each item is one sentence).\n"
            "2) Randomly mutate the different parts from Step 1.\n"
            "   Keep the instruction intent, but rephrase to be different in expression.\n"
            "   Do NOT explain.\n"
            "3) Combine the mutated different parts with PromptA, selectively replacing them into PromptA.\n"
            "   Output the intermediate combined prompt (before crossover).\n"
            "4) Cross over the intermediate prompt from Step 3 with the following basic prompt and generate a final prompt.\n"
            "   Output the final prompt bracketed with <prompt> and </prompt>.\n"
            "   Inside <prompt>...</prompt>, output only the final sentences (one sentence per line).\n"
            "\n"
            f"style_hint: {style_hint}\n\n"
            f"PromptA (current best):\n{basic_txt}\n\n"
            f"PromptB (donor 1):\n{b_txt}\n\n"
            f"PromptC (donor 2):\n{c_txt}\n\n"
            f"Basic Prompt:\n{basic_txt}\n"
        )

        try:
            resp = self._client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "你是提示词进化助手，输出必须是句子行列表。"},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.9,
                max_tokens=220,
            )
            content = (resp.choices[0].message.content or "").strip()
            lines = self._parse_llm_lines(content)
            return lines or None
        except Exception as e:
            logger.warning(f"LLM DE evolve failed, fallback to heuristic. err={type(e).__name__}: {e}")
            return None

    def _heuristic_de_evolve(
        self,
        *,
        basic: List[str],
        b_plan: List[str],
        c_plan: List[str],
        style_hint: str,
        max_len: int = 12,
    ) -> List[str]:
        basic = list(basic or [])
        b_plan = list(b_plan or [])
        c_plan = list(c_plan or [])
        if not basic:
            return []

        c_set = {(x or "").strip() for x in c_plan if (x or "").strip()}
        diff = [(x or "").strip() for x in b_plan if (x or "").strip() and (x or "").strip() not in c_set]

        mutated_diff: List[str] = []
        for s in diff:
            mutated_diff.append(self.rewrite_sentence(s, style_hint))

        child = basic + mutated_diff

        # crossover-ish: randomly keep some of the inserted sentences
        if mutated_diff:
            inserted_set = {(x or "").strip() for x in mutated_diff if (x or "").strip()}
            kept: List[str] = []
            for s in child:
                k = (s or "").strip()
                if not k:
                    continue
                if k in inserted_set:
                    if random.random() < 0.55:
                        kept.append(k)
                else:
                    kept.append(k)
            child = kept

        child = self._dedup_preserve_order(child)
        if len(child) > max_len:
            # Protect reflection/experience lines from truncation,
            # so “什么时候好/坏、怎么恢复”的经验不会在启发式分支里被裁掉。
            def is_protected_line(x: str) -> bool:
                s = (x or "")
                return (
                    "反思：" in s
                    or "成功经验" in s
                    or "失败经验" in s
                    or "skills 压缩版" in s
                )

            while len(child) > max_len:
                removable_idx = None
                for i in range(len(child) - 1, -1, -1):
                    if not is_protected_line(child[i]):
                        removable_idx = i
                        break
                if removable_idx is None:
                    break
                child.pop(removable_idx)
        return child

    def mutate(
        self,
        genome: List[str],
        *,
        b_plan: Optional[List[str]] = None,
        c_plan: Optional[List[str]] = None,
    ) -> List[str]:
        """
        EvoPrompt-DE-inspired mutation/crossover for prompt-text genomes.
        - basic: 当前被当作“a”的提示
        - b_plan/c_plan: 用于构造 differential 部分（b - c）
        """
        if not genome:
            return genome

        g = list(genome)
        max_len = 12
        style_hint = "表达不同但保持指令含义，尽量更具体可执行，分步且可纠错"

        # Prefer DE-like evolution when enough parents exist.
        if b_plan and c_plan and random.random() < 0.7:
            if self._client:
                logger.info("PromptTemplateMutator: using LLM-DE evolve branch")
            child = self._llm_de_evolve(basic=g, b_plan=b_plan, c_plan=c_plan, style_hint=style_hint)
            if child is None:
                logger.info("PromptTemplateMutator: LLM-DE branch returned None, using heuristic DE evolve")
                child = self._heuristic_de_evolve(
                    basic=g,
                    b_plan=b_plan,
                    c_plan=c_plan,
                    style_hint=style_hint,
                    max_len=max_len,
                )
        else:
            op = random.choice(["rewrite", "reorder"])
            logger.info(f"PromptTemplateMutator: using heuristic branch op={op}")
            if op == "rewrite" and g:
                i = random.randrange(len(g))
                g[i] = self.rewrite_sentence(g[i], style_hint)
            elif op == "reorder" and len(g) >= 2:
                i, j = random.sample(range(len(g)), 2)
                g[i], g[j] = g[j], g[i]
            child = g

        child = self._dedup_preserve_order(child)
        if len(child) > max_len:
            # Protect reflection/experience lines from truncation.
            def is_protected_line(x: str) -> bool:
                s = (x or "")
                return (
                    "反思：" in s
                    or "成功经验" in s
                    or "失败经验" in s
                    or "skills 压缩版" in s
                )

            while len(child) > max_len:
                removable_idx = None
                for i in range(len(child) - 1, -1, -1):
                    if not is_protected_line(child[i]):
                        removable_idx = i
                        break
                if removable_idx is None:
                    break
                child.pop(removable_idx)
        return child


def _default_prompt_template_texts(flavor: str) -> List[str]:
    # Templates are explicit policy carriers with six rule blocks:
    # - decomposition principle
    # - tool-calling preference
    # - failure handling
    # - trajectory repair
    # - explore vs execute
    # - stop/backoff
    common = [
        "你是TDW搬运智能体。不要输出解释，只输出下一步动作。",
        "当前目标: {goal}",
        "当前里程碑状态: {state}",
        "停滞提示: {stall_hint}",
        "最近动作: {recent_actions}",
        "可用动作(节选): {available_actions}",
        "【目标分解原则】将任务拆成可执行的短步骤，优先推进里程碑到下一阶段。",
        "【工具调用偏好】仅从可用动作中选择；优先选择可立即执行且能带来新进展的动作。",
        "【失败处理规则】若停滞计数升高，切换到更保守的推进动作，避免重复无效往返。",
        "【轨迹修正规则】若检测到偏离目标，先回到最近可验证的里程碑，再继续推进。",
        "【探索/执行规则】信息不足时先探索获取关键线索；信息充分时直接执行推进动作。",
        "【停止/回退规则】连续多次无进展时，停止重复并回退到可执行的替代动作。",
    ]
    if flavor == "stuff":
        variants = [
            common + ["【skills 压缩版】\n- 识别目标物品\n- 导航到物品位置\n- 抓取物品\n- 调整物品朝向\n- 运输到放置目标位置\n- 放置物品"],
            common + ["【skills 压缩版】\n- 识别目标物品\n- 导航到物品位置\n- 抓取物品\n- 运输到放置目标位置\n- 放置物品"],
            common + ["【skills 压缩版】\n- 识别目标物品\n- 导航到物品位置\n- 抓取物品\n- 调整物品朝向\n- 运输到放置目标位置\n- 放置物品"],
        ]
    else:
        variants = [
            common + ["【skills 压缩版】\n- 识别目标食物\n- 导航到食物位置\n- 抓取食物\n- 运输到放置目标位置\n- 放置食物"],
            common + ["【skills 压缩版】\n- 识别目标食物\n- 导航到食物位置\n- 抓取食物\n- 运输到放置目标位置\n- 放置食物"],
            common + ["【skills 压缩版】\n- 识别目标食物\n- 导航到食物位置\n- 抓取食物\n- 运输到放置目标位置\n- 放置食物"],
        ]
    return ["\n".join(v) for v in variants]


def _text_to_genome(template_text: str) -> List[str]:
    lines = [x.strip() for x in str(template_text).splitlines()]
    return [x for x in lines if x]


def _genome_to_text(genome: List[str]) -> str:
    return "\n".join([x.strip() for x in genome if str(x).strip()])


def _infer_plan_ids_from_template_text(template_text: str, flavor: str) -> List[str]:
    raw = str(template_text or "")
    # Prefer extracting from the explicit skills block if present,
    # so rule blocks do not pollute plan-id inference.
    skills = raw
    m = re.search(r"【\s*skills\s*压缩版\s*】(.*)", raw, flags=re.IGNORECASE | re.DOTALL)
    if m:
        skills = m.group(1)

    t = skills.lower()
    ids: List[str] = []
    if flavor == "stuff":
        rules = [
            (["确认", "识别", "目标"], "s1"),
            (["导航", "前往"], "s2"),
            (["抓取", "拾取"], "s3"),
            (["调整", "朝向"], "s4"),
            (["运输", "送到", "移动到目标"], "s5"),
            (["放置", "放下"], "s6"),
        ]
    else:
        rules = [
            (["确认", "识别", "目标"], "f1"),
            (["导航", "前往"], "f2"),
            (["抓取", "拾取"], "f3"),
            (["运输", "送到", "移动到目标"], "f4"),
            (["放置", "放下"], "f5"),
        ]
    for kws, sid in rules:
        if any(k in t for k in kws):
            ids.append(sid)
    if not ids:
        ids = ["s1", "s2", "s3", "s5", "s6"] if flavor == "stuff" else ["f1", "f2", "f3", "f4", "f5"]
    return ids


def _ids_to_skills_block(ids: List[str], *, flavor: str) -> str:
    """
    Convert subtask ids (f1..f5 / s1..s6) into a compact "skills" block text.
    We intentionally do not expose ids to the LLM; we expose short skill sentences only.
    """
    # Ensure sentences contain the keywords used in _infer_plan_ids_from_template_text.
    if flavor == "stuff":
        mapping = {
            "s1": "识别目标物品",
            "s2": "导航到物品位置",
            "s3": "抓取物品",
            "s4": "调整物品朝向",
            "s5": "运输到放置目标位置",
            "s6": "放置物品",
        }
    else:
        mapping = {
            "f1": "识别目标食物",
            "f2": "导航到食物位置",
            "f3": "抓取食物",
            "f4": "运输到放置目标位置",
            "f5": "放置食物",
        }

    out_lines: List[str] = []
    seen: set[str] = set()
    for _id in ids or []:
        sid = str(_id).strip()
        if not sid or sid in seen:
            continue
        seen.add(sid)
        s = mapping.get(sid)
        if s:
            out_lines.append(f"- {s}")
    # If ids are unknown, return empty string (caller can fallback).
    return "\n".join(out_lines)


def _behavior_from_template_text(template_text: str, inferred_plan: List[str], flavor: str) -> Tuple[float, float]:
    text = (template_text or "").lower()
    action_kws = ["抓", "放", "交互", "拾取", "放置", "运输", "调整"]
    lines = [x.strip() for x in text.splitlines() if x.strip()]
    if not lines:
        return 0.0, 0.0

    # interaction intensity：包含交互动词的句子占比
    inter_lines = 0
    for ln in lines:
        if any(k in ln for k in action_kws):
            inter_lines += 1
    interaction_intensity = inter_lines / max(len(lines), 1)

    # goal-directedness：与 canonical 的单调一致度（LCS/canonical_len）
    if flavor == "stuff":
        canonical = ["s1", "s2", "s3", "s4", "s5", "s6"]
    else:
        canonical = ["f1", "f2", "f3", "f4", "f5"]
    n, m = len(inferred_plan), len(canonical)
    dp = [0] * (m + 1)
    for i in range(1, n + 1):
        prev = 0
        for j in range(1, m + 1):
            tmp = dp[j]
            if inferred_plan[i - 1] == canonical[j - 1]:
                dp[j] = prev + 1
            else:
                dp[j] = max(dp[j], dp[j - 1])
            prev = tmp
    goal_directedness = dp[m] / max(len(canonical), 1)
    return float(interaction_intensity), float(goal_directedness)


def run_qd_search_prompt_text(
    historical_results: List[HistoricalResult],
    output_dir: Path,
    iterations: int = 200,
    *,
    flavor: str,
    seed_templates_target: int = 6,
) -> None:
    """
    路线B：把 prompt 文本当个体基因做 QD。
    """
    if not historical_results:
        logger.error("没有历史数据，无法做提示词演化")
        return

    # 构建文本种子：
    # 1) 默认模板
    # 2) 把历史经验压缩成 skills 块，并同时注入“成功经验/失败经验”的变异反思材料，
    #    让 prompt_text 的演化过程包含“什么时候好/什么时候坏、先后顺序、失败恢复”。
    seeds_text = list(_default_prompt_template_texts(flavor))
    seen: set[str] = set(["\n".join(_text_to_genome(s)) for s in seeds_text])

    # 用 completion_rate 与 progress_stall_counter 的中位数做一个“好/坏”的粗分界
    # （historical_results 里只要有 stall counter，就能更贴近导师要的 when-good/when-bad）。
    comp = sorted(float(getattr(x, "completion_rate", 0.0) or 0.0) for x in historical_results)
    if comp:
        mid = comp[len(comp) // 2]
    else:
        mid = 0.5

    stalls = sorted(int(getattr(x, "progress_stall_counter", 0) or 0) for x in historical_results)
    if stalls:
        stall_mid = stalls[len(stalls) // 2]
    else:
        stall_mid = 0

    # 同时取高 completion 和低 completion 的 episode 作为“成功/失败经验”素材，交织补齐种子
    good_eps = sorted(historical_results, key=lambda x: x.completion_rate, reverse=True)
    bad_eps = sorted(historical_results, key=lambda x: x.completion_rate, reverse=False)

    candidates: List[HistoricalResult] = []
    gi, bi = 0, 0
    while (gi < len(good_eps) or bi < len(bad_eps)) and len(candidates) < max(10, seed_templates_target * 2):
        if gi < len(good_eps):
            candidates.append(good_eps[gi])
            gi += 1
        if bi < len(bad_eps):
            candidates.append(bad_eps[bi])
            bi += 1

    for h in candidates:
        if len(seeds_text) >= seed_templates_target:
            break
        if not h.subtask_sequence:
            continue
        skills_block = _ids_to_skills_block(h.subtask_sequence, flavor=flavor)
        ids_hint = ", ".join(map(str, h.subtask_sequence))
        completion_rate = float(getattr(h, "completion_rate", 0.0) or 0.0)
        stall_cnt = int(getattr(h, "progress_stall_counter", 0) or 0)
        is_good = completion_rate >= mid and stall_cnt <= stall_mid
        tag = "成功经验" if is_good else "失败经验"
        # 反思文本：尽量避免使用会干扰 _infer_plan_ids_from_template_text 的动作关键词，
        # 让 skills 压缩块主要承担“技能ID推断”，反思主要承担“什么时候好/什么时候坏、怎么恢复”的经验总结。
        reflect = (
            "反思：保持该技能顺序的交互闭环；当停滞计数升高时仍优先按同一顺序推进。\n"
            if is_good
            else "反思：不要重复低价值动作；当停滞计数升高时先重估下一步可执行动作，再优先选择可推进的交互动作。\n"
        )
        t = (
            "你是TDW搬运智能体。根据当前状态输出下一步动作。\n"
            "优先保持计划连贯，并在停滞时快速切换纠错策略。\n"
            f"{tag}（skills 压缩版）：\n"
            f"{skills_block if skills_block else ids_hint}\n"
            f"{reflect}"
        )
        k = "\n".join(_text_to_genome(t))
        if k in seen:
            continue
        seeds_text.append(t)
        seen.add(k)

    # 如果仍不足目标数量，使用启发式对已有种子做轻量“扩充变体”，
    # 以避免因为历史 episode 子任务链高度重复导致种子数达不到要求。
    # 这一步不依赖 LLM，保证离线流程可用且 seed_templates_count 能补齐。
    max_attempts = seed_templates_target * 20
    attempts = 0
    while len(seeds_text) < seed_templates_target and attempts < max_attempts:
        attempts += 1
        base = random.choice(seeds_text)
        g = _text_to_genome(base)
        if not g:
            continue
        op = random.choice(["rewrite", "reorder"])
        if op == "rewrite":
            i = random.randrange(len(g))
            g[i] = PromptTemplateMutator._heuristic_rewrite(g[i])
        elif op == "reorder" and len(g) >= 2:
            i, j = random.sample(range(len(g)), 2)
            g[i], g[j] = g[j], g[i]
        t = _genome_to_text(g)
        k = "\n".join(_text_to_genome(t))
        if k in seen:
            continue
        seeds_text.append(t)
        seen.add(k)

    seed_genomes = [_text_to_genome(t) for t in seeds_text if _text_to_genome(t)]
    me = MapElites(
        behavior_bins=[10, 10],
        behavior_ranges=[(0.0, 1.0), (0.0, 1.0)],
        rng_seed=42,
    )
    evaluator = TDWQualityEvaluator(historical_results)
    mutator = PromptTemplateMutator()

    def eval_genome(g: List[str]) -> Tuple[float, Behavior, Dict[str, Any]]:
        txt = _genome_to_text(g)
        plan_ids = _infer_plan_ids_from_template_text(txt, flavor=flavor)
        q, _old_b, info = evaluator.evaluate_plan(plan_ids)
        b = _behavior_from_template_text(txt, plan_ids, flavor=flavor)
        info = dict(info or {})
        info["prompt_template_text"] = txt
        info["genome_mode"] = "prompt_text"
        info["inferred_plan_ids"] = plan_ids
        return float(q), b, info

    # init
    for g in seed_genomes:
        q, b, info = eval_genome(g)
        me.add(QDIndividual(plan=list(g), quality=float(q), behavior=b, info=info))

    for it in range(iterations):
        a = me.sample_parent()
        if not a:
            break
        b = me.sample_parent()
        c = me.sample_parent()

        b_plan = list(b.plan) if b else None
        c_plan = list(c.plan) if c else None

        child = mutator.mutate(list(a.plan), b_plan=b_plan, c_plan=c_plan)
        q, b, info = eval_genome(child)
        me.add(QDIndividual(plan=list(child), quality=float(q), behavior=b, info=info))
        if (it + 1) % 50 == 0:
            logger.info(f"MAP-Elites(prompt_text) 迭代 {it+1}/{iterations}, repertoire={len(me.repertoire)}")

    output_dir.mkdir(parents=True, exist_ok=True)
    repertoire_path = output_dir / "qd_repertoire.json"
    me.save(repertoire_path)
    logger.info(f"QD(prompt_text) repertoire 已保存到: {repertoire_path}")

    best = me.best()
    if best:
        best_text = str((best.info or {}).get("prompt_template_text") or _genome_to_text(best.plan))
        best_result = {
            "quality": best.quality,
            "plan": best.plan,
            "behavior": list(best.behavior),
            "info": best.info,
            "prompt_template_text": best_text,
            "baseline_stats": evaluator.baseline_stats,
        }
        best_path = output_dir / "best_qd_plan.json"
        best_path.write_text(json.dumps(best_result, ensure_ascii=False, indent=2), encoding="utf-8")
        logger.info(f"QD(prompt_text) 最佳模板已保存到: {best_path}")

    stats = {
        "total_repertoire_size": len(me.repertoire),
        "behavior_bins": [10, 10],
        "behavior_ranges": [(0.0, 1.0), (0.0, 1.0)],
        "iterations": iterations,
        "genome_mode": "prompt_text",
        "seed_templates_count": len(seed_genomes),
        "baseline_stats": evaluator.baseline_stats,
    }
    (output_dir / "qd_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")


def load_historical_results(results_dir: Path) -> List[HistoricalResult]:
    """从结果目录加载历史实验数据"""
    results = []
    result_dict = {}  # 用于去重：unique_key -> HistoricalResult
    loaded_files = []
    skipped_files = []

    # 查找所有 *_metrics.json 文件（支持两种格式：episode_* 和 *_{source}_ep{episode}）
    for metrics_file in sorted(results_dir.glob("*_metrics.json")):
        try:
            data = json.loads(metrics_file.read_text(encoding="utf-8"))
            episode = data.get("episode", 0)
            
            # 如果文件中没有episode字段，从文件名提取（支持两种格式）
            if episode == 0:
                # 格式1: episode_{episode}_metrics.json
                match = re.search(r"episode_(\d+)_metrics\.json", metrics_file.name)
                if match:
                    episode = int(match.group(1))
                else:
                    # 格式2: {source}_ep{episode}_metrics.json
                    match = re.search(r"_ep(\d+)_metrics\.json", metrics_file.name)
                    if match:
                        episode = int(match.group(1))
                    else:
                        logger.warning(f"无法从文件名提取episode编号: {metrics_file.name}")
                        skipped_files.append(metrics_file.name)
                        continue
            
            # 使用文件名作为唯一键（因为现在不同源目录的相同episode被视为不同结果）
            unique_key = metrics_file.stem  # 文件名（不含扩展名）
            
            # 检查是否有重复的文件（保留第一个）
            if unique_key in result_dict:
                logger.debug(f"跳过重复文件: {metrics_file.name} (已存在)")
                skipped_files.append(f"{metrics_file.name} (重复)")
                continue
            
            total_steps = data.get("total_steps", 0)
            total_tokens = data.get("total_tokens", 0)
            total_time = data.get("total_time", 0)
            success = data.get("success", False)
            completion_rate = data.get("completion_rate", 0.0)
            task_flavor = str(data.get("task_flavor") or "").lower().strip()

            # 从子任务链文件中提取任务信息（支持两种命名格式）
            # 格式1: subtask_chain_{episode}.json
            subtask_file = metrics_file.parent / f"subtask_chain_{episode}.json"
            # 格式2: {source}_ep{episode}_subtask_chain.json
            if not subtask_file.exists():
                match = re.search(r"(.+?)_ep\d+_metrics\.json", metrics_file.name)
                if match:
                    source_prefix = match.group(1)
                    subtask_file = metrics_file.parent / f"{source_prefix}_ep{episode}_subtask_chain.json"
            subtask_sequence = []
            task_description = data.get("task_description", "Unknown task")

            if subtask_file.exists():
                try:
                    subtask_data = json.loads(subtask_file.read_text(encoding="utf-8"))
                    subtask_sequence = [st.get("id", "") for st in subtask_data.get("subtasks", [])]
                    # 优先使用子任务文件中的任务描述
                    if subtask_data.get("task_description"):
                        task_description = subtask_data.get("task_description")
                    # 若 metrics 未提供 flavor，尝试从 decomposition_mode 或 id 前缀推断
                    if not task_flavor:
                        dm = str(subtask_data.get("decomposition_mode") or "").lower()
                        if "stuff" in dm:
                            task_flavor = "stuff"
                        elif "food" in dm:
                            task_flavor = "food"
                        else:
                            # fallback by id prefix
                            if any(str(x).startswith("s") for x in subtask_sequence):
                                task_flavor = "stuff"
                            elif any(str(x).startswith("f") for x in subtask_sequence):
                                task_flavor = "food"
                except Exception as e:
                    logger.warning(f"读取子任务文件失败 {subtask_file}: {e}")
            else:
                logger.debug(f"未找到子任务链文件: {subtask_file.name} (episode {episode})")
            if task_flavor not in ("food", "stuff"):
                # final fallback
                task_flavor = "food"

            # 生成任务签名（包含源目录信息，如果有）
            match = re.search(r"(.+?)_ep\d+_metrics", metrics_file.name)
            if match:
                source_prefix = match.group(1)
                task_signature = f"{source_prefix}_ep{episode}"
            else:
                task_signature = f"episode_{episode}"
            
            result = HistoricalResult(
                episode=episode,
                task_signature=task_signature,
                task_flavor=task_flavor,
                subtask_sequence=subtask_sequence,
                total_steps=total_steps,
                total_tokens=total_tokens,
                total_time=total_time,
                success=success,
                completion_rate=completion_rate,
                progress_stall_counter=int(data.get("progress_stall_counter", 0) or 0),
                task_description=task_description,
            )
            
            result_dict[unique_key] = result
            loaded_files.append(task_signature)

        except Exception as e:
            logger.warning(f"读取metrics文件失败 {metrics_file}: {e}")
            skipped_files.append(f"{metrics_file.name} (错误: {e})")
    
    # 转换为列表
    results = list(result_dict.values())
    
    # 输出详细统计
    logger.info(f"📊 数据加载统计:")
    logger.info(f"   ✅ 成功加载: {len(results)} 个episode")
    if loaded_files:
        logger.debug(f"   加载的episode: {', '.join(loaded_files[:10])}{'...' if len(loaded_files) > 10 else ''}")
    if skipped_files:
        logger.info(f"   ⚠️  跳过/失败: {len(skipped_files)} 个文件")
        if len(skipped_files) <= 5:
            for f in skipped_files:
                logger.debug(f"     - {f}")

    # 如果没有找到新格式的文件，尝试查找旧格式的 metrics.json（兼容性）
    if len(results) == 0:
        for metrics_file in results_dir.rglob("metrics.json"):
            try:
                data = json.loads(metrics_file.read_text(encoding="utf-8"))
                episode = data.get("episode", 0)
                total_steps = data.get("total_steps", 0)
                total_tokens = data.get("total_tokens", 0)
                total_time = data.get("total_time", 0)
                success = data.get("success", False)
                task_flavor = str(data.get("task_flavor") or "").lower().strip()

                # 从子任务链文件中提取任务信息
                subtask_file = metrics_file.parent / f"subtask_chain_{episode}.json"
                subtask_sequence = []
                task_description = "Unknown task"

                if subtask_file.exists():
                    try:
                        subtask_data = json.loads(subtask_file.read_text(encoding="utf-8"))
                        subtask_sequence = [st.get("id", "") for st in subtask_data.get("subtasks", [])]
                        task_description = subtask_data.get("task_description", "Unknown task")
                        if not task_flavor:
                            dm = str(subtask_data.get("decomposition_mode") or "").lower()
                            if "stuff" in dm:
                                task_flavor = "stuff"
                            elif "food" in dm:
                                task_flavor = "food"
                            else:
                                if any(str(x).startswith("s") for x in subtask_sequence):
                                    task_flavor = "stuff"
                                elif any(str(x).startswith("f") for x in subtask_sequence):
                                    task_flavor = "food"
                    except Exception as e:
                        logger.warning(f"读取子任务文件失败 {subtask_file}: {e}")

                completion_rate = data.get("completion_rate", 0.0)

                if task_flavor not in ("food", "stuff"):
                    task_flavor = "food"
                results.append(HistoricalResult(
                    episode=episode,
                    task_signature=f"episode_{episode}",
                    task_flavor=task_flavor,
                    subtask_sequence=subtask_sequence,
                    total_steps=total_steps,
                    total_tokens=total_tokens,
                    total_time=total_time,
                    success=success,
                    completion_rate=completion_rate,
                    progress_stall_counter=int(data.get("progress_stall_counter", 0) or 0),
                    task_description=task_description,
                ))

            except Exception as e:
                logger.warning(f"读取metrics文件失败 {metrics_file}: {e}")

    logger.info(f"加载了 {len(results)} 个历史结果")
    return results


def generate_seed_plans(historical_results: List[HistoricalResult], num_seeds: int = 10) -> List[List[str]]:
    """从历史结果中生成种子计划"""
    import random
    seed_plans = []
    # Infer which canonical id family to use for basic plans
    has_s = any(any(str(x).startswith("s") for x in (r.subtask_sequence or [])) for r in historical_results)

    # ✅ 改进：使用高完成率的计划（不仅仅是 success=True）
    # 因为 TDW 任务很少能达到 100% 完成，我们使用 completion_rate >= 0.6 作为"成功"标准
    high_success_results = [
        r for r in historical_results 
        if r.completion_rate >= 0.6 and r.subtask_sequence
    ]
    
    # 按完成率排序，优先使用高完成率的
    high_success_results.sort(key=lambda x: x.completion_rate, reverse=True)
    
    # 添加高完成率的计划作为种子
    for result in high_success_results[:min(num_seeds//2, len(high_success_results))]:
        if result.subtask_sequence not in seed_plans:  # 避免重复
            seed_plans.append(result.subtask_sequence)
            logger.debug(f"添加高完成率种子: episode_{result.episode}, completion={result.completion_rate:.1%}")

    # 生成一些变异种子
    if high_success_results:
        base_plan = high_success_results[0].subtask_sequence
        for i in range(min(num_seeds - len(seed_plans), 5)):
            # 简单变异：随机交换顺序
            mutated = base_plan.copy()
            if len(mutated) >= 2:
                idx1, idx2 = random.sample(range(len(mutated)), 2)
                mutated[idx1], mutated[idx2] = mutated[idx2], mutated[idx1]
            if mutated not in seed_plans:  # 避免重复
                seed_plans.append(mutated)

    # 如果没有足够的历史数据，生成一些基础计划
    if len(seed_plans) < num_seeds:
        if has_s:
            basic_plans = [
                ["s1", "s2", "s3", "s4", "s5", "s6"],  # 标准物品任务序列
                ["s1", "s2", "s3", "s5", "s6"],        # 不显式调整方向
                ["s2", "s3", "s4", "s5", "s6"],        # 假设已识别目标
            ]
        else:
            basic_plans = [
                ["f1", "f2", "f3", "f4", "f5"],  # 标准食物任务序列
                ["f1", "f2", "f3", "f4"],        # 简化的序列
                ["f1", "f3", "f4", "f5"],        # 跳过导航
                ["f2", "f3", "f4"],              # 当前最佳计划
            ]
        for plan in basic_plans:
            if plan not in seed_plans and len(seed_plans) < num_seeds:
                seed_plans.append(plan)

    logger.info(f"生成了 {len(seed_plans)} 个种子计划 (其中 {len(high_success_results)} 个来自高完成率episode)")
    return seed_plans


def run_qd_search(
    historical_results: List[HistoricalResult],
    output_dir: Path,
    iterations: int = 200,
    *,
    flavor: Optional[str] = None,
    genome_mode: str = "plan_ids",
    seed_templates_target: int = 6,
):
    """运行QD搜索（输入已加载的历史结果）"""

    # 1. 加载历史数据
    if not historical_results:
        logger.error("没有找到历史实验数据，请先运行 TDW 实验")
        return

    if genome_mode == "prompt_text":
        run_qd_search_prompt_text(
            historical_results=historical_results,
            output_dir=output_dir,
            iterations=iterations,
            flavor=(flavor or "food"),
            seed_templates_target=seed_templates_target,
        )
        return

    # 2. 创建评估器
    evaluator = TDWQualityEvaluator(historical_results)

    # 3. 生成种子计划
    seed_plans = generate_seed_plans(historical_results)

    # 4. 设置 MAP-Elites 参数（2D 行为空间）
    # behavior = (interactivity, planning)，都在 [0,1] 附近离散分箱
    behavior_bins = [10, 10]
    behavior_ranges = [
        (0.0, 1.0),  # interactivity
        (0.0, 1.0),  # planning
    ]

    # 5. 初始化 MAP-Elites
    map_elites = MapElites(
        behavior_bins=behavior_bins,
        behavior_ranges=behavior_ranges,
        rng_seed=42
    )

    # 6. 运行搜索
    logger.info(f"开始 QD 搜索: {iterations} 次迭代")
    map_elites.run(
        seed_plans=seed_plans,
        evaluator=evaluator.evaluate_plan,
        iterations=iterations,
        mutation_prob=0.8
    )

    # 7. 保存结果
    output_dir.mkdir(parents=True, exist_ok=True)

    # 保存 repertoire
    repertoire_path = output_dir / "qd_repertoire.json"
    map_elites.save(repertoire_path)
    logger.info(f"QD repertoire 已保存到: {repertoire_path}")

    # 分析结果
    best_individual = map_elites.best()
    if best_individual:
        if flavor:
            logger.info(f"🎯 QD 搜索完成 (flavor={flavor})!")
        else:
            logger.info("🎯 QD 搜索完成!")
        logger.info(f"最佳计划质量: {best_individual.quality:.3f}")
        logger.info(f"最佳计划序列: {best_individual.plan}")
        logger.info(f"行为特征: {best_individual.behavior}")
        logger.info(f"详细信息: {best_individual.info}")

        # 保存最佳结果
        best_result = {
            "quality": best_individual.quality,
            "plan": best_individual.plan,
            "behavior": list(best_individual.behavior),
            "info": best_individual.info,
            "baseline_stats": evaluator.baseline_stats,
        }

        best_path = output_dir / "best_qd_plan.json"
        best_path.write_text(json.dumps(best_result, ensure_ascii=False, indent=2), encoding="utf-8")
        logger.info(f"最佳计划已保存到: {best_path}")

    # 统计信息
    stats = {
        "total_repertoire_size": len(map_elites.repertoire),
        "behavior_bins": behavior_bins,
        "behavior_ranges": behavior_ranges,
        "iterations": iterations,
        "baseline_stats": evaluator.baseline_stats,
        "seed_plans_count": len(seed_plans),
    }

    stats_path = output_dir / "qd_stats.json"
    stats_path.write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    logger.info(f"QD 统计信息已保存到: {stats_path}")


def main():
    parser = argparse.ArgumentParser(description="QD 离线评估脚本")
    parser.add_argument(
        "--results-dir",
        type=str,
        default="results_pf_merged_pf",
        help="历史实验结果目录"
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default="experiments/qd_results",
        help="QD 搜索结果输出目录"
    )
    parser.add_argument(
        "--iterations",
        type=int,
        default=200,
        help="QD 搜索迭代次数"
    )
    parser.add_argument(
        "--split-by-flavor",
        action="store_true",
        help="按 task_flavor(food/stuff) 分别训练并输出到 output_dir/<flavor>/"
    )
    parser.add_argument(
        "--genome-mode",
        type=str,
        default="plan_ids",
        choices=["plan_ids", "prompt_text"],
        help="演化个体类型: plan_ids(默认) 或 prompt_text(导师路线B)"
    )
    parser.add_argument(
        "--seed-templates",
        type=int,
        default=6,
        help="prompt_text 路线下的初始种子提示模板数量（routes B 的种群大小）"
    )

    args = parser.parse_args()

    results_dir = Path(args.results_dir)
    output_dir = Path(args.output_dir)

    if not results_dir.exists():
        logger.error(f"结果目录不存在: {results_dir}")
        return

    logger.info("🚀 开始 QD 离线评估")
    logger.info(f"历史数据目录: {results_dir}")
    logger.info(f"输出目录: {output_dir}")
    logger.info(f"迭代次数: {args.iterations}")
    logger.info(f"基因类型: {args.genome_mode}")

    all_results = load_historical_results(results_dir)
    if not all_results:
        logger.error("没有找到历史实验数据，请先运行 TDW 实验")
        return

    if args.split_by_flavor:
        for flv in ("food", "stuff"):
            subset = [r for r in all_results if r.task_flavor == flv]
            if not subset:
                logger.warning(f"⚠️ 跳过 flavor={flv}: 没有对应的历史数据")
                continue
            logger.info(f"🧬 开始按 flavor 训练: {flv} (n={len(subset)})")
            run_qd_search(
                subset,
                output_dir / flv,
                args.iterations,
                flavor=flv,
                genome_mode=args.genome_mode,
                seed_templates_target=args.seed_templates,
            )
    else:
        run_qd_search(
            all_results,
            output_dir,
            args.iterations,
            genome_mode=args.genome_mode,
            seed_templates_target=args.seed_templates,
        )

    logger.info("✅ QD 离线评估完成")


if __name__ == "__main__":
    main()
