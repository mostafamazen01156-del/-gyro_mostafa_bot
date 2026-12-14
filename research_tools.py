"""Lightweight public-web research using DuckDuckGo HTML results."""
import requests
from bs4 import BeautifulSoup
from urllib.parse import quote

def search_web(query, limit=6):
    if not query or len(query)>500:
        raise ValueError("اكتب عبارة بحث واضحة (حتى 500 حرف).")
    url="https://html.duckduckgo.com/html/?q="+quote(query)
    headers={"User-Agent":"Mozilla/5.0 (compatible; MOSTAFA-AI/1.0)"}
    r=requests.get(url, headers=headers, timeout=(8,18))
    r.raise_for_status()
    soup=BeautifulSoup(r.text,"html.parser")
    results=[]
    for item in soup.select(".result"):
        a=item.select_one(".result__a")
        snippet=item.select_one(".result__snippet")
        if not a: continue
        results.append({"title":a.get_text(" ",strip=True),"url":a.get("href",""),
                        "snippet":snippet.get_text(" ",strip=True) if snippet else ""})
        if len(results)>=max(1,min(int(limit),8)): break
    if not results:
        raise RuntimeError("محرك البحث لم يرجّع نتائج. جرّب صياغة تانية.")
    return results
