import React, { useEffect, useRef, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { KeyRound, Loader2, User } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import StatusBadge from '../components/StatusBadge';
import { changeUserPassword } from '../services/analyticsService';

function validateClientPassword(pw) {
  if (pw.length < 8) return 'New password must be at least 8 characters long.';
  if (!/[A-Z]/.test(pw)) return 'New password must include at least one uppercase letter.';
  if (!/[a-z]/.test(pw)) return 'New password must include at least one lowercase letter.';
  if (!/[0-9]/.test(pw)) return 'New password must include at least one digit.';
  return null;
}

export default function ProfilePage() {
  const { user, verifySession } = useAuth();
  const location = useLocation();
  const changePasswordSectionRef = useRef(null);
  const currentPasswordInputRef = useRef(null);
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);
  const [successMsg, setSuccessMsg] = useState(null);

  useEffect(() => {
    if (location.hash === '#change-password' && changePasswordSectionRef.current) {
      changePasswordSectionRef.current.scrollIntoView({ behavior: 'smooth', block: 'start' });
      currentPasswordInputRef.current?.focus({ preventScroll: true });
    }
  }, [location.hash]);

  async function handlePasswordChange(e) {
    e.preventDefault();
    setError(null);
    setSuccessMsg(null);

    if (!currentPassword) {
      setError('Please enter your current password.');
      return;
    }
    const pwErr = validateClientPassword(newPassword);
    if (pwErr) {
      setError(pwErr);
      return;
    }
    if (newPassword !== confirmPassword) {
      setError('New passwords do not match.');
      return;
    }

    setSubmitting(true);
    try {
      const res = await changeUserPassword({
        current_password: currentPassword,
        new_password: newPassword,
      });
      setSuccessMsg(res.message);
      setCurrentPassword('');
      setNewPassword('');
      setConfirmPassword('');
      await verifySession();
    } catch (err) {
      setError(err.message || 'Unable to update password.');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="two-col-grid">
      <section className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">User Profile</h2>
            <p className="card-subtitle">Authenticated MySQL user account</p>
          </div>
          <div className="kpi-icon">
            <User size={16} />
          </div>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
          <div>
            <div className="filter-label">Full Name</div>
            <div style={{ fontSize: '15px', fontWeight: 600 }}>{user?.full_name}</div>
          </div>
          <div>
            <div className="filter-label">Email</div>
            <div className="mono">{user?.email}</div>
          </div>
          <div>
            <div className="filter-label">Role</div>
            <div style={{ marginTop: '4px' }}>
              <StatusBadge value={user?.role === 'admin' ? 'High' : 'Qualified'} />{' '}
              <span className="mono" style={{ marginLeft: '6px' }}>
                {user?.role}
              </span>
            </div>
          </div>
          <div>
            <div className="filter-label">Member Since</div>
            <div className="mono">
              {user?.created_at ? new Date(user.created_at).toLocaleString() : '—'}
            </div>
          </div>
        </div>
      </section>

      <section
        id="change-password"
        ref={changePasswordSectionRef}
        className="card"
        style={{ scrollMarginTop: '20px' }}
      >
        <div className="card-header">
          <div>
            <h2 className="card-title">Change Password</h2>
            <p className="card-subtitle">
              Rotating your password revokes all prior JWT sessions across devices
            </p>
          </div>
          <div className="kpi-icon">
            <KeyRound size={16} />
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

        <form className="auth-form" onSubmit={handlePasswordChange} noValidate>
          <div className="auth-field">
            <label className="auth-label" htmlFor="cp-current">
              Current Password
            </label>
            <input
              id="cp-current"
              ref={currentPasswordInputRef}
              type="password"
              className="auth-input"
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              autoComplete="current-password"
              required
            />
          </div>

          <div className="auth-field">
            <label className="auth-label" htmlFor="cp-new">
              New Password
            </label>
            <input
              id="cp-new"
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
            <label className="auth-label" htmlFor="cp-confirm">
              Confirm New Password
            </label>
            <input
              id="cp-confirm"
              type="password"
              className="auth-input"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              autoComplete="new-password"
              required
            />
          </div>

          <button type="submit" className="auth-btn" disabled={submitting}>
            {submitting ? <Loader2 size={15} className="spin" /> : <KeyRound size={15} />}
            <span>{submitting ? 'Updating...' : 'Update Password'}</span>
          </button>
        </form>
      </section>
    </div>
  );
}
