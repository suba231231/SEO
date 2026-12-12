import sqlite3
import uuid
import pytest
from alembic import command
from alembic.config import Config
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.audit_log import AuditLog
from app.models.project import Site
from app.models.user import User
from app.security.passwords import hash_password


async def register_user(
    client: AsyncClient, email: str, password: str = "StrongPass123!"
) -> str:
    resp = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["csrf_token"]


@pytest.mark.asyncio
async def test_health_and_security_headers(client: AsyncClient) -> None:
    r1 = await client.get("/health")
    assert r1.status_code == 200
    assert r1.json() == {"status": "ok"}
    assert r1.headers["x-content-type-options"] == "nosniff"
    assert r1.headers["x-frame-options"] == "DENY"
    assert "default-src 'self'" in r1.headers["content-security-policy"]

    r2 = await client.get("/ready")
    assert r2.status_code == 200
    assert r2.json()["database"] == "ok"


@pytest.mark.asyncio
async def test_register_login_cookies_and_csrf_protection(client: AsyncClient) -> None:
    # Unauthenticated /me fails
    assert (await client.get("/api/v1/auth/me")).status_code == 401

    csrf = await register_user(client, "alice@example.com")
    set_cookie_headers = client.cookies
    assert "access_token" in set_cookie_headers
    assert "csrf_token" in set_cookie_headers

    me = await client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == "alice@example.com"
    assert me.json()["role"] == "user"

    # Mutating without CSRF header fails with 403
    no_csrf = await client.post("/api/v1/projects", json={"name": "No CSRF"})
    assert no_csrf.status_code == 403

    # Mutating with valid CSRF header succeeds
    with_csrf = await client.post(
        "/api/v1/projects",
        json={"name": "Alice SEO"},
        headers={"X-CSRF-Token": csrf},
    )
    assert with_csrf.status_code == 201

    # Logout requires CSRF and clears session
    assert (await client.post("/api/v1/auth/logout")).status_code == 403
    out = await client.post(
        "/api/v1/auth/logout", headers={"X-CSRF-Token": csrf}
    )
    assert out.status_code == 200
    assert (await client.get("/api/v1/auth/me")).status_code == 401


@pytest.mark.asyncio
async def test_login_rate_limiting_and_audit_log(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await register_user(client, "bob@example.com", "ValidPass123!")
    client.cookies.clear()

    limit = get_settings().rate_limit_login_per_min
    for _ in range(limit):
        resp = await client.post(
            "/api/v1/auth/login",
            json={"email": "bob@example.com", "password": "WrongPassword!"},
        )
        assert resp.status_code == 401

    blocked = await client.post(
        "/api/v1/auth/login",
        json={"email": "bob@example.com", "password": "WrongPassword!"},
    )
    assert blocked.status_code == 429

    logs = (
        await db_session.execute(
            select(AuditLog).where(AuditLog.action == "user.login_failed")
        )
    ).scalars().all()
    assert len(logs) == limit


@pytest.mark.asyncio
async def test_cross_user_project_isolation_and_site_authorization(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    # User A creates project + authorized target site
    csrf_a = await register_user(client, "owner@example.com")
    proj_resp = await client.post(
        "/api/v1/projects",
        json={"name": "Owner Project"},
        headers={"X-CSRF-Token": csrf_a},
    )
    assert proj_resp.status_code == 201
    project_id = proj_resp.json()["id"]

    # Target site without crawl_authorized=True is rejected
    unauth_site = await client.post(
        f"/api/v1/projects/{project_id}/sites",
        json={"base_url": "https://example.com", "site_role": "target", "crawl_authorized": False},
        headers={"X-CSRF-Token": csrf_a},
    )
    assert unauth_site.status_code == 400

    # URL with credentials is rejected
    cred_site = await client.post(
        f"/api/v1/projects/{project_id}/sites",
        json={"base_url": "https://user:pass@example.com", "site_role": "target", "crawl_authorized": True},
        headers={"X-CSRF-Token": csrf_a},
    )
    assert cred_site.status_code == 422

    # Valid authorized target site succeeds
    site_resp = await client.post(
        f"/api/v1/projects/{project_id}/sites",
        json={"base_url": "https://example.com", "site_role": "target", "crawl_authorized": True},
        headers={"X-CSRF-Token": csrf_a},
    )
    assert site_resp.status_code == 201
    site_id = site_resp.json()["id"]

    # Switch to User B
    client.cookies.clear()
    csrf_b = await register_user(client, "attacker@example.com")

    # User B cannot list, read, update, delete, or add sites to User A's project
    assert (await client.get("/api/v1/projects")).json() == []
    assert (await client.get(f"/api/v1/projects/{project_id}")).status_code == 403
    assert (
        await client.patch(
            f"/api/v1/projects/{project_id}",
            json={"name": "Hijacked"},
            headers={"X-CSRF-Token": csrf_b},
        )
    ).status_code == 403
    assert (
        await client.delete(
            f"/api/v1/projects/{project_id}",
            headers={"X-CSRF-Token": csrf_b},
        )
    ).status_code == 403
    assert (
        await client.post(
            f"/api/v1/projects/{project_id}/sites",
            json={"base_url": "https://evil.com", "site_role": "competitor"},
            headers={"X-CSRF-Token": csrf_b},
        )
    ).status_code == 403

    # Regular user cannot access admin audit logs
    assert (await client.get("/api/v1/audit-logs/admin")).status_code == 403

    # Log back in as User A and delete project -> cascades sites + logs deletion
    client.cookies.clear()
    login_a = await client.post(
        "/api/v1/auth/login",
        json={"email": "owner@example.com", "password": "StrongPass123!"},
    )
    csrf_a2 = login_a.json()["csrf_token"]
    del_resp = await client.delete(
        f"/api/v1/projects/{project_id}", headers={"X-CSRF-Token": csrf_a2}
    )
    assert del_resp.status_code == 204

    remaining_site = (
        await db_session.execute(select(Site).where(Site.id == uuid.UUID(site_id)))
    ).scalar_one_or_none()
    assert remaining_site is None


@pytest.mark.asyncio
async def test_admin_rbac_audit_logs(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    admin_user = User(
        email="admin@example.com",
        password_hash=hash_password("AdminSecret123!"),
        role="admin",
    )
    db_session.add(admin_user)
    await db_session.commit()

    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": "AdminSecret123!"},
    )
    assert login_resp.status_code == 200

    admin_logs = await client.get("/api/v1/audit-logs/admin")
    assert admin_logs.status_code == 200
    assert any(item["action"] == "user.login" for item in admin_logs.json())


def test_alembic_migration_upgrade_head(tmp_path, monkeypatch) -> None:
    db_file = tmp_path / "alembic_test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{db_file}")
    get_settings.cache_clear()

    cfg = Config("alembic.ini")
    command.upgrade(cfg, "head")

    conn = sqlite3.connect(db_file)
    tables = {
        row[0]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    }
    conn.close()
    get_settings.cache_clear()

    assert {"users", "projects", "sites", "audit_logs"}.issubset(tables)
