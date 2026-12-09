import React from 'react';

const TONE_TO_ACCENT = {
  positive: 'positive',
  negative: 'negative',
  warning: 'gold',
  neutral: 'teal',
};

export default function KpiCard({
  label,
  value,
  subtitle,
  icon: Icon,
  tone = 'neutral',
  accent,
}) {
  const resolvedAccent = accent || TONE_TO_ACCENT[tone] || 'teal';

  return (
    <div className={`kpi-card accent-${resolvedAccent}`}>
      {Icon && (
        <div className={`kpi-icon ${resolvedAccent}`} aria-hidden="true">
          <Icon size={18} />
        </div>
      )}
      <div className="kpi-content">
        <div className="kpi-value mono">{value}</div>
        <div className="kpi-label">{label}</div>
        {subtitle && <div className={`kpi-sub ${tone}`}>{subtitle}</div>}
      </div>
    </div>
  );
}
