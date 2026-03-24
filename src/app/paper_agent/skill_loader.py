from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)

_FM_RE = re.compile(r"^---\s*\r?\n(.*?)\r?\n---\s*\r?\n", re.DOTALL)


@dataclass(frozen=True)
class LoadedSkill:
    skill_id: str
    title: str
    description: str
    body: str


def _split_frontmatter(raw: str) -> tuple[dict[str, str], str]:
    s = raw.lstrip("\ufeff")
    m = _FM_RE.match(s)
    if not m:
        return {}, s.strip()
    fm_block = m.group(1)
    body = s[m.end() :].strip()
    meta: dict[str, str] = {}
    for line in fm_block.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if ":" in line:
            k, _, v = line.partition(":")
            meta[k.strip()] = v.strip().strip('"').strip("'")
    return meta, body


class PaperSkillLoader:
    """从 `paper_agent/skills/<id>/SKILL.md` 加载技能说明（渐进披露）。"""

    def __init__(self, skills_dir: Path | None = None) -> None:
        base = Path(__file__).resolve().parent
        self._dir = skills_dir or (base / "skills")
        self._by_id: dict[str, LoadedSkill] = {}
        self._load()

    def _load(self) -> None:
        if not self._dir.is_dir():
            logger.debug("Paper skills dir missing: %s", self._dir)
            return
        for sub in sorted(self._dir.iterdir()):
            if not sub.is_dir():
                continue
            fp = sub / "SKILL.md"
            if not fp.is_file():
                continue
            text = fp.read_text(encoding="utf-8")
            meta, body = _split_frontmatter(text)
            sid = meta.get("id") or sub.name
            title = meta.get("name") or meta.get("title") or sub.name
            desc = meta.get("description") or ""
            if not desc and body:
                first_para = body.split("\n\n", 1)[0].replace("\n", " ").strip()
                desc = first_para[:220] + ("…" if len(first_para) > 220 else "")
            self._by_id[sid] = LoadedSkill(
                skill_id=sid, title=title, description=desc, body=body.strip()
            )

    def format_catalog(self) -> str:
        if not self._by_id:
            return "(暂无技能文档)"
        lines = ["可用技能（需要细节时请调用 load_skill）：", ""]
        for sk in sorted(self._by_id.values(), key=lambda x: x.skill_id):
            lines.append(f"- **{sk.skill_id}**: {sk.title} — {sk.description}")
        return "\n".join(lines)

    def get_body(self, skill_id: str) -> str | None:
        key = skill_id.strip()
        sk = self._by_id.get(key)
        if sk is not None:
            return sk.body
        for sid, loaded in self._by_id.items():
            if sid.lower() == key.lower():
                return loaded.body
        return None

    def list_ids(self) -> list[str]:
        return sorted(self._by_id.keys())
