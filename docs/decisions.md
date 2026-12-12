# Recorded Architectural Decisions & Assumptions

## Phase 1: Setup, Database & Authentication

1. **Session & CSRF Protection**:
   - Authentication uses an `HS256` JWT stored in an `HttpOnly`, `SameSite=Lax` cookie (`access_token`).
   - Mutating endpoints (`POST`, `PUT`, `PATCH`, `DELETE`) on authenticated routes and `/api/v1/auth/logout` enforce double-submit CSRF protection (`csrf_token` cookie must match `X-CSRF-Token` header).
   - `login` and `register` issue both `access_token` and `csrf_token` cookies so clients immediately have a valid CSRF token without extra round-trips; `GET /api/v1/auth/csrf` is also available.
   - `COOKIE_SECURE` defaults to `false` in `.env.example` for local `http://localhost` development and must be `true` in production HTTPS deployments.

2. **Database & Local Testing**:
   - Production & Docker Compose use PostgreSQL 16 with `pgvector` and Redis 7.
   - Because Docker/PostgreSQL/Redis may not be running natively on every developer laptop (including the Windows host used for initial build), `app/db.py` and `tests/conftest.py` support `TEST_DATABASE_URL` (defaulting to `sqlite+aiosqlite` in tests if Postgres is not specified) and an in-memory sliding-window fallback in `RateLimiter` when Redis is unreachable.

3. **Project & Site Authorization**:
   - Every project belongs to `owner_id`. Non-admin users can only access or mutate their own projects and sites.
   - Adding a `target` site requires `crawl_authorized=true` (Section 5.4 compliance), recording `authorized_at` timestamp.

4. **UI Direction (Phase 7)**:
   - Per user feedback ("make ui better"), the Phase 7 React + TypeScript + Vite dashboard will feature a refined, modern analytics aesthetic with clear visual hierarchy, responsive data tables, accessible color contrast, interactive filters, and polished loading/empty/error states.
