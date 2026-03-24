import re

import arxiv


def normalize_arxiv_source_id(raw: str) -> str:
    """
    新格式 arXiv ID 去掉版本后缀，避免同一论文因 v1/v2 被重复导入。
    旧格式（如 hep-th/9901001）原样返回。
    """
    s = (raw or "").strip()
    if not s:
        return s
    m = re.match(r"^(\d{4}\.\d{4,5})v\d+$", s, re.IGNORECASE)
    if m:
        return m.group(1)
    return s


def parse_arxiv_id(value: str) -> str:
    value = value.strip()
    value = re.sub(r"^arxiv:\s*", "", value, flags=re.IGNORECASE)
    if value.startswith("http"):
        # 支持新 ID（如 2401.12345v2）与旧式 category/id（如 hep-th/9901001）
        match = re.search(
            r"arxiv\.org/(?:abs|pdf)/(.+?)(?:\.pdf)?(?:$|[?#])",
            value,
            flags=re.IGNORECASE,
        )
        if match:
            raw = match.group(1).strip().rstrip("/")
            if raw.lower().endswith(".pdf"):
                raw = raw[:-4]
            return raw
    value = value.rstrip("/")
    if value.lower().endswith(".pdf"):
        value = value[:-4]
    return value


def fetch_arxiv_metadata(arxiv_id_or_url: str) -> dict[str, str]:
    arxiv_id = parse_arxiv_id(arxiv_id_or_url)
    if not arxiv_id:
        raise ValueError("Invalid arXiv ID or URL")

    client = arxiv.Client(page_size=1, delay_seconds=0.5, num_retries=3)
    search = arxiv.Search(id_list=[arxiv_id], max_results=1)
    try:
        result = next(client.results(search), None)
    except Exception as exc:
        raise ValueError(f"Failed to fetch arXiv metadata: {exc}") from exc

    if not result:
        raise ValueError("arXiv paper not found")

    short_id = result.get_short_id()
    if not short_id:
        raise ValueError("arXiv metadata missing source ID")

    source_id = normalize_arxiv_source_id(short_id)
    pdf_url = result.pdf_url or f"https://arxiv.org/pdf/{short_id}.pdf"
    categories = list(result.categories or [])
    primary_category = result.primary_category or ""
    tag_values: list[str] = []
    if primary_category:
        tag_values.append(f"primary:{primary_category}")
    if categories:
        tag_values.extend(categories)
    tags = ", ".join(dict.fromkeys(tag_values))
    title = " ".join((result.title or "").split())
    if len(title) > 500:
        title = title[:497].rstrip() + "..."
    return {
        "title": title,
        "authors": ", ".join([a.name for a in result.authors]),
        "abstract": (result.summary or "").strip(),
        "source": "arxiv",
        "source_id": source_id,
        "pdf_url": pdf_url,
        "tags": tags,
    }
