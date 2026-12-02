import React from 'react';
import { ListChecks, ShieldCheck, AlertTriangle, AlertOctagon, FileJson, Gauge, Rocket } from 'lucide-react';
import { cx, PRIORITY_META } from './ui';

function Stat({ icon: Icon, label, value, sub, tone = 'text-slate-100', active, onClick }) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={!onClick}
      className={cx(
        'text-left rounded-2xl bg-slate-900/60 border p-3.5 transition',
        active ? 'border-indigo-500/60 bg-indigo-950/30' : 'border-slate-800',
        onClick && 'hover:border-slate-600 cursor-pointer'
      )}
    >
      <div className="flex items-center justify-between">
        <span className="text-[10px] uppercase tracking-wider text-slate-400 font-semibold">{label}</span>
        <Icon className="w-4 h-4 text-slate-500" />
      </div>
      <div className={cx('text-2xl font-black font-mono mt-1', tone)}>{value}</div>
      {sub && <div className="text-[10px] text-slate-500 mt-0.5">{sub}</div>}
    </button>
  );
}

export default function IntentStats({ stats, loading, statusFilter, onFilterStatus }) {
  const s = stats || {};
  const by = s.by_status || {};
  const ready = (by.VALIDATED || 0) + (by.PATH_COMPUTED || 0) + (by.DEPLOYED || 0);
  const v = (n) => (loading && !stats ? '…' : n ?? 0);
  const toggle = (st) => onFilterStatus && (() => onFilterStatus(statusFilter === st ? '' : st));
  const prio = s.by_priority || {};
  const prioTotal = Object.values(prio).reduce((a, b) => a + b, 0);

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 md:grid-cols-4 xl:grid-cols-7 gap-3">
        <Stat icon={ListChecks} label="Intents" value={v(s.total_intents)} sub={`${v(s.submissions)} submission(s)`}
              active={!statusFilter} onClick={onFilterStatus && (() => onFilterStatus(''))} />
        <Stat icon={ShieldCheck} label="Ready" value={v(ready)} tone="text-emerald-300" sub="validated, computed or deployed"
              active={statusFilter === 'VALIDATED'} onClick={toggle('VALIDATED')} />
        <Stat icon={AlertTriangle} label="Needs review" value={v(by.NEEDS_REVIEW)} tone="text-amber-300" sub="warnings to confirm"
              active={statusFilter === 'NEEDS_REVIEW'} onClick={toggle('NEEDS_REVIEW')} />
        <Stat icon={AlertOctagon} label="Invalid" value={v(by.INVALID)} tone="text-rose-300" sub="errors block the policy"
              active={statusFilter === 'INVALID'} onClick={toggle('INVALID')} />
        <Stat icon={FileJson} label="Policies" value={v(s.policies)} tone="text-cyan-300" sub={`${v(s.policy_versions)} version(s)`} />
        <Stat icon={Gauge} label="Avg confidence"
              value={s.average_confidence != null ? `${Math.round(s.average_confidence * 100)}%` : '—'}
              tone="text-indigo-300"
              sub={s.confidence_samples ? `evidence share, ${s.confidence_samples} intent(s)` : 'no evidence-based scores yet'} />
        <Stat icon={Rocket} label="Deployed" value={v(by.DEPLOYED)} tone="text-indigo-200"
              sub={by.DEPLOY_FAILED ? `${by.DEPLOY_FAILED} failed attempt(s)` : 'verified by SR apply engine'}
              active={statusFilter === 'DEPLOYED'} onClick={toggle('DEPLOYED')} />
      </div>
      {prioTotal > 0 && (
        <div className="flex items-center gap-3 text-[10px] text-slate-400">
          <span className="uppercase tracking-wider font-semibold">Priority mix</span>
          <div className="flex-1 flex h-2 rounded-full overflow-hidden bg-slate-800">
            {['CRITICAL', 'HIGH', 'MEDIUM', 'LOW'].map(l => prio[l] ? (
              <div key={l} title={`${l}: ${prio[l]}`} style={{ width: `${(prio[l] / prioTotal) * 100}%` }}
                   className={cx('h-full border-r border-slate-950', PRIORITY_META[l].split(' ').find(c => c.startsWith('bg-')))} />
            ) : null)}
          </div>
          {['CRITICAL', 'HIGH', 'MEDIUM', 'LOW'].map(l => (
            <span key={l} className="font-mono">{l[0]}{l.slice(1).toLowerCase()} {prio[l] || 0}</span>
          ))}
        </div>
      )}
    </div>
  );
}
