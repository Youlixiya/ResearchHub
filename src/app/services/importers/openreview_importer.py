import httpx

OPENREVIEW_API = "https://api2.openreview.net/notes"


async def fetch_openreview_papers(venue: str, year: int) -> list[dict[str, str]]:
    venue_key = f"{venue.upper()}.cc/{year}/Conference"
    params = {"content.venueid": venue_key, "limit": 50}
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(OPENREVIEW_API, params=params)
        resp.raise_for_status()
        data = resp.json()
    notes = data.get("notes", [])
    items: list[dict[str, str]] = []
    for n in notes:
        content = n.get("content", {})
        title = content.get("title", {}).get("value", "") if isinstance(content.get("title"), dict) else content.get("title", "")
        abstract = content.get("abstract", {}).get("value", "") if isinstance(content.get("abstract"), dict) else content.get("abstract", "")
        authors = content.get("authors", {}).get("value", []) if isinstance(content.get("authors"), dict) else content.get("authors", [])
        forum_id = n.get("forum", "")
        pdf_url = f"https://openreview.net/pdf?id={forum_id}" if forum_id else ""
        items.append(
            {
                "title": title or "Untitled",
                "authors": ", ".join(authors) if isinstance(authors, list) else str(authors),
                "abstract": abstract or "",
                "source": "openreview",
                "source_id": forum_id,
                "pdf_url": pdf_url,
            }
        )
    return items
