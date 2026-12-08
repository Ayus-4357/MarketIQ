import React, { useState } from 'react';
import { useOutletContext } from 'react-router-dom';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Activity, Building2, CheckCircle2, Flame } from 'lucide-react';
import ApiStateNotice from '../components/ApiStateNotice';
import KpiCard from '../components/KpiCard';
import ChartCard from '../components/ChartCard';
import DataTable from '../components/DataTable';
import StatusBadge from '../components/StatusBadge';
import { useChartTheme } from '../components/chartTheme';
import useApiQuery from '../hooks/useApiQuery';
import { fetchAccountIntelligenceData } from '../services/analyticsService';
import { formatPercent } from '../utils/formatters';

export default function AccountsPage() {
  const chartTheme = useChartTheme();
  const { dateRange, filterOptions } = useOutletContext();
  const [industry, setIndustry] = useState('all');
  const [companySize, setCompanySize] = useState('all');
  const [region, setRegion] = useState('all');
  const [tier, setTier] = useState('all');

  const { data, loading, error, retry } = useApiQuery(
    (signal) =>
      fetchAccountIntelligenceData({ industry, companySize, region, tier }, signal),
    [industry, companySize, region, tier]
  );

  return (
    <>
      {dateRange !== 'all' && (
        <div className="info-banner">
          <span>
            <strong>Scope Note:</strong> Account Pulse scores are computed across all loaded
            engagement history (`vw_account_pulse`); global date range slicing does not apply to
            this endpoint.
          </span>
        </div>
      )}

      {data?.formulaNote && (
        <section className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">
                Explainable Account Engagement Methodology (No AI Claims)
              </h2>
              <p className="card-subtitle">
                Every account&apos;s Pulse Score is computed deterministically from auditable SQL
                inputs.
              </p>
            </div>
            <span className="badge info">Rule-Based Formula</span>
          </div>
          <div className="formula-box">{data.formulaNote}</div>
        </section>
      )}

      <div className="filter-bar">
        <div className="filter-field">
          <span className="filter-label">Industry:</span>
          <select
            className="select-control"
            value={industry}
            onChange={(e) => setIndustry(e.target.value)}
          >
            <option value="all">All Industries</option>
            {filterOptions.industries.map((ind) => (
              <option key={ind} value={ind}>
                {ind}
              </option>
            ))}
          </select>
        </div>

        <div className="filter-field">
          <span className="filter-label">Size:</span>
          <select
            className="select-control"
            value={companySize}
            onChange={(e) => setCompanySize(e.target.value)}
          >
            <option value="all">All Sizes</option>
            {filterOptions.companySizes.map((sz) => (
              <option key={sz} value={sz}>
                {sz}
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

        <div className="filter-field">
          <span className="filter-label">Tier:</span>
          <select
            className="select-control"
            value={tier}
            onChange={(e) => setTier(e.target.value)}
          >
            <option value="all">All Tiers</option>
            <option value="High">High</option>
            <option value="Medium">Medium</option>
            <option value="Low">Low</option>
          </select>
        </div>

        <button
          type="button"
          className="reset-btn"
          onClick={() => {
            setIndustry('all');
            setCompanySize('all');
            setRegion('all');
            setTier('all');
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
              label="Tracked Accounts"
              value={data.kpis.totalAccounts}
              subtitle="Matching B2B accounts"
              icon={Building2}
            />
            <KpiCard
              label="High-Engagement Accounts"
              value={`${data.kpis.highEngagementCount} (${formatPercent(
                data.kpis.highEngagementPct
              )})`}
              subtitle="Pulse Score ≥ 75"
              icon={Flame}
              tone="positive"
            />
            <KpiCard
              label="Average Pulse Score"
              value={data.kpis.avgPulseScore.toFixed(1)}
              subtitle="Mean deterministic score"
              icon={Activity}
            />
            <KpiCard
              label="Accounts with Conversions"
              value={data.kpis.convertedAccountsCount}
              subtitle="≥ 1 closed-won lead"
              icon={CheckCircle2}
              tone="positive"
            />
          </div>

          <div className="charts-grid">
            <ChartCard
              title="Account Distribution by Engagement Tier"
              subtitle="Threshold rules: High ≥ 75, Medium 40–74, Low < 40"
            >
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.tierDistribution}>
                  <CartesianGrid {...chartTheme.gridProps} />
                  <XAxis dataKey="tier" tick={chartTheme.axisTick} />
                  <YAxis allowDecimals={false} tick={chartTheme.axisTick} />
                  <Tooltip contentStyle={chartTheme.tooltipStyle} labelStyle={chartTheme.tooltipLabelStyle} itemStyle={chartTheme.tooltipItemStyle} />
                  <Bar dataKey="count" name="Accounts" radius={[6, 6, 0, 0]}>
                    {data.tierDistribution.map((entry) => (
                      <Cell key={entry.tier} fill={entry.color} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </ChartCard>

            <ChartCard
              title="Top Accounts — Pulse Score Breakdown"
              subtitle="Stacked points: Web Events + Campaign Touches + Lead Progression"
            >
              {data.topScoreBreakdown.length === 0 ? (
                <div className="empty-state">No accounts match the selected filters.</div>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={data.topScoreBreakdown}
                    layout="vertical"
                    margin={{ left: 32, right: 16 }}
                  >
                    <CartesianGrid {...chartTheme.gridProps} horizontal={false} vertical />
                    <XAxis type="number" tick={chartTheme.axisTick} />
                    <YAxis
                      dataKey="account_name"
                      type="category"
                      width={145}
                      tick={chartTheme.axisTick}
                    />
                    <Tooltip contentStyle={chartTheme.tooltipStyle} labelStyle={chartTheme.tooltipLabelStyle} itemStyle={chartTheme.tooltipItemStyle} />
                    <Legend wrapperStyle={chartTheme.legendStyle} />
                    <Bar dataKey="web_score" name="Web Score" stackId="a" fill="#06B6D4" />
                    <Bar
                      dataKey="campaign_score"
                      name="Campaign Score"
                      stackId="a"
                      fill="#6366F1"
                    />
                    <Bar
                      dataKey="lead_score"
                      name="Lead Score"
                      stackId="a"
                      fill="#10B981"
                      radius={[0, 4, 4, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </ChartCard>
          </div>

          <DataTable
            title="Account Intelligence Ledger"
            subtitle="Full score components and CRM progression per account"
            rows={data.rows}
            columns={[
              { key: 'account_id', label: 'ID', mono: true, sortable: true },
              { key: 'account_name', label: 'Account Name', primary: true, sortable: true },
              { key: 'industry', label: 'Industry', sortable: true },
              { key: 'company_size', label: 'Size', sortable: true },
              { key: 'region', label: 'Region', sortable: true },
              { key: 'web_events_count', label: 'Web Events', mono: true, sortable: true },
              { key: 'high_intent_events', label: 'High-Intent', mono: true, sortable: true },
              { key: 'lead_count', label: 'Leads', mono: true, sortable: true },
              {
                key: 'highest_lead_stage',
                label: 'Top Stage',
                sortable: true,
                render: (r) => <StatusBadge value={r.highest_lead_stage} />,
              },
              { key: 'pulse_score', label: 'Pulse Score', mono: true, sortable: true },
              {
                key: 'engagement_tier',
                label: 'Tier',
                sortable: true,
                render: (r) => <StatusBadge value={r.engagement_tier} />,
              },
              { key: 'last_activity_at', label: 'Last Activity', mono: true, sortable: true },
            ]}
          />
        </>
      )}
    </>
  );
}
