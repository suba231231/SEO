# System Architecture

```mermaid
flowchart LR
    UI["React + TypeScript + Vite Dashboard"] -->|HttpOnly Cookie + X-CSRF-Token| API["FastAPI Backend"]
    API -->|SQLAlchemy 2.0 Async| DB[("PostgreSQL 16 + pgvector")]
    API -->|Rate Limit & Queue| Redis[("Redis 7")]
    API -->|SSRF-Hardened SafeHttpClient| Web["Target & Competitor Sites"]
    API -->|Embeddings & Clustering| NLP["Sentence Embeddings + Agglomerative Clustering"]
    API -->|Delimited Untrusted Prompts| LLM["Provider-Neutral LLM / Template Fallback"]
```

## Components
- **Backend (`backend/app`)**: FastAPI application with async SQLAlchemy 2.0, Alembic migrations (`0001`–`0006`), Argon2id + JWT `HttpOnly` cookie auth, double-submit CSRF, and RBAC ownership checks.
- **SSRF-Safe Crawler (`backend/app/security/ssrf.py`, `backend/app/services/crawler.py`)**: Resolves DNS once, blocks private/loopback/link-local/metadata/IPv4-mapped IPv6 addresses, connects to the pinned IP with `sni_hostname`, re-validates up to 5 redirects, enforces a 5 MB streaming + decompressed cap, and parses XML sitemaps with `defusedxml`.
- **Audit & Scoring (`backend/app/services/auditor.py`, `scoring.py`)**: Evaluates 17+ technical checks, scores priority using business impact, severity, reach, ease, and confidence, and verifies fixed issues on re-crawl.
- **Keywords, Intent & Gaps (`backend/app/services/keywords.py`, `gap_analysis.py`)**: Extracts/imports keywords, clusters with outlier separation, classifies intent, and computes 0–1 competitor topic coverage.
- **Briefs, Gates & Linking (`backend/app/services/briefs.py`, `content_gates.py`)**: Generates schema-validated briefs, enforces 7 anti-stuffing/uniqueness/source gates with targeted section regeneration, scores content 0–100, and suggests internal links.
- **Frontend (`frontend/src`)**: 9-view React dashboard with SVG health gauge, intent bars, filters, and CSV/HTML/PDF exports.
