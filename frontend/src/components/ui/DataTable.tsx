import React, { useMemo, useState } from "react";
import { ArrowUpDown, ChevronLeft, ChevronRight } from "lucide-react";
import { Button } from "./Button";

export interface Column<T> {
  key: string;
  header: string;
  sortValue?: (row: T) => string | number;
  render: (row: T) => React.ReactNode;
}

interface DataTableProps<T> {
  rows: T[];
  columns: Column<T>[];
  rowKey: (row: T) => string;
  pageSize?: number;
  onRowClick?: (row: T) => void;
}

export function DataTable<T>({
  rows,
  columns,
  rowKey,
  pageSize = 15,
  onRowClick,
}: DataTableProps<T>) {
  const [sortKey, setSortKey] = useState<string | null>(null);
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");
  const [compact, setCompact] = useState(false);
  const [page, setPage] = useState(0);

  const sorted = useMemo(() => {
    if (!sortKey) return rows;
    const col = columns.find((c) => c.key === sortKey);
    if (!col?.sortValue) return rows;
    const fn = col.sortValue;
    return [...rows].sort((a, b) => {
      const av = fn(a);
      const bv = fn(b);
      if (av < bv) return sortDir === "asc" ? -1 : 1;
      if (av > bv) return sortDir === "asc" ? 1 : -1;
      return 0;
    });
  }, [rows, columns, sortKey, sortDir]);

  const totalPages = Math.max(1, Math.ceil(sorted.length / pageSize));
  const safePage = Math.min(page, totalPages - 1);
  const slice = sorted.slice(safePage * pageSize, (safePage + 1) * pageSize);

  return (
    <div>
      <div className="row between" style={{ marginBottom: "var(--space-2)" }}>
        <span className="muted tabular" style={{ fontSize: "var(--text-xs)" }}>
          Showing {slice.length} of {rows.length} rows
        </span>
        <Button size="sm" variant="ghost" onClick={() => setCompact((c) => !c)}>
          Density: {compact ? "Compact" : "Comfortable"}
        </Button>
      </div>
      <div className="ui-table-wrap">
        <table className={`ui-table ${compact ? "compact" : ""}`}>
          <thead>
            <tr>
              {columns.map((col) => (
                <th key={col.key}>
                  {col.sortValue ? (
                    <button
                      type="button"
                      onClick={() => {
                        if (sortKey === col.key) setSortDir((d) => (d === "asc" ? "desc" : "asc"));
                        else {
                          setSortKey(col.key);
                          setSortDir("desc");
                        }
                      }}
                      className="row"
                      style={{ background: "transparent", border: 0, color: "inherit", font: "inherit", textTransform: "inherit", cursor: "pointer", gap: 4 }}
                    >
                      <span>{col.header}</span>
                      <ArrowUpDown size={12} />
                    </button>
                  ) : (
                    col.header
                  )}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {slice.map((row) => (
              <tr
                key={rowKey(row)}
                onClick={() => onRowClick?.(row)}
                style={{ cursor: onRowClick ? "pointer" : undefined }}
              >
                {columns.map((col) => (
                  <td key={col.key}>{col.render(row)}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {totalPages > 1 && (
        <div className="row between" style={{ marginTop: "var(--space-3)" }}>
          <span className="muted tabular" style={{ fontSize: "var(--text-xs)" }}>
            Page {safePage + 1} of {totalPages}
          </span>
          <div className="row" style={{ gap: 6 }}>
            <Button size="sm" variant="secondary" disabled={safePage === 0} onClick={() => setPage((p) => p - 1)}>
              <ChevronLeft size={14} /> Prev
            </Button>
            <Button size="sm" variant="secondary" disabled={safePage >= totalPages - 1} onClick={() => setPage((p) => p + 1)}>
              Next <ChevronRight size={14} />
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
