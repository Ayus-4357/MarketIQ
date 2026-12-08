import { useMemo } from 'react';
import { useTheme } from '../context/ThemeContext';

const DARK_CHART_THEME = {
  gridProps: {
    strokeDasharray: '3 3',
    stroke: '#1F2937',
    vertical: false,
  },
  axisTick: {
    fill: '#94A3B8',
    fontSize: 11,
  },
  tooltipStyle: {
    backgroundColor: '#0F172A',
    border: '1px solid #334155',
    borderRadius: '8px',
    color: '#F8FAFC',
    fontSize: '12px',
  },
  tooltipLabelStyle: {
    color: '#CBD5E1',
    fontWeight: 600,
    marginBottom: '4px',
  },
  tooltipItemStyle: {
    color: '#F8FAFC',
  },
  legendStyle: {
    color: '#94A3B8',
    fontSize: '12px',
  },
  referenceLineStroke: '#475569',
};

const LIGHT_CHART_THEME = {
  gridProps: {
    strokeDasharray: '3 3',
    stroke: '#E2E8F0',
    vertical: false,
  },
  axisTick: {
    fill: '#475569',
    fontSize: 11,
  },
  tooltipStyle: {
    backgroundColor: '#FFFFFF',
    border: '1px solid #CBD5E1',
    borderRadius: '8px',
    color: '#0F172A',
    fontSize: '12px',
    boxShadow: '0 8px 24px rgba(15, 23, 42, 0.12)',
  },
  tooltipLabelStyle: {
    color: '#0F172A',
    fontWeight: 600,
    marginBottom: '4px',
  },
  tooltipItemStyle: {
    color: '#1E293B',
  },
  legendStyle: {
    color: '#475569',
    fontSize: '12px',
  },
  referenceLineStroke: '#94A3B8',
};

export function useChartTheme() {
  const { isDark } = useTheme();
  return useMemo(() => (isDark ? DARK_CHART_THEME : LIGHT_CHART_THEME), [isDark]);
}

export const CHART_GRID_PROPS = DARK_CHART_THEME.gridProps;
export const CHART_AXIS_TICK = DARK_CHART_THEME.axisTick;
export const CHART_TOOLTIP_STYLE = DARK_CHART_THEME.tooltipStyle;
