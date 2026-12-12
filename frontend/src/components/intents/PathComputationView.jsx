import React, { useState } from 'react';
import { Route, Play, Rocket, Info, ArrowRight, AlertTriangle } from 'lucide-react';
import { intentApi } from '../../services/intentApi';
import { Spinner, ErrorNote, btn, cx, Pill, formatTime, EmptyState, CheckIcon } from './ui';

export default function PathComputationView({ intent, catalog, onUpdated }) {
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState(null);
  const [confirmDeploy, setConfirmDeploy] = useState(false);
  const pc = intent.path_computation;
  const dep = intent.deployment;
  const valid = intent.analysis.validation.is_valid;

  const run = async (kind) => {
    setBusy(kind);
    setError(null);
    try {
      const rec = kind === 'compute' ? await intentApi.computePath(intent.id)
        : kind === 'best_effort' ? await intentApi.deployBestEffort(intent.id) : await intentApi.deploy(intent.id);
      setConfirmDeploy(false);
      onUpdated?.(rec);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <button className={btn.primary} disabled={!valid || busy || !catalog?.path_engine_connected} onClick={() => run('compute')}>
          {busy === 'compute' ? <Spinner label="" /> : <Play className="w-3.5 h-3.5" />}
          {pc ? 'Recompute SR path' : 'Compute SR path'}
        </button>
        {!valid && <span className="text-[11px] text-rose-300">Fix the validation errors first.</span>}
        {pc && <span className="text-[11px] text-slate-500">Last computed {formatTime(pc.computed_at)} with {pc.engine_intent}</span>}
      </div>
      <ErrorNote error={error} />

      {!pc && (
        <EmptyState icon={Route} title="No path computed yet">
          This runs the existing Segment Routing path engine with the intent's category, then checks every candidate against the intent's constraints.
        </EmptyState>
      )}

      {pc && (
        <>
          <div className={cx('rounded-xl border p-3', pc.status === 'COMPLIANT_PATH_FOUND' ? 'border-emerald-700/50 bg-emerald-950/20' : 'border-rose-800/50 bg-rose-950/20')}>
            <div className="flex items-center justify-between flex-wrap gap-2">
              <span className={cx('text-xs font-bold', pc.status === 'COMPLIANT_PATH_FOUND' ? 'text-emerald-300' : 'text-rose-300')}>
                {pc.status === 'COMPLIANT_PATH_FOUND' ? 'Compliant path found' : 'No candidate meets every constraint'}
              </span>
              <span className="text-[10px] font-mono text-slate-500">{pc.engine}</span>
            </div>
            {pc.selected && (
              <div className="mt-2 space-y-1">
                <div className="flex items-center gap-1.5 flex-wrap font-mono text-[11px] text-cyan-200">
                  {pc.selected.path.map((r, i) => (
                    <React.Fragment key={i}>
                      <span className="px-2 py-0.5 bg-slate-900 rounded border border-slate-700">{r} <span className="text-slate-500">{pc.selected.segment_list[i] ?? ''}</span></span>
                      {i < pc.selected.path.length - 1 && <ArrowRight className="w-3 h-3 text-slate-500" />}
                    </React.Fragment>
                  ))}
                </div>
                <div className="text-[10px] text-slate-400 font-mono">Segment list (node SIDs): [{pc.selected.segment_list.join(', ')}]</div>
              </div>
            )}
            <p className="text-[11px] text-slate-400 mt-1.5">{pc.selection}</p>
          </div>

          <div className="grid grid-cols-2 md:grid-cols-4 gap-2 text-[11px]">
            <div className="rounded-lg border border-slate-800 p-2"><div className="text-slate-500 text-[10px]">Telemetry</div><div className="font-mono">{pc.inputs.telemetry_live ? 'live' : 'not live'}</div></div>
            <div className="rounded-lg border border-slate-800 p-2"><div className="text-slate-500 text-[10px]">Utilisation input</div><div className="font-mono">{pc.inputs.utilization_pct}%</div></div>
            <div className="rounded-lg border border-slate-800 p-2"><div className="text-slate-500 text-[10px]">ML prediction</div><div className="font-mono">{pc.inputs.prediction_available ? `${pc.inputs.current_congestion} → ${pc.inputs.predicted_congestion}` : 'unavailable'}</div></div>
            <div className="rounded-lg border border-slate-800 p-2"><div className="text-slate-500 text-[10px]">Early warning</div><div className="font-mono">{pc.early_warning_active ? 'active' : 'inactive'}</div></div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-[11px] min-w-[640px]">
              <thead className="text-slate-500 text-left">
                <tr className="border-b border-slate-800">
                  <th className="py-1.5 pr-2">Candidate</th><th className="py-1.5 pr-2">Hops</th><th className="py-1.5 pr-2">Latency*</th>
                  <th className="py-1.5 pr-2">Jitter*</th><th className="py-1.5 pr-2">Loss*</th><th className="py-1.5 pr-2">Util*</th>
                  <th className="py-1.5 pr-2">Score</th><th className="py-1.5">Constraints</th>
                </tr>
              </thead>
              <tbody>
                {pc.candidates.map((c) => {
                  const chosen = pc.selected && c.path.join() === pc.selected.path.join();
                  return (
                    <tr key={c.id} className={cx('border-b border-slate-800/60 align-top', chosen && 'bg-emerald-950/20')}>
                      <td className="py-1.5 pr-2 font-mono text-slate-200">{c.path_str}{chosen && <Pill className="ml-1 text-emerald-300 border-emerald-600/40">selected</Pill>}{c.is_selected && !chosen && <Pill className="ml-1 text-slate-300 border-slate-600">engine pick</Pill>}</td>
                      <td className="py-1.5 pr-2 font-mono">{c.hops}</td>
                      <td className="py-1.5 pr-2 font-mono">{c.latency_ms} ms</td>
                      <td className="py-1.5 pr-2 font-mono">{c.jitter_ms} ms</td>
                      <td className="py-1.5 pr-2 font-mono">{c.packet_loss_pct}%</td>
                      <td className="py-1.5 pr-2 font-mono">{c.utilization_pct}%</td>
                      <td className="py-1.5 pr-2 font-mono">{c.score}</td>
                      <td className="py-1.5">
                        <span className="flex items-start gap-1"><CheckIcon passed={c.constraint_check.passed} />
                          <span className="text-slate-400">{c.constraint_check.passed ? 'all met' : c.constraint_check.violations.join('; ')}</span></span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <ul className="text-[10px] text-slate-500 space-y-0.5">
            {pc.notes.map((n, i) => <li key={i} className="flex gap-1"><Info className="w-3 h-3 flex-shrink-0 mt-px" />{n}</li>)}
            <li>* Estimated by the path engine model.</li>
          </ul>
        </>
      )}

      {pc?.status === 'NO_COMPLIANT_PATH' && pc.best_effort && (
        <div className="rounded-xl border border-amber-700/50 bg-amber-950/20 p-3 space-y-2">
          <div className="flex items-center justify-between gap-2 flex-wrap">
            <span className="text-xs font-semibold text-amber-200 flex items-center gap-1.5"><AlertTriangle className="w-3.5 h-3.5" />Closest path (best effort)</span>
            {intent.status === 'DEGRADED' && dep?.best_effort && <Pill className="text-amber-200 border-amber-500/40 bg-amber-500/10">Running best effort</Pill>}
          </div>
          <div className="font-mono text-[11px] text-amber-100">{pc.best_effort.path.join(' → ')}</div>
          <ul className="text-[11px] text-slate-300 space-y-0.5">
            {pc.best_effort.shortfalls.map((s) => (
              <li key={s.field}>Misses {s.label}: {s.value} {s.unit} vs limit {s.limit} {s.unit} ({s.miss_pct}% off). It would meet a limit of {pc.best_effort.suggested_constraints[s.field]} {s.unit}.</li>
            ))}
          </ul>
          <p className="text-[10px] text-slate-500">New intents use it only if you accept. Traffic that is already deployed is moved here automatically when its path stops meeting the intent, and moved back once a compliant path exists.</p>
          {catalog?.deploy_available && !(intent.status === 'DEGRADED' && dep?.best_effort) && (
            <button className={btn.secondary} disabled={busy === 'best_effort'} onClick={() => run('best_effort')}>
              {busy === 'best_effort' ? <Spinner label="" /> : <Rocket className="w-3.5 h-3.5" />}Accept closest path
            </button>
          )}
        </div>
      )}

      {catalog?.deploy_available && pc?.status === 'COMPLIANT_PATH_FOUND' && (
        <div className="rounded-xl border border-slate-800 bg-slate-950/40 p-3 space-y-2">
          <div className="flex items-center justify-between gap-2 flex-wrap">
            <span className="text-xs font-semibold text-slate-200 flex items-center gap-1.5"><Rocket className="w-3.5 h-3.5 text-indigo-400" />Deployment</span>
            {dep && <Pill className={dep.status === 'DEPLOYED' ? 'text-indigo-200 border-indigo-400/40 bg-indigo-500/15' : 'text-rose-300 border-rose-500/30 bg-rose-500/10'}>{dep.status === 'DEPLOYED' ? 'Verified by SR apply engine' : 'Not deployed: attempt failed'}</Pill>}
          </div>
          <p className="text-[11px] text-slate-400 leading-relaxed"><AlertTriangle className="w-3.5 h-3.5 text-amber-400 inline mr-1 -mt-0.5" />
            Uses the existing <span className="font-mono">/sr-policy/apply</span> engine. It sets the next hop on the headend with <span className="font-mono">ip route replace</span> and checks it with <span className="font-mono">ip route get</span>; it does not program an SR label stack. Status shows deployed only if that engine reports verified forwarding.
          </p>
          {dep && (
            <div className="text-[11px] font-mono text-slate-300 space-y-0.5">
              <div>Attempted {formatTime(dep.attempted_at)} · engine status {dep.engine_status || 'n/a'}</div>
              {dep.verification && <div className="text-emerald-300">{dep.verification}</div>}
              {dep.error && <div className="text-rose-300">{dep.error}</div>}
            </div>
          )}
          {confirmDeploy ? (
            <span className="inline-flex items-center gap-2 text-[11px] text-amber-200">
              Apply {pc.selected.path.join(' → ')} on {pc.selected.path[0]}?
              <button className={btn.danger} disabled={busy === 'deploy'} onClick={() => run('deploy')}>{busy === 'deploy' ? <Spinner label="" /> : 'Apply'}</button>
              <button className={btn.ghost} onClick={() => setConfirmDeploy(false)}>Cancel</button>
            </span>
          ) : (
            <button className={btn.secondary} onClick={() => setConfirmDeploy(true)}><Rocket className="w-3.5 h-3.5" />{dep ? 'Try again' : 'Apply to network'}</button>
          )}
        </div>
      )}
    </div>
  );
}
