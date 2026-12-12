import React, { Suspense, lazy, useEffect, useMemo, useRef, useState } from "react";
import { AnimatePresence, MotionConfig, motion } from "motion/react";
import { apiFetch } from "./api/client";
import { AuthView } from "./components/AuthView";
import { CommandItem, CommandPalette } from "./components/layout/CommandPalette";
import { Sidebar, ViewId } from "./components/layout/Sidebar";
import { TopBar } from "./components/layout/TopBar";
import { Button } from "./components/ui/Button";
import { EmptyState } from "./components/ui/EmptyState";
import { useToast } from "./components/ui/Overlays";
import { Skeleton } from "./components/ui/ProgressBar";
import { useTheme } from "./context/ThemeContext";
import type {
  Brief,
  ClusterItem,
  CrawlHistoryEntry,
  CrawlJob,
  GapSummary,
  InternalLinkSuggestion,
  Issue,
  KeywordItem,
  Project,
  QualityScore,
  User,
} from "./types";

const OverviewPage = lazy(() => import("./pages/OverviewPage").then((m) => ({ default: m.OverviewPage })));
const CrawlJobsPage = lazy(() => import("./pages/CrawlJobsPage").then((m) => ({ default: m.CrawlJobsPage })));
const IssuesPage = lazy(() => import("./pages/IssuesPage").then((m) => ({ default: m.IssuesPage })));
const KeywordClustersPage = lazy(() => import("./pages/KeywordClustersPage").then((m) => ({ default: m.KeywordClustersPage })));
const IntentDistributionPage = lazy(() => import("./pages/IntentDistributionPage").then((m) => ({ default: m.IntentDistributionPage })));
const CompetitorGapsPage = lazy(() => import("./pages/CompetitorGapsPage").then((m) => ({ default: m.CompetitorGapsPage })));
const BriefsQualityPage = lazy(() => import("./pages/BriefsQualityPage").then((m) => ({ default: m.BriefsQualityPage })));
const InternalLinkingPage = lazy(() => import("./pages/InternalLinkingPage").then((m) => ({ default: m.InternalLinkingPage })));
const HistoryExportsPage = lazy(() => import("./pages/HistoryExportsPage").then((m) => ({ default: m.HistoryExportsPage })));

export function App() {
  const { toggleTheme } = useTheme();
  const { pushToast } = useToast();

  const [user, setUser] = useState<User | null>(null);
  const [authChecked, setAuthChecked] = useState(false);
  const [view, setView] = useState<ViewId>("overview");
  const [collapsed, setCollapsed] = useState(() => {
    try {
      return localStorage.getItem("seo_ui_sidebar_collapsed") === "true";
    } catch {
      return false;
    }
  });
  const [cmdOpen, setCmdOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState("");
  const [crawls, setCrawls] = useState<CrawlJob[]>([]);
  const [selectedCrawlId, setSelectedCrawlId] = useState("");
  const [issues, setIssues] = useState<Issue[]>([]);
  const [keywords, setKeywords] = useState<KeywordItem[]>([]);
  const [clusters, setClusters] = useState<ClusterItem[]>([]);
  const [targetCrawlId, setTargetCrawlId] = useState("");
  const [compCrawlId, setCompCrawlId] = useState("");
  const [gapSummary, setGapSummary] = useState<GapSummary | null>(null);
  const [briefs, setBriefs] = useState<Brief[]>([]);
  const [linkSuggestions, setLinkSuggestions] = useState<InternalLinkSuggestion[]>([]);
  const [history, setHistory] = useState<CrawlHistoryEntry[]>([]);

  const selectedProject = useMemo(
    () => projects.find((p) => p.id === selectedProjectId) || null,
    [projects, selectedProjectId]
  );

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setCmdOpen((o) => !o);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const authCheckStarted = useRef(false);
  useEffect(() => {
    if (authCheckStarted.current) return;
    authCheckStarted.current = true;
    const hasSessionCookie = document.cookie.split("; ").some((c) => c.startsWith("csrf_token="));
    if (!hasSessionCookie) {
      setUser(null);
      setAuthChecked(true);
      return;
    }
    apiFetch<User>("/api/v1/auth/me").then(setUser).catch(() => setUser(null)).finally(() => setAuthChecked(true));
  }, []);

  useEffect(() => {
    if (user) loadProjects();
  }, [user]);

  useEffect(() => {
    if (selectedProject) refreshProjectData(selectedProject);
  }, [selectedProjectId, projects]);

  const toggleCollapse = () => {
    setCollapsed((prev) => {
      const next = !prev;
      try {
        localStorage.setItem("seo_ui_sidebar_collapsed", String(next));
      } catch {
        // ignore
      }
      return next;
    });
  };

  async function loadProjects() {
    try {
      const list = await apiFetch<Project[]>("/api/v1/projects");
      setProjects(list);
      if (list.length > 0 && !list.some((p) => p.id === selectedProjectId)) {
        setSelectedProjectId(list[0].id);
      }
    } catch (err) {
      setError((err as Error).message);
    }
  }

  async function refreshProjectData(proj: Project, preferredCrawlId?: string) {
    setLoading(true);
    setError(null);
    try {
      const allCrawls: CrawlJob[] = [];
      for (const s of proj.sites) {
        allCrawls.push(...(await apiFetch<CrawlJob[]>(`/api/v1/sites/${s.id}/crawls`)));
      }
      allCrawls.sort((a, b) => b.created_at.localeCompare(a.created_at));
      setCrawls(allCrawls);

      const targetSiteIds = new Set(proj.sites.filter((s) => s.site_role === "target").map((s) => s.id));
      const compSiteIds = new Set(proj.sites.filter((s) => s.site_role === "competitor").map((s) => s.id));
      const chosenId = preferredCrawlId ?? selectedCrawlId;
      const latestTarget =
        (chosenId ? allCrawls.find((c) => c.id === chosenId && targetSiteIds.has(c.site_id)) : undefined) ||
        allCrawls.find((c) => targetSiteIds.has(c.site_id) && c.pages_crawled > 0) ||
        allCrawls.find((c) => targetSiteIds.has(c.site_id));
      const latestComp =
        allCrawls.find((c) => compSiteIds.has(c.site_id) && c.pages_crawled > 0) ||
        allCrawls.find((c) => compSiteIds.has(c.site_id));

      if (latestTarget) {
        setSelectedCrawlId(latestTarget.id);
        setTargetCrawlId(latestTarget.id);
        const [iss, links] = await Promise.all([
          apiFetch<Issue[]>(`/api/v1/crawls/${latestTarget.id}/issues`),
          apiFetch<InternalLinkSuggestion[]>(`/api/v1/crawls/${latestTarget.id}/internal-links`),
        ]);
        setIssues(iss);
        setLinkSuggestions(links);
      } else {
        setIssues([]);
        setLinkSuggestions([]);
      }
      if (latestComp) setCompCrawlId(latestComp.id);
      const historySiteId = latestTarget?.site_id || proj.sites.find((s) => s.site_role === "target")?.id;
      setHistory(historySiteId ? await apiFetch<CrawlHistoryEntry[]>(`/api/v1/sites/${historySiteId}/history`) : []);

      const [kws, cls, gaps, brfs] = await Promise.all([
        apiFetch<KeywordItem[]>(`/api/v1/projects/${proj.id}/keywords`),
        apiFetch<ClusterItem[]>(`/api/v1/projects/${proj.id}/clusters`),
        apiFetch<GapSummary>(`/api/v1/projects/${proj.id}/gaps`),
        apiFetch<Brief[]>(`/api/v1/projects/${proj.id}/briefs`),
      ]);
      setKeywords(kws);
      setClusters(cls);
      setGapSummary(gaps);
      setBriefs(brfs);
    } catch (err) {
      const msg = (err as Error).message;
      setError(msg);
      pushToast(msg, "error");
    } finally {
      setLoading(false);
    }
  }

  async function runWithToast(fn: () => Promise<void>, successMsg?: string, preferredCrawlId?: string) {
    try {
      await fn();
      if (selectedProject) await refreshProjectData(selectedProject, preferredCrawlId);
      if (successMsg) pushToast(successMsg, "success");
    } catch (err) {
      pushToast((err as Error).message, "error");
    }
  }

  const commands: CommandItem[] = [
    { id: "nav-overview", label: "Go to Overview", group: "Navigation", onRun: () => setView("overview") },
    { id: "nav-crawls", label: "Go to Crawl Jobs", group: "Navigation", onRun: () => setView("crawls") },
    { id: "nav-issues", label: "Go to Issues", group: "Navigation", onRun: () => setView("issues") },
    { id: "nav-clusters", label: "Go to Keyword Clusters", group: "Navigation", onRun: () => setView("clusters") },
    { id: "nav-intent", label: "Go to Intent Distribution", group: "Navigation", onRun: () => setView("intent") },
    { id: "nav-gaps", label: "Go to Competitor Gaps", group: "Navigation", onRun: () => setView("gaps") },
    { id: "nav-briefs", label: "Go to Briefs & Quality", group: "Navigation", onRun: () => setView("briefs") },
    { id: "nav-linking", label: "Go to Internal Linking", group: "Navigation", onRun: () => setView("linking") },
    { id: "nav-history", label: "Go to History & Exports", group: "Navigation", onRun: () => setView("history") },
    { id: "act-theme", label: "Toggle Dark / Light Theme", group: "Actions", onRun: toggleTheme },
  ];

  if (!authChecked) {
    return (
      <div style={{ padding: 32, maxWidth: 960, margin: "0 auto", display: "grid", gap: 16 }}>
        <Skeleton height={48} />
        <Skeleton height={220} />
      </div>
    );
  }
  if (!user) return <AuthView onAuthenticated={setUser} />;

  return (
    <MotionConfig reducedMotion="user">
      <div className={`app-shell ${collapsed ? "collapsed" : ""}`}>
        <Sidebar
          view={view}
          onSelect={setView}
          collapsed={collapsed}
          onToggleCollapse={toggleCollapse}
          openIssueCount={issues.filter((i) => i.status === "open").length}
          user={user}
        />

        <div className="main-col">
          <TopBar
            projects={projects}
            selectedProjectId={selectedProjectId}
            onSelectProject={setSelectedProjectId}
            onCreateProject={async (name) => {
              const created = await apiFetch<Project>("/api/v1/projects", {
                method: "POST",
                body: JSON.stringify({ name }),
              });
              setProjects((prev) => [created, ...prev]);
              setSelectedProjectId(created.id);
              pushToast(`Project "${created.name}" created`, "success");
            }}
            onRenameProject={async (id, name) => {
              const updated = await apiFetch<Project>(`/api/v1/projects/${id}`, {
                method: "PATCH",
                body: JSON.stringify({ name }),
              });
              setProjects((prev) => prev.map((p) => (p.id === id ? updated : p)));
              pushToast(`Project renamed to "${updated.name}"`, "success");
            }}
            onDeleteProject={async (id) => {
              await apiFetch(`/api/v1/projects/${id}`, { method: "DELETE" });
              setProjects((prev) => {
                const next = prev.filter((p) => p.id !== id);
                setSelectedProjectId(next[0]?.id || "");
                return next;
              });
              pushToast("Project deleted", "success");
            }}
            onOpenCommandPalette={() => setCmdOpen(true)}
            user={user}
            onLogout={async () => {
              await apiFetch("/api/v1/auth/logout", { method: "POST" });
              setUser(null);
              setProjects([]);
            }}
          />

          <main className="page-container">
            {error && (
              <div className="ui-card row between" role="alert" style={{ marginBottom: 16, borderColor: "var(--color-danger)" }}>
                <span style={{ color: "var(--color-danger)", fontSize: "var(--text-sm)" }}>{error}</span>
                {selectedProject && (
                  <Button size="sm" variant="secondary" onClick={() => refreshProjectData(selectedProject)}>
                    Retry
                  </Button>
                )}
              </div>
            )}

            {!selectedProject ? (
              <EmptyState
                title="Welcome to SEO Intelligence"
                description="Create your first project from the top bar to start crawling, auditing, and analyzing competitor gaps."
              />
            ) : (
              <Suspense fallback={<Skeleton height={320} />}>
                <AnimatePresence mode="wait">
                  <motion.div
                    key={view}
                    initial={{ opacity: 0, y: 8 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0 }}
                    transition={{ duration: 0.2, ease: [0.22, 1, 0.36, 1] }}
                  >
                    {view === "overview" && (
                      <OverviewPage
                        project={selectedProject}
                        crawls={crawls}
                        issues={issues}
                        keywords={keywords}
                        clusters={clusters}
                        gapSummary={gapSummary}
                        history={history}
                        loading={loading}
                        onRunCrawl={() => {
                          const target = selectedProject.sites.find((s) => s.site_role === "target") || selectedProject.sites[0];
                          if (target) {
                            runWithToast(
                              () => apiFetch(`/api/v1/sites/${target.id}/crawls`, { method: "POST", body: JSON.stringify({ max_pages: 50, max_depth: 4, rate_limit_rps: 5.0 }) }),
                              "Crawl started"
                            );
                          }
                        }}
                        onGoToCrawls={() => setView("crawls")}
                      />
                    )}
                    {view === "crawls" && (
                      <CrawlJobsPage
                        project={selectedProject}
                        crawls={crawls}
                        onAddSite={async (url, role, authorized) => {
                          await apiFetch(`/api/v1/projects/${selectedProject.id}/sites`, {
                            method: "POST",
                            body: JSON.stringify({ base_url: url, site_role: role, crawl_authorized: authorized }),
                          });
                          await loadProjects();
                          pushToast("Site added to project", "success");
                        }}
                        onStartCrawl={async (siteId) => {
                          try {
                            const created = await apiFetch<CrawlJob>(`/api/v1/sites/${siteId}/crawls`, {
                              method: "POST",
                              body: JSON.stringify({ max_pages: 50, max_depth: 4, rate_limit_rps: 5.0 }),
                            });
                            if (selectedProject) await refreshProjectData(selectedProject, created.id);
                            pushToast("Crawl job started", "success");
                          } catch (err) {
                            pushToast((err as Error).message, "error");
                          }
                        }}
                        onDeleteSite={async (siteId) => {
                          try {
                            await apiFetch(`/api/v1/projects/${selectedProject.id}/sites/${siteId}`, { method: "DELETE" });
                            await loadProjects();
                            pushToast("Site removed from project", "success");
                          } catch (err) {
                            pushToast((err as Error).message, "error");
                          }
                        }}
                        onCancelCrawl={(crawlId) =>
                          runWithToast(() => apiFetch(`/api/v1/crawls/${crawlId}/cancel`, { method: "POST" }), "Crawl cancelled")
                        }
                        onDeleteCrawl={(crawlId) =>
                          runWithToast(() => apiFetch(`/api/v1/crawls/${crawlId}`, { method: "DELETE" }), "Crawl deleted")
                        }
                        onClearEmptyCrawls={(crawlIds) =>
                          runWithToast(async () => {
                            await Promise.all(crawlIds.map((id) => apiFetch(`/api/v1/crawls/${id}`, { method: "DELETE" })));
                          }, `Cleared ${crawlIds.length} empty/failed crawl(s)`)
                        }
                        onRunAudit={(crawlId) =>
                          runWithToast(() => apiFetch(`/api/v1/crawls/${crawlId}/audit`, { method: "POST" }), "Technical audit complete", crawlId)
                        }
                      />
                    )}
                    {view === "issues" && (
                      <IssuesPage
                        issues={issues}
                        onUpdateStatus={(id, status) =>
                          runWithToast(() => apiFetch(`/api/v1/issues/${id}`, { method: "PATCH", body: JSON.stringify({ status }) }), "Issue status updated")
                        }
                        onReCrawlVerify={() => setView("crawls")}
                      />
                    )}
                    {view === "clusters" && (
                      <KeywordClustersPage
                        clusters={clusters}
                        onExtractAndCluster={(seeds) =>
                          runWithToast(async () => {
                            await apiFetch(`/api/v1/projects/${selectedProject.id}/keywords/extract`, {
                              method: "POST",
                              body: JSON.stringify({ crawl_job_id: selectedCrawlId || null, seed_keywords: seeds }),
                            });
                            await apiFetch(`/api/v1/projects/${selectedProject.id}/keywords/cluster`, {
                              method: "POST",
                              body: JSON.stringify({ similarity_threshold: 0.35 }),
                            });
                          }, "Keywords extracted and clustered")
                        }
                      />
                    )}
                    {view === "intent" && (
                      <IntentDistributionPage keywords={keywords} onGoToClusters={() => setView("clusters")} />
                    )}
                    {view === "gaps" && (
                      <CompetitorGapsPage
                        crawls={crawls}
                        targetCrawlId={targetCrawlId}
                        compCrawlId={compCrawlId}
                        setTargetCrawlId={setTargetCrawlId}
                        setCompCrawlId={setCompCrawlId}
                        gapSummary={gapSummary}
                        onAnalyze={() =>
                          runWithToast(async () => {
                            const res = await apiFetch<GapSummary>(`/api/v1/projects/${selectedProject.id}/gaps/analyze`, {
                              method: "POST",
                              body: JSON.stringify({ target_crawl_id: targetCrawlId, competitor_crawl_id: compCrawlId, gap_threshold: 0.15 }),
                            });
                            setGapSummary(res);
                          }, "Gap analysis complete")
                        }
                        onCreateBriefFromGap={(topic, intent) => {
                          runWithToast(async () => {
                            await apiFetch(`/api/v1/projects/${selectedProject.id}/briefs`, {
                              method: "POST",
                              body: JSON.stringify({ primary_keyword: topic, intent }),
                            });
                            setView("briefs");
                          }, `Brief created for "${topic}"`);
                        }}
                      />
                    )}
                    {view === "briefs" && (
                      <BriefsQualityPage
                        briefs={briefs}
                        onCreateBrief={(kw, intent) =>
                          runWithToast(
                            () => apiFetch(`/api/v1/projects/${selectedProject.id}/briefs`, { method: "POST", body: JSON.stringify({ primary_keyword: kw, intent }) }),
                            "SEO brief generated"
                          )
                        }
                        onGenerateDraft={async (briefId, stuffed) => {
                          const kw = briefs.find((b) => b.id === briefId)?.brief_json.primary_keyword || "seo";
                          const body = stuffed
                            ? { auto_regenerate: false, sections: [{ heading: `${kw} Overview`, body: `${kw}, ${kw}, ${kw}! Studies show 99% fail without ${kw}.` }] }
                            : { auto_regenerate: true };
                          await apiFetch(`/api/v1/briefs/${briefId}/draft`, { method: "POST", body: JSON.stringify(body) });
                          const qs = await apiFetch<QualityScore>(`/api/v1/briefs/${briefId}/score`, { method: "POST" });
                          await refreshProjectData(selectedProject);
                          pushToast(stuffed ? "Stuffed draft rejected by quality gates" : "Clean draft passed all gates", stuffed ? "info" : "success");
                          return qs;
                        }}
                      />
                    )}
                    {view === "linking" && (
                      <InternalLinkingPage
                        suggestions={linkSuggestions}
                        canGenerate={Boolean(selectedCrawlId)}
                        onGenerate={async () => {
                          try {
                            const res = await apiFetch<InternalLinkSuggestion[]>(`/api/v1/crawls/${selectedCrawlId}/internal-links`, { method: "POST" });
                            if (selectedProject) await refreshProjectData(selectedProject, selectedCrawlId);
                            if (res.length === 0) {
                              pushToast("0 suggestions found — needs 2+ crawled HTML pages with related topics", "info");
                            } else {
                              pushToast(`Generated ${res.length} internal link suggestions`, "success");
                            }
                          } catch (err) {
                            pushToast((err as Error).message, "error");
                          }
                        }}
                      />
                    )}
                    {view === "history" && (
                      <HistoryExportsPage projectId={selectedProject.id} history={history} />
                    )}
                  </motion.div>
                </AnimatePresence>
              </Suspense>
            )}
          </main>
        </div>
      </div>

      <CommandPalette open={cmdOpen} onClose={() => setCmdOpen(false)} commands={commands} />
    </MotionConfig>
  );
}
