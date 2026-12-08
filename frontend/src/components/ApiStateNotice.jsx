import React from 'react';
import { AlertCircle, Loader2, RefreshCw } from 'lucide-react';

export default function ApiStateNotice({
  loading,
  error,
  onRetry,
  loadingText = 'Loading live analytics from MySQL via FastAPI...',
}) {
  if (loading) {
    return (
      <div className="state-card" role="status" aria-live="polite">
        <Loader2 size={22} className="spin" style={{ color: 'var(--accent-indigo)' }} />
        <div>{loadingText}</div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="state-card error" role="alert">
        <AlertCircle size={22} style={{ color: 'var(--status-danger)' }} />
        <div style={{ color: 'var(--text-primary)', fontWeight: 600 }}>
          Unable to load live data
        </div>
        <div style={{ maxWidth: '520px', fontSize: '12.5px' }}>{error}</div>
        {onRetry && (
          <button type="button" className="retry-btn" onClick={onRetry}>
            <RefreshCw size={13} />
            <span>Retry</span>
          </button>
        )}
      </div>
    );
  }

  return null;
}
