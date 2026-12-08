import React, { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { KeyRound, Loader2 } from 'lucide-react';
import MarketIQLogo from '../components/MarketIQLogo';
import { resetPassword } from '../services/analyticsService';

function validateClientPassword(pw) {
  if (pw.length < 8) return 'Password must be at least 8 characters long.';
  if (!/[A-Z]/.test(pw)) return 'Password must include at least one uppercase letter.';
  if (!/[a-z]/.test(pw)) return 'Password must include at least one lowercase letter.';
  if (!/[0-9]/.test(pw)) return 'Password must include at least one digit.';
  return null;
}

export default function ResetPasswordPage() {
  const [searchParams] = useSearchParams();
  const initialToken = searchParams.get('token') || '';

  const [token, setToken] = useState(initialToken);
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);
  const [successMsg, setSuccessMsg] = useState(null);

  async function handleSubmit(e) {
    e.preventDefault();
    setError(null);
    setSuccessMsg(null);

    if (token.trim().length < 16) {
      setError('A valid password reset token is required.');
      return;
    }
    const pwErr = validateClientPassword(newPassword);
    if (pwErr) {
      setError(pwErr);
      return;
    }
    if (newPassword !== confirmPassword) {
      setError('Passwords do not match.');
      return;
    }

    setSubmitting(true);
    try {
      const res = await resetPassword({ token: token.trim(), new_password: newPassword });
      setSuccessMsg(res.message);
      setNewPassword('');
      setConfirmPassword('');
    } catch (err) {
      setError(err.message || 'Unable to reset password.');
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
            <h1 className="auth-title">Set New Password</h1>
            <p className="auth-subtitle">Complete single-use password recovery</p>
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
            <label className="auth-label" htmlFor="reset-token">
              Reset Token
            </label>
            <input
              id="reset-token"
              type="text"
              className="auth-input mono"
              placeholder="Paste token from reset email"
              value={token}
              onChange={(e) => setToken(e.target.value)}
              required
            />
          </div>

          <div className="auth-field">
            <label className="auth-label" htmlFor="reset-new-pw">
              New Password
            </label>
            <input
              id="reset-new-pw"
              type="password"
              className="auth-input"
              placeholder="Min 8 chars, upper, lower, digit"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              autoComplete="new-password"
              required
            />
          </div>

          <div className="auth-field">
            <label className="auth-label" htmlFor="reset-confirm-pw">
              Confirm New Password
            </label>
            <input
              id="reset-confirm-pw"
              type="password"
              className="auth-input"
              placeholder="Re-enter new password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              autoComplete="new-password"
              required
            />
          </div>

          <button type="submit" className="auth-btn" disabled={submitting}>
            {submitting ? <Loader2 size={15} className="spin" /> : <KeyRound size={15} />}
            <span>{submitting ? 'Updating password...' : 'Reset Password'}</span>
          </button>
        </form>

        <div className="auth-links">
          <Link to="/login" className="auth-link">
            Return to Sign In
          </Link>
        </div>
      </div>
    </div>
  );
}
