import React from 'react';

const STATUS_TONE_MAP = {
  active: 'success',
  SUCCESS: 'success',
  Converted: 'success',
  High: 'success',
  'Closed-Won': 'success',
  paused: 'warning',
  PARTIAL_SUCCESS: 'warning',
  Medium: 'warning',
  WARNING: 'warning',
  Nurturing: 'info',
  Qualified: 'info',
  Open: 'info',
  completed: 'info',
  FAILED: 'danger',
  ERROR: 'danger',
  Disqualified: 'danger',
  Low: 'neutral',
  New: 'neutral',
};

export default function StatusBadge({ value }) {
  const tone = STATUS_TONE_MAP[value] || 'neutral';
  return <span className={`badge ${tone}`}>{value}</span>;
}
