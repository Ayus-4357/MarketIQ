import React, { useEffect, useState } from 'react';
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
import { CheckCircle2, DollarSign, UserCheck, Users } from 'lucide-react';
import ApiStateNotice from '../components/ApiStateNotice';
import KpiCard from '../components/KpiCard';
import ChartCard from '../components/ChartCard';
import DataTable from '../components/DataTable';
import StatusBadge from '../components/StatusBadge';
import { useChartTheme } from '../components/chartTheme';
import useApiQuery from '../hooks/useApiQuery';
import { fetchLeadsData } from '../services/analyticsService';
import { formatCurrency, formatPercent } from '../utils/formatters';

const PAGE_SIZE = 8;

export default function LeadsPage() {
  const chartTheme = useChartTheme();
  const { dateRange, filterOptions } = useOutletContext();
  const [channel, setChannel] = useState('all');
  const [stage, setStage] = useState('all');
  const [status, setStatus] = useState('all');
  const [attributionType, setAttributionType] = useState('all');
  const [page, setPage] = useState(1);

  useEffect(() => {
    setPage(1);
  }, [dateRange]);

  const { data, loading, error, retry } = useApiQuery(
    (signal) =>
      fetchLeadsData(
        {
          dateRange,
          channel,
          stage,
          status,
          attributionType,
          page,
          pageSize: PAGE_SIZE,
        },
        signal
      ),
    [dateRange, channel, stage, status, attributionType, page]
  );

  return (
    <>
      <div className="filter-bar">
        <div className="filter-field">
          <span className="filter-label">Channel:</span>
          <select
            className="select-control"
            value={channel}
            onChange={(e) => {
              setChannel(e.target.value);
              setPage(1);
            }}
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
          <span className="filter-label">Stage:</span>
          <select
            className="select-control"
            value={stage}
            onChange={(e) => {
              setStage(e.target.value);
              setPage(1);
            }}
          >
            <option value="all">All Stages</option>
            {filterOptions.leadStages.map((st) => (
              <option key={st} value={st}>
                {st}
              </option>
            ))}
          </select>
        </div>

        <div className="filter-field">
          <span className="filter-label">Status:</span>
          <select
            className="select-control"
            value={status}
            onChange={(e) => {
              setStatus(e.target.value);
              setPage(1);
            }}
          >
            <option value="all">All Statuses</option>
            {filterOptions.leadStatuses.map((st) => (
              <option key={st} value={st}>
                {st}
              </option>
            ))}
          </select>
        </div>

        <div className="filter-field">
          <span className="filter-label">Attribution:</span>
          <select
            className="select-control"
            value={attributionType}
            onChange={(e) => {
              setAttributionType(e.target.value);
              setPage(1);
            }}
          >
            <option value="all">All</option>
            <option value="Campaign-Attributed">Campaign-Attributed</option>
            <option value="Unattributed">Unattributed</option>
          </select>
        </div>

        <button
          type="button"
          className="reset-btn"
          onClick={() => {
            setChannel('all');
            setStage('all');
            setStatus('all');
            setAttributionType('all');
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
              label="Total CRM Sample Leads"
              value={data.kpis.totalLeads}
              subtitle={`${data.kpis.disqualifiedCount} disqualified lead(s) included in scope`}
              icon={Users}
            />
            <KpiCard
              label="Qualified Leads (MQL+)"
              value={data.kpis.qualifiedCount}
              subtitle="MQL, SQL, Opportunity & Won"
              icon={UserCheck}
            />
            <KpiCard
              label="Lead Conversion Rate"
              value={formatPercent(data.kpis.conversionRatePct)}
              subtitle={`${data.kpis.convertedCount} closed-won deals`}
              icon={CheckCircle2}
              tone="positive"
            />
            <KpiCard
              label="Revenue & Avg Deal Value"
              value={`${formatCurrency(data.kpis.totalRevenue)} · ${formatCurrency(
                data.kpis.avgDealValue
              )}`}
              subtitle={`${formatCurrency(
                data.kpis.attributedRevenue
              )} attributed + ${formatCurrency(data.kpis.unattributedRevenue)} unattributed`}
              icon={DollarSign}
              tone="positive"
            />
          </div>

          <div className="charts-grid">
            <ChartCard
              title="Lead Volume by Funnel Stage"
              subtitle="Current stage snapshot across matching CRM lead records"
            >
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.stageDistribution}>
                  <CartesianGrid {...chartTheme.gridProps} />
                  <XAxis dataKey="stage" tick={chartTheme.axisTick} />
                  <YAxis allowDecimals={false} tick={chartTheme.axisTick} />
                  <Tooltip contentStyle={chartTheme.tooltipStyle} labelStyle={chartTheme.tooltipLabelStyle} itemStyle={chartTheme.tooltipItemStyle} />
                  <Bar dataKey="count" name="Leads" fill="#6366F1" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </ChartCard>

            <ChartCard
              title="Leads Created vs. Converted Trend"
              subtitle="Acquisition & conversion count by lead created_date"
            >
              {data.trend.length === 0 ? (
                <div className="empty-state">No lead records match the selected filters.</div>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={data.trend}>
                    <CartesianGrid {...chartTheme.gridProps} />
                    <XAxis dataKey="weekLabel" tick={chartTheme.axisTick} />
                    <YAxis allowDecimals={false} tick={chartTheme.axisTick} />
                    <Tooltip contentStyle={chartTheme.tooltipStyle} labelStyle={chartTheme.tooltipLabelStyle} itemStyle={chartTheme.tooltipItemStyle} />
                    <Legend wrapperStyle={chartTheme.legendStyle} />
                    <Line
                      type="monotone"
                      dataKey="leads_created"
                      name="Leads Created"
                      stroke="#06B6D4"
                      strokeWidth={2.5}
                    />
                    <Line
                      type="monotone"
                      dataKey="leads_converted"
                      name="Converted"
                      stroke="#10B981"
                      strokeWidth={2.5}
                    />
                  </LineChart>
                </ResponsiveContainer>
              )}
            </ChartCard>
          </div>

          <DataTable
            title="CRM Lead Records (Synthetic — No PII)"
            subtitle="Server-paginated from MySQL vw_lead_analytics"
            rows={data.rows}
            serverPagination={{
              page: data.pagination.page,
              totalPages: data.pagination.totalPages,
              totalItems: data.pagination.totalItems,
              onPageChange: setPage,
            }}
            columns={[
              { key: 'lead_id', label: 'Lead ID', mono: true, sortable: true },
              { key: 'account_name', label: 'Account', primary: true, sortable: true },
              { key: 'campaign_name', label: 'Source Campaign', sortable: true },
              { key: 'channel', label: 'Channel', sortable: true },
              {
                key: 'lead_stage',
                label: 'Stage',
                sortable: true,
                render: (r) => <StatusBadge value={r.lead_stage} />,
              },
              {
                key: 'lead_status',
                label: 'Status',
                sortable: true,
                render: (r) => <StatusBadge value={r.lead_status} />,
              },
              {
                key: 'revenue_amount',
                label: 'Attributed Deal',
                mono: true,
                sortable: true,
                render: (r) => (r.revenue_amount > 0 ? formatCurrency(r.revenue_amount) : '—'),
              },
              { key: 'created_date', label: 'Created Date', mono: true, sortable: true },
              {
                key: 'converted_date',
                label: 'Converted Date',
                mono: true,
                sortable: true,
                render: (r) => r.converted_date || '—',
              },
            ]}
          />
        </>
      )}
    </>
  );
}
