import React, { useState, useEffect, useCallback } from 'react';
import {
  ShieldCheck, AlertTriangle, CheckCircle2, RefreshCw, Activity, RotateCw, Timer, Route, Crosshair, History, Brain,
} from 'lucide-react';
import { intentApi } from '../services/intentApi';
import { StatusBadge, formatTime } from '../components/intents/ui';
import { PageHeader, Panel, MetricCard, StatusPill, ErrorBanner, EmptyState, cx } from '../components/ui/NocUI';

// Assurance engine view: live checks + root cause for each deployed intent, and SLA reports built from the
// stored assurance samples (backend/intent_engine/sla.py). Every figure on this page comes from the backend.

const WINDOWS = [
  { label: '1 h', sec: 3600 },
  { label: '24 h', sec: 86400 },
  { label: '7 d', sec: 7 * 86400 },
];

const STATE_VARIANT = { SATISFIED: 'success', AT_RISK: 'warning', VIOLATED: 'danger', UNKNOWN: 'neutral' };
const STATE_BAR = { SATISFIED: 'bg-emerald-500', AT_RISK: 'bg-amber-400', VIOLATED: 'bg-rose-500', UNKNOWN: 'bg-slate-600' };

const CHECK_LABELS = {
  adjacency: 'Hop links up',
  path: 'Forwarding path',
  labels: 'SR label stack',
  sla: 'End-to-end SLA',
  utilization: 'Link utilisation',
  bgp: 'BGP sessions',
  forecast: 'Failure forecast',
  ml_risk: 'ML congestion risk',
  sla_risk: 'ML SLA-breach risk',
  anomaly: 'ML anomaly watch',
};

export function fmtDuration(sec) {
  if (sec === null || sec === undefined) return '—';
  if (sec < 60) return `${Math.round(sec)} s`;
  if (sec < 3600) return `${Math.floor(sec / 60)} min ${Math.round(sec % 60)} s`;
  if (sec < 86400) return `${Math.floor(sec / 3600)} h ${Math.round((sec % 3600) / 60)} min`;
  return `${Math.floor(sec / 86400)} d ${Math.round((sec % 86400) / 3600)} h`;
}

const fmtPct = (v, digits = 2) => (v === null || v === undefined ? '—' : `${Number(v).toFixed(digits)}%`);
const fmtEpoch = (t) => (t ? new Date(t * 1000).toLocaleString() : '—');

function Timeline({ report }) {
  if (!report) return null;
  const { since, until } = report.window;
  const span = until - since || 1;
  return (
    <div>
      <div className="relative h-4 w-full rounded bg-slate-800/70 overflow-hidden border border-slate-800">
        {(report.timeline || []).map((seg, i) => (
          <div
            key={i}
            title={`${seg.status}: ${fmtEpoch(seg.start)} → ${fmtEpoch(seg.end)}`}
            className={cx('absolute top-0 h-full', STATE_BAR[seg.status] || STATE_BAR.UNKNOWN)}
            style={{ left: `${((seg.start - since) / span) * 100}%`, width: `${Math.max(0.2, ((seg.end - seg.start) / span) * 100)}%` }}
          />
        ))}
      </div>
      <div className="flex justify-between text-[10px] text-slate-500 mt-1 font-mono">
        <span>{fmtEpoch(since)}</span>
        <span className="flex gap-3">
          {['SATISFIED', 'AT_RISK', 'VIOLATED'].map(s => (
            <span key={s} className="flex items-center gap-1">
              <span className={cx('inline-block w-2 h-2 rounded-sm', STATE_BAR[s])} />{s.replace('_', ' ').toLowerCase()}
            </span>
          ))}
          <span className="flex items-center gap-1"><span className="inline-block w-2 h-2 rounded-sm bg-slate-800 border border-slate-700" />no data</span>
        </span>
        <span>{fmtEpoch(until)}</span>
      </div>
    </div>
  );
}

function RootCause({ cause }) {
  if (!cause) return null;
  const violated = cause.severity === 'VIOLATED';
  return (
    <div className={cx('rounded-md border p-3 flex gap-3',
      violated ? 'border-rose-500/40 bg-rose-500/10' : 'border-amber-500/40 bg-amber-500/10')}>
      <Crosshair className={cx('w-4 h-4 mt-0.5 flex-shrink-0', violated ? 'text-rose-400' : 'text-amber-400')} />
      <div className="text-xs min-w-0">
        <div className="font-semibold text-slate-100">
          Likely cause: {CHECK_LABELS[cause.check] || cause.check}
          {cause.element && <span className="ml-2 font-mono text-sky-300">{cause.element}</span>}
        </div>
        <div className="text-slate-300 mt-0.5">{cause.reason}</div>
        {cause.contributing?.length > 0 && (
          <div className="text-[11px] text-slate-400 mt-1">
            Also affected: {cause.contributing.map(c => CHECK_LABELS[c] || c).join(', ')}
          </div>
        )}
      </div>
    </div>
  );
}

// The loop from the project diagram: Route Deployment -> Assurance Engine -> "Policy still satisfied?"
// -> YES: final output (optimized and valid route) / NO: continuous re-evaluation with new telemetry.
function AssuranceLoop({ latest, reevaluations }) {
  if (!latest) return null;
  const yes = latest.satisfied;
  const lastEv = (reevaluations || [])[reevaluations.length - 1];
  const failing = (latest.checks || []).filter(c => c.state === 'VIOLATED' || c.state === 'AT_RISK').length;
  const box = 'rounded-md border p-2.5 min-w-0 flex-1';
  const arrow = <span className="text-slate-600 self-center flex-shrink-0">→</span>;
  return (
    <div className="flex flex-col md:flex-row gap-2 text-[11px]">
      <div className={cx(box, 'border-emerald-500/30 bg-emerald-500/5')}>
        <div className="text-slate-400 uppercase tracking-wider text-[10px]">Route deployment</div>
        <div className="font-mono text-slate-200 truncate">{(latest.path || []).join(' → ')}</div>
      </div>
      {arrow}
      <div className={cx(box, 'border-sky-500/30 bg-sky-500/5')}>
        <div className="text-slate-400 uppercase tracking-wider text-[10px]">Assurance engine</div>
        <div className="text-slate-200">{(latest.checks || []).length} checks · {failing ? `${failing} not satisfied` : 'all satisfied'}</div>
      </div>
      {arrow}
      <div className={cx(box, yes ? 'border-emerald-500/40 bg-emerald-500/10' : 'border-rose-500/40 bg-rose-500/10')}>
        <div className="text-slate-400 uppercase tracking-wider text-[10px]">Policy still satisfied?</div>
        <div className={cx('font-semibold', yes ? 'text-emerald-300' : 'text-rose-300')}>
          {yes ? 'YES' : 'NO'}{latest.status === 'AT_RISK' && yes ? ' (at risk, watching)' : ''}
        </div>
      </div>
      {arrow}
      {yes ? (
        <div className={cx(box, 'border-emerald-500/40 bg-emerald-500/10')}>
          <div className="text-slate-400 uppercase tracking-wider text-[10px]">Final process output</div>
          <div className="text-emerald-200">Optimized and valid route</div>
        </div>
      ) : (
        <div className={cx(box, 'border-slate-500/40 bg-slate-800/60')}>
          <div className="text-slate-400 uppercase tracking-wider text-[10px]">Continuous re-evaluation</div>
          <div className="text-slate-200 truncate">
            {latest.reevaluation ? `${latest.reevaluation.outcome} (${latest.reevaluation.trigger})`
              : latest.trigger ? `triggered: ${latest.trigger}`
                : lastEv ? `last: ${lastEv.outcome}` : 'waiting for the breach to persist (hysteresis)'}
          </div>
        </div>
      )}
    </div>
  );
}

const VERDICT_VARIANT = { EFFECTIVE: 'success', NOT_EFFECTIVE: 'danger', PENDING: 'neutral' };

function Effectiveness({ eff }) {
  if (!eff) return null;
  const r = eff.route || {};
  return (
    <div className="space-y-2">
      <div className="text-[11px] font-medium text-slate-400">Effectiveness</div>
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <Stat label="Policy satisfied" value={fmtPct(r.satisfied_pct, 1)} hint={`${r.satisfied_cycles ?? 0} of ${r.cycles ?? 0} cycles`} />
        <Stat label="Mean RTT" value={r.mean_rtt_ms != null ? `${r.mean_rtt_ms} ms` : '—'} hint="Measured end to end" />
        <Stat label="Mean loss" value={r.mean_loss_pct != null ? `${r.mean_loss_pct}%` : '—'} />
        <Stat label="Moves that helped" value={fmtPct(eff.move_effectiveness_pct, 0)} hint={`${eff.moves_effective} of ${eff.moves_judged} judged`} />
      </div>
      {eff.moves?.length > 0 && (
        <div className="overflow-x-auto rounded-md border border-slate-800">
          <table className="w-full text-left">
            <thead className="bg-slate-950 text-[10px] uppercase tracking-wider text-slate-500">
              <tr>
                <th className="px-2.5 py-2">Move</th>
                <th className="px-2.5 py-2">Before</th>
                <th className="px-2.5 py-2">After (next 3 cycles)</th>
                <th className="px-2.5 py-2">Verdict</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800">
              {[...eff.moves].reverse().map((m, i) => (
                <tr key={i} className="text-slate-300 align-top">
                  <td className="px-2.5 py-2">
                    <div className="font-mono">{m.outcome}</div>
                    <div className="text-[10px] text-slate-500">{fmtEpoch(m.t)} · {m.trigger}</div>
                  </td>
                  <td className="px-2.5 py-2">
                    <div className="font-mono">{m.before.status} · {m.before.rtt_avg_ms != null ? `${m.before.rtt_avg_ms} ms` : 'no reply'}</div>
                    <div className="text-[10px] text-slate-500 font-mono">{(m.before.path || []).join(' → ')}</div>
                  </td>
                  <td className="px-2.5 py-2">
                    <div className="font-mono">{m.after.statuses.join(', ') || '—'} · {m.after.rtt_avg_ms != null ? `${m.after.rtt_avg_ms} ms` : '—'}</div>
                    <div className="text-[10px] text-slate-500 font-mono">{(m.after.path || []).join(' → ')}</div>
                  </td>
                  <td className="px-2.5 py-2">
                    <StatusPill status={m.verdict.replace('_', ' ')} variant={VERDICT_VARIANT[m.verdict]} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

// The assurance engine's ML: SLA-breach risk of the selected intent now, plus how the model scored on held-out
// lab telemetry against the rules used before (numbers from the training report, never made up here).
function MlAssurance({ ml, info }) {
  if (!info?.available) {
    return (
      <EmptyState icon={Brain} title="ML model not loaded"
        description="Train it with: python3 -m backend.intent_engine.sla_risk_train <run dir>. The assurance checks keep running without it." />
    );
  }
  const r = info.metrics?.risk || {};
  const a = info.metrics?.anomaly || {};
  const p = ml?.p_breach;
  const th = ml?.threshold ?? info.threshold;
  return (
    <div className="space-y-4 text-xs">
      {ml ? (
        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-slate-400">SLA-breach risk for this intent now</span>
            <span className={cx('font-mono font-semibold', ml.at_risk ? 'text-amber-300' : 'text-emerald-300')}>
              {(p * 100).toFixed(0)}%
            </span>
          </div>
          <div className="relative h-2 rounded bg-slate-800">
            <div className={cx('h-2 rounded', ml.at_risk ? 'bg-amber-400' : 'bg-emerald-500')} style={{ width: `${Math.min(100, p * 100)}%` }} />
            <div className="absolute -top-1 h-4 w-px bg-slate-300" style={{ left: `${th * 100}%` }} title={`alert at ${(th * 100).toFixed(0)}%`} />
          </div>
          <div className="text-[11px] text-slate-500">Alert line at {(th * 100).toFixed(0)}%. Above it the check turns AT RISK; if it stays there the engine re-evaluates the path.</div>
          {ml.drivers?.length > 0 && (
            <ul className="list-disc list-inside text-slate-300 space-y-0.5">
              {ml.drivers.map((d, i) => <li key={i}>{d}</li>)}
            </ul>
          )}
          {ml.anomaly && (
            <div className="text-slate-400">
              Anomaly watch: {ml.anomaly.links?.length
                ? <span className="text-amber-300">unusual telemetry on <span className="font-mono">{ml.anomaly.links.join(', ')}</span></span>
                : <span className="text-emerald-300">every hop looks normal</span>}
            </div>
          )}
        </div>
      ) : (
        <p className="text-slate-500">No ML score for this intent yet (needs a few telemetry samples of its hops).</p>
      )}

      <div>
        <div className="text-[11px] font-medium text-slate-400 mb-1.5">
          How the model did on held-out lab telemetry ({info.algorithm}; anomaly: {info.anomaly_algorithm})
        </div>
        <div className="overflow-x-auto rounded-md border border-slate-800">
          <table className="w-full text-left">
            <thead className="bg-slate-950 text-[10px] uppercase tracking-wider text-slate-500">
              <tr><th className="px-2.5 py-2">Predictor</th><th className="px-2.5 py-2">PR-AUC</th><th className="px-2.5 py-2">Precision</th><th className="px-2.5 py-2">Recall</th></tr>
            </thead>
            <tbody className="divide-y divide-slate-800 text-slate-300 font-mono">
              {[['This model', r.model], ['Rules used before', r.rules_before], ['Link forecaster alone', r.link_forecaster_only]]
                .filter(([, d]) => d).map(([n, d]) => (
                  <tr key={n}><td className="px-2.5 py-1.5 font-sans">{n}</td><td className="px-2.5 py-1.5">{d.pr_auc ?? '—'}</td>
                    <td className="px-2.5 py-1.5">{d.precision}</td><td className="px-2.5 py-1.5">{d.recall}</td></tr>
                ))}
            </tbody>
          </table>
        </div>
        <div className="text-[11px] text-slate-500 mt-1.5">
          Breaches flagged while the SLA was still met: {r.episodes?.model?.flagged_share != null ? `${(r.episodes.model.flagged_share * 100).toFixed(0)}%` : '—'} with
          {' '}{r.episodes?.model?.false_alarms_per_intent_hour ?? '—'} false alarms per intent-hour
          (rules: {r.episodes?.rules_before?.flagged_share != null ? `${(r.episodes.rules_before.flagged_share * 100).toFixed(0)}%` : '—'} with {r.episodes?.rules_before?.false_alarms_per_intent_hour ?? '—'}).
          Anomaly watch caught {a.flagged_share != null ? `${(a.flagged_share * 100).toFixed(0)}%` : '—'} of injected faults before the normal checks saw them.
          Predicts gradual trouble only; sudden cuts are handled by BFD and TI-LFA.
        </div>
      </div>
    </div>
  );
}

function Stat({ label, value, hint }) {
  return (
    <div className="p-3 rounded-md bg-slate-950 border border-slate-800">
      <span className="text-[10px] text-slate-500 block">{label}</span>
      <span className="font-mono font-semibold text-slate-100">{value}</span>
      {hint && <span className="text-[10px] text-slate-500 block mt-0.5">{hint}</span>}
    </div>
  );
}

export default function Assurance() {
  const [windowSec, setWindowSec] = useState(3600);
  const [summary, setSummary] = useState(null);
  const [selectedId, setSelectedId] = useState('');
  const [assurance, setAssurance] = useState(null);
  const [report, setReport] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [mlInfo, setMlInfo] = useState(null);

  useEffect(() => {
    intentApi.assuranceModel().then(setMlInfo).catch(() => setMlInfo(null));
  }, []);

  const intents = summary?.intents || [];
  const totals = summary?.totals;

  const loadSummary = useCallback(async () => {
    try {
      const data = await intentApi.assuranceSummary(windowSec);
      setSummary(data);
      setError(null);
      const list = data?.intents || [];
      setSelectedId(cur => (list.some(d => d.intent_id === cur) ? cur : (list.find(d => d.deployed) || list[0])?.intent_id || ''));
    } catch (e) {
      setError(e.message);
    }
  }, [windowSec]);

  const loadSelected = useCallback(async (id) => {
    if (!id) {
      setAssurance(null);
      setReport(null);
      return;
    }
    const [a, r] = await Promise.allSettled([intentApi.assurance(id), intentApi.sla(id, windowSec)]);
    setAssurance(a.status === 'fulfilled' ? a.value : null);
    setReport(r.status === 'fulfilled' ? r.value : null);
  }, [windowSec]);

  useEffect(() => {
    loadSummary();
    const t = setInterval(loadSummary, 10000);
    return () => clearInterval(t);
  }, [loadSummary]);

  useEffect(() => {
    loadSelected(selectedId);
    const t = setInterval(() => loadSelected(selectedId), 10000);
    return () => clearInterval(t);
  }, [selectedId, loadSelected]);

  const handleRunCheck = async (action) => {
    if (!selectedId) return;
    setBusy(true);
    setError(null);
    try {
      if (action === 'assure') await intentApi.assure(selectedId);
      else await intentApi.reevaluate(selectedId);
      await Promise.all([loadSelected(selectedId), loadSummary()]);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const latest = assurance?.latest;
  const selected = intents.find(d => d.intent_id === selectedId);
  const topCause = totals && Object.entries(totals.breaches_by_check || {})[0];
  const compliance = totals?.compliance_pct;

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-12">
      <PageHeader
        category="NETWORK ASSURANCE"
        title="Deployed Path Health & SLA Assurance"
        subtitle="Monitors every deployed route and evaluates how effective it is. Policy still satisfied? Yes: the route stays as the optimized, valid output. No: continuous re-evaluation with new telemetry."
        status={
          <StatusPill
            status={totals?.deployed ? 'MONITORING ACTIVE' : 'STANDBY'}
            variant={totals?.deployed ? 'success' : 'neutral'}
          />
        }
        actions={
          <div className="flex items-center gap-2">
            <div className="flex rounded-md border border-slate-700 overflow-hidden">
              {WINDOWS.map(w => (
                <button
                  key={w.sec}
                  onClick={() => setWindowSec(w.sec)}
                  className={cx('px-2.5 py-1.5 text-xs font-medium transition',
                    windowSec === w.sec ? 'bg-sky-600 text-white' : 'bg-slate-800 text-slate-300 hover:bg-slate-700')}
                >
                  {w.label}
                </button>
              ))}
            </div>
            <button
              onClick={() => { loadSummary(); loadSelected(selectedId); }}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-md bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-medium border border-slate-700 transition"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              Refresh
            </button>
          </div>
        }
      />

      <ErrorBanner message={error} onRetry={loadSummary} />

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          label="SLA Compliance"
          value={compliance === null || compliance === undefined ? '—' : compliance.toFixed(2)}
          unit={compliance === null || compliance === undefined ? '' : '%'}
          subtext={`${totals?.deployed ?? 0} deployed · ${totals?.intents ?? 0} with history`}
          icon={ShieldCheck}
          status={compliance === null || compliance === undefined ? 'neutral' : compliance >= 99.9 ? 'success' : compliance >= 99 ? 'warning' : 'danger'}
        />
        <MetricCard
          label="SLA Violations"
          value={totals?.violations ?? 0}
          subtext={totals?.open_violations ? `${totals.open_violations} still open` : 'None open now'}
          icon={totals?.open_violations ? AlertTriangle : CheckCircle2}
          status={totals?.open_violations ? 'danger' : totals?.violations ? 'warning' : 'success'}
        />
        <MetricCard
          label="Mean Time To Restore"
          value={fmtDuration(totals?.mttr_sec)}
          subtext={topCause ? `Top cause: ${CHECK_LABELS[topCause[0]] || topCause[0]}` : 'No breaches in window'}
          icon={Timer}
          status="info"
        />
        <MetricCard
          label="Automatic Reroutes"
          value={totals?.reroutes ?? 0}
          subtext="Moves by the closed loop in window"
          icon={Route}
          status="info"
        />
      </div>

      {intents.length === 0 ? (
        <Panel title="Deployed Path Assurance" icon={ShieldCheck}>
          <EmptyState
            icon={ShieldCheck}
            title="No deployed intent paths"
            description="Deploy a policy from Intent Management or Closed-Loop Workflow. The assurance engine checks it every 10 s and builds its SLA report here."
          />
        </Panel>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <Panel title="Intents" subtitle="SLA compliance in the selected window" icon={ShieldCheck} noPadding>
            <div className="divide-y divide-slate-800">
              {intents.map((r) => {
                const isSelected = r.intent_id === selectedId;
                const st = r.current?.status;
                return (
                  <button
                    key={r.intent_id}
                    onClick={() => setSelectedId(r.intent_id)}
                    className={cx('w-full text-left p-3.5 transition',
                      isSelected ? 'bg-sky-500/10 border-l-2 border-l-sky-400' : 'hover:bg-slate-800/40')}
                  >
                    <div className="flex items-center justify-between gap-2 mb-1">
                      <span className="text-xs font-mono font-semibold text-slate-100 truncate">
                        {r.name || r.intent_id}
                      </span>
                      {r.deployed && st
                        ? <StatusPill status={st.replace('_', ' ')} variant={STATE_VARIANT[st]} />
                        : <StatusBadge status={r.intent_status || 'WITHDRAWN'} />}
                    </div>
                    <div className="flex items-center justify-between text-[11px] text-slate-400">
                      <span className="font-mono truncate">{(r.current?.path || []).join(' → ') || '—'}</span>
                      <span className="font-mono text-slate-300 flex-shrink-0 ml-2">{fmtPct(r.compliance_pct)}</span>
                    </div>
                  </button>
                );
              })}
            </div>
          </Panel>

          <div className="lg:col-span-2 space-y-6">
            <Panel
              title="Assurance Loop & Live Checks"
              subtitle={latest ? `Last cycle ${formatTime(latest.ts) || latest.ts}` : 'Waiting for the first assurance cycle'}
              icon={Activity}
              actions={selected?.deployed && (
                <>
                  <button
                    onClick={() => handleRunCheck('assure')}
                    disabled={busy}
                    className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 text-[11px] font-medium transition disabled:opacity-50"
                  >
                    Run Check Now
                  </button>
                  <button
                    onClick={() => handleRunCheck('reevaluate')}
                    disabled={busy}
                    className="flex items-center gap-1 px-2.5 py-1 rounded bg-sky-600 hover:bg-sky-500 text-white text-[11px] font-medium transition disabled:opacity-50"
                  >
                    <RotateCw className="w-3 h-3" />
                    Re-evaluate Path
                  </button>
                </>
              )}
            >
              {!selected?.deployed ? (
                <EmptyState
                  icon={Activity}
                  title="Not deployed now"
                  description="This intent is no longer installed, so there are no live checks. Its SLA history is still shown below."
                />
              ) : latest ? (
                <div className="space-y-3 text-xs">
                  <AssuranceLoop latest={latest} reevaluations={assurance?.reevaluations || []} />
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                    <Stat label="Status" value={latest.status} hint={latest.satisfied ? 'Policy still satisfied' : 'Policy not satisfied'} />
                    <Stat label="Traced path" value={(latest.trace || []).join(' → ') || '—'} />
                    <Stat
                      label="End-to-end"
                      value={latest.sla?.rtt_avg_ms != null ? `${latest.sla.rtt_avg_ms} ms` : 'no reply'}
                      hint={latest.sla?.loss_pct != null ? `${latest.sla.loss_pct}% loss` : undefined}
                    />
                  </div>
                  <RootCause cause={latest.root_cause} />
                  <div className="divide-y divide-slate-800 rounded-md border border-slate-800 bg-slate-950">
                    {(latest.checks || []).map((chk) => (
                      <div key={chk.check} className="p-2.5 flex items-center justify-between gap-3">
                        <div className="min-w-0">
                          <div className="text-slate-200 font-medium">{CHECK_LABELS[chk.check] || chk.check}</div>
                          <div className="text-[11px] text-slate-400 break-words">{chk.detail}</div>
                        </div>
                        {chk.check === 'anomaly' && chk.value?.links?.length
                          ? <StatusPill status="WATCH" variant="warning" />
                          : <StatusPill status={chk.state.replace('_', ' ')} variant={STATE_VARIANT[chk.state] || 'neutral'} />}
                      </div>
                    ))}
                  </div>
                </div>
              ) : (
                <EmptyState
                  icon={Activity}
                  title="No assurance cycle yet"
                  description="The engine runs every 10 s. Click 'Run Check Now' to check this path at once."
                />
              )}
            </Panel>

            {selected?.deployed && (
              <Panel title="ML Assurance" subtitle="SLA-breach risk and anomaly watch, learned from recorded lab telemetry" icon={Brain}>
                <MlAssurance ml={latest?.sla_ml} info={mlInfo} />
              </Panel>
            )}

            <Panel
              title="SLA Report"
              subtitle={report ? `${WINDOWS.find(w => w.sec === windowSec)?.label} window · ${report.samples} samples · ${fmtPct(report.coverage_pct, 1)} of the time observed` : undefined}
              icon={History}
            >
              {report && report.samples > 0 ? (
                <div className="space-y-4 text-xs">
                  <Timeline report={report} />
                  <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                    <Stat label="SLA compliance" value={fmtPct(report.compliance_pct)} hint="Satisfied or at risk, of observed time" />
                    <Stat label="Fully healthy" value={fmtPct(report.strict_compliance_pct)} hint="All checks satisfied" />
                    <Stat label="Time violated" value={fmtDuration(report.time_sec?.VIOLATED)} hint={`${report.violations} violation(s)${report.open_violation ? ', one open now' : ''}`} />
                    <Stat label="MTTR" value={fmtDuration(report.mttr_sec)} hint={`Longest ${fmtDuration(report.longest_violation_sec)}`} />
                    <Stat label="Re-evaluations" value={report.reevaluations}
                      hint={Object.entries(report.reevaluations_by_trigger || {}).map(([k, v]) => `${v} ${k}`).join(', ') || 'none'} />
                    <Stat label="Reroutes" value={report.reroutes} hint={`${report.distinct_paths} distinct path(s) used`} />
                  </div>

                  <Effectiveness eff={report.effectiveness} />

                  {Object.keys(report.breaches_by_check || {}).length > 0 && (
                    <div>
                      <div className="text-[11px] font-medium text-slate-400 mb-1.5">Breached cycles by cause</div>
                      <div className="space-y-1">
                        {(() => {
                          const entries = Object.entries(report.breaches_by_check);
                          const max = Math.max(...entries.map(e => e[1]));
                          return entries.map(([k, n]) => (
                            <div key={k} className="flex items-center gap-2">
                              <span className="w-32 text-slate-300 truncate">{CHECK_LABELS[k] || k}</span>
                              <div className="flex-1 h-2 bg-slate-800 rounded">
                                <div className="h-2 bg-sky-500 rounded" style={{ width: `${(n / max) * 100}%` }} />
                              </div>
                              <span className="w-8 text-right font-mono text-slate-400">{n}</span>
                            </div>
                          ));
                        })()}
                      </div>
                    </div>
                  )}

                  <div>
                    <div className="text-[11px] font-medium text-slate-400 mb-1.5">Violation episodes</div>
                    {report.episodes?.length ? (
                      <div className="overflow-x-auto rounded-md border border-slate-800">
                        <table className="w-full text-left">
                          <thead className="bg-slate-950 text-[10px] uppercase tracking-wider text-slate-500">
                            <tr>
                              <th className="px-2.5 py-2">Started</th>
                              <th className="px-2.5 py-2">Duration</th>
                              <th className="px-2.5 py-2">Likely cause</th>
                              <th className="px-2.5 py-2">State</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-slate-800">
                            {[...report.episodes].reverse().map((e, i) => (
                              <tr key={i} className="text-slate-300">
                                <td className="px-2.5 py-2 font-mono whitespace-nowrap">{fmtEpoch(e.start)}</td>
                                <td className="px-2.5 py-2 font-mono whitespace-nowrap">{fmtDuration(e.duration_sec)}</td>
                                <td className="px-2.5 py-2">
                                  {e.root_cause ? (
                                    <>
                                      <span className="text-slate-200">{CHECK_LABELS[e.root_cause.check] || e.root_cause.check}</span>
                                      {e.root_cause.element && <span className="ml-1.5 font-mono text-sky-300">{e.root_cause.element}</span>}
                                      <div className="text-[11px] text-slate-400">{e.root_cause.reason}</div>
                                    </>
                                  ) : '—'}
                                </td>
                                <td className="px-2.5 py-2">
                                  <StatusPill status={e.resolved ? 'RESTORED' : 'OPEN'} variant={e.resolved ? 'success' : 'danger'} />
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    ) : (
                      <p className="text-slate-500">No SLA violations in this window.</p>
                    )}
                  </div>
                </div>
              ) : (
                <EmptyState
                  icon={History}
                  title="No history in this window"
                  description="Samples are saved every assurance cycle (10 s) and kept for 7 days. Pick a longer window or wait for the next cycle."
                />
              )}
            </Panel>

            {assurance?.reevaluations?.length > 0 && (
              <Panel title="Recent Re-evaluations" icon={RotateCw} noPadding>
                <div className="divide-y divide-slate-800 text-xs">
                  {[...assurance.reevaluations].reverse().slice(0, 10).map((ev, i) => (
                    <div key={i} className="p-3">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-slate-200">{ev.outcome}</span>
                        <span className="text-[11px] text-slate-500 font-mono">{formatTime(ev.ts) || ev.ts} · {ev.trigger}</span>
                      </div>
                      <div className="text-[11px] text-slate-400 mt-0.5">{ev.reason}</div>
                      {ev.detail && <div className="text-[11px] text-slate-500 mt-0.5">{ev.detail}</div>}
                    </div>
                  ))}
                </div>
              </Panel>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
