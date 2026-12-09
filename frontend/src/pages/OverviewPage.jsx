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
  Target,
  TrendingUp,
  Users,
  Wallet,
} from 'lucide-react';
import ApiStateNotice from '../components/ApiStateNotice';
import KpiCard from '../components/KpiCard';
import ChartCard from '../components/ChartCard';
import DataTable from '../components/DataTable';
import StatusBadge from '../components/StatusBadge';
import {
  FunnelTrapezoidPanel,
  RegionalInsightsPanel,
  TopCampaignRoiPanel,
} from '../components/CommandCenterVisuals';
import { useChartTheme } from '../components/chartTheme';
import useApiQuery from '../hooks/useApiQuery';
import {
  fetchAccountIntelligenceData,
  fetchFunnelAnalysisData,
  fetchOverviewData,
} from '../services/analyticsService';
import { formatCurrency, formatNumber, formatPercent, formatRoi } from '../utils/formatters';

export default function OverviewPage() {
  const chartTheme = useChartTheme();
  const { dateRange, filterOptions } = useOutletContext();
  const [channel, setChannel] = useState('all');
  const [region, setRegion] = useState('all');

  const { data, loading, error, retry } = useApiQuery(
    async (signal) => {
      const [overview, funnel, accounts] = await Promise.all([
        fetchOverviewData({ dateRange, channel, region }, signal),
        fetchFunnelAnalysisData({ channel, region }, signal),
        fetchAccountIntelligenceData({ region }, signal),
      ]);
      return { overview, funnel, accounts };
    },
    [dateRange, channel, region]
  );

  const overview = data?.overview;
  const funnel = data?.funnel;
  const accounts = data?.accounts;
  const latestRun = overview?.kpis?.latestRun;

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

      {!loading && !error && overview && (
        <>
          <div className="kpi-grid">
            <KpiCard
              label="Total Spend"
              value={formatCurrency(overview.kpis.totalSpend)}
              subtitle="Paid & program media spend"
              icon={Wallet}
              accent="teal"
            />
            <KpiCard
              label="Attributed Leads"
              value={formatNumber(overview.kpis.totalLeads)}
              subtitle={`${formatPercent(overview.kpis.conversionRatePct)} lead-to-win rate`}
              icon={Users}
              accent="teal"
            />
            <KpiCard
              label="Conversions"
              value={formatNumber(overview.kpis.totalConversions)}
              subtitle={`${formatCurrency(overview.kpis.attributedRevenue)} attributed`}
              icon={Target}
              accent="gold"
              tone="positive"
            />
            <KpiCard
              label="Blended ROI"
              value={formatRoi(overview.kpis.blendedRoiPct)}
              subtitle="(Attributed Rev - Spend) / Spend"
              icon={TrendingUp}
              accent="positive"
              tone={overview.kpis.blendedRoiPct > 0 ? 'positive' : 'neutral'}
            />
          </div>

          <div className="executive-telemetry-strip">
            <div className="telemetry-item">
              <Activity size={14} style={{ color: 'var(--accent-teal-text)' }} />
              <span className="telemetry-label">Avg Account Pulse Score (Rule-Based, Not AI):</span>
              <strong className="mono">{overview.kpis.avgPulseScore.toFixed(1)}</strong>
            </div>

            <div className="telemetry-item">
              <span className="telemetry-label">Unattributed CRM Revenue:</span>
              <strong className="mono">{formatCurrency(overview.kpis.unattributedRevenue)}</strong>
            </div>

            <div className="telemetry-item">
              <CheckCircle2
                size={14}
                style={{
                  color:
                    latestRun?.status === 'FAILED'
                      ? 'var(--status-danger-text)'
                      : 'var(--accent-gold-text)',
                }}
              />
              <span className="telemetry-label">Latest ETL Run:</span>
              <StatusBadge value={latestRun ? latestRun.status : 'N/A'} />
              {latestRun && (
                <span className="mono">
                  {formatNumber(latestRun.rows_loaded)} loaded ·{' '}
                  {formatNumber(latestRun.rows_quarantined)} quarantined
                </span>
              )}
            </div>
          </div>

          <div className="command-center-grid">
            <ChartCard
              title="Leads & Accounts by Region"
              subtitle={
                dateRange !== 'all'
                  ? 'All loaded account history (region filter active)'
                  : 'Real regional distribution from vw_account_pulse'
              }
              autoHeight
            >
              <RegionalInsightsPanel
                accountsRows={accounts?.rows || []}
                selectedRegion={region}
              />
            </ChartCard>

            <ChartCard
              title="Funnel Performance"
              subtitle={
                dateRange !== 'all'
                  ? 'All loaded CRM snapshots (channel & region filtered)'
                  : 'Lead to Closed-Won snapshot progression'
              }
              autoHeight
            >
              <FunnelTrapezoidPanel
                stages={funnel?.stages || []}
                disqualifiedTotal={funnel?.kpis?.disqualifiedLeadsTotal || 0}
              />
            </ChartCard>

            <ChartCard
              title="Campaign ROI (Top 5)"
              subtitle="Top campaigns ranked by attributed revenue"
              autoHeight
            >
              <TopCampaignRoiPanel campaigns={overview.topCampaigns || []} />
            </ChartCard>
          </div>

          <div className="charts-grid">
            <ChartCard
              title="Spend vs. Attributed Revenue Trend"
              subtitle="Daily performance across active filter scope"
            >
              {overview.trend.length === 0 ? (
                <div className="empty-state">No trend records match the selected filters.</div>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={overview.trend}>
                    <CartesianGrid {...chartTheme.gridProps} />
                    <XAxis dataKey="weekLabel" tick={chartTheme.axisTick} />
                    <YAxis
                      tick={chartTheme.axisTick}
                      tickFormatter={(v) => `$${Math.round(v / 1000)}k`}
                    />
                    <Tooltip
                      contentStyle={chartTheme.tooltipStyle}
                      labelStyle={chartTheme.tooltipLabelStyle}
                      itemStyle={chartTheme.tooltipItemStyle}
                      formatter={(val) => formatCurrency(val)}
                    />
                    <Legend wrapperStyle={chartTheme.legendStyle} />
                    <Line
                      type="monotone"
                      dataKey="spend"
                      name="Ad Spend"
                      stroke={chartTheme.series.secondary}
                      strokeWidth={2.5}
                      dot={{ r: 3 }}
                    />
                    <Line
                      type="monotone"
                      dataKey="attributed_revenue"
                      name="Attributed Revenue"
                      stroke={chartTheme.series.primary}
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
              {overview.roiByChannel.filter((item) => item.roi_pct !== null).length === 0 ? (
                <div className="empty-state">No paid channel ROI records match the filters.</div>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={overview.roiByChannel.filter((item) => item.roi_pct !== null)}
                    layout="vertical"
                    margin={{ left: 28, right: 16 }}
                  >
                    <CartesianGrid {...chartTheme.gridProps} horizontal={false} vertical />
                    <XAxis type="number" tick={chartTheme.axisTick} tickFormatter={(v) => `${v}%`} />
                    <YAxis dataKey="channel" type="category" width={115} tick={chartTheme.axisTick} />
                    <Tooltip
                      contentStyle={chartTheme.tooltipStyle}
                      labelStyle={chartTheme.tooltipLabelStyle}
                      itemStyle={chartTheme.tooltipItemStyle}
                      formatter={(val) => `${val}%`}
                    />
                    <ReferenceLine x={0} stroke={chartTheme.referenceLineStroke} />
                    <Bar dataKey="roi_pct" name="ROI %" radius={[0, 4, 4, 0]}>
                      {overview.roiByChannel
                        .filter((item) => item.roi_pct !== null)
                        .map((entry) => (
                          <Cell
                            key={entry.channel}
                            fill={
                              entry.roi_pct >= 0
                                ? chartTheme.series.primary
                                : chartTheme.series.danger
                            }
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
              rows={overview.topCampaigns}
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
              subtitle="Ranked by explainable rule-based Pulse Score (not AI)"
              rows={overview.topAccounts}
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
