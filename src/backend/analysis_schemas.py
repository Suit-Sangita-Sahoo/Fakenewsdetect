from typing import Annotated, Literal
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, field_validator

Verdict = Literal["True", "False", "Misleading", "Unverified"]
FlagType = Literal["bias", "clickbait", "emotional_manipulation", "logical_fallacy"]


class AnalyzeRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    text: Annotated[str, StringConstraints(min_length=30, max_length=8000)]
    alert_email: EmailStr | None = None


class TestEmailRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    email: EmailStr | None = None


class Source(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Annotated[str, StringConstraints(min_length=1, max_length=300)]
    url: Annotated[str, StringConstraints(min_length=8, max_length=2048)]

    @field_validator("url")
    @classmethod
    def validate_http_url(cls, value: str) -> str:
        parsed = urlparse(value)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("Source URL must use HTTP or HTTPS")
        return value


class NewsArticle(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Annotated[str, StringConstraints(min_length=1, max_length=300)]
    publisher: Annotated[str, StringConstraints(min_length=1, max_length=160)]
    published_at: str | None = Field(default=None, max_length=80)
    description: str = Field(default="", max_length=1200)
    link: Annotated[str, StringConstraints(min_length=8, max_length=2048)]

    @field_validator("link")
    @classmethod
    def validate_http_url(cls, value: str) -> str:
        parsed = urlparse(value)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("News link must use HTTP or HTTPS")
        return value


class NewsClaimCoverage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    claim_text: Annotated[str, StringConstraints(min_length=1, max_length=1200)]
    articles: list[NewsArticle] = Field(max_length=10)


class NewsSearchResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    articles: list[NewsArticle] = Field(max_length=10)
    news_coverage_unavailable: bool = False


class ClaimResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: Annotated[str, StringConstraints(min_length=1, max_length=1200)]
    verdict: Verdict
    confidence: float = Field(ge=0, le=1)
    reasoning: Annotated[str, StringConstraints(min_length=1, max_length=1200)]
    sources: list[Source] = Field(max_length=12)


class LanguageFlag(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: FlagType
    quote: Annotated[str, StringConstraints(min_length=1, max_length=500)]
    explanation: Annotated[str, StringConstraints(min_length=1, max_length=500)]


class AnalysisResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    score: int | None = Field(ge=0, le=100)
    label: Annotated[str, StringConstraints(min_length=1, max_length=100)]
    summary: Annotated[str, StringConstraints(min_length=1, max_length=2000)]
    claims: list[ClaimResult] = Field(max_length=5)
    language_flags: list[LanguageFlag] = Field(max_length=30)
    tips_to_verify: list[Annotated[str, StringConstraints(min_length=1, max_length=400)]] = Field(max_length=10)
    news_coverage: list[NewsClaimCoverage] = Field(default_factory=list, max_length=5)
    news_coverage_unavailable: bool = False

class ClaimExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    factual_claims: list[Annotated[str, StringConstraints(min_length=1, max_length=1200)]] = Field(max_length=5)
    excluded_opinions: list[Annotated[str, StringConstraints(min_length=1, max_length=300)]] = Field(max_length=10)


class ClaimJudgment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    claim_index: int = Field(ge=0, le=4)
    verdict: Verdict
    confidence: float = Field(ge=0, le=1)
    reasoning: Annotated[str, StringConstraints(min_length=1, max_length=1200)]
    source_ids: list[Annotated[str, StringConstraints(min_length=1, max_length=100)]] = Field(max_length=12)


class LanguageAnalysis(BaseModel):
    model_config = ConfigDict(extra="forbid")
    flags: list[LanguageFlag] = Field(max_length=30)
    summary: Annotated[str, StringConstraints(min_length=1, max_length=2000)]


class JudgmentBundle(BaseModel):
    model_config = ConfigDict(extra="forbid")
    judgments: list[ClaimJudgment] = Field(max_length=5)
    flags: list[LanguageFlag] = Field(max_length=30)
    summary: Annotated[str, StringConstraints(min_length=1, max_length=2000)]


class EvidenceSource(BaseModel):
    source_id: str
    title: str
    url: str
    snippet: str
    quality: float = Field(ge=0, le=1)
    source_type: Literal["fact_check", "wikipedia", "news"] = "wikipedia"


class ReportListItem(BaseModel):
    id: str
    created_at: str
    score: int | None
    label: str
    summary: str
    claim_count: int
    verdict_counts: dict[str, int]


class DashboardStats(BaseModel):
    total_reports: int
    total_claims: int
    average_score: int | None
    verdict_counts: dict[str, int]


class StoredAnalysis(AnalysisResult):
    id: str
    created_at: str
    email_alert_sent: bool = False
    email_alert_status: str | None = None
