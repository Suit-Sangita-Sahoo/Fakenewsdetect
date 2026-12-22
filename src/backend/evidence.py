import asyncio
import html
import re
from typing import Any
from urllib.parse import quote

import httpx

from .analysis_schemas import EvidenceSource
from .config import Settings


class EvidenceRetrievalError(RuntimeError):
    def __init__(self, message: str, code: str = "evidence_unavailable") -> None:
        super().__init__(message)
        self.code = code


class EvidenceRetriever:
    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        self.settings = settings
        self.client = client or httpx.AsyncClient(
            timeout=settings.analysis_timeout_seconds,
            headers={"User-Agent": "AI-Fake-News-Claim-Fact-Checker/0.1 (student capstone)"},
        )
        self._owns_client = client is None

    async def close(self) -> None:
        if self._owns_client:
            await self.client.aclose()

    async def retrieve(self, claim: str) -> list[EvidenceSource]:
        if not self.settings.factcheck_api_key.get_secret_value():
            raise EvidenceRetrievalError("Google Fact Check Tools API key is not configured")

        tasks = [self._factcheck(claim), self._wikipedia(claim)]
        results = await asyncio.gather(*tasks)
        return (results[0] + results[1])[: self.settings.analysis_max_evidence_per_claim]

    async def _get_json(self, url: str, params: dict[str, str | int]) -> dict[str, Any]:
        last_exception: Exception | None = None
        for _attempt in range(2):
            try:
                response = await self.client.get(url, params=params)
                if response.status_code == 429:
                    raise EvidenceRetrievalError("Evidence source quota reached", "evidence_quota_exceeded")
                response.raise_for_status()
                data = response.json()
                if not isinstance(data, dict):
                    raise ValueError("Unexpected evidence response")
                return data
            except EvidenceRetrievalError:
                raise
            except (httpx.HTTPError, ValueError) as exc:
                last_exception = exc
                await asyncio.sleep(0.15)
        raise EvidenceRetrievalError("Evidence sources are temporarily unavailable") from last_exception

    async def _factcheck(self, claim: str) -> list[EvidenceSource]:
        data = await self._get_json(
            "https://factchecktools.googleapis.com/v1alpha1/claims:search",
            {"query": claim, "key": self.settings.factcheck_api_key.get_secret_value(), "pageSize": 5},
        )
        sources: list[EvidenceSource] = []
        for match_index, item in enumerate(data.get("claims", [])):
            for review_index, review in enumerate(item.get("claimReview", [])):
                url = review.get("url")
                if not isinstance(url, str) or not url.startswith("https://"):
                    continue
                publisher_data = review.get("publisher")
                publisher = publisher_data.get("name", "Fact check") if isinstance(publisher_data, dict) else "Fact check"
                title_value = review.get("title")
                title = title_value if isinstance(title_value, str) and title_value else f"{publisher} fact check"
                rating_value = review.get("textualRating", "")
                rating = rating_value if isinstance(rating_value, str) else ""
                claim_text = item.get("text", "")
                claim_text = claim_text if isinstance(claim_text, str) else ""
                text = " ".join(part for part in [claim_text, f"Review rating: {rating}" if rating else ""] if part)
                sources.append(EvidenceSource(
                    source_id=f"factcheck-{match_index}-{review_index}", title=title[:300], url=url,
                    snippet=text[:1200], quality=1.0, source_type="fact_check",
                ))
        return sources

    async def _wikipedia(self, claim: str) -> list[EvidenceSource]:
        data = await self._get_json(
            "https://en.wikipedia.org/w/api.php",
            {"action": "query", "list": "search", "srsearch": claim, "srlimit": 3, "format": "json", "formatversion": 2},
        )
        results = data.get("query", {}).get("search", [])
        sources = []
        for index, item in enumerate(results):
            title = str(item.get("title", ""))
            if not title:
                continue
            snippet = html.unescape(re.sub(r"<[^>]+>", " ", str(item.get("snippet", ""))))
            sources.append(EvidenceSource(
                source_id=f"wikipedia-{index}", title=title[:300],
                url=f"https://en.wikipedia.org/wiki/{quote(title.replace(' ', '_'))}",
                snippet=" ".join(snippet.split())[:1200], quality=0.45, source_type="wikipedia",
            ))
        return sources
