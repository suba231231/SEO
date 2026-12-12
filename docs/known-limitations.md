# Known Limitations

1. **No Live Search Engine Metrics**: Without an imported Google Search Console or Keyword Planner CSV, search volume and impressions are not available and are explicitly labeled `"not available"`.
2. **On-Site Coverage vs. Rankings**: Competitor gap analysis measures on-site topical coverage and depth across crawled public pages, not actual search engine rankings or backlink authority.
3. **JavaScript-Rendered Sites**: Playwright rendering is off by default (`use_playwright=false`); sites that rely exclusively on client-side rendering without SSR/prerendering will have minimal extracted text in HTTP-only mode.
4. **Local Embedding Fallback**: When `sentence-transformers` is not installed (or blocked by OS policy), the platform uses a deterministic 384-dimensional hashed n-gram embedding fallback; semantic recall is strongest when `sentence-transformers` (`all-MiniLM-L6-v2`) is active in Docker/Linux.
5. **Single-Host Concurrency**: Default local execution uses FastAPI `BackgroundTasks` for crawl jobs; high-volume production deployments should run the dedicated Redis worker container.
