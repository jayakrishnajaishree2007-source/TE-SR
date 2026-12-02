import React from 'react';
import { AlertOctagon, AlertTriangle, Info, Loader2, CheckCircle2, XCircle } from 'lucide-react';

const cx = (...c) => c.filter(Boolean).join(' ');
export { cx };

export const STATUS_META = {
  INVALID: { label: 'Invalid', cls: 'bg-rose-500/10 text-rose-300 border-rose-500/30' },
  NEEDS_REVIEW: { label: 'Needs review', cls: 'bg-amber-500/10 text-amber-300 border-amber-500/30' },
  VALIDATED: { label: 'Validated', cls: 'bg-emerald-500/10 text-emerald-300 border-emerald-500/30' },
  PATH_COMPUTED: { label: 'Path computed', cls: 'bg-cyan-500/10 text-cyan-300 border-cyan-500/30' },
  DEPLOY_FAILED: { label: 'Deploy failed', cls: 'bg-rose-500/10 text-rose-300 border-rose-500/30' },
  DEPLOYED: { label: 'Deployed', cls: 'bg-indigo-500/15 text-indigo-200 border-indigo-400/40' },
  DEGRADED: { label: 'Degraded', cls: 'bg-rose-500/10 text-rose-300 border-rose-500/30' },
  WITHDRAWN: { label: 'Withdrawn', cls: 'bg-slate-700/40 text-slate-300 border-slate-600/60' },
};

export const VALIDATION_META = {
  VALID: { label: 'Valid', cls: 'text-emerald-300 bg-emerald-500/10 border-emerald-500/30' },
  VALID_WITH_WARNINGS: { label: 'Valid · warnings', cls: 'text-amber-300 bg-amber-500/10 border-amber-500/30' },
  INVALID: { label: 'Invalid', cls: 'text-rose-300 bg-rose-500/10 border-rose-500/30' },
};

export const FEASIBILITY_META = {
  FEASIBLE: { label: 'Feasible', cls: 'text-emerald-300 bg-emerald-500/10 border-emerald-500/30' },
  AT_RISK: { label: 'At risk', cls: 'text-amber-300 bg-amber-500/10 border-amber-500/30' },
  INFEASIBLE: { label: 'Infeasible', cls: 'text-rose-300 bg-rose-500/10 border-rose-500/30' },
  NOT_ASSESSED: { label: 'Not assessed', cls: 'text-slate-400 bg-slate-800/60 border-slate-700' },
};

export const PRIORITY_META = {
  CRITICAL: 'text-rose-200 bg-rose-600/20 border-rose-500/40',
  HIGH: 'text-orange-200 bg-orange-500/15 border-orange-500/35',
  MEDIUM: 'text-sky-200 bg-sky-500/10 border-sky-500/30',
  LOW: 'text-slate-300 bg-slate-700/40 border-slate-600/60',
};

export function Pill({ className, children, title }) {
  return (
    <span title={title} className={cx('inline-flex items-center gap-1 px-2 py-0.5 rounded-md border text-[10px] font-semibold tracking-wide whitespace-nowrap', className)}>
      {children}
    </span>
  );
}

export const StatusBadge = ({ status }) => {
  const m = STATUS_META[status] || { label: status, cls: 'text-slate-300 border-slate-700' };
  return <Pill className={m.cls}>{m.label}</Pill>;
};
export const ValidationBadge = ({ status }) => {
  const m = VALIDATION_META[status] || { label: status, cls: 'text-slate-300 border-slate-700' };
  return <Pill className={m.cls}>{m.label}</Pill>;
};
export const FeasibilityBadge = ({ value }) => {
  const m = FEASIBILITY_META[value] || { label: value, cls: 'text-slate-300 border-slate-700' };
  return <Pill className={m.cls}>{m.label}</Pill>;
};
export const PriorityBadge = ({ level }) => (
  <Pill className={PRIORITY_META[level] || PRIORITY_META.LOW}>{level}</Pill>
);

export function SeverityIcon({ severity, className = 'w-3.5 h-3.5' }) {
  if (severity === 'ERROR') return <AlertOctagon className={cx(className, 'text-rose-400')} />;
  if (severity === 'WARNING') return <AlertTriangle className={cx(className, 'text-amber-400')} />;
  return <Info className={cx(className, 'text-sky-400')} />;
}

export function CheckIcon({ passed }) {
  return passed
    ? <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 flex-shrink-0" />
    : <XCircle className="w-3.5 h-3.5 text-rose-400 flex-shrink-0" />;
}

export function Panel({ title, icon: Icon, actions, children, className }) {
  return (
    <section className={cx('rounded-2xl bg-slate-900/60 border border-slate-800 overflow-hidden', className)}>
      {(title || actions) && (
        <header className="flex items-center justify-between gap-2 px-4 py-3 border-b border-slate-800 bg-slate-950/40">
          <h2 className="text-xs font-bold text-slate-200 uppercase tracking-wider flex items-center gap-2 font-['Outfit',sans-serif]">
            {Icon && <Icon className="w-4 h-4 text-indigo-400" />}
            {title}
          </h2>
          {actions}
        </header>
      )}
      <div className="p-4">{children}</div>
    </section>
  );
}

export function Spinner({ label }) {
  return (
    <span className="inline-flex items-center gap-2 text-xs text-slate-400">
      <Loader2 className="w-3.5 h-3.5 animate-spin text-indigo-400" />
      {label}
    </span>
  );
}

export function ErrorNote({ error, onRetry }) {
  if (!error) return null;
  return (
    <div className="flex items-start gap-2 p-3 rounded-xl bg-rose-950/40 border border-rose-800/50 text-xs text-rose-200">
      <AlertOctagon className="w-4 h-4 flex-shrink-0 mt-0.5 text-rose-400" />
      <span className="flex-1">{error}</span>
      {onRetry && (
        <button onClick={onRetry} className="text-rose-300 underline underline-offset-2 hover:text-rose-100">Retry</button>
      )}
    </div>
  );
}

export function EmptyState({ icon: Icon, title, children }) {
  return (
    <div className="flex flex-col items-center justify-center text-center py-10 px-4 text-slate-400">
      {Icon && <Icon className="w-8 h-8 text-slate-600 mb-2" />}
      <p className="text-sm font-semibold text-slate-300">{title}</p>
      {children && <p className="text-xs mt-1 max-w-sm">{children}</p>}
    </div>
  );
}

export function Field({ label, children, hint }) {
  return (
    <div className="space-y-0.5">
      <dt className="text-[10px] uppercase tracking-wider text-slate-500 font-semibold">{label}</dt>
      <dd className="text-xs text-slate-200 font-mono">{children ?? <span className="text-slate-600">—</span>}</dd>
      {hint && <p className="text-[10px] text-slate-500">{hint}</p>}
    </div>
  );
}

export const btn = {
  primary: 'inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:bg-slate-800 disabled:text-slate-500 text-white text-xs font-semibold transition',
  secondary: 'inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-slate-800/80 hover:bg-slate-700 disabled:opacity-50 border border-slate-700 text-slate-200 text-xs font-semibold transition',
  ghost: 'inline-flex items-center gap-1 px-2 py-1 rounded-lg hover:bg-slate-800 text-slate-400 hover:text-slate-100 text-xs transition disabled:opacity-40',
  danger: 'inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-rose-600/90 hover:bg-rose-500 text-white text-xs font-semibold transition disabled:opacity-50',
};

export const inputCls = 'w-full bg-slate-950/70 border border-slate-700/80 rounded-xl px-3 py-2 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-indigo-500 transition';

export function formatTime(iso) {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString([], { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
}

export const CONSTRAINT_LABELS = {
  max_latency_ms: { label: 'Max latency', op: '≤', unit: 'ms' },
  min_bandwidth_mbps: { label: 'Min bandwidth', op: '≥', unit: 'Mbps' },
  max_jitter_ms: { label: 'Max jitter', op: '≤', unit: 'ms' },
  max_packet_loss_pct: { label: 'Max packet loss', op: '≤', unit: '%' },
  max_utilization_pct: { label: 'Max link utilisation', op: '≤', unit: '%' },
};

export const humanize = (s) => (s || '').replace(/_/g, ' ').toLowerCase().replace(/^\w/, c => c.toUpperCase());
