
import logging
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

ALLOWED_DOMAINS = (
    "who.int",
    "health.go.ke",
    "kmpdc.go.ke",
    "dha.go.ke",
    "sha.go.ke",
    "nhs.uk",
    "cdc.gov",
    "acog.org",
    "unicef.org",
)


def _get_domain(url):
    try:
        return (urlparse(url).hostname or "").lower()
    except Exception:
        return ""


def _is_allowed(url):
    host = _get_domain(url)

    return any(
        host == domain or host.endswith("." + domain)
        for domain in ALLOWED_DOMAINS
    )


def search_medical_sources(query):
    query = " ".join(str(query or "").split())[:240]

    if not query:
        return {
            "results": [],
            "note": "No search query was supplied."
        }

    try:
        from ddgs import DDGS

        domain_query = " OR ".join(
            f"site:{domain}"
            for domain in ALLOWED_DOMAINS
        )

        search_query = f"{query} ({domain_query})"

        with DDGS() as ddgs:
            raw_results = ddgs.text(
                search_query,
                max_results=8,
                safesearch="moderate",
            )

        results = []
        seen_urls = set()

        for item in raw_results or []:

            url = item.get("href") or item.get("url") or ""

            if not _is_allowed(url):
                continue

            if url in seen_urls:
                continue

            seen_urls.add(url)

            results.append({
                "title": (item.get("title") or "")[:250],
                "url": url[:1000],
                "domain": _get_domain(url),
                "snippet": (
                    item.get("body")
                    or item.get("snippet")
                    or ""
                )[:1200],
            })

            if len(results) >= 4:
                break

        return {
            "results": results,
            "note": (
                "These are search-result snippets from permitted "
                "medical-source domains. They are not the full "
                "articles and have not been independently verified. "
                "Do not use unsupported snippets to establish precise "
                "medical measurements, statistics or clinical advice. "
                "If the evidence is insufficient, say so."
            ),
        }

    except Exception as exc:

        logger.warning(
            "Medical web search unavailable: %s",
            exc
        )

        return {
            "results": [],
            "note": (
                "Live medical-source search is temporarily unavailable. "
                "Do not invent medical facts or claim that a source "
                "has verified an answer. Give only safe general "
                "educational information and recommend clinical "
                "assessment where appropriate."
            ),
        }
