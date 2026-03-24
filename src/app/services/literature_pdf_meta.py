"""从 PDF 字节流推断文献标题、作者、摘要（启发式，无 LLM）。"""

from __future__ import annotations

import re
from pathlib import PurePath

import fitz

# 元数据中常见无效占位
_JUNK_TITLES = frozenset(
    {
        "",
        "untitled",
        "no title",
        "microsoft word",
        "title",
    }
)


def _clean_meta(s: str | None) -> str:
    if not s:
        return ""
    t = " ".join(str(s).split())
    if len(t) > 2 and t.startswith("\xfe\xff"):
        t = t[2:].strip()
    return t.strip()


def _title_from_filename(filename: str) -> str:
    stem = PurePath(filename or "document").stem
    stem = stem.replace("_", " ").replace("-", " ").strip()
    return stem[:500] if stem else "Imported PDF"


def _extract_abstract_block(text: str) -> str:
    if not text:
        return ""
    lower = text.lower()
    key = "abstract"
    idx = lower.find(key)
    if idx < 0:
        return ""
    after = text[idx + len(key) :].lstrip(" \t:\n.-—")
    low = after.lower()
    stops = (
        "\nintroduction",
        "\n1 introduction",
        "\n1. introduction",
        "\nkeywords",
        "\nkey words",
        "\nindex terms",
        "\n1.",
        "\narxiv:",
        "\nccsl",
    )
    end = min(len(after), 12000)
    for s in stops:
        p = low.find(s, 20)
        if p != -1:
            end = min(end, p)
    chunk = after[:end]
    return " ".join(chunk.split())[:15000]


def _guess_authors_from_lines(lines: list[str]) -> str:
    """在标题后的若干行中寻找像作者行的内容。"""
    for line in lines[1:6]:
        s = line.strip()
        if len(s) < 3 or len(s) > 800:
            continue
        if "@" in s and ".edu" in s.lower():
            continue
        if re.match(r"^(figure|table|page)\s*\d", s, re.I):
            continue
        if "," in s or " and " in s.lower() or "·" in s:
            return s[:2000]
        if re.search(r"\b(University|Institute|College|Laboratory|Dept\.)\b", s, re.I):
            break
    return ""


def infer_literature_from_pdf(pdf_bytes: bytes, filename: str = "") -> tuple[str, str, str]:
    """
    返回 (title, authors, abstract)。
    authors 至少为占位符「—」以满足数据库非空约束。
    """
    if not pdf_bytes.startswith(b"%PDF"):
        raise ValueError("不是有效的 PDF 文件")

    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    try:
        meta = doc.metadata or {}
        m_title = _clean_meta(meta.get("title"))
        m_author = _clean_meta(meta.get("author"))

        if m_title and m_title.lower() in _JUNK_TITLES:
            m_title = ""
        if m_title and len(m_title) > 500:
            m_title = m_title[:497].rstrip() + "..."

        early_parts: list[str] = []
        for i in range(min(4, doc.page_count)):
            early_parts.append(doc[i].get_text("text") or "")
        early = "\n".join(early_parts)
        lines = [ln.strip() for ln in early.splitlines() if ln.strip()]

        title = m_title
        if not title and lines:
            for cand in lines[:8]:
                if len(cand) < 8:
                    continue
                if re.match(r"^(arxiv:|doi:|https?://|vol\.|no\.|issn|isbn)", cand, re.I):
                    continue
                if re.fullmatch(r"\d+", cand):
                    continue
                title = " ".join(cand.split())[:500]
                break
        if not title:
            title = _title_from_filename(filename)[:500]

        authors = m_author if m_author else _guess_authors_from_lines(lines)
        if not authors:
            authors = "—"

        abstract = _extract_abstract_block(early)
        if meta.get("subject"):
            subj = _clean_meta(meta.get("subject"))
            if len(subj) > 40 and not abstract:
                abstract = subj[:15000]

        return title, authors[:2000], abstract
    finally:
        doc.close()
