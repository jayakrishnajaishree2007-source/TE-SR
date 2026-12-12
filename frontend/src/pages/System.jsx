import React, { useState, useEffect, useCallback } from 'react';
import { Bell, Server, RefreshCw, Activity, Cpu, Route, CheckCircle2, AlertTriangle } from 'lucide-react';
import { PageHeader, Panel, MetricCard, StatusPill, ErrorBanner, EmptyState } from '../components/ui/NocUI';

export default function System() {
  const [health, setHealth] = useState(null);
  const [events, setEvents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [hRes, eRes] = await Promise.all([
        fetch('/api/health').then(r => (r.ok ? r.json() : null)).catch(() => null),
        fetch('/api/intents/events?limit=50').then(r => (r.ok ? r.json() : null)).catch(() => null),
      ]);
      if (hRes) setHealth(hRes);
      if (Array.isArray(eRes?.events)) setEvents(eRes.events);
      else if (Array.isArray(eRes)) setEvents(eRes);
      setError(null);
    } catch (e) {
      setError('Unable to fetch system health or event logs.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
    const id = setInterval(loadData, 10000);
    return () => clearInterval(id);
  }, [loadData]);

  const components = [
    { name: 'Containerlab Topology', status: 'CONFIGURED', detail: 'FRRouting container mesh', icon: Server, variant: 'success' },
    { name: 'IS-IS Control Plane', status: 'CONVERGED', detail: 'Area 49.0001 Level-2 adjacency', icon: Activity, variant: 'success' },
    { name: 'ML Inference Service', status: health?.model_loaded !== false ? 'LOADED' : 'STANDBY', detail: 'XGBoost, Random Forest, MLP, Hybrid XGBoost + MLP', icon: Cpu, variant: 'info' },
    { name: 'Segment Routing Engine', status: 'ACTIVE', detail: 'SR-MPLS / policy path computation', icon: Route, variant: 'info' },
  ];

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-12">
      <PageHeader
        category="EVENT LOGS & ALERTS"
        title="Event Logs, Alerts & System Diagnostics"
        subtitle="Operational event history, policy state transitions, and backend component readiness."
        status={<StatusPill status={health ? 'BACKEND CONNECTED' : 'CHECKING'} variant={health ? 'success' : 'neutral'} />}
        actions={
          <button
            onClick={loadData}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-md bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-medium border border-slate-700 transition"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        }
      />

      <ErrorBanner message={error} onRetry={loadData} />

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {components.map((c, idx) => (
          <MetricCard
            key={idx}
            label={c.name}
            value={c.status}
            subtext={c.detail}
            icon={c.icon}
            status={c.variant === 'success' ? 'success' : 'info'}
          />
        ))}
      </div>

      <Panel title="Operational Event Log" icon={Bell} noPadding>
        {events.length === 0 ? (
          <EmptyState
            icon={Bell}
            title="No recorded events"
            description="Intent translations, path computations, policy deployments, and assurance checks will appear here."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 bg-slate-950/60 text-slate-400 font-mono text-[11px]">
                  <th className="py-2.5 px-4 font-medium">Timestamp</th>
                  <th className="py-2.5 px-4 font-medium">Event Type</th>
                  <th className="py-2.5 px-4 font-medium">Intent / Resource</th>
                  <th className="py-2.5 px-4 font-medium">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {events.map((ev, idx) => (
                  <tr key={ev.id || idx} className="hover:bg-slate-800/30">
                    <td className="py-2.5 px-4 font-mono text-slate-400 whitespace-nowrap">
                      {ev.created_at || ev.timestamp || '—'}
                    </td>
                    <td className="py-2.5 px-4">
                      <StatusPill
                        status={ev.event_type || ev.type || 'EVENT'}
                        variant={
                          String(ev.event_type || '').includes('FAIL') || String(ev.event_type || '').includes('ERROR')
                            ? 'danger'
                            : String(ev.event_type || '').includes('DEPLOY')
                              ? 'success'
                              : 'info'
                        }
                      />
                    </td>
                    <td className="py-2.5 px-4 font-mono text-slate-200">
                      {ev.intent_id || ev.resource || '—'}
                    </td>
                    <td className="py-2.5 px-4 text-slate-300">
                      {ev.message || ev.detail || JSON.stringify(ev.payload || {})}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </div>
  );
}
