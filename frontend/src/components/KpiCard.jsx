import React from 'react';

export default function KpiCard({ label, value, subtitle, icon: Icon, tone = 'neutral' }) {
  return (
    <div className="kpi-card">
      <div className="kpi-top">
        <span className="kpi-label">{label}</span>
        {Icon && (
          <div className="kpi-icon">
            <Icon size={16} />
          </div>
        )}
      </div>
      <div className="kpi-value mono">{value}</div>
      {subtitle && <div className={`kpi-sub ${tone}`}>{subtitle}</div>}
    </div>
  );
}
