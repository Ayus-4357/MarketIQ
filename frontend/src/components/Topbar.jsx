import React, { useEffect, useRef, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import {
  Calendar,
  ChevronDown,
  Database,
  KeyRound,
  LogOut,
  Menu,
  Moon,
  Sun,
  User,
  Wifi,
  WifiOff,
} from 'lucide-react';
import { useTheme } from '../context/ThemeContext';

function getUserInitials(fullName, email) {
  const cleaned = (fullName || '').trim();
  if (cleaned) {
    const parts = cleaned.split(/\s+/).filter(Boolean);
    if (parts.length >= 2) {
      return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
    }
    return parts[0].slice(0, 2).toUpperCase();
  }
  const emailPrefix = (email || '').trim();
  return emailPrefix ? emailPrefix.slice(0, 2).toUpperCase() : 'U';
}

export default function Topbar({
  title,
  subtitle,
  breadcrumb,
  dateRange,
  onDateRangeChange,
  apiHealth,
  user,
  onLogout,
  onOpenMobileMenu,
}) {
  const status = apiHealth?.status || 'checking';
  const latestRun = apiHealth?.latestRun;
  const { theme, toggleTheme } = useTheme();
  const location = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef(null);

  useEffect(() => {
    setMenuOpen(false);
  }, [location.pathname, location.hash]);

  useEffect(() => {
    if (!menuOpen) return undefined;

    function handleClickOutside(event) {
      if (menuRef.current && !menuRef.current.contains(event.target)) {
        setMenuOpen(false);
      }
    }

    function handleKeyDown(event) {
      if (event.key === 'Escape') {
        setMenuOpen(false);
      }
    }

    document.addEventListener('mousedown', handleClickOutside);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [menuOpen]);

  const initials = getUserInitials(user?.full_name, user?.email);

  return (
    <header className="topbar">
      <div className="topbar-left">
        <button
          type="button"
          className="icon-btn mobile-menu-btn"
          onClick={onOpenMobileMenu}
          aria-label="Open navigation menu"
        >
          <Menu size={17} />
        </button>

        <div className="page-heading">
          <h1 className="page-title">{title}</h1>
          <span className="page-breadcrumb">
            MarketIQ / {breadcrumb}
            {subtitle ? ` · ${subtitle}` : ''}
          </span>
        </div>
      </div>

      <div className="topbar-right">
        <div
          className={`api-pill ${status}`}
          title={
            status === 'connected'
              ? 'Connected to FastAPI & MySQL 8.0'
              : apiHealth?.error || 'Checking FastAPI health'
          }
        >
          {status === 'offline' ? <WifiOff size={13} /> : <Wifi size={13} />}
          <span>
            {status === 'connected'
              ? 'API CONNECTED'
              : status === 'offline'
              ? 'API OFFLINE'
              : 'CHECKING API...'}
          </span>
        </div>

        <div
          className="demo-pill"
          title="Database holds clearly labelled synthetic B2B sample datasets"
        >
          <Database size={13} />
          <span>SYNTHETIC SAMPLE DATA</span>
        </div>

        <div
          className="freshness-pill"
          title={
            latestRun?.runId
              ? `Latest MySQL ETL run: ${latestRun.runId} (${latestRun.rowsLoaded} rows loaded)`
              : 'No ETL run metadata available'
          }
        >
          <span
            className="freshness-dot"
            style={{
              background:
                status !== 'connected'
                  ? 'var(--text-muted)'
                  : latestRun?.status === 'FAILED'
                  ? 'var(--status-danger)'
                  : latestRun?.status === 'PARTIAL_SUCCESS'
                  ? 'var(--status-warning)'
                  : 'var(--status-success)',
            }}
          />
          <span>
            {latestRun ? (
              <>
                Last ETL: <strong className="mono">{latestRun.status}</strong> (
                {latestRun.finishedAt || 'in progress'})
              </>
            ) : (
              'Last ETL: Unavailable'
            )}
          </span>
        </div>

        <div className="filter-field">
          <Calendar size={14} style={{ color: 'var(--text-muted)' }} />
          <select
            className="select-control"
            value={dateRange}
            onChange={(e) => onDateRangeChange(e.target.value)}
            aria-label="Global Date Range"
          >
            <option value="all">All Loaded Data</option>
            <option value="90d">Last 90 Days</option>
            <option value="30d">Last 30 Days</option>
            <option value="7d">Last 7 Days</option>
          </select>
        </div>

        <button
          type="button"
          className="theme-toggle-btn"
          onClick={toggleTheme}
          aria-label={theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'}
          title={theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'}
        >
          {theme === 'dark' ? <Sun size={15} /> : <Moon size={15} />}
        </button>

        {user && (
          <div className="profile-menu" ref={menuRef}>
            <button
              type="button"
              className="profile-trigger"
              onClick={() => setMenuOpen((prev) => !prev)}
              aria-haspopup="menu"
              aria-expanded={menuOpen}
              aria-label="Open account menu"
            >
              <span className="avatar-circle" aria-hidden="true">
                {initials}
              </span>
              <span className="profile-trigger-name">{user.full_name}</span>
              <ChevronDown
                size={14}
                className={`profile-chevron ${menuOpen ? 'open' : ''}`}
                aria-hidden="true"
              />
            </button>

            {menuOpen && (
              <div className="profile-dropdown" role="menu" aria-label="Account menu">
                <div className="profile-dropdown-header">
                  <span className="avatar-circle lg" aria-hidden="true">
                    {initials}
                  </span>
                  <div className="profile-dropdown-meta">
                    <span className="profile-dropdown-name">{user.full_name}</span>
                    <span className="profile-dropdown-email">{user.email}</span>
                    <span className="profile-role-badge">{user.role || 'analyst'}</span>
                  </div>
                </div>

                <div className="profile-dropdown-divider" />

                <Link
                  to="/profile"
                  role="menuitem"
                  className="profile-dropdown-item"
                  onClick={() => setMenuOpen(false)}
                >
                  <User size={14} />
                  <span>My Profile</span>
                </Link>

                <Link
                  to="/profile#change-password"
                  role="menuitem"
                  className="profile-dropdown-item"
                  onClick={() => setMenuOpen(false)}
                >
                  <KeyRound size={14} />
                  <span>Change Password</span>
                </Link>

                <div className="profile-dropdown-divider" />

                <button
                  type="button"
                  role="menuitem"
                  className="profile-dropdown-item danger"
                  onClick={() => {
                    setMenuOpen(false);
                    onLogout();
                  }}
                >
                  <LogOut size={14} />
                  <span>Logout</span>
                </button>
              </div>
            )}
          </div>
        )}
      </div>
    </header>
  );
}
