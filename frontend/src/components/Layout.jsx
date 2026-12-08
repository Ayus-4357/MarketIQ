import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import { AlertTriangle, Info, RefreshCw } from 'lucide-react';
import Sidebar from './Sidebar';
import Topbar from './Topbar';
import { useAuth } from '../context/AuthContext';
import { fetchFilterOptions, fetchHealthStatus } from '../services/analyticsService';

const PAGE_META = {
  '/': { title: 'Overview Dashboard', breadcrumb: 'Executive' },
  '/campaigns': { title: 'Campaign Analytics', breadcrumb: 'Marketing Analytics' },
  '/accounts': { title: 'Account Intelligence', breadcrumb: 'Marketing Analytics' },
  '/leads': { title: 'Lead Analytics', breadcrumb: 'Marketing Analytics' },
  '/channels': { title: 'Channel Performance', breadcrumb: 'Marketing Analytics' },
  '/funnel': { title: 'Funnel Analysis', breadcrumb: 'Marketing Analytics' },
  '/pipeline': { title: 'Data Pipeline Monitoring', breadcrumb: 'Data Engineering' },
  '/data-quality': { title: 'Data Quality Reports', breadcrumb: 'Data Engineering' },
  '/profile': { title: 'User Profile & Security', breadcrumb: 'Account' },
};

const EMPTY_FILTER_OPTIONS = {
  channels: [],
  regions: [],
  objectives: [],
  statuses: [],
  industries: [],
  companySizes: [],
  leadStages: ['Lead', 'MQL', 'SQL', 'Opportunity', 'Closed-Won'],
  leadStatuses: [],
  dqSources: [],
  dqIssueTypes: [],
};

export default function Layout() {
  const { user, logout } = useAuth();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [dateRange, setDateRange] = useState('all');
  const [apiHealth, setApiHealth] = useState({
    status: 'checking',
    latestRun: null,
    error: null,
  });
  const [filterOptions, setFilterOptions] = useState(EMPTY_FILTER_OPTIONS);
  const [refreshToken, setRefreshToken] = useState(0);
  const location = useLocation();
  const pageContentRef = useRef(null);

  useEffect(() => {
    if (!location.hash && pageContentRef.current) {
      pageContentRef.current.scrollTop = 0;
    }
  }, [location.pathname, location.hash]);

  const refreshHealth = useCallback(() => {
    setRefreshToken((prev) => prev + 1);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    let active = true;

    setApiHealth((prev) => ({ ...prev, status: 'checking', error: null }));

    Promise.all([
      fetchHealthStatus(controller.signal),
      fetchFilterOptions(controller.signal),
    ])
      .then(([health, filters]) => {
        if (!active) return;
        const isConnected = health?.status === 'ok' && health?.database === 'connected';
        setApiHealth({
          status: isConnected ? 'connected' : 'offline',
          latestRun: health?.latestRun || null,
          error: isConnected ? null : 'Backend health check did not report database connectivity.',
        });
        if (filters) {
          setFilterOptions(filters);
        }
      })
      .catch((err) => {
        if (!active || err.name === 'AbortError') return;
        setApiHealth({
          status: 'offline',
          latestRun: null,
          error: err.message || 'FastAPI backend is unreachable.',
        });
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, [refreshToken]);

  const meta = PAGE_META[location.pathname] || {
    title: 'MarketIQ',
    breadcrumb: 'Dashboard',
  };

  return (
    <div className="app-shell">
      <Sidebar
        collapsed={collapsed}
        onToggleCollapse={() => setCollapsed((prev) => !prev)}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />

      <div className={`main-area ${collapsed ? 'sidebar-collapsed' : ''}`}>
        <Topbar
          title={meta.title}
          breadcrumb={meta.breadcrumb}
          dateRange={dateRange}
          onDateRangeChange={setDateRange}
          apiHealth={apiHealth}
          user={user}
          onLogout={logout}
          onOpenMobileMenu={() => setMobileOpen(true)}
        />

        <main ref={pageContentRef} className="page-content">
          {apiHealth.status === 'offline' ? (
            <div className="info-banner danger">
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                <AlertTriangle size={16} style={{ color: 'var(--status-danger)', flexShrink: 0 }} />
                <span>
                  <strong>API OFFLINE:</strong> {apiHealth.error}
                </span>
              </div>
              <button type="button" className="retry-btn" onClick={refreshHealth}>
                <RefreshCw size={13} />
                <span>Retry Connection</span>
              </button>
            </div>
          ) : (
            <div className="info-banner">
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                <Info size={16} style={{ color: 'var(--accent-indigo)', flexShrink: 0 }} />
                <span>
                  <strong>Live FastAPI + MySQL · Synthetic B2B Sample Dataset</strong> — Metrics
                  are queried from MySQL 8.0 analytical views backed by clearly labelled synthetic CSV
                  sources.
                </span>
              </div>
            </div>
          )}

          <Outlet
            context={{
              dateRange,
              setDateRange,
              filterOptions,
              apiHealth,
              refreshHealth,
            }}
          />
        </main>
      </div>
    </div>
  );
}
