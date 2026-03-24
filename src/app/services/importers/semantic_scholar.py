import httpx

BASE_URL = "https://api.semanticscholar.org/graph/v1/paper/search"


async def search_semantic_scholar(query: str, limit: int = 20) -> list[dict[str, str]]:
    params = {
        "query": query,
        "limit": limit,
        "fields": "title,abstract,authors,venue,year,externalIds,url,openAccessPdf",
    }
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(BASE_URL, params=params)
        resp.raise_for_status()
        data = resp.json()
    results: list[dict[str, str]] = []
    for item in data.get("data", []):
        authors = ", ".join([a.get("name", "") for a in item.get("authors", [])])
        pdf = (item.get("openAccessPdf") or {}).get("url", "")
        results.append(
            {
                "title": item.get("title", ""),
                "authors": authors,
                "abstract": item.get("abstract", "") or "",
                "source": "semantic_scholar",
                "source_id": str(item.get("paperId", "")),
                "pdf_url": pdf,
            }
        )
    return results
