import React from 'react';
import { NavLink } from 'react-router-dom';
import {
  BarChart3,
  Building2,
  ChevronLeft,
  ChevronRight,
  Database,
  Filter,
  GitBranch,
  LayoutDashboard,
  ShieldAlert,
  UserCheck,
  Users,
  X,
} from 'lucide-react';
import MarketIQLogo from './MarketIQLogo';

const NAV_GROUPS = [
  {
    label: 'Executive',
    items: [{ to: '/', label: 'Overview Dashboard', icon: LayoutDashboard, end: true }],
  },
  {
    label: 'Marketing Analytics',
    items: [
      { to: '/campaigns', label: 'Campaign Analytics', icon: BarChart3 },
      { to: '/accounts', label: 'Account Intelligence', icon: Building2 },
      { to: '/leads', label: 'Lead Analytics', icon: Users },
      { to: '/channels', label: 'Channel Performance', icon: GitBranch },
      { to: '/funnel', label: 'Funnel Analysis', icon: Filter },
    ],
  },
  {
    label: 'Data Engineering',
    items: [
      { to: '/pipeline', label: 'Pipeline Monitoring', icon: Database },
      { to: '/data-quality', label: 'Data Quality Reports', icon: ShieldAlert },
    ],
  },
  {
    label: 'Account',
    items: [{ to: '/profile', label: 'Profile & Security', icon: UserCheck }],
  },
];

export default function Sidebar({
  collapsed,
  onToggleCollapse,
  mobileOpen,
  onCloseMobile,
}) {
  return (
    <>
      <div
        className={`sidebar-backdrop ${mobileOpen ? 'visible' : ''}`}
        onClick={onCloseMobile}
      />
      <aside
        className={`sidebar ${collapsed ? 'collapsed' : ''} ${
          mobileOpen ? 'mobile-open' : ''
        }`}
      >
        <div className="sidebar-header">
          <div className="brand">
            <MarketIQLogo size={34} />
            {!collapsed && (
              <div className="brand-text">
                <span className="brand-title">MarketIQ</span>
                <span className="brand-subtitle">B2B Marketing Intelligence</span>
              </div>
            )}
          </div>

          <button
            type="button"
            className="icon-btn"
            onClick={mobileOpen ? onCloseMobile : onToggleCollapse}
            title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            aria-label="Toggle sidebar"
          >
            {mobileOpen ? (
              <X size={16} />
            ) : collapsed ? (
              <ChevronRight size={16} />
            ) : (
              <ChevronLeft size={16} />
            )}
          </button>
        </div>

        <nav className="sidebar-nav">
          {NAV_GROUPS.map((group) => (
            <div key={group.label}>
              <div className="nav-group-label">
                {collapsed ? group.label.slice(0, 3) : group.label}
              </div>
              <div className="nav-list">
                {group.items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      end={item.end}
                      onClick={onCloseMobile}
                      className={({ isActive }) =>
                        `nav-item ${isActive ? 'active' : ''}`
                      }
                      title={collapsed ? item.label : undefined}
                    >
                      <Icon size={17} />
                      <span className="nav-label">{item.label}</span>
                    </NavLink>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        {!collapsed && (
          <div className="sidebar-footer">
            <div>Live FastAPI + MySQL 8.0</div>
            <div className="mono" style={{ fontSize: '11px', marginTop: '2px' }}>
              Dataset: Synthetic B2B CSVs
            </div>
          </div>
        )}
      </aside>
    </>
  );
}
