import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { Loader2, Mail } from 'lucide-react';
import MarketIQLogo from '../components/MarketIQLogo';
import { forgotPassword } from '../services/analyticsService';

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);
  const [successMsg, setSuccessMsg] = useState(null);

  async function handleSubmit(e) {
    e.preventDefault();
    setError(null);
    setSuccessMsg(null);

    const trimmed = email.trim();
    if (!trimmed || !trimmed.includes('@')) {
      setError('Please enter a valid email address.');
      return;
    }

    setSubmitting(true);
    try {
      const res = await forgotPassword({ email: trimmed });
      setSuccessMsg(res.message);
    } catch (err) {
      setError(err.message || 'Unable to send password reset email.');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="auth-shell">
      <div className="auth-card">
        <div className="auth-header">
          <MarketIQLogo size={38} />
          <div>
            <h1 className="auth-title">Reset Password</h1>
            <p className="auth-subtitle">Request a single-use expiring reset link via SMTP</p>
          </div>
        </div>

        {error && (
          <div className="auth-alert error" role="alert">
            {error}
          </div>
        )}
        {successMsg && (
          <div className="auth-alert success" role="status">
            {successMsg}
          </div>
        )}

        <form className="auth-form" onSubmit={handleSubmit} noValidate>
          <div className="auth-field">
            <label className="auth-label" htmlFor="forgot-email">
              Account Email
            </label>
            <input
              id="forgot-email"
              type="email"
              className="auth-input"
              placeholder="analyst@company.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              autoComplete="email"
              required
            />
          </div>

          <button type="submit" className="auth-btn" disabled={submitting}>
            {submitting ? <Loader2 size={15} className="spin" /> : <Mail size={15} />}
            <span>{submitting ? 'Sending...' : 'Send Reset Link'}</span>
          </button>
        </form>

        <div className="auth-links">
          <Link to="/login" className="auth-link">
            Back to Sign In
          </Link>
          <Link to="/reset-password" className="auth-link">
            Have a reset token?
          </Link>
        </div>
      </div>
    </div>
  );
}
