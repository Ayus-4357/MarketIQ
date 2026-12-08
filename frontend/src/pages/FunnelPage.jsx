import React, { useState } from 'react';
import { useOutletContext } from 'react-router-dom';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { AlertTriangle, CheckCircle2, Filter, TrendingDown } from 'lucide-react';
import ApiStateNotice from '../components/ApiStateNotice';
import KpiCard from '../components/KpiCard';
import ChartCard from '../components/ChartCard';
import DataTable from '../components/DataTable';
import { useChartTheme } from '../components/chartTheme';
import useApiQuery from '../hooks/useApiQuery';
import { fetchFunnelAnalysisData } from '../services/analyticsService';
import { formatNumber, formatPercent } from '../utils/formatters';

const FUNNEL_COLORS = ['#6366F1', '#4F46E5', '#06B6D4', '#0EA5E9', '#10B981'];

export default function FunnelPage() {
  const chartTheme = useChartTheme();
  const { dateRange, filterOptions } = useOutletContext();
  const [channel, setChannel] = useState('all');
  const [region, setRegion] = useState('all');

  const { data, loading, error, retry } = useApiQuery(
    (signal) => fetchFunnelAnalysisData({ channel, region }, signal),
    [channel, region]
  );

  return (
    <>
      {dateRange !== 'all' && (
        <div className="info-banner">
          <span>
            <strong>Scope Note:</strong> Funnel progression uses all loaded lead snapshots (
            <code className="mono">vw_funnel_stages</code>); global date range slicing does not
            apply to this endpoint.
          </span>
        </div>
      )}

      {data?.assumptionNote && (
        <div className="info-banner">
          <span>
            <strong>Funnel Assumption:</strong> {data.assumptionNote}
          </span>
        </div>
      )}

      <div className="filter-bar">
        <div className="filter-field">
          <span className="filter-label">Channel:</span>
          <select
            className="select-control"
            value={channel}
            onChange={(e) => setChannel(e.target.value)}
          >
            <option value="all">All Channels</option>
            {filterOptions.channels.map((ch) => (
              <option key={ch} value={ch}>
                {ch}
              </option>
            ))}
            <option value="Unattributed">Unattributed</option>
          </select>
        </div>

        <div className="filter-field">
          <span className="filter-label">Region:</span>
          <select
            className="select-control"
            value={region}
            onChange={(e) => setRegion(e.target.value)}
          >
            <option value="all">All Regions</option>
            {filterOptions.regions.map((reg) => (
              <option key={reg} value={reg}>
                {reg}
              </option>
            ))}
          </select>
        </div>

        <button
          type="button"
          className="reset-btn"
          onClick={() => {
            setChannel('all');
            setRegion('all');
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
              label="Active Top-of-Funnel Leads"
              value={formatNumber(data.kpis.topOfFunnelLeads)}
              subtitle={`${formatNumber(
                data.kpis.disqualifiedLeadsTotal
              )} disqualified lead(s) reported separately`}
              icon={Filter}
            />
            <KpiCard
              label="MQL → SQL Conversion"
              value={formatPercent(data.kpis.mqlToSqlPct)}
              subtitle="Sales qualification handoff"
              icon={CheckCircle2}
            />
            <KpiCard
              label="Lead → Closed-Won Rate"
              value={formatPercent(data.kpis.overallWinRatePct)}
              subtitle="End-to-end active lead conversion"
              icon={TrendingDown}
              tone="positive"
            />
            <KpiCard
              label="Highest Drop-Off Stage"
              value={data.kpis.biggestDropStage}
              subtitle={`${formatPercent(data.kpis.biggestDropPct)} drop from previous stage`}
              icon={AlertTriangle}
              tone="warning"
            />
          </div>

          <div className="charts-grid">
            <ChartCard
              title="B2B Conversion Funnel"
              subtitle="Cumulative non-disqualified progression from Lead to Closed-Won"
            >
              {data.kpis.topOfFunnelLeads === 0 ? (
                <div className="empty-state">
                  No active progressing leads match the selected filters (disqualified:{' '}
                  {data.kpis.disqualifiedLeadsTotal}).
                </div>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.stages} layout="vertical" margin={{ left: 16, right: 20 }}>
                    <CartesianGrid {...chartTheme.gridProps} horizontal={false} vertical />
                    <XAxis type="number" tick={chartTheme.axisTick} />
                    <YAxis dataKey="stage_name" type="category" width={95} tick={chartTheme.axisTick} />
                    <Tooltip contentStyle={chartTheme.tooltipStyle} labelStyle={chartTheme.tooltipLabelStyle} itemStyle={chartTheme.tooltipItemStyle} />
                    <Bar dataKey="count" name="Cumulative Leads" radius={[0, 6, 6, 0]}>
                      {data.stages.map((entry, idx) => (
                        <Cell
                          key={entry.stage_name}
                          fill={FUNNEL_COLORS[idx % FUNNEL_COLORS.length]}
                        />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              )}
            </ChartCard>

            <ChartCard
              title="Stage-to-Stage Drop-Off Rate %"
              subtitle="Percentage of progressing leads lost before reaching each stage"
            >
              {data.kpis.topOfFunnelLeads === 0 ? (
                <div className="empty-state">No stage drop-off percentages to display.</div>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.stages.slice(1)}>
                    <CartesianGrid {...chartTheme.gridProps} />
                    <XAxis dataKey="stage_name" tick={chartTheme.axisTick} />
                    <YAxis tick={chartTheme.axisTick} tickFormatter={(v) => `${v}%`} />
                    <Tooltip
                      contentStyle={chartTheme.tooltipStyle} labelStyle={chartTheme.tooltipLabelStyle} itemStyle={chartTheme.tooltipItemStyle}
                      formatter={(val) => (val === null ? 'N/A' : `${Number(val).toFixed(1)}%`)}
                    />
                    <Bar
                      dataKey="drop_off_pct"
                      name="Drop-Off %"
                      fill="#F43F5E"
                      radius={[6, 6, 0, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </ChartCard>
          </div>

          <DataTable
            title="Funnel Stage Breakdown"
            subtitle="Disqualified leads are tracked separately and excluded from progressing counts"
            rows={data.stages}
            columns={[
              { key: 'stage_order', label: 'Order', mono: true, sortable: true },
              { key: 'stage_name', label: 'Funnel Stage', primary: true, sortable: true },
              {
                key: 'current_stage_count',
                label: 'Current Snapshot',
                mono: true,
                sortable: true,
                render: (r) => formatNumber(r.current_stage_count),
              },
              {
                key: 'count',
                label: 'Cumulative Reached',
                mono: true,
                sortable: true,
                render: (r) => formatNumber(r.count),
              },
              {
                key: 'disqualified_at_stage',
                label: 'Disqualified',
                mono: true,
                sortable: true,
                render: (r) => formatNumber(r.disqualified_at_stage),
              },
              {
                key: 'pct_of_top',
                label: '% of Initial',
                mono: true,
                sortable: true,
                render: (r) => formatPercent(r.pct_of_top),
              },
              {
                key: 'step_conversion_pct',
                label: 'Step Conv. %',
                mono: true,
                sortable: true,
                render: (r) => formatPercent(r.step_conversion_pct),
              },
              {
                key: 'drop_off_count',
                label: 'Drop-Off Count',
                mono: true,
                sortable: true,
                render: (r) => formatNumber(r.drop_off_count),
              },
              {
                key: 'drop_off_pct',
                label: 'Drop-Off %',
                mono: true,
                sortable: true,
                render: (r) => formatPercent(r.drop_off_pct),
              },
            ]}
          />
        </>
      )}
    </>
  );
}
