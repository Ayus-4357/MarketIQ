import { useMemo } from 'react';
import { useTheme } from '../context/ThemeContext';

const DARK_CHART_THEME = {
  gridProps: {
    strokeDasharray: '3 3',
    stroke: '#1A3347',
    vertical: false,
  },
  axisTick: {
    fill: '#8FA4B8',
    fontSize: 11,
  },
  tooltipStyle: {
    backgroundColor: '#0B1B28',
    border: '1px solid #274863',
    borderRadius: '8px',
    color: '#F1F5F9',
    fontSize: '12px',
    boxShadow: '0 10px 24px rgba(2, 8, 14, 0.5)',
  },
  tooltipLabelStyle: {
    color: '#E9CD82',
    fontWeight: 600,
    marginBottom: '4px',
  },
  tooltipItemStyle: {
    color: '#F1F5F9',
  },
  legendStyle: {
    color: '#A1B5C8',
    fontSize: '12px',
  },
  referenceLineStroke: '#D9B45A',
  series: {
    primary: '#14B8A6',
    secondary: '#38BDF8',
    gold: '#E2C16B',
    positive: '#10B981',
    warning: '#D9B45A',
    danger: '#F43F5E',
    neutral: '#6C849A',
  },
  funnelColors: ['#0D9488', '#14B8A6', '#2DD4BF', '#D9B45A', '#E2C16B'],
  tierColorMap: {
    High: '#14B8A6',
    Medium: '#D9B45A',
    Low: '#6C849A',
  },
};

const LIGHT_CHART_THEME = {
  gridProps: {
    strokeDasharray: '3 3',
    stroke: '#E2DDD0',
    vertical: false,
  },
  axisTick: {
    fill: '#47586B',
    fontSize: 11,
  },
  tooltipStyle: {
    backgroundColor: '#FFFFFF',
    border: '1px solid #CCC4B2',
    borderRadius: '8px',
    color: '#13202E',
    fontSize: '12px',
    boxShadow: '0 8px 24px rgba(19, 32, 46, 0.10)',
  },
  tooltipLabelStyle: {
    color: '#0F766E',
    fontWeight: 600,
    marginBottom: '4px',
  },
  tooltipItemStyle: {
    color: '#13202E',
  },
  legendStyle: {
    color: '#47586B',
    fontSize: '12px',
  },
  referenceLineStroke: '#B08328',
  series: {
    primary: '#0F766E',
    secondary: '#0284C7',
    gold: '#B08328',
    positive: '#047857',
    warning: '#B08328',
    danger: '#BE123C',
    neutral: '#687889',
  },
  funnelColors: ['#0F766E', '#0D9488', '#14B8A6', '#B08328', '#C69838'],
  tierColorMap: {
    High: '#0F766E',
    Medium: '#B08328',
    Low: '#687889',
  },
};

export function useChartTheme() {
  const { isDark } = useTheme();
  return useMemo(() => (isDark ? DARK_CHART_THEME : LIGHT_CHART_THEME), [isDark]);
}

export const CHART_GRID_PROPS = DARK_CHART_THEME.gridProps;
export const CHART_AXIS_TICK = DARK_CHART_THEME.axisTick;
export const CHART_TOOLTIP_STYLE = DARK_CHART_THEME.tooltipStyle;
