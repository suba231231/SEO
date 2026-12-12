# API Reference

All `/api/v1/*` routes (except `/health`, `/ready`, `/api/v1/auth/csrf`, `/api/v1/auth/register`, `/api/v1/auth/login`) require an `access_token` `HttpOnly` cookie. Mutating requests require a matching `X-CSRF-Token` header and `csrf_token` cookie. Interactive OpenAPI docs are served at `/docs`.

## System & Auth
- `GET /health` — Liveness probe
- `GET /ready` — Database readiness probe
- `GET /api/v1/auth/csrf` — Issue CSRF cookie/token
- `POST /api/v1/auth/register` — Register user (Argon2id)
- `POST /api/v1/auth/login` — Login (rate-limited, audit-logged)
- `POST /api/v1/auth/logout` — Clear session cookies
- `GET /api/v1/auth/me` — Current user profile

## Projects, Sites & Audit Logs
- `GET /api/v1/projects`, `POST /api/v1/projects`
- `GET /api/v1/projects/{project_id}`, `PATCH /api/v1/projects/{project_id}`, `DELETE /api/v1/projects/{project_id}`
- `POST /api/v1/projects/{project_id}/sites` (requires `crawl_authorized=true` for target sites)
- `DELETE /api/v1/projects/{project_id}/sites/{site_id}`
- `GET /api/v1/audit-logs`, `GET /api/v1/audit-logs/admin` (admin only)

## Crawling & Technical Audit
- `POST /api/v1/sites/{site_id}/crawls`, `GET /api/v1/sites/{site_id}/crawls`
- `GET /api/v1/crawls/{crawl_id}`, `POST /api/v1/crawls/{crawl_id}/cancel`, `GET /api/v1/crawls/{crawl_id}/pages`
- `POST /api/v1/crawls/{crawl_id}/audit`, `GET /api/v1/crawls/{crawl_id}/issues`
- `PATCH /api/v1/issues/{issue_id}` (`open` | `in_progress` | `fixed` | `ignored`)
- `GET /api/v1/sites/{site_id}/history`

## Keywords, Gaps, Briefs, Linking & Exports
- `POST /api/v1/projects/{project_id}/keywords/extract`, `POST /api/v1/projects/{project_id}/keywords/import-csv`
- `POST /api/v1/projects/{project_id}/keywords/cluster`, `GET /api/v1/projects/{project_id}/clusters`, `GET /api/v1/projects/{project_id}/keywords`
- `POST /api/v1/projects/{project_id}/gaps/analyze`, `GET /api/v1/projects/{project_id}/gaps`
- `POST /api/v1/projects/{project_id}/briefs`, `GET /api/v1/projects/{project_id}/briefs`
- `POST /api/v1/briefs/{brief_id}/draft`, `POST /api/v1/briefs/{brief_id}/score`
- `POST /api/v1/crawls/{crawl_id}/internal-links`, `GET /api/v1/crawls/{crawl_id}/internal-links`
- `GET /api/v1/projects/{project_id}/export/{csv|html|pdf}`
