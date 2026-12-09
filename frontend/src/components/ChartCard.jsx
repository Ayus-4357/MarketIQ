import React from 'react';

export default function ChartCard({
  title,
  subtitle,
  badge,
  action,
  autoHeight = false,
  children,
}) {
  return (
    <section className="card chart-card">
      <div className="card-header">
        <div style={{ minWidth: 0 }}>
          <h2 className="card-title">{title}</h2>
          {subtitle && <p className="card-subtitle">{subtitle}</p>}
        </div>
        {(badge || action) && (
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexShrink: 0 }}>
            {badge && <span className="badge info">{badge}</span>}
            {action}
          </div>
        )}
      </div>
      <div className={autoHeight ? 'chart-body-auto' : 'chart-body'}>{children}</div>
    </section>
  );
}
