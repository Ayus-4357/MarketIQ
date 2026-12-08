import React, { useState } from 'react';
import { useOutletContext } from 'react-router-dom';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Award, DollarSign, GitBranch, TrendingUp } from 'lucide-react';
import ApiStateNotice from '../components/ApiStateNotice';
import KpiCard from '../components/KpiCard';
import ChartCard from '../components/ChartCard';
import DataTable from '../components/DataTable';
import { useChartTheme } from '../components/chartTheme';
import useApiQuery from '../hooks/useApiQuery';
import { fetchChannelPerformanceData } from '../services/analyticsService';
import {
  formatCurrency,
  formatCurrencyDecimal,
  formatNumber,
  formatPercent,
  formatRoi,
} from '../utils/formatters';

export default function ChannelsPage() {
  const chartTheme = useChartTheme();
  const { dateRange, filterOptions } = useOutletContext();
  const [channel, setChannel] = useState('all');
  const [objective, setObjective] = useState('all');

  const { data, loading, error, retry } = useApiQuery(
    (signal) => fetchChannelPerformanceData({ channel, objective }, signal),
    [channel, objective]
  );

  return (
    <>
      {dateRange !== 'all' && (
        <div className="info-banner">
          <span>
            <strong>Scope Note:</strong> Channel benchmarks are aggregated from{' '}
            <code className="mono">vw_channel_summary</code> across all loaded data; global date
            range slicing does not apply to this endpoint.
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
          </select>
        </div>

        <div className="filter-field">
          <span className="filter-label">Objective:</span>
          <select
            className="select-control"
            value={objective}
            onChange={(e) => setObjective(e.target.value)}
          >
            <option value="all">All Objectives</option>
            {filterOptions.objectives.map((obj) => (
              <option key={obj} value={obj}>
                {obj}
              </option>
            ))}
          </select>
        </div>

        <button
          type="button"
          className="reset-btn"
          onClick={() => {
            setChannel('all');
            setObjective('all');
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
              label="Top Paid ROI Channel"
              value={data.kpis.topRoiChannel}
              subtitle={`ROI: ${formatRoi(data.kpis.topRoiPct)}`}
              icon={Award}
              tone="positive"
            />
            <KpiCard
              label="Lowest Paid CPL Channel"
              value={data.kpis.lowestCplChannel}
              subtitle={`CPL: ${formatCurrencyDecimal(data.kpis.lowestCpl)}`}
              icon={TrendingUp}
              tone="positive"
            />
            <KpiCard
              label="Active Channels"
              value={data.kpis.activeChannels}
              subtitle="Channels in active scope"
              icon={GitBranch}
            />
            <KpiCard
              label="Blended Cost Per Lead"
              value={formatCurrencyDecimal(data.kpis.blendedCpl)}
              subtitle="Total Spend / Total Leads"
              icon={DollarSign}
            />
          </div>

          <div className="charts-grid">
            <ChartCard
              title="Spend vs. Attributed Revenue by Channel"
              subtitle="ROI computed from channel totals (never averaged)"
            >
              {data.rows.length === 0 ? (
                <div className="empty-state">No channels match the selected filters.</div>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.rows}>
                    <CartesianGrid {...chartTheme.gridProps} />
                    <XAxis dataKey="channel" tick={chartTheme.axisTick} />
                    <YAxis
                      tick={chartTheme.axisTick}
                      tickFormatter={(v) => `$${Math.round(v / 1000)}k`}
                    />
                    <Tooltip
                      contentStyle={chartTheme.tooltipStyle} labelStyle={chartTheme.tooltipLabelStyle} itemStyle={chartTheme.tooltipItemStyle}
                      formatter={(val) => formatCurrency(val)}
                    />
                    <Legend wrapperStyle={chartTheme.legendStyle} />
                    <Bar dataKey="total_spend" name="Spend" fill="#6366F1" radius={[4, 4, 0, 0]} />
                    <Bar
                      dataKey="attributed_revenue"
                      name="Attributed Revenue"
                      fill="#10B981"
                      radius={[4, 4, 0, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </ChartCard>

            <ChartCard
              title="Channel Conversion Rate % vs. CTR %"
              subtitle="Click engagement compared against lead-to-conversion efficiency"
            >
              {data.rows.length === 0 ? (
                <div className="empty-state">No channels match the selected filters.</div>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.rows}>
                    <CartesianGrid {...chartTheme.gridProps} />
                    <XAxis dataKey="channel" tick={chartTheme.axisTick} />
                    <YAxis tick={chartTheme.axisTick} tickFormatter={(v) => `${v}%`} />
                    <Tooltip
                      contentStyle={chartTheme.tooltipStyle} labelStyle={chartTheme.tooltipLabelStyle} itemStyle={chartTheme.tooltipItemStyle}
                      formatter={(val) => (val === null ? 'N/A' : `${Number(val).toFixed(2)}%`)}
                    />
                    <Legend wrapperStyle={chartTheme.legendStyle} />
                    <Bar dataKey="ctr_pct" name="CTR %" fill="#06B6D4" radius={[4, 4, 0, 0]} />
                    <Bar
                      dataKey="conversion_rate_pct"
                      name="Conversion Rate %"
                      fill="#F59E0B"
                      radius={[4, 4, 0, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </ChartCard>
          </div>

          <DataTable
            title="Channel Benchmark Matrix"
            subtitle="Zero-spend organic channels display N/A for ROI"
            rows={data.rows}
            columns={[
              { key: 'channel', label: 'Channel', primary: true, sortable: true },
              { key: 'campaigns_count', label: 'Campaigns', mono: true, sortable: true },
              {
                key: 'total_spend',
                label: 'Spend',
                mono: true,
                sortable: true,
                render: (r) => formatCurrency(r.total_spend),
              },
              {
                key: 'impressions',
                label: 'Impressions',
                mono: true,
                sortable: true,
                render: (r) => formatNumber(r.impressions),
              },
              {
                key: 'clicks',
                label: 'Clicks',
                mono: true,
                sortable: true,
                render: (r) => formatNumber(r.clicks),
              },
              {
                key: 'ctr_pct',
                label: 'CTR %',
                mono: true,
                sortable: true,
                render: (r) => formatPercent(r.ctr_pct, 2),
              },
              { key: 'leads_count', label: 'Leads', mono: true, sortable: true },
              {
                key: 'cpl',
                label: 'CPL',
                mono: true,
                sortable: true,
                render: (r) => formatCurrencyDecimal(r.cpl),
              },
              { key: 'conversions_count', label: 'Conv.', mono: true, sortable: true },
              {
                key: 'conversion_rate_pct',
                label: 'Conv. %',
                mono: true,
                sortable: true,
                render: (r) => formatPercent(r.conversion_rate_pct),
              },
              {
                key: 'attributed_revenue',
                label: 'Revenue',
                mono: true,
                sortable: true,
                render: (r) => formatCurrency(r.attributed_revenue),
              },
              {
                key: 'roi_pct',
                label: 'ROI %',
                mono: true,
                sortable: true,
                render: (r) => formatRoi(r.roi_pct),
              },
            ]}
          />
        </>
      )}
    </>
  );
}
