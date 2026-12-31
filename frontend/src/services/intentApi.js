// Client for the Intent Translation API (backend/intent_engine).
// Uses the same backend base URL as the rest of the dashboard.
export const API_BASE = (import.meta.env.VITE_API_BASE || 'http://localhost:8000').replace(/\/$/, '');

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

async function request(path, { method = 'GET', body, signal } = {}) {
  let res;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      method,
      signal,
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch (err) {
    if (err.name === 'AbortError') throw err;
    throw new ApiError(`Cannot reach the backend at ${API_BASE}. Is it running?`, 0);
  }
  if (res.status === 204) return null;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    let detail = data?.detail;
    if (Array.isArray(detail)) detail = detail.map(d => d.msg).join('; ');
    throw new ApiError(detail || `Request failed (${res.status})`, res.status);
  }
  return data;
}

const qs = (params) => {
  const p = new URLSearchParams();
  Object.entries(params || {}).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') p.set(k, v);
  });
  const s = p.toString();
  return s ? `?${s}` : '';
};

export const intentApi = {
  catalog: () => request('/api/intents/catalog'),
  stats: () => request('/api/intents/stats'),
  parse: (text, signal) => request('/api/intents/parse', { method: 'POST', body: { text }, signal }),
  submit: (text, name) => request('/api/intents', { method: 'POST', body: { text, name: name || undefined } }),
  list: (params) => request(`/api/intents${qs(params)}`),
  get: (id) => request(`/api/intents/${id}`),
  update: (id, body) => request(`/api/intents/${id}`, { method: 'PUT', body }),
  review: (id, body) => request(`/api/intents/${id}/review`, { method: 'PATCH', body }),
  remove: (id) => request(`/api/intents/${id}`, { method: 'DELETE' }),
  events: (id) => request(`/api/intents/${id}/events`),
  policy: (id, version) => request(`/api/intents/${id}/policy${qs({ version })}`),
  policyVersions: (id) => request(`/api/intents/${id}/policy/versions`),
  regeneratePolicy: (id) => request(`/api/intents/${id}/policy`, { method: 'POST' }),
  computePath: (id) => request(`/api/intents/${id}/compute-path`, { method: 'POST' }),
  deploy: (id) => request(`/api/intents/${id}/deploy`, { method: 'POST' }),
  deployBestEffort: (id) => request(`/api/intents/${id}/deploy?best_effort=true`, { method: 'POST' }),
  networkPolicies: () => request('/api/network-policies'),
  updateNetworkPolicies: (changes, by) => request('/api/network-policies', { method: 'PUT', body: { changes, by } }),
  validateRoute: (id, path) => request(`/api/intents/${id}/validate`, { method: 'POST', body: path ? { path } : {} }),
  workflow: (id) => request(`/api/intents/${id}/workflow`),
  assurance: (id) => request(`/api/intents/${id}/assurance`),
  assure: (id) => request(`/api/intents/${id}/assure`, { method: 'POST' }),
  reevaluate: (id) => request(`/api/intents/${id}/reevaluate`, { method: 'POST' }),
  withdraw: (id) => request(`/api/intents/${id}/withdraw`, { method: 'POST' }),
  deployments: () => request('/api/workflow/deployments'),
  sla: (id, window = 3600) => request(`/api/intents/${id}/sla${qs({ window })}`),
  assuranceModel: () => request('/api/assurance/model'),
  assuranceSummary: (window = 3600) => request(`/api/assurance/summary${qs({ window })}`),
  fallback: (id) => request(`/api/intents/${id}/fallback`),
  setFallback: (id, body) => request(`/api/intents/${id}/fallback`, { method: 'PUT', body }),
  overrideFallback: (id, step) => request(`/api/intents/${id}/fallback/override`, { method: 'POST', body: { step } }),
  answerDecision: (id, step) => request(`/api/intents/${id}/decision`, { method: 'POST', body: { step } }),
  forecastLinks: () => request('/api/forecast/links'),
  quantumCompare: () => request('/api/quantum/compare'),
  forecastModel: () => request('/api/forecast/model'),
  faults: () => request('/api/lab/faults'),
  startFault: (body) => request('/api/lab/faults', { method: 'POST', body }),
  clearFault: (link) => request(link ? `/api/lab/faults/${link}` : '/api/lab/faults', { method: 'DELETE' }),
  startOutageProbe: (src, dst, seconds = 20) => request(`/api/lab/outage-probe${qs({ src, dst, seconds })}`, { method: 'POST' }),
  outageProbe: () => request('/api/lab/outage-probe'),
  exportUrl: (policyId, version) => `${API_BASE}/api/policies/${policyId}/export${qs({ version })}`,
};
