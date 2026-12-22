"""Small, secret-safe NewsData.io client and MongoDB-backed search cache."""

import asyncio
import hashlib
import html
import logging
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.parse import quote_plus, urlparse

import httpx

from .analysis_schemas import NewsArticle
from .config import Settings

logger = logging.getLogger(__name__)
NEWS_ENDPOINT = "https://newsdata.io/api/2/news"
GOOGLE_NEWS_RSS_BASE = "https://news.google.com/rss"
GOOGLE_NEWS_TOPICS = {
    "business": "BUSINESS",
    "entertainment": "ENTERTAINMENT",
    "health": "HEALTH",
    "science": "SCIENCE",
    "sports": "SPORTS",
    "technology": "TECHNOLOGY",
    "world": "WORLD",
}
STOP_WORDS = {"about", "after", "again", "also", "among", "because", "before", "being", "could", "every", "from", "have", "into", "more", "most", "over", "should", "their", "there", "these", "they", "this", "those", "through", "under", "were", "which", "while", "with", "would"}


def build_search_query(text: str) -> str:
    """Build a concise, deterministic lexical query from a claim or headline."""
    words = re.findall(r"[\w'-]+", text, flags=re.UNICODE)
    selected = [word for word in words if len(word) > 2 and word.casefold() not in STOP_WORDS][:8]
    return " ".join(selected)[:100]


class NewsDataService:
    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        self.settings = settings
        self.client = client or httpx.AsyncClient(timeout=settings.news_timeout_seconds)
        self._owns_client = client is None
        self.last_error_code: str | None = None

    async def close(self) -> None:
        if self._owns_client:
            await self.client.aclose()

    async def search(
        self,
        query: str,
        *,
        category: str | None = None,
        cache: Any | None = None,
        use_rss_fallback: bool = False,
    ) -> tuple[list[NewsArticle], bool, str | None]:
        cleaned_query = " ".join(query.split())[:100]
        cleaned_category = category.strip().lower() if category else None

        cache_id = hashlib.sha256(f"{cleaned_query.casefold()}|{cleaned_category or ''}".encode()).hexdigest()
        now = datetime.now(timezone.utc)
        if cache is not None:
            try:
                document = await cache.find_one({"_id": cache_id, "expires_at": {"$gt": now}})
                if document is not None and bool(document.get("available", True)):
                    return [NewsArticle.model_validate(item) for item in document.get("articles", [])], True, None
            except Exception as exc:
                logger.warning("News cache read failed (%s).", type(exc).__name__)

        cache_ttl = timedelta(hours=1)
        if not self.settings.newsdata_api_key.get_secret_value():
            self.last_error_code = "not_configured"
            articles, available, error_message = (
                [],
                False,
                "News coverage is not configured. Add NEWSDATA_API_KEY to the backend environment.",
            )
        else:
            articles, available, error_message = await self._fetch(cleaned_query, cleaned_category)

        if not available and use_rss_fallback:
            logger.info(
                "Falling back to Google News RSS (newsdata_error=%s).",
                self.last_error_code or "unavailable",
            )
            rss_articles, rss_available, rss_error = await self._fetch_google_news_rss(
                cleaned_query, cleaned_category
            )
            if rss_available:
                articles, available, error_message = rss_articles, True, None
                cache_ttl = timedelta(minutes=15)
            elif rss_error:
                error_message = rss_error

        if cache is not None and available:
            try:
                await cache.replace_one(
                    {"_id": cache_id},
                    {
                        "_id": cache_id,
                        "category": cleaned_category,
                        "articles": [item.model_dump() for item in articles],
                        "available": available,
                        "expires_at": now + cache_ttl,
                    },
                    upsert=True,
                )
            except Exception as exc:
                logger.warning("News cache write failed (%s).", type(exc).__name__)
        return articles, available, error_message

    async def _fetch_google_news_rss(
        self, query: str, category: str | None
    ) -> tuple[list[NewsArticle], bool, str | None]:
        locale = "hl=en-IN&gl=IN&ceid=IN:en"
        if query:
            search_term = f"{query} {category}" if category and category != "top" else query
            url = f"{GOOGLE_NEWS_RSS_BASE}/search?q={quote_plus(search_term)}&{locale}"
        elif category and category in GOOGLE_NEWS_TOPICS:
            url = f"{GOOGLE_NEWS_RSS_BASE}/headlines/section/topic/{GOOGLE_NEWS_TOPICS[category]}?{locale}"
        elif category and category != "top":
            url = f"{GOOGLE_NEWS_RSS_BASE}/search?q={quote_plus(category)}&{locale}"
        else:
            url = f"{GOOGLE_NEWS_RSS_BASE}?{locale}"

        try:
            response = await self.client.get(
                url,
                headers={"User-Agent": "ClearSignalFactChecker/1.0"},
                follow_redirects=True,
            )
            if response.status_code >= 400:
                logger.warning("Google News RSS request failed: HTTP %s", response.status_code)
                return [], False, "News coverage is temporarily unavailable. Try again later."
            raw_xml = response.content
            if len(raw_xml) > 2 * 1024 * 1024:
                logger.warning("Google News RSS response exceeded size limit.")
                return [], False, "News coverage is temporarily unavailable. Try again later."
            articles = self._parse_rss(raw_xml)
            self.last_error_code = None
            return articles, True, None
        except (httpx.HTTPError, ET.ParseError, ValueError) as exc:
            logger.warning("Google News RSS fallback failed (%s).", type(exc).__name__)
            return [], False, "News coverage could not be reached. Check the backend network connection and try again."

    @staticmethod
    def _parse_rss(raw_xml: bytes, limit: int = 10) -> list[NewsArticle]:
        root = ET.fromstring(raw_xml)
        articles: list[NewsArticle] = []
        for item in root.findall("./channel/item"):
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            if not title or not link:
                continue
            parsed = urlparse(link)
            if parsed.scheme not in {"http", "https"} or not parsed.hostname:
                continue

            source_el = item.find("source")
            publisher = (source_el.text or "").strip() if source_el is not None else ""
            if not publisher:
                publisher = parsed.hostname

            # Strip trailing " - Publisher" suffix added by Google News RSS titles.
            if publisher and title.endswith(f" - {publisher}"):
                title = title[: -(len(publisher) + 3)].strip() or title

            raw_description = item.findtext("description") or ""
            description = " ".join(html.unescape(re.sub(r"<[^>]*>", " ", raw_description)).split())[:1200]
            if description.casefold() == title.casefold():
                description = ""

            pub_date_raw = (item.findtext("pubDate") or "").strip()
            published_at: str | None = None
            if pub_date_raw:
                try:
                    dt = parsedate_to_datetime(pub_date_raw)
                    if dt.tzinfo is None:
                        dt = dt.replace(tzinfo=timezone.utc)
                    published_at = dt.astimezone(timezone.utc).isoformat()
                except (TypeError, ValueError):
                    published_at = pub_date_raw[:80]

            articles.append(
                NewsArticle(
                    title=title[:300],
                    publisher=publisher[:160],
                    published_at=published_at,
                    description=description,
                    link=link,
                )
            )
            if len(articles) >= limit:
                break
        return articles

    async def _fetch(self, query: str, category: str | None) -> tuple[list[NewsArticle], bool, str | None]:
        self.last_error_code = None
        api_key = self.settings.newsdata_api_key.get_secret_value()
        if not api_key:
            self.last_error_code = "not_configured"
            return [], False, "News coverage is not configured. Add NEWSDATA_API_KEY to the backend environment."
        params: dict[str, str | int] = {"size": 5}
        if query:
            params["q"] = query
        if category:
            params["category"] = category
        last_error: Exception | None = None
        for attempt in range(2):
            try:
                response = await self.client.get(
                    NEWS_ENDPOINT,
                    params=params,
                    headers={"X-ACCESS-KEY": api_key},
                )
                if response.status_code >= 400:
                    message = self._safe_error_message(response, api_key)
                    logger.warning("NewsData.io request failed: HTTP %s; error=%s", response.status_code, message)
                    if response.status_code == 401:
                        self.last_error_code = "invalid_key"
                        return [], False, "News coverage is unavailable because the configured NewsData.io key is invalid. Check NEWSDATA_API_KEY."
                    if response.status_code == 429:
                        self.last_error_code = "quota_reached"
                        return [], False, "News coverage is unavailable because the NewsData.io quota or rate limit was reached. Try again later."
                    if response.status_code == 403:
                        self.last_error_code = "plan_restricted"
                        return [], False, "News coverage is unavailable for the current NewsData.io plan or access settings."
                    self.last_error_code = "service_unreachable"
                    return [], False, "NewsData.io is temporarily unavailable. Try again later."
                response.raise_for_status()
                payload = response.json()
                if not isinstance(payload, dict) or payload.get("status") != "success":
                    message = self._safe_error_message(response, api_key)
                    self.last_error_code = "service_unreachable"
                    logger.warning("NewsData.io returned an unsuccessful response: HTTP %s; error=%s", response.status_code, message)
                    return [], False, "NewsData.io returned an invalid response. Try again later."
                raw_results = payload.get("results", [])
                if not isinstance(raw_results, list):
                    self.last_error_code = "service_unreachable"
                    return [], False, "NewsData.io returned an invalid response. Try again later."
                articles = [article for item in raw_results[:5] if isinstance(item, dict) if (article := self._parse_article(item)) is not None]
                return articles, True, None
            except (httpx.HTTPError, ValueError) as exc:
                last_error = exc
                safe_error = self._redact(str(exc), api_key)
                logger.warning("NewsData.io request attempt failed: HTTP status unavailable; error=%s", safe_error[:240])
                if attempt == 0:
                    await asyncio.sleep(0.15)
        self.last_error_code = "service_unreachable"
        safe_error = self._redact(str(last_error or "unknown error"), api_key)
        logger.warning("NewsData.io request failed after retry: HTTP status unavailable; error=%s", safe_error[:240])
        return [], False, "NewsData.io could not be reached. Check the backend network connection and try again."

    @staticmethod
    def _safe_error_message(response: httpx.Response, api_key: str) -> str:
        try:
            payload = response.json()
            details = payload.get("results", payload) if isinstance(payload, dict) else payload
            message = details.get("message", details.get("code", "upstream request failed")) if isinstance(details, dict) else "upstream request failed"
            message = str(message)
        except ValueError:
            message = "upstream request failed"
        return NewsDataService._redact(" ".join(message.split()), api_key)[:240]

    @staticmethod
    def _redact(message: str, api_key: str) -> str:
        if api_key:
            message = message.replace(api_key, "[REDACTED]")
        message = re.sub(r"(?i)(apikey|x-access-key)(\s*[:=]\s*)[^\s&,;]+", r"\1\2[REDACTED]", message)
        return message

    @staticmethod
    def _parse_article(item: dict[str, Any]) -> NewsArticle | None:
        link = item.get("url")
        if not isinstance(link, str):
            return None
        parsed = urlparse(link)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            return None
        source = item.get("source")
        publisher = source.get("name") if isinstance(source, dict) else None
        if not isinstance(publisher, str) or not publisher.strip():
            publisher = parsed.hostname
        title = item.get("title")
        if not isinstance(title, str) or not title.strip():
            return None
        description = item.get("meta_description")
        if not isinstance(description, str):
            description = ""
        description = " ".join(html.unescape(re.sub(r"<[^>]*>", " ", description)).split())[:1200]
        published = item.get("published_at")
        return NewsArticle(
            title=title.strip()[:300],
            publisher=publisher.strip()[:160],
            published_at=published[:80] if isinstance(published, str) else None,
            description=description,
            link=link,
        )
