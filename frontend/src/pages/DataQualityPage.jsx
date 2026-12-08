import React, { useState } from 'react';
import { useOutletContext } from 'react-router-dom';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { AlertOctagon, CopyCheck, FileWarning, ShieldAlert } from 'lucide-react';
import ApiStateNotice from '../components/ApiStateNotice';
import KpiCard from '../components/KpiCard';
import ChartCard from '../components/ChartCard';
import DataTable from '../components/DataTable';
import StatusBadge from '../components/StatusBadge';
import { useChartTheme } from '../components/chartTheme';
import useApiQuery from '../hooks/useApiQuery';
import { fetchDataQualityIssuesData } from '../services/analyticsService';
import { formatNumber, formatPercent } from '../utils/formatters';

const PAGE_SIZE = 8;

export default function DataQualityPage() {
  const chartTheme = useChartTheme();
  const { filterOptions } = useOutletContext();
  const [sourceName, setSourceName] = useState('all');
  const [issueType, setIssueType] = useState('all');
  const [severity, setSeverity] = useState('all');
  const [page, setPage] = useState(1);

  const { data, loading, error, retry } = useApiQuery(
    (signal) =>
      fetchDataQualityIssuesData(
        {
          sourceName,
          issueType,
          severity,
          page,
          pageSize: PAGE_SIZE,
        },
        signal
      ),
    [sourceName, issueType, severity, page]
  );

  return (
    <>
      <div className="filter-bar">
        <div className="filter-field">
          <span className="filter-label">Source:</span>
          <select
            className="select-control"
            value={sourceName}
            onChange={(e) => {
              setSourceName(e.target.value);
              setPage(1);
            }}
          >
            <option value="all">All Sources</option>
            {filterOptions.dqSources.map((src) => (
              <option key={src} value={src}>
                {src}
              </option>
            ))}
          </select>
        </div>

        <div className="filter-field">
          <span className="filter-label">Issue Type:</span>
          <select
            className="select-control"
            value={issueType}
            onChange={(e) => {
              setIssueType(e.target.value);
              setPage(1);
            }}
          >
            <option value="all">All Types</option>
            {filterOptions.dqIssueTypes.map((tp) => (
              <option key={tp} value={tp}>
                {tp}
              </option>
            ))}
          </select>
        </div>

        <div className="filter-field">
          <span className="filter-label">Severity:</span>
          <select
            className="select-control"
            value={severity}
            onChange={(e) => {
              setSeverity(e.target.value);
              setPage(1);
            }}
          >
            <option value="all">All Severities</option>
            <option value="ERROR">ERROR</option>
            <option value="WARNING">WARNING</option>
          </select>
        </div>

        <button
          type="button"
          className="reset-btn"
          onClick={() => {
            setSourceName('all');
            setIssueType('all');
            setSeverity('all');
            setPage(1);
          }}
        >
          Reset Filters
        </button>
      </div>

      {(loading || error) && <ApiStateNotice loading={loading} error={error} onRetry={retry} />}

      {!loading && !error && data && (
        <>
          <div className="kpi-grid">
            <KpiCard
              label="Quality Issues Logged"
              value={data.kpis.totalIssues}
              subtitle="Matching validation & dedupe events"
              icon={ShieldAlert}
            />
            <KpiCard
              label="Overall Quarantine Rate"
              value={formatPercent(data.kpis.quarantineRatePct, 2)}
              subtitle="Quarantined / Total rows read"
              icon={FileWarning}
              tone="warning"
            />
            <KpiCard
              label="Duplicates Handled"
              value={formatNumber(data.kpis.duplicatesHandled)}
              subtitle="Across all recorded ETL batches"
              icon={CopyCheck}
            />
            <KpiCard
              label="Top Failing Source"
              value={data.kpis.topFailingSource}
              subtitle={`${data.kpis.topFailingCount} issues in active filter`}
              icon={AlertOctagon}
              tone="negative"
            />
          </div>

          <div className="charts-grid">
            <ChartCard
              title="Issues by Source & Severity"
              subtitle="Validation errors vs. deduplication warnings"
            >
              {data.issuesBySource.length === 0 ? (
                <div className="empty-state">No data quality issues match the filters.</div>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.issuesBySource}>
                    <CartesianGrid {...chartTheme.gridProps} />
                    <XAxis dataKey="source" tick={chartTheme.axisTick} />
                    <YAxis allowDecimals={false} tick={chartTheme.axisTick} />
                    <Tooltip contentStyle={chartTheme.tooltipStyle} labelStyle={chartTheme.tooltipLabelStyle} itemStyle={chartTheme.tooltipItemStyle} />
                    <Legend wrapperStyle={chartTheme.legendStyle} />
                    <Bar dataKey="ERROR" name="ERROR" stackId="a" fill="#F43F5E" />
                    <Bar
                      dataKey="WARNING"
                      name="WARNING"
                      stackId="a"
                      fill="#F59E0B"
                      radius={[4, 4, 0, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </ChartCard>

            <ChartCard
              title="Quarantine & Duplicate Rate % Over Runs"
              subtitle="Data hygiene percentage across recorded ETL batches"
            >
              {data.qualityTrend.length === 0 ? (
                <div className="empty-state">No ETL run hygiene metrics available.</div>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={data.qualityTrend}>
                    <CartesianGrid {...chartTheme.gridProps} />
                    <XAxis dataKey="run_id" tick={chartTheme.axisTick} />
                    <YAxis tick={chartTheme.axisTick} tickFormatter={(v) => `${v}%`} />
                    <Tooltip contentStyle={chartTheme.tooltipStyle} labelStyle={chartTheme.tooltipLabelStyle} itemStyle={chartTheme.tooltipItemStyle} formatter={(v) => `${v}%`} />
                    <Legend wrapperStyle={chartTheme.legendStyle} />
                    <Line
                      type="monotone"
                      dataKey="quarantine_rate_pct"
                      name="Quarantine %"
                      stroke="#F43F5E"
                      strokeWidth={2.5}
                    />
                    <Line
                      type="monotone"
                      dataKey="duplicate_rate_pct"
                      name="Duplicate %"
                      stroke="#06B6D4"
                      strokeWidth={2.5}
                    />
                  </LineChart>
                </ResponsiveContainer>
              )}
            </ChartCard>
          </div>

          <DataTable
            title="Data Quality & Quarantine Ledger (MySQL: data_quality_issues)"
            subtitle="Server-paginated row-level validation errors and deduplication actions"
            rows={data.rows}
            serverPagination={{
              page: data.pagination.page,
              totalPages: data.pagination.totalPages,
              totalItems: data.pagination.totalItems,
              onPageChange: setPage,
            }}
            columns={[
              { key: 'issue_id', label: 'Issue ID', mono: true, primary: true, sortable: true },
              { key: 'run_id', label: 'Run ID', mono: true, sortable: true },
              { key: 'source_name', label: 'Source', sortable: true },
              { key: 'issue_type', label: 'Issue Type', mono: true, sortable: true },
              {
                key: 'severity',
                label: 'Severity',
                sortable: true,
                render: (r) => <StatusBadge value={r.severity} />,
              },
              { key: 'field_name', label: 'Field', mono: true, sortable: true },
              { key: 'record_identifier', label: 'Record Key', mono: true, sortable: true },
              { key: 'issue_detail', label: 'Root-Cause Detail' },
              { key: 'detected_at', label: 'Detected At', mono: true, sortable: true },
            ]}
          />
        </>
      )}
    </>
  );
}
