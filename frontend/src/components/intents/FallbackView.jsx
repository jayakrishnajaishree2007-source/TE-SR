import React, { useCallback, useEffect, useState } from 'react';
import { ShieldCheck, ArrowDown, ArrowUp, Plus, Trash2, Save, CheckCircle2, Pin, PlayCircle, AlertTriangle, Timer } from 'lucide-react';
import { intentApi } from '../../services/intentApi';
import { Spinner, ErrorNote, btn, cx, Pill, Panel, inputCls, formatTime } from './ui';

// Per-intent fallback order ("ladder"). Packets never wait for a person: when a live flow's intent can't be
// met the controller walks down this approved order by itself, marks the intent DEGRADED, alerts, and climbs
// back up when a better step works again. Only a *new* intent asks the administrator, with a timeout.

const KINDS = [
  ['relax', 'Relaxed limits'],
  ['best_effort', 'Closest path (best effort)'],
  ['igp', 'Plain IS-IS (withdraw policy)'],
];
const LIMITS = [
  ['max_latency_ms', 'Max latency', 'ms'],
  ['min_bandwidth_mbps', 'Min bandwidth', 'Mbps'],
  ['max_jitter_ms', 'Max jitter', 'ms'],
  ['max_packet_loss_pct', 'Max loss', '%'],
  ['max_utilization_pct', 'Max utilisation', '%'],
];

function Countdown({ deadline }) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => { const t = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(t); }, []);
  const left = Math.max(0, Math.round((new Date(deadline).getTime() - now) / 1000));
  return <span className="font-mono">{Math.floor(left / 60)}:{String(left % 60).padStart(2, '0')}</span>;
}

function StepEditor({ step, index, count, onChange, onMove, onRemove }) {
  if (step.kind === 'primary') {
    return (
      <div className="flex items-center gap-2 text-[11px] text-slate-300">
        <span className="w-5 text-slate-500 font-mono">1.</span>
        <span className="font-semibold">{step.label}</span>
        <span className="text-slate-500">(the intent as requested, always first)</span>
      </div>
    );
  }
  const cons = step.constraints || {};
  return (
    <div className="rounded-lg border border-slate-800 bg-slate-950/50 p-2 space-y-2">
      <div className="flex items-center gap-2">
        <span className="w-5 text-slate-500 font-mono text-[11px]">{index + 1}.</span>
        <select className={cx(inputCls, 'w-56')} value={step.kind}
                onChange={(e) => onChange({ kind: e.target.value, label: '', constraints: e.target.value === 'relax' ? cons : undefined })}>
          {KINDS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}
        </select>
        <input className={inputCls} placeholder="Label (optional)" value={step.label || ''} maxLength={120}
               onChange={(e) => onChange({ ...step, label: e.target.value })} />
        <button className={btn.ghost} disabled={index <= 1} onClick={() => onMove(-1)} aria-label="Move up"><ArrowUp className="w-3.5 h-3.5" /></button>
        <button className={btn.ghost} disabled={index >= count - 1} onClick={() => onMove(1)} aria-label="Move down"><ArrowDown className="w-3.5 h-3.5" /></button>
        <button className={btn.ghost} onClick={onRemove} aria-label="Remove step"><Trash2 className="w-3.5 h-3.5 text-rose-400" /></button>
      </div>
      {step.kind === 'relax' && (
        <div className="flex flex-wrap gap-2 pl-7">
          {LIMITS.map(([key, label, unit]) => (
            <label key={key} className="flex items-center gap-1 text-[10px] text-slate-400">
              {label}
              <input type="number" min="0" step="any" className={cx(inputCls, 'w-20 py-1')} value={cons[key] ?? ''}
                     placeholder="—"
                     onChange={(e) => {
                       const next = { ...cons };
                       if (e.target.value === '') delete next[key]; else next[key] = Number(e.target.value);
                       onChange({ ...step, label: '', constraints: next });
                     }} />
              {unit}
            </label>
          ))}
        </div>
      )}
    </div>
  );
}

export default function FallbackView({ intent, onUpdated }) {
  const [fb, setFb] = useState(null);
  const [steps, setSteps] = useState([]);
  const [timeout, setTimeoutS] = useState(300);
  const [safeDefault, setSafeDefault] = useState('fallback');
  const [checks, setChecks] = useState(1);
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState(null);

  const adopt = (data) => {
    setFb(data);
    setSteps(data.steps);
    setTimeoutS(data.decision_timeout_s);
    setSafeDefault(data.safe_default);
    setChecks(data.recovery_checks);
  };
  const load = useCallback(async () => {
    try { adopt(await intentApi.fallback(intent.id)); setError(null); } catch (err) { setError(err.message); }
  }, [intent.id]);
  useEffect(() => { load(); }, [load, intent.updated_at]);

  const act = async (kind, fn) => {
    setBusy(kind);
    setError(null);
    try {
      const res = await fn();
      if (res?.steps) adopt(res); else if (res?.fallback) adopt(res.fallback);
      const rec = await intentApi.get(intent.id);
      onUpdated?.(rec);
      if (!res?.steps && !res?.fallback) await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(null);
    }
  };
  const save = (approve) => act(approve ? 'approve' : 'save', () => intentApi.setFallback(intent.id, {
    steps: steps.map(({ kind, label, constraints }) => ({ kind, label, constraints })), approve,
    decision_timeout_s: Number(timeout), safe_default: safeDefault, recovery_checks: Number(checks),
  }));

  if (!fb) return error ? <ErrorNote error={error} onRetry={load} /> : <Spinner label="Loading fallback order…" />;

  const st = fb.state || {};
  const pending = fb.pending?.status === 'OPEN' ? fb.pending : null;
  const evalByIndex = Object.fromEntries((fb.evaluation || []).map(e => [e.index, e]));
  const inForce = fb.in_force.steps;
  const activeStep = fb.live ? (st.active_step ?? 0) : null;
  const setStep = (i, s) => setSteps(steps.map((x, j) => (j === i ? s : x)));
  const move = (i, d) => { const n = [...steps]; [n[i], n[i + d]] = [n[i + d], n[i]]; setSteps(n); };

  return (
    <div className="space-y-4">
      <ErrorNote error={error} />

      {pending && (
        <div className="rounded-xl border border-amber-500/40 bg-amber-950/20 p-3 space-y-2">
          <div className="flex items-center gap-2 text-xs font-semibold text-amber-200">
            <AlertTriangle className="w-4 h-4" />Decision needed: {pending.question}
          </div>
          <p className="text-[11px] text-amber-100/80">
            Nothing is blocked: this flow follows IS-IS until you answer. If nobody answers within <Countdown deadline={pending.deadline} />,
            {pending.safe_default === 'fallback' ? ' the first achievable step of the approved order is applied.' : ' it stays on IS-IS.'}
          </p>
          <div className="flex flex-wrap gap-2">
            {pending.options.filter(o => o.achievable && o.kind !== 'igp').map(o => (
              <button key={o.index} className={btn.secondary} disabled={!!busy}
                      onClick={() => act(`d${o.index}`, () => intentApi.answerDecision(intent.id, o.index))}>
                {busy === `d${o.index}` ? <Spinner label="" /> : null}Use step {o.index + 1}: {o.label}
              </button>
            ))}
            <button className={btn.ghost} disabled={!!busy} onClick={() => act('dnone', () => intentApi.answerDecision(intent.id, null))}>Keep on IS-IS</button>
          </div>
        </div>
      )}

      <Panel title="Fallback order in force" icon={ShieldCheck}
             actions={fb.live && st.pinned != null && (
               <button className={btn.secondary} disabled={!!busy} onClick={() => act('resume', () => intentApi.overrideFallback(intent.id, null))}>
                 <PlayCircle className="w-3.5 h-3.5" />Resume automatic
               </button>)}>
        <p className="text-[11px] text-slate-400 mb-2">
          {fb.in_force.implicit
            ? 'No approved order yet, so live flows use the default: the intent as requested, then the closest path.'
            : `Approved by ${fb.approved_by} on ${formatTime(fb.approved_at)}.`}
          {' '}When a live flow can't meet its intent the controller moves down this list on its own and alerts you; it moves back up when a better step works again.
        </p>
        <ol className="space-y-1">
          {inForce.map((s, i) => {
            const ev = evalByIndex[i];
            const active = activeStep === i;
            return (
              <li key={i} className={cx('flex items-center gap-2 rounded-lg px-2 py-1.5 text-[11px] border',
                active ? (i === 0 ? 'border-emerald-500/40 bg-emerald-950/20' : 'border-amber-500/40 bg-amber-950/20') : 'border-transparent')}>
                <span className="w-5 font-mono text-slate-500">{i + 1}.</span>
                <span className="text-slate-200 flex-1">{s.label}</span>
                {ev && <Pill className={ev.achievable ? 'text-emerald-300 border-emerald-500/30' : 'text-slate-500 border-slate-700'}>
                  {ev.achievable ? (ev.path?.length ? ev.path.join(' → ') : 'achievable') : 'not achievable now'}</Pill>}
                {active && <Pill className={i === 0 ? 'text-emerald-200 border-emerald-500/40' : 'text-amber-200 border-amber-500/40'}>
                  {i === 0 ? 'In use' : 'In use (DEGRADED)'}</Pill>}
                {active && st.pinned === i && <Pill className="text-indigo-200 border-indigo-500/40"><Pin className="w-3 h-3 inline" /> pinned by {st.pinned_by}</Pill>}
                {fb.live && !active && ev?.achievable && (
                  <button className={btn.ghost} disabled={!!busy} title="Override: pin this step (automatic moves pause)"
                          onClick={() => act(`o${i}`, () => intentApi.overrideFallback(intent.id, i))}>
                    {busy === `o${i}` ? <Spinner label="" /> : <Pin className="w-3.5 h-3.5" />}Use
                  </button>
                )}
              </li>
            );
          })}
          {fb.live && st.on_igp && activeStep >= inForce.length && (
            <li className="rounded-lg px-2 py-1.5 text-[11px] border border-rose-500/40 bg-rose-950/20 text-rose-200">
              Emergency: every path was broken, so the policy was withdrawn and IS-IS carries the traffic.
            </li>
          )}
        </ol>
        {fb.hold_down_active && (
          <p className="mt-2 text-[11px] text-amber-300 flex items-center gap-1"><Timer className="w-3.5 h-3.5" />
            Flap dampening active: voluntary moves are paused for a few minutes (broken paths still move).</p>
        )}
        {!fb.evaluation?.length && <p className="mt-2 text-[11px] text-slate-500">Compute the SR path to see which steps are achievable now.</p>}
      </Panel>

      <Panel title={fb.is_suggestion ? 'Edit and approve a fallback order (suggested)' : (fb.approved ? 'Edit the approved order' : 'Draft order (not in force until approved)')} icon={CheckCircle2}>
        <div className="space-y-2">
          {steps.map((s, i) => (
            <StepEditor key={i} step={s} index={i} count={steps.length} onChange={(n) => setStep(i, n)}
                        onMove={(d) => move(i, d)} onRemove={() => setSteps(steps.filter((_, j) => j !== i))} />
          ))}
          <button className={btn.ghost} disabled={steps.length >= 6}
                  onClick={() => setSteps([...steps.filter(s => s.kind !== 'igp'), { kind: 'relax', constraints: {} }, ...steps.filter(s => s.kind === 'igp')])}>
            <Plus className="w-3.5 h-3.5" />Add step
          </button>
        </div>
        <div className="mt-3 grid sm:grid-cols-3 gap-2 text-[11px] text-slate-400">
          <label className="space-y-1">New intent: wait for an answer (seconds)
            <input type="number" min="10" max="86400" className={inputCls} value={timeout} onChange={(e) => setTimeoutS(e.target.value)} />
          </label>
          <label className="space-y-1">If nobody answers
            <select className={inputCls} value={safeDefault} onChange={(e) => setSafeDefault(e.target.value)}>
              <option value="fallback">Apply the first achievable step</option>
              <option value="igp">Keep the flow on IS-IS</option>
            </select>
          </label>
          <label className="space-y-1">Confirmations before moving back up
            <input type="number" min="1" max="10" className={inputCls} value={checks} onChange={(e) => setChecks(e.target.value)} />
          </label>
        </div>
        <div className="mt-3 flex gap-2">
          <button className={btn.primary} disabled={!!busy} onClick={() => save(true)}>
            {busy === 'approve' ? <Spinner label="" /> : <CheckCircle2 className="w-3.5 h-3.5" />}Approve this order
          </button>
          <button className={btn.secondary} disabled={!!busy} onClick={() => save(false)}>
            {busy === 'save' ? <Spinner label="" /> : <Save className="w-3.5 h-3.5" />}Save as draft
          </button>
        </div>
      </Panel>
    </div>
  );
}
