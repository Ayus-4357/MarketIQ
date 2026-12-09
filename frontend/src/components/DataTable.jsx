import React, { useMemo, useState } from 'react';
import { ArrowDown, ArrowDownUp, ArrowUp } from 'lucide-react';

export default function DataTable({
  title,
  subtitle,
  columns,
  rows,
  pageSize = 8,
  serverPagination = null,
  emptyMessage = 'No records match the selected filters.',
}) {
  const [sortKey, setSortKey] = useState(null);
  const [sortDir, setSortDir] = useState('desc');
  const [clientPage, setClientPage] = useState(1);

  const sortedRows = useMemo(() => {
    if (!sortKey) return rows;
    return [...rows].sort((a, b) => {
      const av = a[sortKey];
      const bv = b[sortKey];
      if (av === null || av === undefined) return 1;
      if (bv === null || bv === undefined) return -1;
      if (typeof av === 'number' && typeof bv === 'number') {
        return sortDir === 'asc' ? av - bv : bv - av;
      }
      return sortDir === 'asc'
        ? String(av).localeCompare(String(bv))
        : String(bv).localeCompare(String(av));
    });
  }, [rows, sortKey, sortDir]);

  const isServerPaged = Boolean(serverPagination);
  const totalItems = isServerPaged ? serverPagination.totalItems : sortedRows.length;
  const totalPages = isServerPaged
    ? Math.max(1, serverPagination.totalPages)
    : Math.max(1, Math.ceil(sortedRows.length / pageSize));
  const safePage = isServerPaged
    ? Math.min(serverPagination.page, totalPages)
    : Math.min(clientPage, totalPages);
  const visibleRows = isServerPaged
    ? sortedRows
    : sortedRows.slice((safePage - 1) * pageSize, safePage * pageSize);

  function handleSort(col) {
    if (!col.sortable) return;
    if (sortKey === col.key) {
      setSortDir((prev) => (prev === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortKey(col.key);
      setSortDir('desc');
    }
    if (!isServerPaged) {
      setClientPage(1);
    }
  }

  function handlePageChange(nextPage) {
    if (isServerPaged) {
      serverPagination.onPageChange(nextPage);
    } else {
      setClientPage(nextPage);
    }
  }

  return (
    <section className="card">
      {(title || subtitle) && (
        <div className="card-header">
          <div>
            {title && <h2 className="card-title">{title}</h2>}
            {subtitle && <p className="card-subtitle">{subtitle}</p>}
          </div>
          <span className="badge neutral mono">{totalItems} rows</span>
        </div>
      )}

      {rows.length === 0 ? (
        <div className="empty-state">{emptyMessage}</div>
      ) : (
        <>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  {columns.map((col) => {
                    const isSorted = sortKey === col.key;
                    const ariaSort = col.sortable
                      ? isSorted
                        ? sortDir === 'asc'
                          ? 'ascending'
                          : 'descending'
                        : 'none'
                      : undefined;

                    return (
                      <th
                        key={col.key}
                        className={col.sortable ? 'sortable' : ''}
                        onClick={() => handleSort(col)}
                        aria-sort={ariaSort}
                      >
                        <span className="th-inner">
                          {col.label}
                          {col.sortable && (
                            <span
                              className={`sort-icon ${isSorted ? 'active' : ''}`}
                              aria-hidden="true"
                            >
                              {!isSorted ? (
                                <ArrowDownUp size={11} />
                              ) : sortDir === 'asc' ? (
                                <ArrowUp size={11} />
                              ) : (
                                <ArrowDown size={11} />
                              )}
                            </span>
                          )}
                        </span>
                      </th>
                    );
                  })}
                </tr>
              </thead>
              <tbody>
                {visibleRows.map((row, idx) => (
                  <tr
                    key={
                      row.issue_id ||
                      row.lead_id ||
                      row.account_id ||
                      row.campaign_id ||
                      row.run_id ||
                      row.channel ||
                      row.stage_name ||
                      row.id ||
                      idx
                    }
                  >
                    {columns.map((col) => (
                      <td
                        key={col.key}
                        className={`${col.primary ? 'primary-cell' : ''} ${
                          col.mono ? 'mono' : ''
                        }`}
                      >
                        {col.render ? col.render(row) : row[col.key] ?? '—'}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {totalPages > 1 && (
            <div className="table-footer">
              <span>
                Page <strong className="mono">{safePage}</strong> of{' '}
                <strong className="mono">{totalPages}</strong> ·{' '}
                <span className="mono">{totalItems}</span> total rows
              </span>
              <div className="pagination-btns">
                <button
                  type="button"
                  className="page-btn"
                  disabled={safePage <= 1}
                  onClick={() => handlePageChange(Math.max(1, safePage - 1))}
                >
                  Previous
                </button>
                <button
                  type="button"
                  className="page-btn"
                  disabled={safePage >= totalPages}
                  onClick={() => handlePageChange(Math.min(totalPages, safePage + 1))}
                >
                  Next
                </button>
              </div>
            </div>
          )}
        </>
      )}
    </section>
  );
}
