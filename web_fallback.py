import json
import re
import urllib.parse
import urllib.request
from typing import Any

try:
    from ddgs import DDGS

    HAS_DDGS = True
except ImportError:
    DDGS = None
    HAS_DDGS = False

USER_AGENT = "CodeAlpha-FAQChatbot/3.0 (Local Educational Assistant)"

WIKI_PREFIX_RE = re.compile(
    r"^(?:what\s+is|what\s+are|who\s+is|who\s+was|where\s+is|when\s+was|define|explain|tell\s+me\s+about|meaning\s+of)\s+(?:a\s+|an\s+|the\s+)?",
    re.I,
)


def _http_get_json(url: str, timeout: float = 4.0) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="ignore"))


def fetch_wikipedia_summary(query: str) -> dict | None:
    """Looks up a clean factual summary from Wikipedia using Opensearch + REST Summary API."""
    topic = WIKI_PREFIX_RE.sub("", query.strip()).strip(" ?!.,\"'")
    if len(topic) < 2 or len(topic.split()) > 8:
        return None

    try:
        search_url = (
            "https://en.wikipedia.org/w/api.php?"
            + urllib.parse.urlencode(
                {
                    "action": "opensearch",
                    "search": topic,
                    "limit": 3,
                    "namespace": 0,
                    "format": "json",
                }
            )
        )
        search_data = _http_get_json(search_url, timeout=3.5)
        titles = search_data[1] if isinstance(search_data, list) and len(search_data) > 1 else []
        if not titles:
            return None

        best_title = titles[0]
        encoded = urllib.parse.quote(best_title.replace(" ", "_"), safe="")
        summary_url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{encoded}"
        summary = _http_get_json(summary_url, timeout=3.5)

        if summary.get("type") == "disambiguation":
            if len(titles) > 1:
                encoded2 = urllib.parse.quote(titles[1].replace(" ", "_"), safe="")
                summary = _http_get_json(f"https://en.wikipedia.org/api/rest_v1/page/summary/{encoded2}", timeout=3.5)
            else:
                return None

        extract = (summary.get("extract") or "").strip()
        if len(extract) < 40:
            return None

        page_url = (
            ((summary.get("content_urls") or {}).get("desktop") or {}).get("page")
            or f"https://en.wikipedia.org/wiki/{encoded}"
        )
        return {
            "title": summary.get("title") or best_title,
            "url": page_url,
            "snippet": extract,
            "category": "Wikipedia",
            "score": 0.90,
            "source_type": "web",
        }
    except Exception:
        return None


def fetch_web_results(query: str, max_results: int = 4) -> list[dict]:
    """Runs zero-API-key metasearch via ddgs and returns cleaned results."""
    if not HAS_DDGS or DDGS is None:
        return []
    try:
        raw_results = DDGS(timeout=6).text(query, max_results=max_results, safesearch="moderate")
        cleaned = []
        seen_urls = set()
        for r in raw_results or []:
            title = str(r.get("title") or "").strip()
            body = str(r.get("body") or "").strip()
            href = str(r.get("href") or "").strip()
            if not body or len(body) < 25 or href in seen_urls:
                continue
            seen_urls.add(href)
            cleaned.append(
                {
                    "title": title or "Web Result",
                    "url": href,
                    "snippet": re.sub(r"\s+", " ", body),
                    "category": "Web",
                    "score": 0.82,
                    "source_type": "web",
                }
            )
        return cleaned
    except Exception:
        return []


def search_live_knowledge(query: str) -> dict:
    """Combines Wikipedia + DDGS web results into both an instant readable reply and LLM RAG context."""
    sources: list[dict] = []
    wiki = fetch_wikipedia_summary(query)
    if wiki:
        sources.append(wiki)

    web_hits = fetch_web_results(query, max_results=4)
    for hit in web_hits:
        if not any(s.get("url") == hit["url"] for s in sources):
            sources.append(hit)

    if not sources:
        return {"found": False, "answer": "", "sources": [], "context_text": ""}

    # Build concise, readable answer for non-LLM fallback mode
    if wiki:
        # Take first 2-3 clean sentences from Wikipedia extract
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", wiki["snippet"]) if s.strip()]
        lead = " ".join(sentences[:3])
        extra = ""
        if web_hits:
            extra = f"\n\nAdditional context ({web_hits[0]['title']}): {web_hits[0]['snippet']}"
        direct_answer = f"{lead}{extra}"
    else:
        bullets = []
        for hit in sources[:3]:
            bullets.append(f"• {hit['title']}: {hit['snippet']}")
        direct_answer = "\n\n".join(bullets)

    context_blocks = [
        f"[Web Source {i} — {s['title']} ({s['url']})]\n{s['snippet']}"
        for i, s in enumerate(sources[:4], start=1)
    ]

    return {
        "found": True,
        "answer": direct_answer,
        "sources": sources[:4],
        "context_text": "\n\n".join(context_blocks),
    }