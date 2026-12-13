"""Optional Tavily-backed web retrieval; disabled unless an API key is configured."""
import asyncio
import json
import os
from urllib.request import Request, urlopen


def _search_sync(query: str, api_key: str) -> list[dict]:
    payload = json.dumps({
        "api_key": api_key,
        "query": query[:1000],
        "search_depth": "advanced",
        "max_results": 5,
        "include_answer": False,
        "include_raw_content": False,
    }).encode("utf-8")
    request = Request(
        "https://api.tavily.com/search",
        data=payload,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=12) as response:
        data = json.loads(response.read(1_000_000).decode("utf-8"))
    results = []
    for item in data.get("results", [])[:5]:
        title = str(item.get("title", ""))[:300]
        url = str(item.get("url", ""))[:1000]
        content = str(item.get("content", ""))[:1600]
        if title and url and content:
            results.append({"title": title, "url": url, "content": content})
    return results


async def search_web(query: str) -> list[dict]:
    key = os.getenv("TAVILY_API_KEY", "").strip()
    if not key or not query.strip():
        return []
    try:
        return await asyncio.wait_for(asyncio.to_thread(_search_sync, query, key), timeout=15)
    except Exception:
        return []
