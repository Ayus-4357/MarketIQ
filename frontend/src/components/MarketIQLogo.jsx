import React, { useId } from 'react';

/**
 * Reusable standalone MarketIQ SVG mark combining ascending intelligence bars
 * and a gold-tipped forward pulse curve over a deep-navy/teal badge.
 */
export default function MarketIQLogo({ size = 34, className = '', title = 'MarketIQ' }) {
  const uid = useId().replace(/:/g, '');
  const bgId = `mq-bg-${uid}`;
  const orbitId = `mq-orbit-${uid}`;

  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 40 40"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      role="img"
      aria-label={title}
      style={{ flexShrink: 0, display: 'block' }}
    >
      <defs>
        <linearGradient id={bgId} x1="2" y1="2" x2="38" y2="38" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#082436" />
          <stop offset="52%" stopColor="#0D9488" />
          <stop offset="100%" stopColor="#14B8A6" />
        </linearGradient>
        <linearGradient id={orbitId} x1="7" y1="26" x2="33" y2="9" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#5EEAD4" />
          <stop offset="100%" stopColor="#E2C16B" />
        </linearGradient>
      </defs>
      <rect x="1" y="1" width="38" height="38" rx="10" fill={`url(#${bgId})`} />
      <rect x="1.5" y="1.5" width="37" height="37" rx="9.5" stroke="#5EEAD4" strokeOpacity="0.3" />
      <rect x="9" y="21" width="4.8" height="10" rx="2" fill="#FFFFFF" fillOpacity="0.78" />
      <rect x="16.6" y="16" width="4.8" height="15" rx="2" fill="#FFFFFF" fillOpacity="0.9" />
      <rect x="24.2" y="11" width="4.8" height="20" rx="2" fill="#FFFFFF" />
      <path
        d="M7.5 25.5C13.5 23.2 21 16.5 31.5 10"
        stroke={`url(#${orbitId})`}
        strokeWidth="2.4"
        strokeLinecap="round"
      />
      <circle cx="31.5" cy="10" r="2.7" fill="#E2C16B" />
      <circle cx="31.5" cy="10" r="4.5" stroke="#E2C16B" strokeOpacity="0.55" strokeWidth="1.2" />
    </svg>
  );
}
