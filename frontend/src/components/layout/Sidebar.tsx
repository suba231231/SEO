import React from "react";
import { motion } from "motion/react";
import {
  Activity,
  AlertTriangle,
  Compass,
  FileText,
  GitCompare,
  History,
  LayoutDashboard,
  Link2,
  PanelLeftClose,
  PanelLeftOpen,
  Sparkles,
  Tags,
} from "lucide-react";
import type { User } from "../../types";
import { Badge } from "../ui/Badge";
import { Tooltip } from "../ui/Badge";

export type ViewId =
  | "overview"
  | "crawls"
  | "issues"
  | "clusters"
  | "intent"
  | "gaps"
  | "briefs"
  | "linking"
  | "history";

interface NavGroup {
  label: string;
  items: { id: ViewId; label: string; icon: React.ReactNode; badge?: number }[];
}

export const Sidebar: React.FC<{
  view: ViewId;
  onSelect: (v: ViewId) => void;
  collapsed: boolean;
  onToggleCollapse: () => void;
  openIssueCount: number;
  user: User;
}> = ({ view, onSelect, collapsed, onToggleCollapse, openIssueCount, user }) => {
  const groups: NavGroup[] = [
    {
      label: "Monitor",
      items: [
        { id: "overview", label: "Overview", icon: <LayoutDashboard size={17} /> },
        { id: "crawls", label: "Crawl Jobs", icon: <Activity size={17} /> },
        { id: "issues", label: "Issues", icon: <AlertTriangle size={17} />, badge: openIssueCount },
      ],
    },
    {
      label: "Research",
      items: [
        { id: "clusters", label: "Keyword Clusters", icon: <Tags size={17} /> },
        { id: "intent", label: "Intent Distribution", icon: <Compass size={17} /> },
        { id: "gaps", label: "Competitor Gaps", icon: <GitCompare size={17} /> },
      ],
    },
    {
      label: "Content",
      items: [
        { id: "briefs", label: "Briefs & Quality", icon: <FileText size={17} /> },
        { id: "linking", label: "Internal Linking", icon: <Link2 size={17} /> },
      ],
    },
    {
      label: "Reports",
      items: [{ id: "history", label: "History & Exports", icon: <History size={17} /> }],
    },
  ];

  const allItems = groups.flatMap((g) => g.items);

  return (
    <>
      <aside className="sidebar" aria-label="Primary navigation">
        <div className="sidebar-brand">
          <div className="brand-mark">
            <span className="brand-badge">
              <Sparkles size={15} />
            </span>
            {!collapsed && <span>SEO Intelligence</span>}
          </div>
          <button
            type="button"
            className="ui-btn ui-btn-ghost ui-btn-icon"
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            onClick={onToggleCollapse}
          >
            {collapsed ? <PanelLeftOpen size={16} /> : <PanelLeftClose size={16} />}
          </button>
        </div>

        <nav className="sidebar-sections">
          {groups.map((group) => (
            <div key={group.label}>
              {!collapsed && <div className="sidebar-group-label">{group.label}</div>}
              {group.items.map((item) => {
                const active = view === item.id;
                const btn = (
                  <button
                    key={item.id}
                    type="button"
                    aria-current={active ? "page" : undefined}
                    className={`sidebar-nav-item ${active ? "active" : ""}`}
                    style={{ justifyContent: collapsed ? "center" : "space-between" }}
                    onClick={() => onSelect(item.id)}
                  >
                    {active && (
                      <motion.span
                        layoutId="activeNavPill"
                        className="sidebar-active-pill"
                        transition={{ duration: 0.2, ease: [0.22, 1, 0.36, 1] }}
                      />
                    )}
                    <span className="row" style={{ gap: 10, flexWrap: "nowrap", position: "relative" }}>
                      {item.icon}
                      {!collapsed && <span>{item.label}</span>}
                    </span>
                    {!collapsed && item.badge !== undefined && item.badge > 0 && (
                      <Badge tone="danger" style={{ position: "relative" }}>
                        {item.badge}
                      </Badge>
                    )}
                  </button>
                );

                return collapsed ? (
                  <Tooltip key={item.id} content={item.label}>
                    {btn}
                  </Tooltip>
                ) : (
                  btn
                );
              })}
            </div>
          ))}
        </nav>

        <div className="sidebar-footer">
          <div className="avatar-circle" aria-hidden="true">
            {user.email.slice(0, 2).toUpperCase()}
          </div>
          {!collapsed && (
            <div style={{ minWidth: 0 }}>
              <div style={{ fontSize: "var(--text-xs)", fontWeight: 600, overflow: "hidden", textOverflow: "ellipsis" }}>
                {user.email}
              </div>
              <div className="muted" style={{ fontSize: "var(--text-xs)" }}>
                {user.role === "admin" ? "Admin Workspace" : "Pro Workspace"}
              </div>
            </div>
          )}
        </div>
      </aside>

      <nav className="mobile-nav" aria-label="Mobile navigation">
        {allItems.map((item) => (
          <button
            key={item.id}
            type="button"
            className={`ui-btn ui-btn-sm ${view === item.id ? "ui-btn-primary" : "ui-btn-ghost"}`}
            onClick={() => onSelect(item.id)}
          >
            {item.icon}
          </button>
        ))}
      </nav>
    </>
  );
};
