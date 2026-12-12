import React from "react";
import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { IssuesPage } from "../pages/IssuesPage";
import { ThemeProvider } from "../context/ThemeContext";
import { safeHttpUrl } from "../utils/safe";
import type { Issue } from "../types";

describe("Frontend Security & UI Verification", () => {
  it("renders crawled XSS payload in issue title as plain text, never HTML", () => {
    const xssPayload = "<img src=x onerror=alert(1)>";
    const issues: Issue[] = [
      {
        id: "iss-1",
        crawl_job_id: "crawl-1",
        site_id: "site-1",
        check_id: "TITLE_MISSING",
        title: xssPayload,
        severity: "high",
        status: "open",
        affected_urls: ["https://example.com/"],
        evidence: {},
        why_it_matters: "Matters",
        how_to_fix: "Fix",
        priority_score: 75,
        priority_band: "High",
        factor_breakdown: { business_impact: 0.9, severity: 0.75, reach: 0.5, ease: 0.8, confidence: 0.95 },
      },
    ];

    const { container } = render(
      <ThemeProvider>
        <IssuesPage
          issues={issues}
          onUpdateStatus={async () => {}}
          onReCrawlVerify={() => {}}
        />
      </ThemeProvider>
    );

    expect(container.querySelector("img")).toBeNull();
    expect(screen.getByText(xssPayload)).toBeTruthy();
  });

  it("blocks javascript: URLs and allows http/https URLs", () => {
    expect(safeHttpUrl("javascript:alert(1)")).toBeNull();
    expect(safeHttpUrl("data:text/html,<script>alert(1)</script>")).toBeNull();
    expect(safeHttpUrl("https://example.com/docs")).toBe("https://example.com/docs");
  });
});
