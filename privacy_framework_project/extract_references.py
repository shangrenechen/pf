#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Extract reference sections from a list of PDFs and merge into a single .tex file.

Output:
- references_merged_raw.tex : raw extracted reference text per source (verbatim blocks)
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import List, Tuple


PDF_PATHS: List[str] = [
    r"C:\Users\X\Desktop\论文研究\ACM MM\3746027.3754880.pdf",
    r"C:\Users\X\Desktop\论文研究\ACM MM\2508.08930v1.pdf",
    r"C:\Users\X\Desktop\论文研究\ACM MM\2504.12330v1.pdf",
    r"C:\Users\X\Desktop\论文研究\ACM MM\2501.15953v1.pdf",
    r"C:\Users\X\Desktop\论文研究\ACM MM\2405.07784v1.pdf",
    r"C:\Users\X\Desktop\论文研究\许鹏飞已看论文\任务规划\Agent任务规划\2601.04748v2.pdf",
    r"C:\Users\X\Desktop\论文研究\许鹏飞已看论文\任务规划\Agent任务规划\arXiv-Fan Wei-2025-DeepPlanner Scaling Planning Capability for Deep Research Agents via Advantage Shaping.pdf",
    r"C:\Users\X\Desktop\论文研究\许鹏飞已看论文\任务规划\Agent任务规划\arXiv-Ling_Shaobin_et_al-2025-ELHPlan_Efficient_Long-Horizon_Task_Planning_for_Multi-Agent_Collaboration.pdf.pdf",
    r"C:\Users\X\Desktop\论文研究\许鹏飞已看论文\任务规划\Agent任务规划\arXiv-Tan_Weihao_et_al-2025-StarDojo_Benchmarking_Open-Ended_Behaviors_of_Agentic_MLLMs.pdf.pdf",
    r"C:\Users\X\Desktop\论文研究\许鹏飞已看论文\任务规划\Agent任务规划\ICLR-Zhang Hongxin-2024-Building Cooperative Embodied Agents Modularly with Large Language Models.pdf",
    r"C:\Users\X\Desktop\论文研究\许鹏飞已看论文\任务规划\Agent任务规划\ICML-12895_Hierarchical_Planning_fo.pdf",
    r"C:\Users\X\Desktop\论文研究\许鹏飞已看论文\任务规划\Agent任务规划\ICLR-Yao Shunyu-2023-ReAct Synergizing Reasoning and Acting in Language Models.pdf",
    r"C:\Users\X\Desktop\论文研究\许鹏飞已看论文\任务规划\Agent任务规划\ICML-14660_HyperTree_Planning_Enhan.pdf",
    r"C:\Users\X\Desktop\论文研究\许鹏飞已看论文\任务规划\Agent任务规划\ICML-Erdogan_Lutfi_Eren_et_al-2025-PLAN-AND-ACT_Improving_Planning_of_Agents_for_Long-Horizon_Tasks.pdf.pdf",
    r"C:\Users\X\Desktop\论文研究\许鹏飞已看论文\任务规划\Agent任务规划\IROS-Kannan Shyam Sundar-2023-SMART-LLM Smart Multi-Agent Robot Task Planning using Large Language Models.pdf",
    r"C:\Users\X\Desktop\论文研究\许鹏飞已看论文\任务规划\Agent任务规划\NeurIPS-Shen Yongliang-2024-TaskBench Benchmarking Large Language Models for Task Automation.pdf",
    r"C:\Users\X\Desktop\论文研究\许鹏飞已看论文\任务规划\Agent任务规划\NeurIPS-Yao Shunyu-2023-Tree of Thoughts Deliberate Problem Solving with Large Language Models.pdf",
]


def _load_pdf_reader():
    for name in ("pypdf", "PyPDF2"):
        try:
            mod = __import__(name)
            return mod
        except Exception:
            continue
    return None


def extract_text(path: Path) -> str:
    mod = _load_pdf_reader()
    if mod is None:
        return ""

    PdfReader = getattr(mod, "PdfReader", None)
    if PdfReader is None:
        return ""

    try:
        reader = PdfReader(str(path))
        out: List[str] = []
        for pg in reader.pages:
            try:
                t = pg.extract_text() or ""
            except Exception:
                t = ""
            if t:
                out.append(t)
        return "\n".join(out)
    except Exception:
        return ""


def find_references(txt: str) -> str:
    if not txt:
        return ""
    t = txt.replace("\r", "\n")

    # last occurrence wins
    m = None
    for pat in (r"\n\s*References\s*\n", r"\n\s*REFERENCES\s*\n", r"\n\s*Bibliography\s*\n", r"\n\s*参考文献\s*\n"):
        for mm in re.finditer(pat, t):
            m = mm
    if not m:
        return ""

    tail = t[m.end():].strip()
    if not tail:
        return ""

    # cut at common appendix markers (best-effort)
    cut = len(tail)
    for pat in (r"\n\s*Appendix\s*\n", r"\n\s*ACKNOWLEDG", r"\n\s*Supplement", r"\n\s*附录\s*\n"):
        mm = re.search(pat, tail, flags=re.IGNORECASE)
        if mm:
            cut = min(cut, mm.start())
    tail = tail[:cut].strip()
    return tail


def escape_for_verbatim_block(s: str) -> str:
    # verbatim doesn't need escaping; keep only safe replacement for backslash to avoid odd encoding issues
    return s


def main() -> int:
    root = Path(__file__).resolve().parent
    out_path = root / "references_merged_raw.tex"

    merged_lines: List[str] = []
    merged_lines.append("% Auto-extracted references (raw).")
    merged_lines.append("% Each SOURCE section is a verbatim dump of its References.")

    missing: List[str] = []
    for p in PDF_PATHS:
        path = Path(p)
        merged_lines.append("")
        merged_lines.append("% ============================================================")
        merged_lines.append(f"% SOURCE: {path}")
        merged_lines.append("% ============================================================")
        if not path.exists():
            missing.append(f"{path} (missing file)")
            merged_lines.append(r"\begin{verbatim}")
            merged_lines.append("[FILE NOT FOUND]")
            merged_lines.append(r"\end{verbatim}")
            continue

        txt = extract_text(path)
        refs = find_references(txt)
        if not refs:
            missing.append(f"{path} (no refs found / extraction failed)")
            merged_lines.append(r"\begin{verbatim}")
            merged_lines.append("[NO REFERENCES SECTION FOUND OR TEXT EXTRACTION FAILED]")
            merged_lines.append(r"\end{verbatim}")
            continue

        merged_lines.append(r"\begin{verbatim}")
        merged_lines.append(escape_for_verbatim_block(refs))
        merged_lines.append(r"\end{verbatim}")

    out_path.write_text("\n".join(merged_lines) + "\n", encoding="utf-8")
    print(f"wrote: {out_path}")
    print(f"missing_or_failed: {len(missing)}")
    for x in missing[:20]:
        print(" -", x)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

