from typing import Any

from bson import ObjectId
from fastapi.testclient import TestClient
from pymongo.errors import DuplicateKeyError

from src.backend.config import Settings
from src.backend.main import create_app

ORIGIN = "http://localhost:5173"


class InsertResult:
    def __init__(self, inserted_id: ObjectId) -> None:
        self.inserted_id = inserted_id


class FakeUsers:
    def __init__(self) -> None:
        self.items: dict[str, dict[str, Any]] = {}
        self.indexes: list[tuple[str, bool, str]] = []

    async def create_index(self, field: str, unique: bool, name: str) -> str:
        self.indexes.append((field, unique, name))
        return name

    async def insert_one(self, document: dict[str, Any]) -> InsertResult:
        if document["email"] in self.items:
            raise DuplicateKeyError("duplicate")
        stored = dict(document)
        stored["_id"] = ObjectId()
        self.items[stored["email"]] = stored
        return InsertResult(stored["_id"])

    async def find_one(self, query: dict[str, Any], projection: dict[str, int] | None = None) -> dict[str, Any] | None:
        if "email" in query:
            item = self.items.get(query["email"])
        else:
            item = next((user for user in self.items.values() if user["_id"] == query.get("_id")), None)
        if item is None:
            return None
        result = dict(item)
        if projection and projection.get("password_hash") == 0:
            result.pop("password_hash", None)
        return result


class FakeDatabase:
    def __init__(self) -> None:
        self.users = FakeUsers()


def make_client(database: FakeDatabase | None = None) -> TestClient:
    settings = Settings(
        frontend_url=ORIGIN,
        jwt_secret="a-test-secret-that-is-long-enough-123456",
        auth_cookie_secure=False,
        auth_login_rate_limit=20,
        auth_signup_rate_limit=20,
    )
    app = create_app(settings, manage_database=False)
    app.state.database = database or FakeDatabase()
    return TestClient(app)


def test_signup_sets_http_only_cookie_and_creates_account() -> None:
    with make_client() as client:
        response = client.post(
            "/api/v1/auth/signup",
            headers={"Origin": ORIGIN},
            json={"email": "Student@example.com", "password": "CapstonePass9!", "name": "Student"},
        )
        assert response.status_code == 201
        assert response.json()["email"] == "student@example.com"
        cookie = response.headers["set-cookie"].lower()
        assert "httponly" in cookie
        assert "samesite=lax" in cookie
        assert "secure" not in cookie
        assert "password" not in response.json()


def test_signup_rejects_weak_password() -> None:
    with make_client() as client:
        response = client.post(
            "/api/v1/auth/signup",
            headers={"Origin": ORIGIN},
            json={"email": "student@example.com", "password": "weakpassword", "name": "Student"},
        )
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "validation_error"


def test_login_uses_generic_invalid_credentials_message() -> None:
    with make_client() as client:
        response = client.post(
            "/api/v1/auth/login",
            headers={"Origin": ORIGIN},
            json={"email": "missing@example.com", "password": "incorrect"},
        )
        assert response.status_code == 401
        assert response.json()["error"]["message"] == "invalid email or password"


def test_login_me_and_logout_flow() -> None:
    with make_client() as client:
        created = client.post(
            "/api/v1/auth/signup",
            headers={"Origin": ORIGIN},
            json={"email": "student@example.com", "password": "CapstonePass9!", "name": "Student"},
        )
        assert created.status_code == 201
        logged_in = client.post(
            "/api/v1/auth/login",
            headers={"Origin": ORIGIN},
            json={"email": "student@example.com", "password": "CapstonePass9!"},
        )
        assert logged_in.status_code == 200
        me = client.get("/api/v1/auth/me")
        assert me.status_code == 200
        assert me.json()["name"] == "Student"
        logout = client.post("/api/v1/auth/logout", headers={"Origin": ORIGIN})
        assert logout.status_code == 200
        assert client.get("/api/v1/auth/me").status_code == 401


def test_state_change_requires_allowed_origin() -> None:
    with make_client() as client:
        response = client.post(
            "/api/v1/auth/signup",
            headers={"Origin": "https://attacker.example"},
            json={"email": "student@example.com", "password": "CapstonePass9!", "name": "Student"},
        )
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "origin_forbidden"


def test_signup_is_rate_limited() -> None:
    settings = Settings(
        frontend_url=ORIGIN,
        jwt_secret="a-test-secret-that-is-long-enough-123456",
        auth_cookie_secure=False,
        auth_signup_rate_limit=1,
    )
    app = create_app(settings, manage_database=False)
    app.state.database = FakeDatabase()
    with TestClient(app, client=("127.0.0.2", 12345)) as client:
        first = client.post(
            "/api/v1/auth/signup",
            headers={"Origin": ORIGIN},
            json={"email": "one@example.com", "password": "CapstonePass9!", "name": "One"},
        )
        second = client.post(
            "/api/v1/auth/signup",
            headers={"Origin": ORIGIN},
            json={"email": "two@example.com", "password": "CapstonePass9!", "name": "Two"},
        )
        assert first.status_code == 201
        assert second.status_code == 429
        assert second.json()["error"]["code"] == "rate_limited"


def test_unexpected_exception_never_returns_traceback() -> None:
    class BrokenUsers(FakeUsers):
        async def find_one(self, query: dict[str, Any], projection: dict[str, int] | None = None) -> None:
            raise RuntimeError("sensitive database detail")

    db = FakeDatabase()
    db.users = BrokenUsers()
    with TestClient(create_app(Settings(frontend_url=ORIGIN, jwt_secret="a-test-secret-that-is-long-enough-123456", auth_cookie_secure=False), manage_database=False), raise_server_exceptions=False) as client:
        client.app.state.database = db
        response = client.post(
            "/api/v1/auth/login",
            headers={"Origin": ORIGIN},
            json={"email": "student@example.com", "password": "CapstonePass9!"},
        )
        assert response.status_code == 500
        assert "sensitive database detail" not in response.text
        assert "Traceback" not in response.text


def test_database_routes_return_503_when_database_is_unavailable() -> None:
    settings = Settings(
        frontend_url=ORIGIN,
        jwt_secret="a-test-secret-that-is-long-enough-123456",
        auth_cookie_secure=False,
    )
    with TestClient(create_app(settings, manage_database=False)) as client:
        response = client.post(
            "/api/v1/auth/signup",
            headers={"Origin": ORIGIN},
            json={"email": "student@example.com", "password": "CapstonePass9!", "name": "Student"},
        )
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "service_unavailable"


def test_health_reports_database_down_when_unavailable() -> None:
    settings = Settings(
        frontend_url=ORIGIN,
        jwt_secret="a-test-secret-that-is-long-enough-123456",
        auth_cookie_secure=False,
    )
    with TestClient(create_app(settings, manage_database=False)) as client:
        response = client.get("/health")
        assert response.status_code == 503
        assert response.json() == {"status": "degraded", "database": "down"}
