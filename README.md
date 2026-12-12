# AI-Powered SEO Intelligence & Content Optimization Engine

A self-hosted, security-hardened SEO intelligence platform that safely crawls websites, runs technical and content audits, discovers and clusters keywords, classifies search intent, performs competitor content-gap analysis, generates schema-validated SEO briefs with anti-stuffing quality gates, suggests internal links, and ranks all recommendations by business impact.

## Quickstart

### With Docker Compose (Recommended)
```bash
cp .env.example .env
# Edit .env to set a strong 32+ character JWT_SECRET_KEY
docker compose up --build
```
- Dashboard: `http://localhost:5173`
- API & OpenAPI Docs: `http://localhost:8000/docs`

### Local Development (Without Docker)
```powershell
.\scripts\start.ps1
# In a second terminal:
cd frontend && npm install && npm run dev
```

### Demo & Sample Reports
```powershell
.\.venv\Scripts\python.exe scripts\demo_seed.py
```
Generates `docs/sample-audit-report.html` and `docs/sample-audit-report.pdf` from a real crawl + audit + gap analysis run against the local fixture sites.

## Verification Summary (Real Runs)
- **Pytest Suite**: `53 passed` in `26.52s`, `90%` overall coverage across `backend/app`.
- **200-Page Crawl Performance**: `200 pages in 8.10s`, peak traced memory `4.17 MB`.
- **Intent Classifier (120 hand-labelled keywords)**: `98.33%` accuracy, `0.9832` macro-F1.
- **Static Analysis (`bandit -r backend/app -ll`)**: `0` Medium/High issues across `5,368` lines of code.
- **Dependency Audit (`pip-audit`)**: `No known vulnerabilities found`.
- **Frontend Build (`npm run build`)**: `tsc && vite build` passed in `646ms`.

## Documentation
- [Architecture](docs/architecture.md)
- [API Reference](docs/api.md)
- [Scoring & Gap-Analysis Methodology](docs/methodology.md)
- [Security Notes](docs/security.md)
- [User Guide](docs/user-guide.md)
- [Known Limitations](docs/known-limitations.md)
- [Architectural Decisions](docs/decisions.md)
