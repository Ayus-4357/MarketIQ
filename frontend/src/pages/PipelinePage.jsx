import React, { useState } from 'react';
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
import { CheckCircle2, Clock, Database, Layers } from 'lucide-react';
import ApiStateNotice from '../components/ApiStateNotice';
import KpiCard from '../components/KpiCard';
import ChartCard from '../components/ChartCard';
import DataTable from '../components/DataTable';
import StatusBadge from '../components/StatusBadge';
import { useChartTheme } from '../components/chartTheme';
import useApiQuery from '../hooks/useApiQuery';
import { fetchPipelineRunsData } from '../services/analyticsService';
import { formatNumber, formatPercent } from '../utils/formatters';

export default function PipelinePage() {
  const chartTheme = useChartTheme();
  const [status, setStatus] = useState('all');

  const { data, loading, error, retry } = useApiQuery(
    (signal) => fetchPipelineRunsData({ status }, signal),
    [status]
  );

  return (
    <>
      <div className="filter-bar">
        <div className="filter-field">
          <span className="filter-label">Run Status:</span>
          <select
            className="select-control"
            value={status}
            onChange={(e) => setStatus(e.target.value)}
          >
            <option value="all">All Statuses</option>
            <option value="SUCCESS">SUCCESS</option>
            <option value="PARTIAL_SUCCESS">PARTIAL_SUCCESS</option>
            <option value="FAILED">FAILED</option>
          </select>
        </div>

        <button type="button" className="reset-btn" onClick={() => setStatus('all')}>
          Reset Filters
        </button>
      </div>

      {(loading || error) && <ApiStateNotice loading={loading} error={error} onRetry={retry} />}

      {!loading && !error && data && (
        <>
          <div className="kpi-grid">
            <KpiCard
              label="Total ETL Runs"
              value={data.kpis.totalRuns}
              subtitle="Matching pipeline batches"
              icon={Layers}
            />
            <KpiCard
              label="Run Completion Rate"
              value={formatPercent(data.kpis.successRatePct)}
              subtitle="SUCCESS or PARTIAL_SUCCESS runs"
              icon={CheckCircle2}
              tone="positive"
            />
            <KpiCard
              label="Latest Batch Output"
              value={`${formatNumber(data.kpis.lastLoaded)} loaded`}
              subtitle={`${formatNumber(data.kpis.lastQuarantined)} rows quarantined`}
              icon={Database}
            />
            <KpiCard
              label="Avg Execution Duration"
              value={`${data.kpis.avgDurationSec.toFixed(2)}s`}
              subtitle="End-to-end batch runtime"
              icon={Clock}
            />
          </div>

          <div className="charts-grid">
            <ChartCard
              title="Records Processed per ETL Run"
              subtitle="Valid Loaded vs. Duplicates Removed vs. Quarantined"
            >
              {data.chartRuns.length === 0 ? (
                <div className="empty-state">No ETL runs match the selected status filter.</div>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.chartRuns}>
                    <CartesianGrid {...chartTheme.gridProps} />
                    <XAxis dataKey="run_id" tick={chartTheme.axisTick} />
                    <YAxis tick={chartTheme.axisTick} />
                    <Tooltip contentStyle={chartTheme.tooltipStyle} labelStyle={chartTheme.tooltipLabelStyle} itemStyle={chartTheme.tooltipItemStyle} />
                    <Legend wrapperStyle={chartTheme.legendStyle} />
                    <Bar dataKey="rows_loaded" name="Loaded" stackId="a" fill="#10B981" />
                    <Bar
                      dataKey="duplicates_removed"
                      name="Duplicates Removed"
                      stackId="a"
                      fill="#06B6D4"
                    />
                    <Bar
                      dataKey="rows_quarantined"
                      name="Quarantined"
                      stackId="a"
                      fill="#F59E0B"
                      radius={[4, 4, 0, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </ChartCard>

            <ChartCard
              title="Pipeline Execution Duration (Seconds)"
              subtitle="Runtime trend across recorded runs"
            >
              {data.chartRuns.length === 0 ? (
                <div className="empty-state">No ETL runs match the selected status filter.</div>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={data.chartRuns}>
                    <CartesianGrid {...chartTheme.gridProps} />
                    <XAxis dataKey="run_id" tick={chartTheme.axisTick} />
                    <YAxis tick={chartTheme.axisTick} tickFormatter={(v) => `${v}s`} />
                    <Tooltip contentStyle={chartTheme.tooltipStyle} labelStyle={chartTheme.tooltipLabelStyle} itemStyle={chartTheme.tooltipItemStyle} formatter={(v) => `${v}s`} />
                    <Line
                      type="monotone"
                      dataKey="duration_sec"
                      name="Duration (sec)"
                      stroke="#6366F1"
                      strokeWidth={2.5}
                    />
                  </LineChart>
                </ResponsiveContainer>
              )}
            </ChartCard>
          </div>

          <DataTable
            title="ETL Run History Ledger (MySQL: etl_runs)"
            subtitle="Audit trail of batch counts, status, and error details"
            rows={data.rows}
            columns={[
              { key: 'run_id', label: 'Run ID', mono: true, primary: true, sortable: true },
              {
                key: 'status',
                label: 'Status',
                sortable: true,
                render: (r) => <StatusBadge value={r.status} />,
              },
              { key: 'started_at', label: 'Started At', mono: true, sortable: true },
              {
                key: 'duration_sec',
                label: 'Duration',
                mono: true,
                sortable: true,
                render: (r) => (r.duration_sec !== null ? `${r.duration_sec}s` : '—'),
              },
              { key: 'rows_read', label: 'Read', mono: true, sortable: true },
              { key: 'rows_valid', label: 'Valid', mono: true, sortable: true },
              { key: 'duplicates_removed', label: 'Dupes', mono: true, sortable: true },
              { key: 'rows_quarantined', label: 'Quarantined', mono: true, sortable: true },
              { key: 'rows_loaded', label: 'Loaded', mono: true, sortable: true },
              {
                key: 'error_message',
                label: 'Notes / Error',
                render: (r) => r.error_message || '—',
              },
            ]}
          />
        </>
      )}
    </>
  );
}
