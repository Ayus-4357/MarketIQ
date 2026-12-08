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
import { DollarSign, Layers, MousePointerClick, TrendingUp } from 'lucide-react';
import ApiStateNotice from '../components/ApiStateNotice';
import KpiCard from '../components/KpiCard';
import ChartCard from '../components/ChartCard';
import DataTable from '../components/DataTable';
import StatusBadge from '../components/StatusBadge';
import { useChartTheme } from '../components/chartTheme';
import useApiQuery from '../hooks/useApiQuery';
import { fetchCampaignsData } from '../services/analyticsService';
import {
  formatCurrency,
  formatCurrencyDecimal,
  formatNumber,
  formatPercent,
  formatRoi,
} from '../utils/formatters';

export default function CampaignsPage() {
  const chartTheme = useChartTheme();
  const { dateRange, filterOptions } = useOutletContext();
  const [channel, setChannel] = useState('all');
  const [status, setStatus] = useState('all');
  const [search, setSearch] = useState('');

  const { data, loading, error, retry } = useApiQuery(
    (signal) => fetchCampaignsData({ dateRange, channel, status, search }, signal),
    [dateRange, channel, status, search]
  );

  return (
    <>
      {data?.attributionNote && (
        <div className="info-banner">
          <span>
            <strong>Attribution & Edge-Case Note:</strong> {data.attributionNote}
          </span>
        </div>
      )}

      <div className="filter-bar">
        <div className="filter-field">
          <span className="filter-label">Search:</span>
          <input
            type="text"
            className="input-control"
            placeholder="Campaign ID or name..."
            aria-label="Search campaigns by ID or name"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>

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
          <span className="filter-label">Status:</span>
          <select
            className="select-control"
            value={status}
            onChange={(e) => setStatus(e.target.value)}
          >
            <option value="all">All Statuses</option>
            {filterOptions.statuses.map((st) => (
              <option key={st} value={st}>
                {st}
              </option>
            ))}
          </select>
        </div>

        <button
          type="button"
          className="reset-btn"
          onClick={() => {
            setChannel('all');
            setStatus('all');
            setSearch('');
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
              label="Active / Matching Campaigns"
              value={`${data.kpis.activeCount} / ${data.kpis.totalCount}`}
              subtitle="Filtered campaign scope"
              icon={Layers}
            />
            <KpiCard
              label="Total Campaign Spend"
              value={formatCurrency(data.kpis.totalSpend)}
              subtitle="Cumulative spend in window"
              icon={DollarSign}
            />
            <KpiCard
              label="Blended CTR & Avg CPC"
              value={`${formatPercent(data.kpis.blendedCtrPct)} · ${formatCurrencyDecimal(
                data.kpis.avgCpc
              )}`}
              subtitle="Clicks / Impressions and Spend / Clicks"
              icon={MousePointerClick}
            />
            <KpiCard
              label="Revenue & Blended ROI"
              value={`${formatCurrency(data.kpis.totalRevenue)} (${formatRoi(
                data.kpis.blendedRoiPct
              )})`}
              subtitle="Attributed closed-won revenue"
              icon={TrendingUp}
              tone="positive"
            />
          </div>

          <div className="charts-grid">
            <ChartCard
              title="Campaign Spend vs. Attributed Revenue"
              subtitle="Comparison across matching campaigns"
            >
              {data.chartCampaigns.length === 0 ? (
                <div className="empty-state">No campaigns match the selected filters.</div>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.chartCampaigns}>
                    <CartesianGrid {...chartTheme.gridProps} />
                    <XAxis dataKey="campaign_id" tick={chartTheme.axisTick} />
                    <YAxis
                      tick={chartTheme.axisTick}
                      tickFormatter={(v) => `$${Math.round(v / 1000)}k`}
                    />
                    <Tooltip
                      contentStyle={chartTheme.tooltipStyle} labelStyle={chartTheme.tooltipLabelStyle} itemStyle={chartTheme.tooltipItemStyle}
                      formatter={(val) => formatCurrency(val)}
                    />
                    <Legend wrapperStyle={chartTheme.legendStyle} />
                    <Bar dataKey="spend" name="Spend" fill="#6366F1" radius={[4, 4, 0, 0]} />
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
              title="Campaign Clicks & Spend Trend"
              subtitle="Daily engagement and media cost"
            >
              {data.trend.length === 0 ? (
                <div className="empty-state">No daily performance records match the filters.</div>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={data.trend}>
                    <CartesianGrid {...chartTheme.gridProps} />
                    <XAxis dataKey="weekLabel" tick={chartTheme.axisTick} />
                    <YAxis yAxisId="left" tick={chartTheme.axisTick} />
                    <YAxis
                      yAxisId="right"
                      orientation="right"
                      tick={chartTheme.axisTick}
                      tickFormatter={(v) => `$${Math.round(v / 1000)}k`}
                    />
                    <Tooltip contentStyle={chartTheme.tooltipStyle} labelStyle={chartTheme.tooltipLabelStyle} itemStyle={chartTheme.tooltipItemStyle} />
                    <Legend wrapperStyle={chartTheme.legendStyle} />
                    <Line
                      yAxisId="left"
                      type="monotone"
                      dataKey="clicks"
                      name="Clicks"
                      stroke="#06B6D4"
                      strokeWidth={2.5}
                    />
                    <Line
                      yAxisId="right"
                      type="monotone"
                      dataKey="spend"
                      name="Spend ($)"
                      stroke="#6366F1"
                      strokeWidth={2.5}
                    />
                  </LineChart>
                </ResponsiveContainer>
              )}
            </ChartCard>
          </div>

          <DataTable
            title="Campaign Performance Ledger"
            subtitle="Click any column header to sort"
            rows={data.rows}
            columns={[
              { key: 'campaign_id', label: 'ID', mono: true, sortable: true },
              { key: 'campaign_name', label: 'Campaign Name', primary: true, sortable: true },
              { key: 'channel', label: 'Channel', sortable: true },
              {
                key: 'status',
                label: 'Status',
                sortable: true,
                render: (r) => <StatusBadge value={r.status} />,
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
              {
                key: 'spend',
                label: 'Spend',
                mono: true,
                sortable: true,
                render: (r) => formatCurrency(r.spend),
              },
              {
                key: 'cpc',
                label: 'CPC',
                mono: true,
                sortable: true,
                render: (r) => formatCurrencyDecimal(r.cpc),
              },
              { key: 'leads_count', label: 'Leads', mono: true, sortable: true },
              { key: 'conversions_count', label: 'Conv.', mono: true, sortable: true },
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
