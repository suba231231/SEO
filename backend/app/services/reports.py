import csv
import io
from typing import Any

from app.models.gap import GapResult, Recommendation
from app.models.issue import Issue
from app.models.keyword import Keyword
from app.models.project import Project
from app.security.sanitize import escape_html, neutralize_csv_cell


def export_project_csv(
    project: Project,
    issues: list[Issue],
    keywords: list[Keyword],
    gaps: list[GapResult],
    recommendations: list[Recommendation],
) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "RecordType",
            "TitleOrPhrase",
            "CategoryOrIntent",
            "SeverityOrClassification",
            "PriorityScore",
            "StatusOrAction",
            "EvidenceURLs",
            "Details",
        ]
    )

    for iss in issues:
        writer.writerow(
            [
                neutralize_csv_cell("issue"),
                neutralize_csv_cell(iss.title),
                neutralize_csv_cell(iss.check_id),
                neutralize_csv_cell(iss.severity),
                neutralize_csv_cell(iss.priority_score),
                neutralize_csv_cell(iss.status),
                neutralize_csv_cell("; ".join(iss.affected_urls[:10])),
                neutralize_csv_cell(iss.how_to_fix),
            ]
        )

    for kw in keywords:
        writer.writerow(
            [
                neutralize_csv_cell("keyword"),
                neutralize_csv_cell(kw.phrase),
                neutralize_csv_cell(kw.intent),
                neutralize_csv_cell(f"conf:{kw.intent_confidence:.2f}"),
                neutralize_csv_cell(""),
                neutralize_csv_cell("needs_review" if kw.needs_review else "classified"),
                neutralize_csv_cell(""),
                neutralize_csv_cell(
                    f"impressions:{kw.impressions if kw.impressions is not None else 'not available'}"
                ),
            ]
        )

    for g in gaps:
        writer.writerow(
            [
                neutralize_csv_cell("competitor_gap"),
                neutralize_csv_cell(g.topic),
                neutralize_csv_cell(g.intent),
                neutralize_csv_cell(g.classification),
                neutralize_csv_cell(f"target:{g.target_coverage:.2f}|comp:{g.competitor_coverage:.2f}"),
                neutralize_csv_cell("cannibalisation_risk" if g.cannibalisation_risk else "ok"),
                neutralize_csv_cell(f"target:{g.target_evidence_url} | comp:{g.competitor_evidence_url}"),
                neutralize_csv_cell("Measures on-site content coverage, not actual search rankings."),
            ]
        )

    for r in recommendations:
        writer.writerow(
            [
                neutralize_csv_cell("recommendation"),
                neutralize_csv_cell(r.proposed_title),
                neutralize_csv_cell(r.intent),
                neutralize_csv_cell(r.priority_band),
                neutralize_csv_cell(r.priority_score),
                neutralize_csv_cell(r.action_type),
                neutralize_csv_cell(r.target_evidence_url),
                neutralize_csv_cell(r.why_it_matters),
            ]
        )

    return buf.getvalue().encode("utf-8")


def export_project_html(
    project: Project,
    issues: list[Issue],
    keywords: list[Keyword],
    gaps: list[GapResult],
    recommendations: list[Recommendation],
    health_score: float | None,
) -> str:
    issue_rows = "\n".join(
        f"<tr><td>{escape_html(i.priority_band)} ({i.priority_score})</td>"
        f"<td>{escape_html(i.check_id)}</td>"
        f"<td>{escape_html(i.title)}</td>"
        f"<td>{escape_html(i.status)}</td>"
        f"<td>{escape_html(', '.join(i.affected_urls[:5]))}</td></tr>"
        for i in issues
    )
    rec_rows = "\n".join(
        f"<tr><td>{escape_html(r.priority_band)} ({r.priority_score})</td>"
        f"<td>{escape_html(r.action_type)}</td>"
        f"<td>{escape_html(r.proposed_title)}</td>"
        f"<td>{escape_html(r.intent)}</td>"
        f"<td>{escape_html(r.why_it_matters)}</td></tr>"
        for r in recommendations
    )
    health_str = f"{health_score:.1f}/100" if health_score is not None else "Not yet audited"

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8"/>
  <title>SEO Audit Report - {escape_html(project.name)}</title>
  <style>
    body {{ font-family: system-ui, -apple-system, sans-serif; margin: 2rem; color: #0f172a; background: #f8fafc; }}
    h1, h2 {{ color: #0f172a; }}
    .card {{ background: #fff; border: 1px solid #e2e8f0; border-radius: 8px; padding: 1.25rem; margin-bottom: 1.5rem; }}
    table {{ width: 100%; border-collapse: collapse; margin-top: 0.75rem; font-size: 0.9rem; }}
    th, td {{ border: 1px solid #e2e8f0; padding: 0.5rem 0.75rem; text-align: left; vertical-align: top; }}
    th {{ background: #f1f5f9; }}
    .note {{ font-size: 0.85rem; color: #475569; }}
  </style>
</head>
<body>
  <h1>SEO Intelligence Report: {escape_html(project.name)}</h1>
  <div class="card">
    <p><strong>Site Health Score:</strong> {escape_html(health_str)}</p>
    <p><strong>Total Issues:</strong> {len(issues)} | <strong>Keywords:</strong> {len(keywords)} | <strong>Content Gaps:</strong> {len(gaps)}</p>
    <p class="note">Note: Competitor gap metrics measure on-site content coverage, not actual search rankings. Missing impression data is labeled "not available".</p>
  </div>
  <div class="card">
    <h2>Prioritized Technical Issues</h2>
    <table>
      <thead><tr><th>Priority</th><th>Check ID</th><th>Title</th><th>Status</th><th>Sample URLs</th></tr></thead>
      <tbody>{issue_rows or '<tr><td colspan="5">No issues recorded.</td></tr>'}</tbody>
    </table>
  </div>
  <div class="card">
    <h2>Content &amp; Gap Recommendations</h2>
    <table>
      <thead><tr><th>Priority</th><th>Action</th><th>Proposed Title</th><th>Intent</th><th>Why It Matters</th></tr></thead>
      <tbody>{rec_rows or '<tr><td colspan="5">No recommendations recorded.</td></tr>'}</tbody>
    </table>
  </div>
</body>
</html>"""


def _build_minimal_pdf(lines: list[str]) -> bytes:
    """Pure-Python network-isolated PDF 1.4 generator (fallback if Pillow C-ext is blocked)."""
    safe_lines = [
        line.encode("latin-1", "replace").decode("latin-1")
        .replace("\\", "\\\\")
        .replace("(", "\\(")
        .replace(")", "\\)")
        for line in lines[:45]
    ]
    stream_ops = ["BT", "/F1 11 Tf", "50 760 Td", "14 TL"]
    for idx, l in enumerate(safe_lines):
        stream_ops.append(f"({l}) Tj" if idx == 0 else f"T* ({l}) Tj")
    stream_ops.append("ET")
    stream_bytes = "\n".join(stream_ops).encode("latin-1")

    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        f"4 0 obj << /Length {len(stream_bytes)} >> stream\n".encode("latin-1")
        + stream_bytes
        + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("latin-1"))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    out.extend(
        f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1")
    )
    return bytes(out)


def export_project_pdf(
    project: Project,
    issues: list[Issue],
    keywords: list[Keyword],
    gaps: list[GapResult],
    recommendations: list[Recommendation],
    health_score: float | None,
) -> bytes:
    """Generate a network-isolated PDF report."""
    health_str = f"{health_score:.1f}/100" if health_score is not None else "Not yet audited"
    summary_lines = [
        f"SEO Intelligence Report: {project.name}",
        f"Site Health Score: {health_str}",
        f"Issues: {len(issues)} | Keywords: {len(keywords)} | Gaps: {len(gaps)} | Recommendations: {len(recommendations)}",
        "Disclaimer: Competitor gap analysis measures on-site content coverage, not search rankings.",
        "",
        "Top Technical Issues:",
    ]
    for iss in issues[:15]:
        summary_lines.append(
            f"- [{iss.priority_band} {iss.priority_score}] {iss.check_id}: {iss.title} ({iss.status})"
        )
    summary_lines.append("")
    summary_lines.append("Top Content Recommendations:")
    for rec in recommendations[:15]:
        summary_lines.append(
            f"- [{rec.priority_band} {rec.priority_score}] {rec.action_type}: {rec.proposed_title} ({rec.intent})"
        )

    try:
        from fpdf import FPDF

        pdf = FPDF()
        pdf.set_auto_page_break(auto=True, margin=15)
        pdf.add_page()
        pdf.set_font("Helvetica", size=11)
        for line in summary_lines:
            safe = line.encode("latin-1", "replace").decode("latin-1")
            pdf.multi_cell(0, 7, safe)
        return bytes(pdf.output())
    except Exception:
        return _build_minimal_pdf(summary_lines)
