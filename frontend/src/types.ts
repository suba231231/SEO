export interface User {
  id: string;
  email: string;
  role: string;
  is_active: boolean;
  created_at: string;
}

export interface Site {
  id: string;
  project_id: string;
  base_url: string;
  domain: string;
  site_role: "target" | "competitor";
  crawl_authorized: boolean;
  created_at: string;
}

export interface Project {
  id: string;
  owner_id: string;
  name: string;
  description: string | null;
  business_value_defaults: Record<string, number>;
  created_at: string;
  sites: Site[];
}

export interface CrawlJob {
  id: string;
  site_id: string;
  status: string;
  max_pages: number;
  max_depth: number;
  rate_limit_rps: number;
  pages_crawled: number;
  pages_failed: number;
  discovered_urls_count: number;
  started_at: string | null;
  finished_at: string | null;
  created_at: string;
}

export interface Issue {
  id: string;
  crawl_job_id: string;
  site_id: string;
  check_id: string;
  title: string;
  severity: string;
  status: string;
  affected_urls: string[];
  evidence: Record<string, unknown>;
  why_it_matters: string;
  how_to_fix: string;
  priority_score: number;
  priority_band: "Critical" | "High" | "Medium" | "Low";
  factor_breakdown: Record<string, unknown>;
}

export interface KeywordItem {
  id: string;
  phrase: string;
  source: string;
  intent: "informational" | "navigational" | "commercial" | "transactional";
  intent_confidence: number;
  intent_reason: string;
  needs_review: boolean;
  impressions: number | null;
  clicks: number | null;
  impressions_display: string;
}

export interface ClusterItem {
  id: string;
  label: string;
  representative_keyword: string;
  cohesion_score: number;
  is_outlier_bucket: boolean;
  members: string[];
}

export interface GapResult {
  id: string;
  topic: string;
  intent: string;
  target_coverage: number;
  competitor_coverage: number;
  classification: "Missing" | "Weak" | "Comparable" | "Stronger";
  target_evidence_url: string;
  competitor_evidence_url: string;
  cannibalisation_risk: boolean;
}

export interface Recommendation {
  id: string;
  action_type: string;
  proposed_title: string;
  proposed_slug: string;
  intent: string;
  keywords: string[];
  competitor_evidence_url: string;
  target_evidence_url: string;
  why_it_matters: string;
  priority_score: number;
  priority_band: string;
  factor_breakdown: Record<string, unknown>;
  effort: string;
  internal_links_to_add: string[];
}

export interface GapSummary {
  disclaimer: string;
  gap_threshold: number;
  gaps_by_intent: Record<string, GapResult[]>;
  recommendations: Recommendation[];
}

export interface Brief {
  id: string;
  brief_json: {
    goal: string;
    audience: string;
    primary_keyword: string;
    secondary_keywords: string[];
    intent: string;
    title_options: string[];
    meta_description_options: string[];
    outline: { level: string; heading: string; key_points: string[] }[];
    questions_to_answer: string[];
    subtopics: string[];
    suggested_schema_type: string;
    call_to_action: string;
  };
  draft_sections: { heading: string; body: string }[];
  draft_text: string;
  gate_results: Record<string, { passed: boolean; [key: string]: unknown }>;
  regeneration_attempts: number;
  needs_human_review: boolean;
}

export interface QualityScore {
  total_score: number;
  relevance_score: number;
  intent_match_score: number;
  topic_coverage_score: number;
  readability_score: number;
  fixes: string[];
}

export interface InternalLinkSuggestion {
  id: string;
  source_url: string;
  target_url: string;
  anchor_text: string;
  context_sentence: string;
  relevance_score: number;
  reason: string;
}

export interface CrawlHistoryEntry {
  crawl_job_id: string;
  created_at: string;
  pages_crawled: number;
  health_score: number | null;
  issue_counts_by_band: Record<string, number>;
  verified_fixed_count: number;
}
