from bs4 import BeautifulSoup
import httpx

CVF_BASE = "https://openaccess.thecvf.com"


async def fetch_cvf_papers(conference: str, year: int) -> list[dict[str, str]]:
    conf = conference.upper()
    url = f"{CVF_BASE}/{conf}{year}"
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(url)
        resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    items: list[dict[str, str]] = []
    for dt in soup.find_all("dt"):
        link = dt.find("a")
        if not link:
            continue
        title = link.text.strip()
        href = link.get("href", "")
        if "paper" not in href:
            continue
        items.append(
            {
                "title": title,
                "authors": "",
                "abstract": "",
                "source": "cvf",
                "source_id": f"{conf}{year}",
                "pdf_url": f"{CVF_BASE}/{href.lstrip('/')}",
            }
        )
        if len(items) >= 100:
            break
    return items
