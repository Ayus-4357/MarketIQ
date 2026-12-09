/**
 * Live FastAPI Analytics & Authentication Service (Phase 5 & Auth).
 *
 * Uses HttpOnly, SameSite cookies (`credentials: 'include'`) so JWTs are not
 * exposed to browser JavaScript storage. Never silently falls back to demoData.js.
 */

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000').replace(
  /\/+$/,
  ''
);

let unauthorizedHandler = null;

export function registerUnauthorizedHandler(handler) {
  unauthorizedHandler = handler;
}

function formatDateIso(dt) {
  const y = dt.getFullYear();
  const m = String(dt.getMonth() + 1).padStart(2, '0');
  const d = String(dt.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

export function dateRangeToParams(dateRange) {
  if (!dateRange || dateRange === 'all') {
    return {};
  }
  const daysMap = { '7d': 7, '30d': 30, '90d': 90 };
  const days = daysMap[dateRange];
  if (!days) return {};

  const end = new Date();
  const start = new Date(end);
  start.setDate(end.getDate() - days);
  return {
    start_date: formatDateIso(start),
    end_date: formatDateIso(end),
  };
}

async function apiRequest(
  path,
  { method = 'GET', params = {}, body = undefined, signal = undefined, triggerUnauthorized = true } = {}
) {
  const url = new URL(`${API_BASE_URL}${path}`);
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') {
      url.searchParams.set(key, String(value));
    }
  });

  const headers = { Accept: 'application/json' };
  const fetchOptions = {
    method,
    headers,
    credentials: 'include',
    signal,
  };

  if (body !== undefined) {
    headers['Content-Type'] = 'application/json';
    fetchOptions.body = JSON.stringify(body);
  }

  let response;
  try {
    response = await fetch(url.toString(), fetchOptions);
  } catch (err) {
    if (err.name === 'AbortError') throw err;
    throw new Error(
      `Unable to reach MarketIQ API at ${API_BASE_URL}. Confirm FastAPI server is running.`
    );
  }

  if (!response.ok) {
    let detail = `API request failed with HTTP ${response.status}`;
    try {
      const payload = await response.json();
      if (payload?.detail) {
        if (typeof payload.detail === 'string') {
          detail = payload.detail;
        } else if (Array.isArray(payload.detail)) {
          detail = payload.detail.map((item) => item.msg || JSON.stringify(item)).join('; ');
        } else {
          detail = JSON.stringify(payload.detail);
        }
      }
    } catch {
      // keep fallback status message
    }

    if (response.status === 401 && triggerUnauthorized && unauthorizedHandler) {
      unauthorizedHandler();
    }

    const error = new Error(detail);
    error.status = response.status;
    throw error;
  }

  return response.json();
}

/* Authentication Endpoints */

export function signupUser(payload, signal) {
  return apiRequest('/api/v1/auth/signup', {
    method: 'POST',
    body: payload,
    signal,
    triggerUnauthorized: false,
  });
}

export function loginUser(payload, signal) {
  return apiRequest('/api/v1/auth/login', {
    method: 'POST',
    body: payload,
    signal,
    triggerUnauthorized: false,
  });
}

export function logoutUser(signal) {
  return apiRequest('/api/v1/auth/logout', {
    method: 'POST',
    signal,
    triggerUnauthorized: false,
  });
}

export function fetchCurrentUser(signal) {
  return apiRequest('/api/v1/auth/me', {
    method: 'GET',
    signal,
    triggerUnauthorized: false,
  });
}

export function changeUserPassword(payload, signal) {
  return apiRequest('/api/v1/auth/change-password', {
    method: 'POST',
    body: payload,
    signal,
    triggerUnauthorized: false,
  });
}

export function forgotPassword(payload, signal) {
  return apiRequest('/api/v1/auth/forgot-password', {
    method: 'POST',
    body: payload,
    signal,
    triggerUnauthorized: false,
  });
}

export function resetPassword(payload, signal) {
  return apiRequest('/api/v1/auth/reset-password', {
    method: 'POST',
    body: payload,
    signal,
    triggerUnauthorized: false,
  });
}

/* Health & Analytics Endpoints */

export function fetchHealthStatus(signal) {
  return apiRequest('/api/v1/health', { signal, triggerUnauthorized: false });
}

export function fetchFilterOptions(signal) {
  return apiRequest('/api/v1/filters', { signal });
}

export function fetchOverviewData({ dateRange = 'all', channel = 'all', region = 'all' } = {}, signal) {
  return apiRequest('/api/v1/overview', {
    params: { ...dateRangeToParams(dateRange), channel, region },
    signal,
  });
}

export function fetchCampaignsData(
  { dateRange = 'all', channel = 'all', status = 'all', region = 'all', search = '' } = {},
  signal
) {
  return apiRequest('/api/v1/campaigns', {
    params: { ...dateRangeToParams(dateRange), channel, status, region, search },
    signal,
  });
}

export function fetchAccountIntelligenceData(
  { industry = 'all', companySize = 'all', region = 'all', tier = 'all' } = {},
  signal
) {
  return apiRequest('/api/v1/accounts/intelligence', {
    params: { industry, company_size: companySize, region, tier },
    signal,
  });
}

export function fetchLeadsData(
  {
    dateRange = 'all',
    channel = 'all',
    campaignId = 'all',
    stage = 'all',
    status = 'all',
    attributionType = 'all',
    search = '',
    page = 1,
    pageSize = 8,
  } = {},
  signal
) {
  return apiRequest('/api/v1/leads', {
    params: {
      ...dateRangeToParams(dateRange),
      channel,
      campaign_id: campaignId,
      stage,
      status,
      attribution_type: attributionType,
      search,
      page,
      page_size: pageSize,
    },
    signal,
  });
}

export function fetchChannelPerformanceData({ channel = 'all', objective = 'all' } = {}, signal) {
  return apiRequest('/api/v1/channels', {
    params: { channel, objective },
    signal,
  });
}

export function fetchFunnelAnalysisData(
  { channel = 'all', campaignId = 'all', region = 'all' } = {},
  signal
) {
  return apiRequest('/api/v1/funnel', {
    params: { channel, campaign_id: campaignId, region },
    signal,
  });
}

export function fetchPipelineRunsData({ status = 'all', limit = 50 } = {}, signal) {
  return apiRequest('/api/v1/pipeline/runs', {
    params: { status, limit },
    signal,
  });
}

export function fetchDataQualityIssuesData(
  {
    sourceName = 'all',
    issueType = 'all',
    severity = 'all',
    runId = 'all',
    page = 1,
    pageSize = 8,
  } = {},
  signal
) {
  return apiRequest('/api/v1/data-quality/issues', {
    params: {
      source_name: sourceName,
      issue_type: issueType,
      severity,
      run_id: runId,
      page,
      page_size: pageSize,
    },
    signal,
  });
}
