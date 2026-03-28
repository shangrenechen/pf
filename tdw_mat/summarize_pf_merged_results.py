from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class EpisodeResult:
    episode: int
    finish: int
    total: int
    completion_rate: float
    steps: int
    tokens: int

    @property
    def success_pct(self) -> float:
        return self.completion_rate * 100.0


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def load_results(root: Path) -> dict[int, EpisodeResult]:
    results: dict[int, EpisodeResult] = {}
    for p in root.glob("*/result_episode.json"):
        try:
            episode = int(p.parent.name)
        except ValueError:
            continue
        data = _read_json(p)
        results[episode] = EpisodeResult(
            episode=episode,
            finish=int(data["finish"]),
            total=int(data["total"]),
            completion_rate=float(data["completion_rate"]),
            steps=int(data["steps"]),
            tokens=int(data["tokens"]),
        )
    return dict(sorted(results.items(), key=lambda kv: kv[0]))


def _fmt_int(n: int | None) -> str:
    return "-" if n is None else f"{n}"


def _fmt_pct(x: float | None, decimals: int = 0) -> str:
    if x is None:
        return "-"
    return f"{x:.{decimals}f}%"


def _fmt_delta_pct(a: float | None, b: float | None, decimals: int = 0) -> str:
    if a is None or b is None:
        return "-"
    d = b - a
    sign = "+" if d >= 0 else ""
    return f"{sign}{d:.{decimals}f}%"


def _fmt_delta_int(a: int | None, b: int | None) -> str:
    if a is None or b is None:
        return "-"
    d = b - a
    sign = "+" if d >= 0 else ""
    return f"{sign}{d}"


def _mean(xs: list[float]) -> float | None:
    return (sum(xs) / len(xs)) if xs else None


def _mean_int(xs: list[int]) -> float | None:
    return (sum(xs) / len(xs)) if xs else None


def build_markdown(
    left_name: str,
    left: dict[int, EpisodeResult],
    right_name: str,
    right: dict[int, EpisodeResult],
) -> str:
    all_eps = sorted(set(left.keys()) | set(right.keys()))

    lines: list[str] = []
    lines.append("# PF merged 实验结果对比汇总\n")
    lines.append(f"- A: `{left_name}`")
    lines.append(f"- B: `{right_name}`")
    lines.append("")
    lines.append("## Episode 级别对比\n")
    lines.append(
        "| Episode | 成功率(A) | 成功率(B) | 提升(Β-A) | 步数(A) | 步数(B) | Δ步数(Β-A) | Token(A) | Token(B) | ΔToken(Β-A) |"
    )
    lines.append("|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")

    for ep in all_eps:
        l = left.get(ep)
        r = right.get(ep)
        lines.append(
            "| "
            + " | ".join(
                [
                    f"{ep}",
                    _fmt_pct(l.success_pct if l else None, 0),
                    _fmt_pct(r.success_pct if r else None, 0),
                    _fmt_delta_pct(l.success_pct if l else None, r.success_pct if r else None, 0),
                    _fmt_int(l.steps if l else None),
                    _fmt_int(r.steps if r else None),
                    _fmt_delta_int(l.steps if l else None, r.steps if r else None),
                    _fmt_int(l.tokens if l else None),
                    _fmt_int(r.tokens if r else None),
                    _fmt_delta_int(l.tokens if l else None, r.tokens if r else None),
                ]
            )
            + " |"
        )

    lines.append("")
    lines.append("## 汇总（对可用 episode 取均值）\n")
    l_succ = [v.success_pct for v in left.values()]
    r_succ = [v.success_pct for v in right.values()]
    l_steps = [v.steps for v in left.values()]
    r_steps = [v.steps for v in right.values()]
    l_tokens = [v.tokens for v in left.values()]
    r_tokens = [v.tokens for v in right.values()]

    avg_l_succ = _mean(l_succ)
    avg_r_succ = _mean(r_succ)
    avg_l_steps = _mean_int(l_steps)
    avg_r_steps = _mean_int(r_steps)
    avg_l_tokens = _mean_int(l_tokens)
    avg_r_tokens = _mean_int(r_tokens)

    lines.append("| 指标 | A | B | Δ(Β-A) |")
    lines.append("|---|---:|---:|---:|")
    lines.append(
        f"| 成功率 | {_fmt_pct(avg_l_succ, 1)} | {_fmt_pct(avg_r_succ, 1)} | {_fmt_delta_pct(avg_l_succ, avg_r_succ, 1)} |"
    )
    lines.append(
        f"| 步数 | {('-' if avg_l_steps is None else f'{avg_l_steps:.1f}')} | {('-' if avg_r_steps is None else f'{avg_r_steps:.1f}')} | {('-' if avg_l_steps is None or avg_r_steps is None else f'{(avg_r_steps-avg_l_steps):+.1f}')} |"
    )
    lines.append(
        f"| Token | {('-' if avg_l_tokens is None else f'{avg_l_tokens:.1f}')} | {('-' if avg_r_tokens is None else f'{avg_r_tokens:.1f}')} | {('-' if avg_l_tokens is None or avg_r_tokens is None else f'{(avg_r_tokens-avg_l_tokens):+.1f}')} |"
    )

    lines.append("")
    lines.append("## 说明\n")
    lines.append(
        "- 数据源：每个结果目录下 `*/result_episode.json` 的 `completion_rate` / `steps` / `tokens` 字段。"
    )
    lines.append(
        "- 若某个 episode 只在单侧目录存在，则另一侧显示为 `-`。"
    )
    lines.append(
        "- 当前结果文件未包含任务类型/场景等元信息，因此表格按 `Episode` 维度对齐汇总。"
    )
    lines.append("")

    return "\n".join(lines)


def main() -> None:
    base = Path(__file__).resolve().parent
    left_dir = base / "results_pf_merged_pf"
    right_dir = base / "results_pf_merged_qd_pf"
    left = load_results(left_dir)
    right = load_results(right_dir)

    md = build_markdown(
        left_name=str(left_dir.name),
        left=left,
        right_name=str(right_dir.name),
        right=right,
    )

    out_path = base / "PF_MERGED_RESULTS_COMPARISON.md"
    out_path.write_text(md, encoding="utf-8")
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()

