import React, { useState, useEffect, useCallback } from 'react';
import { ShieldCheck, AlertTriangle, CheckCircle2, RefreshCw, Activity, RotateCw } from 'lucide-react';
import { useLiveTelemetry } from '../context/LiveTelemetryContext';
import { intentApi } from '../services/intentApi';
import { StatusBadge, formatTime } from '../components/intents/ui';
import { PageHeader, Panel, MetricCard, CongestionBadge, StatusPill, ErrorBanner, EmptyState } from '../components/ui/NocUI';

export default function Assurance() {
  const telemetry = useLiveTelemetry();
  const isLive = telemetry?.isLive;
  const prediction = telemetry?.prediction || 'LOW';
  const currentUtil = telemetry?.features?.link_utilization_pct || 0;

  const [deployments, setDeployments] = useState([]);
  const [selectedId, setSelectedId] = useState('');
  const [assurance, setAssurance] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  const loadDeployments = useCallback(async () => {
    try {
      const data = await intentApi.deployments();
      const list = data?.deployments || [];
      setDeployments(list);
      setError(null);
      if (list.length > 0 && !list.some(d => d.intent_id === selectedId)) {
        setSelectedId(list[0].intent_id);
      }
    } catch (e) {
      setError(e.message);
    }
  }, [selectedId]);

  const loadAssurance = useCallback(async (id) => {
    if (!id) {
      setAssurance(null);
      return;
    }
    try {
      const data = await intentApi.assurance(id);
      setAssurance(data);
    } catch {
      setAssurance(null);
    }
  }, []);

  useEffect(() => {
    loadDeployments();
    const id = setInterval(loadDeployments, 10000);
    return () => clearInterval(id);
  }, [loadDeployments]);

  useEffect(() => {
    loadAssurance(selectedId);
  }, [selectedId, loadAssurance]);

  const handleRunCheck = async (action) => {
    if (!selectedId) return;
    setBusy(true);
    setError(null);
    try {
      if (action === 'assure') {
        await intentApi.assure(selectedId);
      } else {
        await intentApi.reevaluate(selectedId);
      }
      await loadAssurance(selectedId);
      await loadDeployments();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const isRisk = prediction === 'HIGH' || prediction === 'MEDIUM';

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-12">
      <PageHeader
        category="NETWORK ASSURANCE"
        title="Deployed Path Health & SLA Assurance"
        subtitle="Monitor deployed-path health, performance verification checks, SLA compliance, and closed-loop re-evaluation history."
        status={
          <StatusPill
            status={isLive ? 'MONITORING ACTIVE' : 'STANDBY'}
            variant={isLive ? 'success' : 'neutral'}
          />
        }
        actions={
          <button
            onClick={() => { loadDeployments(); loadAssurance(selectedId); }}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-md bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-medium border border-slate-700 transition"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            Refresh
          </button>
        }
      />

      <ErrorBanner message={error} onRetry={loadDeployments} />

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          label="Deployed Policies"
          value={deployments.length}
          subtext="Active dataplane paths"
          icon={ShieldCheck}
          status="info"
        />
        <MetricCard
          label="Current Link Utilization"
          value={currentUtil.toFixed(1)}
          unit="%"
          subtext={isLive ? 'Measured from active flow' : 'No active flow'}
          icon={Activity}
          status={currentUtil > 80 ? 'danger' : currentUtil > 60 ? 'warning' : 'success'}
        />
        <div className="rounded-lg bg-slate-900/90 border border-slate-800 p-4 flex flex-col justify-between">
          <span className="text-[11px] font-medium text-slate-400 uppercase tracking-wider">
            Congestion Classification
          </span>
          <div className="mt-2">
            {isLive ? <CongestionBadge level={prediction} /> : <StatusPill status="STANDBY" variant="neutral" />}
          </div>
          <p className="text-[11px] text-slate-500 mt-1">
            {isRisk ? 'Threshold warning active' : 'Operating within SLA bounds'}
          </p>
        </div>
        <MetricCard
          label="Assurance Status"
          value={assurance?.status || (isRisk ? 'AT RISK' : 'HEALTHY')}
          subtext={assurance?.checked_at ? `Checked ${formatTime(assurance.checked_at)}` : 'Continuous verification'}
          icon={isRisk ? AlertTriangle : CheckCircle2}
          status={isRisk ? 'warning' : 'success'}
        />
      </div>

      {/* Deployed Paths & Assurance Detail */}
      {deployments.length === 0 ? (
        <Panel title="Deployed Path Assurance" icon={ShieldCheck}>
          <EmptyState
            icon={ShieldCheck}
            title="No deployed intent paths"
            description="Deploy a policy from Intent Management or Closed-Loop Workflow to run per-path SLA assurance and re-evaluation checks."
          />
        </Panel>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <Panel title="Deployed Paths" icon={ShieldCheck} noPadding>
            <div className="divide-y divide-slate-800">
              {deployments.map((dep) => {
                const isSelected = dep.intent_id === selectedId;
                return (
                  <button
                    key={dep.intent_id}
                    onClick={() => setSelectedId(dep.intent_id)}
                    className={`w-full text-left p-3.5 transition ${
                      isSelected ? 'bg-sky-500/10 border-l-2 border-l-sky-400' : 'hover:bg-slate-800/40'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2 mb-1">
                      <span className="text-xs font-mono font-semibold text-slate-100">
                        {dep.intent_id}
                      </span>
                      <StatusBadge status={dep.status || 'DEPLOYED'} />
                    </div>
                    <div className="text-[11px] font-mono text-slate-400 truncate">
                      {(dep.path || []).join(' → ')}
                    </div>
                  </button>
                );
              })}
            </div>
          </Panel>

          <Panel
            title="Assurance Checks & Re-evaluation"
            icon={Activity}
            className="lg:col-span-2"
            actions={
              <div className="flex items-center gap-2">
                <button
                  onClick={() => handleRunCheck('assure')}
                  disabled={busy}
                  className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 text-[11px] font-medium transition disabled:opacity-50"
                >
                  Run SLA Check
                </button>
                <button
                  onClick={() => handleRunCheck('reevaluate')}
                  disabled={busy}
                  className="flex items-center gap-1 px-2.5 py-1 rounded bg-sky-600 hover:bg-sky-500 text-white text-[11px] font-medium transition disabled:opacity-50"
                >
                  <RotateCw className="w-3 h-3" />
                  Re-evaluate Path
                </button>
              </div>
            }
          >
            {assurance ? (
              <div className="space-y-4 text-xs">
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                  <div className="p-3 rounded-md bg-slate-950 border border-slate-800">
                    <span className="text-[10px] text-slate-500 block">Assurance State</span>
                    <span className="font-mono font-semibold text-slate-100">{assurance.status || 'UNKNOWN'}</span>
                  </div>
                  <div className="p-3 rounded-md bg-slate-950 border border-slate-800">
                    <span className="text-[10px] text-slate-500 block">Forwarding Trace</span>
                    <span className="font-mono text-sky-300">
                      {(assurance.trace || []).join(' → ') || '—'}
                    </span>
                  </div>
                  <div className="p-3 rounded-md bg-slate-950 border border-slate-800">
                    <span className="text-[10px] text-slate-500 block">Last Verified</span>
                    <span className="font-mono text-slate-300">{formatTime(assurance.checked_at) || '—'}</span>
                  </div>
                </div>

                {Array.isArray(assurance.checks) && assurance.checks.length > 0 && (
                  <div className="space-y-2">
                    <div className="text-[11px] font-medium text-slate-400">Performance &amp; SLA Checks</div>
                    <div className="divide-y divide-slate-800 rounded-md border border-slate-800 bg-slate-950">
                      {assurance.checks.map((chk, idx) => (
                        <div key={idx} className="p-2.5 flex items-center justify-between gap-2">
                          <div>
                            <div className="font-mono text-slate-200">{chk.name || chk.metric}</div>
                            {chk.detail && <div className="text-[11px] text-slate-400">{chk.detail}</div>}
                          </div>
                          <StatusPill
                            status={chk.status || 'OK'}
                            variant={chk.status === 'SATISFIED' || chk.passed ? 'success' : chk.status === 'AT_RISK' ? 'warning' : 'danger'}
                          />
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            ) : (
              <EmptyState
                icon={Activity}
                title="No assurance report yet"
                description="Click 'Run SLA Check' to verify forwarding state and SLA compliance for the selected path."
              />
            )}
          </Panel>
        </div>
      )}
    </div>
  );
}
