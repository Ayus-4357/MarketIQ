import React, { useState } from 'react';
import { useOutletContext } from 'react-router-dom';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  Activity,
  CheckCircle2,
  DollarSign,
  TrendingUp,
  Users,
  Wallet,
} from 'lucide-react';
import ApiStateNotice from '../components/ApiStateNotice';
import KpiCard from '../components/KpiCard';
import ChartCard from '../components/ChartCard';
import DataTable from '../components/DataTable';
import StatusBadge from '../components/StatusBadge';
import { useChartTheme } from '../components/chartTheme';
import useApiQuery from '../hooks/useApiQuery';
import { fetchOverviewData } from '../services/analyticsService';
import { formatCurrency, formatNumber, formatPercent, formatRoi } from '../utils/formatters';

export default function OverviewPage() {
  const chartTheme = useChartTheme();
  const { dateRange, filterOptions } = useOutletContext();
  const [channel, setChannel] = useState('all');
  const [region, setRegion] = useState('all');

  const { data, loading, error, retry } = useApiQuery(
    (signal) => fetchOverviewData({ dateRange, channel, region }, signal),
    [dateRange, channel, region]
  );

  const latestRun = data?.kpis?.latestRun;

  return (
    <>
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
          <div className="kpi-grid cols-6">
            <KpiCard
              label="Total Ad Spend"
              value={formatCurrency(data.kpis.totalSpend)}
              subtitle="Paid & program media spend"
              icon={Wallet}
            />
            <KpiCard
              label="Attributed Revenue"
              value={formatCurrency(data.kpis.attributedRevenue)}
              subtitle={`Direct campaign_id · +${formatCurrency(
                data.kpis.unattributedRevenue
              )} unattributed`}
              icon={DollarSign}
              tone="positive"
            />
            <KpiCard
              label="Blended ROI"
              value={formatRoi(data.kpis.blendedRoiPct)}
              subtitle="(Revenue - Spend) / Spend"
              icon={TrendingUp}
              tone={data.kpis.blendedRoiPct > 0 ? 'positive' : 'neutral'}
            />
            <KpiCard
              label="Attributed Leads & Conv."
              value={`${formatNumber(data.kpis.totalLeads)} (${formatPercent(
                data.kpis.conversionRatePct
              )})`}
              subtitle={`${formatNumber(data.kpis.totalConversions)} closed-won conversions`}
              icon={Users}
            />
            <KpiCard
              label="Avg Account Pulse Score"
              value={data.kpis.avgPulseScore.toFixed(1)}
              subtitle="Deterministic rule-based engagement"
              icon={Activity}
            />
            <KpiCard
              label="Latest ETL Run"
              value={latestRun ? latestRun.status : 'N/A'}
              subtitle={
                latestRun
                  ? `${formatNumber(latestRun.rows_loaded)} rows loaded · ${
                      latestRun.rows_quarantined
                    } quarantined`
                  : 'No runs recorded'
              }
              icon={CheckCircle2}
              tone={latestRun?.status === 'FAILED' ? 'negative' : 'positive'}
            />
          </div>

          <div className="charts-grid">
            <ChartCard
              title="Spend vs. Attributed Revenue Trend"
              subtitle="Daily performance across active filter scope"
            >
              {data.trend.length === 0 ? (
                <div className="empty-state">No trend records match the selected filters.</div>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={data.trend}>
                    <CartesianGrid {...chartTheme.gridProps} />
                    <XAxis dataKey="weekLabel" tick={chartTheme.axisTick} />
                    <YAxis
                      tick={chartTheme.axisTick}
                      tickFormatter={(v) => `$${Math.round(v / 1000)}k`}
                    />
                    <Tooltip
                      contentStyle={chartTheme.tooltipStyle} labelStyle={chartTheme.tooltipLabelStyle} itemStyle={chartTheme.tooltipItemStyle}
                      formatter={(val) => formatCurrency(val)}
                    />
                    <Legend wrapperStyle={chartTheme.legendStyle} />
                    <Line
                      type="monotone"
                      dataKey="spend"
                      name="Ad Spend"
                      stroke="#6366F1"
                      strokeWidth={2.5}
                      dot={{ r: 3 }}
                    />
                    <Line
                      type="monotone"
                      dataKey="attributed_revenue"
                      name="Attributed Revenue"
                      stroke="#10B981"
                      strokeWidth={2.5}
                      dot={{ r: 3 }}
                    />
                  </LineChart>
                </ResponsiveContainer>
              )}
            </ChartCard>

            <ChartCard
              title="ROI % by Marketing Channel"
              subtitle="Calculated from channel totals; $0 spend channels return NULL (excluded from bars)"
            >
              {data.roiByChannel.filter((item) => item.roi_pct !== null).length === 0 ? (
                <div className="empty-state">No paid channel ROI records match the filters.</div>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={data.roiByChannel.filter((item) => item.roi_pct !== null)}
                    layout="vertical"
                    margin={{ left: 28, right: 16 }}
                  >
                    <CartesianGrid {...chartTheme.gridProps} horizontal={false} vertical />
                    <XAxis type="number" tick={chartTheme.axisTick} tickFormatter={(v) => `${v}%`} />
                    <YAxis dataKey="channel" type="category" width={115} tick={chartTheme.axisTick} />
                    <Tooltip
                      contentStyle={chartTheme.tooltipStyle} labelStyle={chartTheme.tooltipLabelStyle} itemStyle={chartTheme.tooltipItemStyle}
                      formatter={(val) => `${val}%`}
                    />
                    <ReferenceLine x={0} stroke={chartTheme.referenceLineStroke} />
                    <Bar dataKey="roi_pct" name="ROI %" radius={[0, 4, 4, 0]}>
                      {data.roiByChannel
                        .filter((item) => item.roi_pct !== null)
                        .map((entry) => (
                          <Cell
                            key={entry.channel}
                            fill={entry.roi_pct >= 0 ? '#10B981' : '#F43F5E'}
                          />
                        ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              )}
            </ChartCard>
          </div>

          <div className="two-col-grid">
            <DataTable
              title="Top 5 Campaigns by Attributed Revenue"
              subtitle="Sorted descending by attributed revenue"
              rows={data.topCampaigns}
              pageSize={5}
              columns={[
                { key: 'campaign_name', label: 'Campaign', primary: true, sortable: true },
                { key: 'channel', label: 'Channel', sortable: true },
                {
                  key: 'spend',
                  label: 'Spend',
                  mono: true,
                  sortable: true,
                  render: (r) => formatCurrency(r.spend),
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

            <DataTable
              title="Top 5 Engaged Accounts"
              subtitle="Ranked by explainable rule-based Pulse Score"
              rows={data.topAccounts}
              pageSize={5}
              columns={[
                { key: 'account_name', label: 'Account', primary: true, sortable: true },
                { key: 'industry', label: 'Industry', sortable: true },
                { key: 'pulse_score', label: 'Pulse Score', mono: true, sortable: true },
                {
                  key: 'engagement_tier',
                  label: 'Tier',
                  sortable: true,
                  render: (r) => <StatusBadge value={r.engagement_tier} />,
                },
                { key: 'converted_leads', label: 'Converted', mono: true, sortable: true },
              ]}
            />
          </div>
        </>
      )}
    </>
  );
}
