#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Merge & deduplicate references extracted from PDFs.

Inputs:
- references_merged_raw.tex (produced by extract_references.py)

Outputs:
- references_merged_dedup.tex  (ACM-like thebibliography list)
- references_merged.bib        (best-effort BibTeX; falls back to @misc with note)
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple


ROOT = Path(__file__).resolve().parent
RAW_PATH = ROOT / "references_merged_raw.tex"
OUT_TEX = ROOT / "references_merged_dedup.tex"
OUT_BIB = ROOT / "references_merged.bib"


@dataclass(frozen=True)
class RefItem:
    source: str
    raw: str  # single-line normalized spacing but original punctuation kept


def _normalize_for_dedup(s: str) -> str:
    t = s.lower()
    t = re.sub(r"\s+", " ", t)
    # drop leading numeric markers like [12]
    t = re.sub(r"^\[\s*\d+\s*\]\s*", "", t)
    # normalize common punctuation
    t = t.replace("–", "-").replace("—", "-")
    # remove punctuation for matching
    t2 = re.sub(r"[^\w\s]", "", t)
    t2 = re.sub(r"\s+", " ", t2).strip()
    return t2


def _make_key(s: str) -> str:
    # Try: first author last name + year + short hash
    # crude year detection
    year = "0000"
    m = re.search(r"\b(19|20)\d{2}\b", s)
    if m:
        year = m.group(0)

    # crude surname detection: take first token before comma or space
    body = re.sub(r"^\[\s*\d+\s*\]\s*", "", s).strip()
    surname = "ref"
    if body:
        # e.g., "Tom Brown, Benjamin Mann, ..." -> Brown
        first = body.split(",")[0].strip()
        parts = re.split(r"\s+", first)
        if parts:
            surname = re.sub(r"[^A-Za-z0-9]+", "", parts[-1]) or "ref"

    h = hashlib.md5(body.encode("utf-8")).hexdigest()[:6]
    return f"{surname}{year}{h}"


def _extract_sources_and_verbatim(raw_text: str) -> List[Tuple[str, str]]:
    """
    Return list of (source_path, verbatim_content).
    """
    # Split by SOURCE markers
    chunks: List[Tuple[str, str]] = []
    # find all SOURCE headers
    pattern = re.compile(r"^% SOURCE:\s*(.+?)\s*$", re.MULTILINE)
    matches = list(pattern.finditer(raw_text))
    for i, m in enumerate(matches):
        source = m.group(1).strip()
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(raw_text)
        seg = raw_text[start:end]
        # pull first verbatim block after header
        vm = re.search(r"\\begin\{verbatim\}(.*?)\\end\{verbatim\}", seg, flags=re.DOTALL)
        verb = (vm.group(1) if vm else "").strip()
        chunks.append((source, verb))
    return chunks


def _parse_numbered_refs(verbatim_block: str) -> List[str]:
    """
    Parse references that start with [n] and may wrap across lines.
    """
    lines = [ln.strip() for ln in verbatim_block.splitlines()]
    refs: List[str] = []
    cur: List[str] = []

    def flush():
        nonlocal cur
        if cur:
            s = " ".join(cur)
            s = re.sub(r"\s+", " ", s).strip()
            if s:
                refs.append(s)
        cur = []

    for ln in lines:
        if re.match(r"^\[\s*\d+\s*\]", ln):
            flush()
            cur.append(ln)
        else:
            if not ln:
                continue
            # continuation
            cur.append(ln)
    flush()
    return refs


def _to_acm_bibitem_text(ref_line: str) -> str:
    """
    Best-effort cleanup: remove leading [n].
    Keep as plain text inside \\bibitem.
    """
    t = re.sub(r"^\[\s*\d+\s*\]\s*", "", ref_line).strip()
    # fix spacing artifacts
    t = re.sub(r"\s+", " ", t)
    # fix PDF line-break hyphenation: "Sünder- hauf" -> "Sünderhauf"
    t = re.sub(r"([A-Za-z])-\s+([a-z])", r"\1\2", t)
    t = re.sub(r"([A-Za-z])-\s+([A-Z])", r"\1\2", t)
    return t


def _to_bibtex(ref_line: str, key: str) -> str:
    """
    Best-effort BibTeX. We don't reliably have structured fields,
    so default to @misc with a note field.
    """
    body = _to_acm_bibitem_text(ref_line)
    # arXiv
    arxiv = None
    m = re.search(r"arXiv\s*(preprint\s*)?(arXiv:)?\s*(\d{4}\.\d{4,5})", body, flags=re.IGNORECASE)
    if m:
        arxiv = m.group(3)
    year = None
    m2 = re.search(r"\b(19|20)\d{2}\b", body)
    if m2:
        year = m2.group(0)

    if arxiv:
        return (
            f"@misc{{{key},\n"
            f"  title        = {{{body}}},\n"
            f"  howpublished = {{arXiv:{arxiv}}},\n"
            + (f"  year         = {{{year}}},\n" if year else "")
            + "}\n"
        )

    return (
        f"@misc{{{key},\n"
        f"  note = {{{body}}},\n"
        + (f"  year = {{{year}}},\n" if year else "")
        + "}\n"
    )


def main() -> int:
    if not RAW_PATH.exists():
        raise SystemExit(f"missing input: {RAW_PATH}")

    raw_text = RAW_PATH.read_text(encoding="utf-8", errors="ignore")
    sources = _extract_sources_and_verbatim(raw_text)
    items: List[RefItem] = []

    for src, verb in sources:
        if not verb or "NO REFERENCES" in verb or "FILE NOT FOUND" in verb:
            continue
        for r in _parse_numbered_refs(verb):
            items.append(RefItem(source=src, raw=r))

    # dedup
    seen: Dict[str, RefItem] = {}
    order: List[str] = []
    for it in items:
        k = _normalize_for_dedup(it.raw)
        if not k:
            continue
        if k not in seen:
            seen[k] = it
            order.append(k)

    dedup_items = [seen[k] for k in order]

    # write ACM-like tex
    tex_lines: List[str] = []
    tex_lines.append("% Merged & deduplicated references (ACM-like).")
    tex_lines.append("% Generated from references_merged_raw.tex")
    tex_lines.append(r"\begin{thebibliography}{999}")
    tex_lines.append("")
    for it in dedup_items:
        body = _to_acm_bibitem_text(it.raw)
        key = _make_key(it.raw)
        tex_lines.append(rf"\bibitem{{{key}}} {body}")
        tex_lines.append("")
    tex_lines.append(r"\end{thebibliography}")
    OUT_TEX.write_text("\n".join(tex_lines).strip() + "\n", encoding="utf-8")

    # write bib
    bib_lines: List[str] = []
    bib_lines.append("% Merged & deduplicated BibTeX (best-effort).")
    bib_lines.append("% Many entries are stored as @misc with note/title.")
    bib_lines.append("% Generated from references_merged_raw.tex")
    bib_lines.append("")
    used_keys = set()
    for it in dedup_items:
        key = _make_key(it.raw)
        if key in used_keys:
            # avoid collisions
            h = hashlib.md5(it.raw.encode("utf-8")).hexdigest()[:8]
            key = f"{key}{h}"
        used_keys.add(key)
        bib_lines.append(_to_bibtex(it.raw, key).rstrip())
        bib_lines.append("")
    OUT_BIB.write_text("\n".join(bib_lines).strip() + "\n", encoding="utf-8")

    print("wrote:", OUT_TEX)
    print("wrote:", OUT_BIB)
    print("raw_items:", len(items))
    print("dedup_items:", len(dedup_items))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

