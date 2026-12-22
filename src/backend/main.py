import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response, UploadFile, File
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import certifi
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pydantic import ValidationError
from pymongo.errors import DuplicateKeyError, PyMongoError
from pymongo import DESCENDING
from PIL import Image, UnidentifiedImageError
import io
import hmac
import ipaddress

from .analysis_schemas import AnalyzeRequest, AnalysisResult, DashboardStats, NewsSearchResponse, ReportListItem, StoredAnalysis, TestEmailRequest
from .analysis_service import AnalysisFailure, AnalysisService
from .config import Settings, get_settings
from .email_service import EmailAlertService
from .rate_limit import InMemoryRateLimiter
from .schemas import LoginRequest, SignupRequest, UserResponse
from .security import create_access_token, decode_access_token, hash_password, verify_password

limiter = InMemoryRateLimiter()
logger = logging.getLogger(__name__)


async def prepare_database(client: AsyncIOMotorClient, database_name: str) -> AsyncIOMotorDatabase:
    """Verify MongoDB and create required indexes before exposing the database."""
    database = client[database_name]
    await database.command("ping")
    await database.users.create_index("email", unique=True, name="unique_user_email")
    await database.reports.create_index([("user_id", 1), ("created_at", DESCENDING)], name="reports_by_user_date")
    await database.news_cache.create_index("expires_at", expireAfterSeconds=0, name="news_cache_ttl")
    return database


class ImageRequestBodyLimitMiddleware:
    """Buffer only a bounded image request before FastAPI parses multipart form data."""

    max_request_bytes = 4 * 1024 * 1024 + 65536

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope.get("type") != "http" or scope.get("path") != "/api/analyze/image-text" or scope.get("method") != "POST":
            await self.app(scope, receive, send)
            return

        chunks: list[bytes] = []
        total = 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            total += len(chunk)
            if total > self.max_request_bytes:
                response = JSONResponse(
                    status_code=413,
                    content={"error": {"code": "upload_too_large", "message": "Image must be 4 MB or smaller", "details": []}},
                )
                await response(scope, receive, send)
                return
            chunks.append(chunk)
            if not message.get("more_body", False):
                break

        body = b"".join(chunks)
        delivered = False

        async def bounded_receive() -> dict[str, Any]:
            nonlocal delivered
            if delivered:
                return {"type": "http.request", "body": b"", "more_body": False}
            delivered = True
            return {"type": "http.request", "body": body, "more_body": False}

        await self.app(scope, bounded_receive, send)


class TrustedVercelProxyMiddleware:
    """Gate API traffic and accept a client IP only behind the shared Vercel secret."""

    def __init__(self, app: Any, *, expected_secret: str, required: bool) -> None:
        self.app = app
        self.expected_secret = expected_secret
        self.required = required

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope.get("type") == "http" and scope.get("path", "").startswith("/api/"):
            headers = {key.lower(): value for key, value in scope.get("headers", [])}
            provided = headers.get(b"x-origin-secret", b"").decode("latin-1")
            trusted_proxy = bool(self.expected_secret) and hmac.compare_digest(provided, self.expected_secret)
            if self.required and not trusted_proxy:
                response = JSONResponse(
                    status_code=403,
                    content={"error": {"code": "proxy_required", "message": "Request could not be processed.", "details": []}},
                )
                await response(scope, receive, send)
                return
            if trusted_proxy:
                forwarded = headers.get(b"x-forwarded-for", b"").decode("latin-1").split(",", 1)[0].strip()
                try:
                    scope["trusted_client_ip"] = str(ipaddress.ip_address(forwarded))
                except ValueError:
                    if self.required:
                        response = JSONResponse(
                            status_code=400,
                            content={"error": {"code": "invalid_proxy_ip", "message": "Request could not be processed.", "details": []}},
                        )
                        await response(scope, receive, send)
                        return
        await self.app(scope, receive, send)


class PrivateApiCacheMiddleware:
    """Prevent shared caches from retaining authenticated or user-specific API responses."""

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        async def no_store_send(message: dict[str, Any]) -> None:
            if scope.get("type") == "http" and scope.get("path", "").startswith("/api/") and message.get("type") == "http.response.start":
                headers = [(key, value) for key, value in message.get("headers", []) if key.lower() != b"cache-control"]
                headers.append((b"cache-control", b"no-store"))
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, no_store_send)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings: Settings = app.state.settings
    if not settings.jwt_secret.get_secret_value():
        raise RuntimeError("JWT_SECRET must be configured before the API starts")
    if settings.require_proxy_auth and not settings.origin_proxy_secret.get_secret_value():
        raise RuntimeError("ORIGIN_PROXY_SECRET must be configured when proxy authentication is required")
    client_kwargs: dict[str, Any] = {'serverSelectionTimeoutMS': 5000}
    uri_lower = settings.mongodb_uri.lower()
    if uri_lower.startswith('mongodb+srv://') or 'tls=true' in uri_lower or 'ssl=true' in uri_lower:
        client_kwargs['tlsCAFile'] = certifi.where()
    client = AsyncIOMotorClient(settings.mongodb_uri, **client_kwargs)
    app.state.mongo_client = client
    app.state.database_init_lock = asyncio.Lock()
    try:
        try:
            app.state.database = await prepare_database(client, settings.database_name)
        except PyMongoError:
            app.state.database = None
            logger.warning("MongoDB is unavailable during startup; database routes will return 503 until it reconnects.")
        app.state.analysis_service = AnalysisService(settings)
        yield
    finally:
        service = getattr(app.state, "analysis_service", None)
        if service is not None:
            await service.close()
        client.close()


def create_app(settings: Settings | None = None, *, manage_database: bool = True) -> FastAPI:
    app_settings = settings or get_settings()
    app = FastAPI(title="Fact Checker API", version="1.0.0", lifespan=lifespan if manage_database else None)
    app.state.settings = app_settings
    app.state.database = None
    app.state.mongo_client = None
    app.state.database_init_lock = asyncio.Lock()
    app.state.analysis_service = None
    app.state.email_service = EmailAlertService(app_settings)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[app_settings.frontend_url],
        allow_credentials=True,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type"],
    )
    app.add_middleware(ImageRequestBodyLimitMiddleware)
    app.add_middleware(
        TrustedVercelProxyMiddleware,
        expected_secret=app_settings.origin_proxy_secret.get_secret_value(),
        required=app_settings.require_proxy_auth,
    )
    app.add_middleware(PrivateApiCacheMiddleware)

    @app.exception_handler(HTTPException)
    async def http_error_handler(_: Request, exc: HTTPException) -> JSONResponse:
        codes = {400: "bad_request", 401: "unauthorized", 403: "origin_forbidden", 409: "conflict", 413: "upload_too_large", 415: "unsupported_media_type", 429: "rate_limited", 503: "service_unavailable"}
        safe_message = str(exc.detail) if exc.status_code in codes else "The request could not be processed."
        return JSONResponse(status_code=exc.status_code, content={"error": {"code": codes.get(exc.status_code, "request_error"), "message": safe_message, "details": []}}, headers=exc.headers)

    @app.exception_handler(ValidationError)
    async def validation_error_handler(_: Request, __: ValidationError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"error": {"code": "validation_error", "message": "The request could not be processed.", "details": []}})

    @app.exception_handler(RequestValidationError)
    async def request_validation_error_handler(_: Request, __: RequestValidationError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"error": {"code": "validation_error", "message": "The request could not be processed.", "details": []}})

    @app.exception_handler(Exception)
    async def unexpected_error_handler(_: Request, __: Exception) -> JSONResponse:
        return JSONResponse(status_code=500, content={"error": {"code": "internal_error", "message": "An internal error occurred.", "details": []}})

    async def ensure_database_ready() -> AsyncIOMotorDatabase:
        database = app.state.database
        if database is not None:
            return database
        client = app.state.mongo_client
        if client is None:
            raise HTTPException(status_code=503, detail="Service unavailable")
        async with app.state.database_init_lock:
            database = app.state.database
            if database is not None:
                return database
            try:
                database = await prepare_database(client, app_settings.database_name)
            except PyMongoError:
                logger.warning("MongoDB is unavailable; database request could not be served.")
                raise HTTPException(status_code=503, detail="Service unavailable") from None
            app.state.database = database
            return database

    async def database_dependency() -> AsyncIOMotorDatabase:
        return await ensure_database_ready()

    async def analysis_service_dependency() -> AnalysisService:
        service = app.state.analysis_service
        if service is None:
            service = AnalysisService(app_settings)
            app.state.analysis_service = service
        return service

    async def require_allowed_origin(request: Request) -> None:
        if request.headers.get("origin", "").rstrip("/") != app_settings.frontend_url:
            raise HTTPException(status_code=403, detail="Origin not allowed")

    def public_user(document: dict[str, Any]) -> UserResponse:
        return UserResponse(id=str(document["_id"]), email=document["email"], name=document["name"])

    async def current_user(request: Request, db: AsyncIOMotorDatabase = Depends(database_dependency)) -> dict[str, Any]:
        token = request.cookies.get(app_settings.auth_cookie_name)
        user_id = decode_access_token(token, app_settings) if token else None
        if not user_id or not ObjectId.is_valid(user_id):
            raise HTTPException(status_code=401, detail="Authentication required")
        user = await db.users.find_one({"_id": ObjectId(user_id)}, {"password_hash": 0})
        if not user:
            raise HTTPException(status_code=401, detail="Authentication required")
        return user

    def set_session_cookie(response: Response, user_id: str) -> None:
        token = create_access_token(user_id, app_settings)
        response.set_cookie(
            key=app_settings.auth_cookie_name,
            value=token,
            max_age=app_settings.auth_cookie_max_age_seconds,
            httponly=True,
            secure=app_settings.auth_cookie_secure,
            samesite=app_settings.auth_cookie_samesite,
            path="/",
        )

    @app.get("/health")
    async def health() -> JSONResponse:
        try:
            database = await ensure_database_ready()
            await database.command("ping")
        except PyMongoError:
            app.state.database = None
            logger.warning("MongoDB health check failed; database is unavailable.")
            return JSONResponse(status_code=503, content={"status": "degraded", "database": "down"})
        except HTTPException:
            return JSONResponse(status_code=503, content={"status": "degraded", "database": "down"})
        return JSONResponse(status_code=200, content={"status": "ok", "database": "up"})

    @app.post("/api/v1/auth/signup", response_model=UserResponse, status_code=201, dependencies=[Depends(require_allowed_origin)])
    async def signup(payload: SignupRequest, request: Request, response: Response, db: AsyncIOMotorDatabase = Depends(database_dependency)) -> UserResponse:
        await limiter.check(request, "signup", app_settings.auth_signup_rate_limit, app_settings)
        document = {"email": str(payload.email).lower(), "name": payload.name, "password_hash": hash_password(payload.password)}
        try:
            result = await db.users.insert_one(document)
        except DuplicateKeyError:
            raise HTTPException(status_code=409, detail="An account with this email already exists") from None
        document["_id"] = result.inserted_id
        set_session_cookie(response, str(result.inserted_id))
        return public_user(document)

    @app.post("/api/v1/auth/login", response_model=UserResponse, dependencies=[Depends(require_allowed_origin)])
    async def login(payload: LoginRequest, request: Request, response: Response, db: AsyncIOMotorDatabase = Depends(database_dependency)) -> UserResponse:
        await limiter.check(request, "login", app_settings.auth_login_rate_limit, app_settings)
        user = await db.users.find_one({"email": str(payload.email).lower()})
        if not user or not verify_password(payload.password, user.get("password_hash", "")):
            raise HTTPException(status_code=401, detail="invalid email or password")
        set_session_cookie(response, str(user["_id"]))
        return public_user(user)

    @app.post("/api/v1/auth/logout", dependencies=[Depends(require_allowed_origin)])
    async def logout(response: Response) -> dict[str, str]:
        response.delete_cookie(key=app_settings.auth_cookie_name, path="/", httponly=True, secure=app_settings.auth_cookie_secure, samesite=app_settings.auth_cookie_samesite)
        return {"message": "Logged out"}

    @app.get("/api/v1/auth/me", response_model=UserResponse)
    async def me(user: dict[str, Any] = Depends(current_user)) -> UserResponse:
        return public_user(user)

    @app.post("/api/analyze", response_model=StoredAnalysis, dependencies=[Depends(require_allowed_origin)])
    async def analyze(
        payload: AnalyzeRequest,
        user: dict[str, Any] = Depends(current_user),
        db: AsyncIOMotorDatabase = Depends(database_dependency),
        service: AnalysisService = Depends(analysis_service_dependency),
    ) -> StoredAnalysis:
        user_id = user["_id"]
        try:
            analysis = await service.analyze(payload.text, news_cache=getattr(db, "news_cache", None))
        except AnalysisFailure as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from None
        now = datetime.now(timezone.utc)
        document = analysis.model_dump()
        document.update({"user_id": user_id, "created_at": now})
        result = await db.reports.insert_one(document)
        report_id = str(result.inserted_id)

        email_alert_sent = False
        email_alert_status: str | None = None
        email_service: EmailAlertService = app.state.email_service
        recipient = email_service.resolve_recipient(str(payload.alert_email) if payload.alert_email else None)
        if email_service.should_send_alert(analysis, include_unverified=bool(payload.alert_email)) and recipient:
            alert_result = await email_service.send_fake_news_alert(
                recipient_email=recipient,
                analysis=analysis,
                report_id=report_id,
                submitted_text=payload.text,
            )
            email_alert_sent = bool(alert_result.get("sent"))
            email_alert_status = alert_result.get("status")
        elif payload.alert_email and not email_service.is_configured:
            email_alert_status = "SMTP is not configured. Set SMTP_HOST, SMTP_USERNAME, and SMTP_PASSWORD in src/backend/.env."

        return StoredAnalysis(
            id=report_id,
            created_at=now.isoformat(),
            email_alert_sent=email_alert_sent,
            email_alert_status=email_alert_status,
            **analysis.model_dump(),
        )

    @app.post("/api/alerts/test-email", dependencies=[Depends(require_allowed_origin)])
    async def test_alert_email(
        payload: TestEmailRequest,
        request: Request,
        user: dict[str, Any] = Depends(current_user),
    ) -> dict[str, Any]:
        del user
        await limiter.check(request, "test_email", 5, app_settings)
        email_service: EmailAlertService = app.state.email_service
        recipient = email_service.resolve_recipient(str(payload.email) if payload.email else None)
        if not recipient:
            raise HTTPException(status_code=400, detail="Provide an email address or set ALERT_RECIPIENT_EMAIL in .env")
        return await email_service.send_test_email(recipient)

    @app.get("/api/news", response_model=NewsSearchResponse)
    async def related_news(
        request: Request,
        q: str | None = Query(default=None, min_length=2, max_length=100),
        category: str | None = Query(default=None, pattern="^(business|crime|domestic|education|entertainment|environment|food|health|lifestyle|politics|science|sports|technology|top|tourism|world)$"),
        user: dict[str, Any] = Depends(current_user),
        db: AsyncIOMotorDatabase = Depends(database_dependency),
        service: AnalysisService = Depends(analysis_service_dependency),
    ) -> NewsSearchResponse:
        del user
        await limiter.check(request, "news", app_settings.news_rate_limit, app_settings)
        articles, available, error_message = await service.news_service.search(
            q or "",
            category=category,
            cache=getattr(db, "news_cache", None),
            use_rss_fallback=app_settings.news_rss_fallback,
        )
        if not available:
            raise HTTPException(status_code=503, detail=error_message or "NewsData.io is temporarily unavailable. Try again later.")
        return NewsSearchResponse(articles=articles)

    @app.post("/api/analyze/image-text", dependencies=[Depends(require_allowed_origin)])
    async def read_image_text(
        request: Request,
        image: UploadFile = File(...),
        user: dict[str, Any] = Depends(current_user),
        db: AsyncIOMotorDatabase = Depends(database_dependency),
        service: AnalysisService = Depends(analysis_service_dependency),
    ) -> dict[str, str]:
        content_length = request.headers.get("content-length", "")
        if content_length.isdecimal() and int(content_length) > 4 * 1024 * 1024 + 65536:
            raise HTTPException(status_code=413, detail="Image must be 4 MB or smaller")
        image_bytes = await image.read(4 * 1024 * 1024 + 1)
        await image.close()
        if not image_bytes or len(image_bytes) > 4 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="Image must be between 1 byte and 4 MB")
        try:
            with Image.open(io.BytesIO(image_bytes)) as uploaded:
                detected_format = uploaded.format
                if detected_format not in {"PNG", "JPEG"}:
                    raise HTTPException(status_code=415, detail="Upload a PNG or JPG image")
                if uploaded.width * uploaded.height > 40_000_000 or max(uploaded.size) > 10_000:
                    raise HTTPException(status_code=413, detail="Image dimensions are too large")
                uploaded.verify()
            mime_type = "image/png" if detected_format == "PNG" else "image/jpeg"
        except HTTPException:
            raise
        except (UnidentifiedImageError, OSError, ValueError):
            raise HTTPException(status_code=415, detail="Upload a valid PNG or JPG image") from None

        try:
            text = await service.read_image(image_bytes, mime_type)
        except AnalysisFailure as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from None
        return {"text": text}

    @app.get("/api/reports", response_model=list[ReportListItem])
    async def list_reports(
        user: dict[str, Any] = Depends(current_user),
        db: AsyncIOMotorDatabase = Depends(database_dependency),
    ) -> list[ReportListItem]:
        cursor = db.reports.find({"user_id": user["_id"]}).sort("created_at", DESCENDING).limit(50)
        documents = await cursor.to_list(length=50)
        rows = []
        for item in documents:
            counts = {verdict: 0 for verdict in ("True", "False", "Misleading", "Unverified")}
            claims = item.get("claims", [])
            for claim in claims:
                if claim.get("verdict") in counts:
                    counts[claim["verdict"]] += 1
            rows.append(ReportListItem(
                id=str(item["_id"]), created_at=item["created_at"].isoformat(),
                score=item["score"], label=item["label"], summary=item["summary"],
                claim_count=len(claims), verdict_counts=counts,
            ))
        return rows

    @app.get("/api/dashboard/stats", response_model=DashboardStats)
    async def dashboard_stats(
        user: dict[str, Any] = Depends(current_user),
        db: AsyncIOMotorDatabase = Depends(database_dependency),
    ) -> DashboardStats:
        owner = user["_id"]
        total_reports = await db.reports.count_documents({"user_id": owner})
        verdict_counts = {verdict: 0 for verdict in ("True", "False", "Misleading", "Unverified")}
        verdict_rows = await db.reports.aggregate([
            {"$match": {"user_id": owner}},
            {"$unwind": "$claims"},
            {"$group": {"_id": "$claims.verdict", "count": {"$sum": 1}}},
        ]).to_list(length=4)
        for row in verdict_rows:
            if row.get("_id") in verdict_counts:
                verdict_counts[row["_id"]] = row["count"]
        score_rows = await db.reports.aggregate([
            {"$match": {"user_id": owner, "score": {"$ne": None}}},
            {"$group": {"_id": None, "average": {"$avg": "$score"}}},
        ]).to_list(length=1)
        average_score = round(score_rows[0]["average"]) if score_rows else None
        return DashboardStats(
            total_reports=total_reports,
            total_claims=sum(verdict_counts.values()),
            average_score=average_score,
            verdict_counts=verdict_counts,
        )

    @app.get("/api/reports/{report_id}", response_model=StoredAnalysis)
    async def get_report(
        report_id: str,
        user: dict[str, Any] = Depends(current_user),
        db: AsyncIOMotorDatabase = Depends(database_dependency),
    ) -> StoredAnalysis:
        if not ObjectId.is_valid(report_id):
            raise HTTPException(status_code=404, detail="Report not found")
        document = await db.reports.find_one({"_id": ObjectId(report_id), "user_id": user["_id"]})
        if not document:
            raise HTTPException(status_code=404, detail="Report not found")
        document["id"] = str(document.pop("_id"))
        document.pop("user_id", None)
        document["created_at"] = document["created_at"].isoformat()
        return StoredAnalysis.model_validate(document)

    @app.delete("/api/reports/{report_id}", status_code=204, dependencies=[Depends(require_allowed_origin)])
    async def delete_report(
        report_id: str,
        user: dict[str, Any] = Depends(current_user),
        db: AsyncIOMotorDatabase = Depends(database_dependency),
    ) -> Response:
        if not ObjectId.is_valid(report_id):
            raise HTTPException(status_code=404, detail="Report not found")
        result = await db.reports.delete_one({"_id": ObjectId(report_id), "user_id": user["_id"]})
        if result.deleted_count == 0:
            raise HTTPException(status_code=404, detail="Report not found")
        return Response(status_code=204)

    return app


app = create_app()
