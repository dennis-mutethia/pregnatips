
import logging
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

# Approved sources for general pregnancy education.
ALLOWED_DOMAINS = (
    "who.int",
    "health.go.ke",
    "nhs.uk",
    "cdc.gov",
    "acog.org",
    "unicef.org",
)


def _is_allowed(url):
    try:
        host = (urlparse(url).hostname or "").lower()

        return any(
            host == domain or host.endswith("." + domain)
            for domain in ALLOWED_DOMAINS
        )

    except Exception:
        return False


def search_medical_sources(query):
    """
    Best-effort public web search through DDGS.

    Only returns results from approved public health domains.
    Never include personal names, phone numbers or identifying
    information in search queries.
    """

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
                max_results=6,
                safesearch="moderate",
            )

        results = []

        for item in raw_results or []:
            url = item.get("href") or item.get("url") or ""

            if not _is_allowed(url):
                continue

            results.append({
                "title": (item.get("title") or "")[:250],
                "url": url[:1000],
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
                "Search results are references for further checking, "
                "not a diagnosis. Prefer the original source page "
                "and its current guidance."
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
                "Live web search is temporarily unavailable. Use only "
                "approved PregnaTips knowledge returned from the "
                "database and advise clinical assessment where appropriate."
            ),
        }
