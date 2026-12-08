import React from 'react';
import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { Loader2 } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export default function ProtectedRoute() {
  const { authStatus, isAuthenticated } = useAuth();
  const location = useLocation();

  if (authStatus === 'loading') {
    return (
      <div className="auth-shell">
        <div className="state-card" role="status" aria-live="polite">
          <Loader2 size={24} className="spin" style={{ color: 'var(--accent-indigo)' }} />
          <div>Verifying your MarketIQ session...</div>
        </div>
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  return <Outlet />;
}
