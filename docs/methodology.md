# Scoring & Gap-Analysis Methodology

## 1. Priority Scoring (0–100)
`Priority = 100 × (0.40 × BusinessImpact + 0.25 × Severity + 0.20 × Reach + 0.15 × Ease) × Confidence`

- **BusinessImpact (0–1)**: `page_value × intent_value` (e.g., pricing/product 1.0, category 0.8, blog 0.5, legal 0.1; transactional 1.0, commercial 0.8, informational 0.5, navigational 0.3).
- **Severity (0–1)**: Critical 1.0, High 0.75, Medium 0.50, Low 0.25.
- **Reach (0–1)**: Share of live pages affected (or imported impressions when available; labeled as a proxy when impressions are absent).
- **Ease (0–1)**: `1 - normalized_effort`.
- **Bands**: Critical `75+`, High `55–74`, Medium `35–54`, Low `<35`. Site-wide `noindex` or `robots.txt` blocks are always **Critical**.

## 2. Competitor Content Coverage (0–1)
For each cleaned topic `T` and site `S`:
`Coverage(T, S) = 0.40 × PassageSim + 0.25 × TitleHeadingPresence + 0.20 × DepthOfTreatment + 0.15 × InternalLinkSupport`

- **Classification** (`gap_threshold = 0.15`):
  - **Missing**: `target_coverage < 0.15` and `competitor_coverage >= 0.25`
  - **Weak**: `target_coverage >= 0.15` and `(competitor_coverage - target_coverage) >= 0.15`
  - **Comparable**: `|competitor_coverage - target_coverage| < 0.15`
  - **Stronger**: `(target_coverage - competitor_coverage) >= 0.15`
- **Important**: This measures on-site content coverage across crawled public pages, **not** actual search rankings or traffic.

## 3. Content Quality Score (0–100) & Anti-Stuffing Gates
- **Sub-scores**: Relevance `30`, Intent Match `25`, Topic Coverage `30`, Readability `15` (Flesch Reading Ease). Keyword density > `2%` penalizes Relevance so stuffing never raises the score.
- **Automatic Gates**: Primary density `<= 2%` (no stacked keywords), inter-section/sentence similarity `<= 0.90`, repeated 5-gram cap, brief alignment `>= 0.50`, existing site similarity `< 0.85`, no `>= 8`-word competitor copies, and `[NEEDS SOURCE]` tagging on unsupported claims.
