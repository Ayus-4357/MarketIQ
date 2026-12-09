import React, { useMemo } from 'react';
import { useChartTheme } from './chartTheme';
import { formatCurrency, formatNumber, formatPercent, formatRoi } from '../utils/formatters';

/**
 * Option 5 layered SVG trapezoid funnel strictly backed by real /api/v1/funnel stages.
 */
export function FunnelTrapezoidPanel({ stages = [], disqualifiedTotal = 0 }) {
  const chartTheme = useChartTheme();
  const maxCount = stages.length > 0 ? Math.max(...stages.map((s) => s.count), 1) : 1;
  const topWidthPct = (count) => Math.max(24, Math.min(100, (count / maxCount) * 100));

  if (!stages.length || stages.every((s) => s.count === 0)) {
    return (
      <div className="empty-state">
        No active progressing leads match the selected filters (disqualified: {disqualifiedTotal}).
      </div>
    );
  }

  return (
    <div className="cc-funnel-wrap">
      <div className="cc-funnel-stack" role="img" aria-label="B2B conversion funnel">
        {stages.map((stage, idx) => {
          const nextStage = stages[idx + 1];
          const upperW = topWidthPct(stage.count);
          const lowerW = nextStage
            ? topWidthPct(nextStage.count)
            : Math.max(18, upperW * 0.72);
          const xTopLeft = (100 - upperW) / 2;
          const xTopRight = 100 - xTopLeft;
          const xBotLeft = (100 - lowerW) / 2;
          const xBotRight = 100 - xBotLeft;
          const fill = chartTheme.funnelColors[idx % chartTheme.funnelColors.length];

          return (
            <div key={stage.stage_name} className="cc-funnel-row">
              <div className="cc-funnel-shape-col">
                <svg
                  viewBox="0 0 100 30"
                  preserveAspectRatio="none"
                  className="cc-funnel-svg"
                  aria-hidden="true"
                >
                  <polygon
                    points={`${xTopLeft},1 ${xTopRight},1 ${xBotRight},29 ${xBotLeft},29`}
                    fill={fill}
                    fillOpacity="0.92"
                  />
                </svg>
              </div>
              <div className="cc-funnel-connector" aria-hidden="true" />
              <div className="cc-funnel-meta">
                <span className="cc-funnel-stage">{stage.stage_name}</span>
                <span className="cc-funnel-count mono">{formatNumber(stage.count)}</span>
                <span className="cc-funnel-pct mono">
                  {stage.pct_of_top !== null && stage.pct_of_top !== undefined
                    ? formatPercent(stage.pct_of_top, 0)
                    : '—'}
                </span>
              </div>
            </div>
          );
        })}
      </div>

      <div className="cc-panel-footnote">
        <span>Cumulative non-disqualified snapshot progression</span>
        <span className="badge warning mono">Disqualified: {formatNumber(disqualifiedTotal)}</span>
      </div>
    </div>
  );
}

/**
 * Aggregates real /api/v1/accounts/intelligence rows by region without fabricating geography.
 */
export function RegionalInsightsPanel({ accountsRows = [], selectedRegion = 'all' }) {
  const regionalStats = useMemo(() => {
    const byRegion = new Map();
    for (const row of accountsRows) {
      const reg = row.region || 'Unspecified';
      const cur = byRegion.get(reg) || {
        region: reg,
        leadsCount: 0,
        accountsCount: 0,
        convertedLeads: 0,
        pulseSum: 0,
      };
      cur.leadsCount += Number(row.lead_count || 0);
      cur.accountsCount += 1;
      cur.convertedLeads += Number(row.converted_leads || 0);
      cur.pulseSum += Number(row.pulse_score || 0);
      byRegion.set(reg, cur);
    }

    const list = Array.from(byRegion.values());
    const totalLeads = list.reduce((acc, item) => acc + item.leadsCount, 0);
    const totalAccounts = list.reduce((acc, item) => acc + item.accountsCount, 0);

    return list
      .map((item) => {
        const sharePct =
          totalLeads > 0
            ? (item.leadsCount / totalLeads) * 100
            : totalAccounts > 0
            ? (item.accountsCount / totalAccounts) * 100
            : 0;
        const avgPulse = item.accountsCount > 0 ? item.pulseSum / item.accountsCount : 0;
        return {
          ...item,
          sharePct,
          avgPulse,
        };
      })
      .sort((a, b) => b.leadsCount - a.leadsCount || b.accountsCount - a.accountsCount);
  }, [accountsRows]);

  if (regionalStats.length === 0) {
    return <div className="empty-state">No regional account/lead records match the active filter.</div>;
  }

  return (
    <div className="cc-bars-wrap">
      <div className="cc-bars-list">
        {regionalStats.map((item) => (
          <div key={item.region} className="cc-bar-row">
            <div className="cc-bar-label-col">
              <span className="cc-bar-name">{item.region}</span>
              <span className="cc-bar-sub mono">
                {formatNumber(item.leadsCount)} leads · {formatNumber(item.accountsCount)} acct ·
                Pulse {item.avgPulse.toFixed(1)}
              </span>
            </div>
            <div className="cc-bar-track" aria-hidden="true">
              <div
                className="cc-bar-fill teal"
                style={{ width: `${Math.max(4, Math.min(100, item.sharePct))}%` }}
              />
            </div>
            <div className="cc-bar-val mono">{formatPercent(item.sharePct, 0)}</div>
          </div>
        ))}
      </div>

      <div className="cc-panel-footnote">
        <span>
          Source: <code className="mono">vw_account_pulse</code>
          {selectedRegion !== 'all' ? ` (${selectedRegion})` : ''}
        </span>
        <span className="mono">{regionalStats.length} active B2B region(s)</span>
      </div>
    </div>
  );
}

/**
 * Option 5 Top 5 Campaign ROI horizontal bar panel handling zero-spend NULL ROI safely.
 */
export function TopCampaignRoiPanel({ campaigns = [] }) {
  if (!campaigns.length) {
    return <div className="empty-state">No campaign records match the active filters.</div>;
  }

  const positiveRois = campaigns
    .map((c) => (typeof c.roi_pct === 'number' && c.roi_pct > 0 ? c.roi_pct : 0));
  const maxRoi = Math.max(...positiveRois, 1);

  return (
    <div className="cc-bars-wrap">
      <div className="cc-bars-list">
        {campaigns.map((camp) => {
          const isZeroSpend = camp.spend <= 0 || camp.roi_pct === null || camp.roi_pct === undefined;
          const isNegative = typeof camp.roi_pct === 'number' && camp.roi_pct < 0;
          const barPct =
            isZeroSpend || isNegative
              ? isNegative
                ? Math.max(6, Math.min(100, (Math.abs(camp.roi_pct) / maxRoi) * 100))
                : 0
              : Math.max(8, Math.min(100, (camp.roi_pct / maxRoi) * 100));

          return (
            <div
              key={camp.campaign_id}
              className="cc-bar-row"
              title={`${camp.campaign_name} (${camp.channel}) — Spend: ${formatCurrency(
                camp.spend
              )}, Attributed Revenue: ${formatCurrency(camp.attributed_revenue)}`}
            >
              <div className="cc-bar-label-col">
                <span className="cc-bar-name">{camp.campaign_name}</span>
                <span className="cc-bar-sub mono">
                  {camp.channel} · Rev {formatCurrency(camp.attributed_revenue)}
                </span>
              </div>
              <div className="cc-bar-track" aria-hidden="true">
                {barPct > 0 && (
                  <div
                    className={`cc-bar-fill ${isNegative ? 'danger' : 'teal'}`}
                    style={{ width: `${barPct}%` }}
                  />
                )}
              </div>
              <div
                className={`cc-bar-val mono ${
                  isZeroSpend ? 'muted' : isNegative ? 'danger' : 'positive'
                }`}
              >
                {formatRoi(camp.roi_pct)}
              </div>
            </div>
          );
        })}
      </div>

      <div className="cc-panel-footnote">
        <span>ROI = (Attributed Rev - Spend) / Spend</span>
        <span className="mono">Spend $0 → N/A</span>
      </div>
    </div>
  );
}
