import React, { useState } from "react";
import { Play, ShieldCheck, Trash2 } from "lucide-react";
import type { CrawlJob, Project } from "../types";
import { safeHttpUrl } from "../utils/safe";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { Switch, Tabs } from "../components/ui/Controls";
import { CrawlProgress } from "../components/ui/DomainCards";
import { EmptyState } from "../components/ui/EmptyState";
import { Input } from "../components/ui/Input";

export const CrawlJobsPage: React.FC<{
  project: Project;
  crawls: CrawlJob[];
  onAddSite: (url: string, role: "target" | "competitor", authorized: boolean) => Promise<void>;
  onDeleteSite: (siteId: string) => Promise<void>;
  onStartCrawl: (siteId: string) => Promise<void>;
  onCancelCrawl: (crawlId: string) => Promise<void>;
  onDeleteCrawl: (crawlId: string) => Promise<void>;
  onClearEmptyCrawls: (crawlIds: string[]) => Promise<void>;
  onRunAudit: (crawlId: string) => Promise<void>;
}> = ({ project, crawls, onAddSite, onDeleteSite, onStartCrawl, onCancelCrawl, onDeleteCrawl, onClearEmptyCrawls, onRunAudit }) => {
  const [url, setUrl] = useState("");
  const [urlError, setUrlError] = useState<string | undefined>();
  const [authError, setAuthError] = useState<string | undefined>();
  const [role, setRole] = useState<"target" | "competitor">("target");
  const [authorized, setAuthorized] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!safeHttpUrl(url)) {
      setUrlError("Enter a valid http:// or https:// URL");
      return;
    }
    setUrlError(undefined);
    if (role === "target" && !authorized) {
      setAuthError("Please confirm you are authorized to crawl this target site.");
      return;
    }
    setAuthError(undefined);
    setSubmitting(true);
    try {
      await onAddSite(url.trim(), role, authorized);
      setUrl("");
      setAuthorized(false);
    } catch (err) {
      setAuthError((err as Error).message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div style={{ display: "grid", gap: 20 }}>
      <Card>
        <h2 style={{ margin: "0 0 14px", fontSize: "var(--text-lg)" }}>Add Site to Project</h2>
        <form onSubmit={handleSubmit} style={{ display: "grid", gap: 14 }}>
          <div className="row" style={{ alignItems: "flex-end" }}>
            <div style={{ flex: 1, minWidth: 260 }}>
              <Input
                label="Site URL"
                placeholder="https://example.com"
                value={url}
                error={urlError}
                onChange={(e) => setUrl(e.target.value)}
                required
              />
            </div>
            <div className="ui-field">
              <span className="ui-label">Site Role</span>
              <Tabs
                value={role}
                onChange={(v) => setRole(v as "target" | "competitor")}
                items={[
                  { value: "target", label: "Target Site" },
                  { value: "competitor", label: "Competitor (Public)" },
                ]}
              />
            </div>
          </div>

          <Switch
            checked={authorized}
            onChange={setAuthorized}
            label="I confirm I am authorized to crawl this site"
            description="Required for target sites. Competitor crawls access public pages only and respect robots.txt."
          />

          <div>
            <Button type="submit" variant="primary" loading={submitting}>
              <ShieldCheck size={15} /> Add Site
            </Button>
          </div>
        </form>
      </Card>

      <Card>
        <h3 style={{ margin: "0 0 12px" }}>Configured Sites</h3>
        {project.sites.length === 0 ? (
          <EmptyState
            title="No sites configured"
            description="Add your target domain above to launch an SSRF-protected crawl."
          />
        ) : (
          <div style={{ display: "grid", gap: 10 }}>
            {project.sites.map((s) => (
              <div key={s.id} className="row between" style={{ padding: "10px 12px", background: "var(--bg-raised)", borderRadius: "var(--radius-sm)" }}>
                <div className="row">
                  <code className="mono" style={{ fontSize: "var(--text-sm)" }}>{s.base_url}</code>
                  <Badge tone={s.site_role === "target" ? "brand" : "info"}>{s.site_role}</Badge>
                  <Badge tone={s.crawl_authorized ? "success" : "neutral"}>
                    {s.crawl_authorized ? "Authorized" : "Public only"}
                  </Badge>
                </div>
                <div className="row" style={{ gap: 8 }}>
                  <Button size="sm" variant="primary" onClick={() => onStartCrawl(s.id)}>
                    <Play size={13} /> Start Crawl
                  </Button>
                  <Button size="sm" variant="ghost" aria-label={`Delete site ${s.base_url}`} onClick={() => onDeleteSite(s.id)}>
                    <Trash2 size={14} /> Delete
                  </Button>
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>

      <div style={{ display: "grid", gap: 12 }}>
        <div className="row between">
          <h3 style={{ margin: 0 }}>Crawl History &amp; Live Progress</h3>
          {(() => {
            const emptyIds = crawls
              .filter((c) => c.pages_crawled === 0 && c.status !== "queued" && c.status !== "running")
              .map((c) => c.id);
            if (emptyIds.length === 0) return null;
            return (
              <Button size="sm" variant="ghost" onClick={() => onClearEmptyCrawls(emptyIds)}>
                <Trash2 size={14} /> Clear Empty / Failed ({emptyIds.length})
              </Button>
            );
          })()}
        </div>
        {crawls.length === 0 ? (
          <EmptyState
            title="No crawl jobs yet"
            description="Start a crawl on any configured site to extract pages, links, and metadata."
          />
        ) : (
          crawls.map((c) => {
            const siteUrl = project.sites.find((s) => s.id === c.site_id)?.base_url;
            return (
              <div key={c.id} style={{ display: "grid", gap: 8 }}>
                <CrawlProgress job={c} siteUrl={siteUrl} onCancel={onCancelCrawl} onDelete={onDeleteCrawl} />
                {c.status === "completed" && (
                  <div>
                    <Button size="sm" variant="secondary" onClick={() => onRunAudit(c.id)}>
                      Run Technical Audit
                    </Button>
                  </div>
                )}
              </div>
            );
          })
        )}
      </div>
    </div>
  );
};
