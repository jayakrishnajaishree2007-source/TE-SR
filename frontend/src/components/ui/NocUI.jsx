import React from 'react';
import { AlertCircle, CheckCircle2, AlertTriangle, Info, Loader2 } from 'lucide-react';

export const cx = (...classes) => classes.filter(Boolean).join(' ');

export const CONGESTION_STYLES = {
  LOW: {
    label: 'LOW',
    badge: 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30',
    dot: 'bg-emerald-400',
    text: 'text-emerald-400',
    bar: 'bg-emerald-500',
  },
  MEDIUM: {
    label: 'MEDIUM',
    badge: 'bg-amber-500/10 text-amber-400 border-amber-500/30',
    dot: 'bg-amber-400',
    text: 'text-amber-400',
    bar: 'bg-amber-500',
  },
  HIGH: {
    label: 'HIGH',
    badge: 'bg-rose-500/10 text-rose-400 border-rose-500/30',
    dot: 'bg-rose-400',
    text: 'text-rose-400',
    bar: 'bg-rose-500',
  },
};

export function CongestionBadge({ level = 'LOW', className }) {
  const key = String(level || 'LOW').toUpperCase();
  const style = CONGESTION_STYLES[key] || CONGESTION_STYLES.LOW;
  return (
    <span
      className={cx(
        'inline-flex items-center gap-1.5 px-2 py-0.5 rounded border text-[11px] font-mono font-semibold tracking-wide',
        style.badge,
        className
      )}
    >
      <span className={cx('w-1.5 h-1.5 rounded-full', style.dot)} />
      {style.label}
    </span>
  );
}

export function StatusPill({ status = 'UNKNOWN', variant = 'neutral', className }) {
  const variants = {
    success: 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30',
    warning: 'bg-amber-500/10 text-amber-400 border-amber-500/30',
    danger: 'bg-rose-500/10 text-rose-400 border-rose-500/30',
    info: 'bg-sky-500/10 text-sky-400 border-sky-500/30',
    neutral: 'bg-slate-800/80 text-slate-300 border-slate-700',
  };
  return (
    <span
      className={cx(
        'inline-flex items-center gap-1.5 px-2 py-0.5 rounded border text-[11px] font-mono font-medium',
        variants[variant] || variants.neutral,
        className
      )}
    >
      {status}
    </span>
  );
}

export function PageHeader({ category, title, subtitle, status, actions }) {
  return (
    <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-800 pb-4">
      <div className="space-y-1">
        {(category || status) && (
          <div className="flex items-center gap-2 flex-wrap">
            {category && (
              <span className="px-2 py-0.5 rounded text-[10px] font-mono font-semibold uppercase tracking-wider bg-slate-800 text-sky-400 border border-slate-700">
                {category}
              </span>
            )}
            {status}
          </div>
        )}
        <h1 className="text-xl font-semibold text-slate-100 tracking-tight">{title}</h1>
        {subtitle && <p className="text-xs text-slate-400 max-w-3xl">{subtitle}</p>}
      </div>
      {actions && <div className="flex items-center gap-2 flex-wrap">{actions}</div>}
    </div>
  );
}

export function Panel({ title, subtitle, icon: Icon, actions, children, className, noPadding = false }) {
  return (
    <section className={cx('rounded-lg bg-slate-900/90 border border-slate-800 overflow-hidden', className)}>
      {(title || actions) && (
        <header className="flex items-center justify-between gap-3 px-4 py-3 border-b border-slate-800 bg-slate-950/50">
          <div className="min-w-0">
            <h2 className="text-xs font-semibold text-slate-200 uppercase tracking-wider flex items-center gap-2">
              {Icon && <Icon className="w-4 h-4 text-sky-400 flex-shrink-0" />}
              <span className="truncate">{title}</span>
            </h2>
            {subtitle && <p className="text-[11px] text-slate-400 mt-0.5 truncate">{subtitle}</p>}
          </div>
          {actions && <div className="flex items-center gap-2 flex-shrink-0">{actions}</div>}
        </header>
      )}
      <div className={noPadding ? '' : 'p-4'}>{children}</div>
    </section>
  );
}

export function MetricCard({ label, value, unit, subtext, icon: Icon, status = 'neutral', className }) {
  const iconColors = {
    success: 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20',
    warning: 'bg-amber-500/10 text-amber-400 border-amber-500/20',
    danger: 'bg-rose-500/10 text-rose-400 border-rose-500/20',
    info: 'bg-sky-500/10 text-sky-400 border-sky-500/20',
    neutral: 'bg-slate-800 text-slate-300 border-slate-700',
  };
  const valueColors = {
    success: 'text-emerald-400',
    warning: 'text-amber-400',
    danger: 'text-rose-400',
    info: 'text-sky-400',
    neutral: 'text-slate-100',
  };

  return (
    <div className={cx('rounded-lg bg-slate-900/90 border border-slate-800 p-4', className)}>
      <div className="flex items-center justify-between gap-2">
        <span className="text-[11px] font-medium text-slate-400 uppercase tracking-wider">{label}</span>
        {Icon && (
          <div className={cx('p-1.5 rounded border', iconColors[status] || iconColors.neutral)}>
            <Icon className="w-3.5 h-3.5" />
          </div>
        )}
      </div>
      <div className="mt-2 flex items-baseline gap-1.5">
        <span className={cx('text-xl font-semibold font-mono tabular-nums', valueColors[status] || valueColors.neutral)}>
          {value}
        </span>
        {unit && <span className="text-xs font-mono text-slate-400">{unit}</span>}
      </div>
      {subtext && <p className="text-[11px] text-slate-500 mt-1 truncate">{subtext}</p>}
    </div>
  );
}

export function ErrorBanner({ message, onRetry }) {
  if (!message) return null;
  return (
    <div className="flex items-start gap-2.5 p-3 rounded-lg bg-rose-950/40 border border-rose-800/60 text-xs text-rose-200">
      <AlertCircle className="w-4 h-4 text-rose-400 flex-shrink-0 mt-0.5" />
      <span className="flex-1">{message}</span>
      {onRetry && (
        <button
          onClick={onRetry}
          className="px-2 py-0.5 rounded bg-rose-900/60 hover:bg-rose-800 text-rose-100 font-medium text-[11px] transition"
        >
          Retry
        </button>
      )}
    </div>
  );
}

export function EmptyState({ icon: Icon = Info, title, description, action }) {
  return (
    <div className="flex flex-col items-center justify-center text-center py-10 px-4">
      <Icon className="w-8 h-8 text-slate-600 mb-2.5" />
      <p className="text-sm font-medium text-slate-300">{title}</p>
      {description && <p className="text-xs text-slate-500 mt-1 max-w-md">{description}</p>}
      {action && <div className="mt-3">{action}</div>}
    </div>
  );
}

export function LoadingState({ label = 'Loading data...' }) {
  return (
    <div className="flex items-center justify-center gap-2 py-8 text-xs text-slate-400">
      <Loader2 className="w-4 h-4 animate-spin text-sky-400" />
      <span>{label}</span>
    </div>
  );
}
