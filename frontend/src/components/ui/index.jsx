import React from 'react';

// Shared building blocks for every console page. Keep page-specific
// styling out of here; these define the common look.

export function cx(...c) {
  return c.filter(Boolean).join(' ');
}

const TONE_TO_BADGE = {
  neutral: 'badge-neutral',
  brand: 'badge-brand',
  success: 'badge-success',
  warning: 'badge-warning',
  danger: 'badge-danger',
  info: 'badge-info',
};

export function Badge({ tone = 'neutral', dot = false, pulse = false, className, children, ...rest }) {
  return (
    <span className={cx(TONE_TO_BADGE[tone] || TONE_TO_BADGE.neutral, className)} {...rest}>
      {dot && <span className={cx('dot bg-current', pulse && 'animate-pulse')} />}
      {children}
    </span>
  );
}

/**
 * Page title block. Every page starts with one of these.
 *   eyebrow  short context label (section name)
 *   badges   status pills shown beside the eyebrow
 *   actions  buttons / summary stats aligned right
 */
export function PageHeader({ icon: Icon, eyebrow, title, description, badges, actions, className }) {
  return (
    <header className={cx('flex flex-col lg:flex-row lg:items-end justify-between gap-4 pb-6 border-b border-line', className)}>
      <div className="min-w-0">
        {(eyebrow || badges) && (
          <div className="flex items-center flex-wrap gap-2 mb-2">
            {eyebrow && <span className="eyebrow text-brand-300">{eyebrow}</span>}
            {badges}
          </div>
        )}
        <h1 className="text-2xl font-semibold text-slate-50 flex items-center gap-2.5">
          {Icon && <Icon className="w-6 h-6 text-slate-400" strokeWidth={1.75} />}
          {title}
        </h1>
        {description && <p className="mt-1.5 text-sm text-slate-400 max-w-3xl leading-relaxed">{description}</p>}
      </div>
      {actions && <div className="flex items-center flex-wrap gap-2 shrink-0">{actions}</div>}
    </header>
  );
}

export function Card({ title, icon: Icon, actions, className, bodyClassName, children, padded = true }) {
  return (
    <section className={cx('card', className)}>
      {(title || actions) && (
        <div className="card-header">
          <h2 className="card-title">
            {Icon && <Icon className="w-4 h-4 text-slate-400" strokeWidth={1.75} />}
            {title}
          </h2>
          {actions && <div className="flex items-center gap-2">{actions}</div>}
        </div>
      )}
      <div className={cx(padded && 'card-body', bodyClassName)}>{children}</div>
    </section>
  );
}

const STAT_TONE = {
  neutral: 'text-slate-50',
  brand: 'text-brand-200',
  success: 'text-emerald-300',
  warning: 'text-amber-300',
  danger: 'text-rose-300',
  info: 'text-sky-300',
};

export function StatCard({ label, value, unit, hint, icon: Icon, tone = 'neutral', trend, className }) {
  return (
    <div className={cx('card p-4 flex flex-col gap-3', className)}>
      <div className="flex items-center justify-between gap-2">
        <span className="eyebrow">{label}</span>
        {Icon && <Icon className="w-4 h-4 text-slate-500" strokeWidth={1.75} />}
      </div>
      <div className="flex items-baseline gap-1.5">
        <span className={cx('text-2xl font-semibold tabular-nums', STAT_TONE[tone])}>{value}</span>
        {unit && <span className="text-sm text-slate-400">{unit}</span>}
        {trend && <span className="ml-1 text-xs text-emerald-400">{trend}</span>}
      </div>
      {hint && <div className="text-xs text-slate-500 leading-snug">{hint}</div>}
    </div>
  );
}

/** Underline tab bar used for in-page sections. */
export function Tabs({ tabs, active, onChange, className }) {
  return (
    <div role="tablist" className={cx('flex items-center gap-1 border-b border-line overflow-x-auto no-scrollbar', className)}>
      {tabs.map((t) => {
        const Icon = t.icon;
        const isActive = active === t.id;
        return (
          <button
            key={t.id}
            role="tab"
            aria-selected={isActive}
            onClick={() => onChange(t.id)}
            className={cx(
              'relative flex items-center gap-2 px-3 h-10 text-sm whitespace-nowrap transition-colors',
              isActive ? 'text-slate-50 font-medium' : 'text-slate-400 hover:text-slate-200'
            )}
          >
            {Icon && <Icon className={cx('w-4 h-4', isActive ? 'text-brand-300' : 'text-slate-500')} strokeWidth={1.75} />}
            {t.label}
            {isActive && <span className="absolute left-2 right-2 -bottom-px h-0.5 rounded-full bg-brand-400" />}
          </button>
        );
      })}
    </div>
  );
}

export function EmptyState({ icon: Icon, title, children, action }) {
  return (
    <div className="flex flex-col items-center justify-center text-center py-12 px-6">
      {Icon && (
        <div className="w-10 h-10 rounded-full bg-surface-2 border border-line flex items-center justify-center mb-3">
          <Icon className="w-5 h-5 text-slate-500" strokeWidth={1.75} />
        </div>
      )}
      {title && <div className="text-sm font-medium text-slate-200">{title}</div>}
      {children && <div className="mt-1 text-sm text-slate-500 max-w-md">{children}</div>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

/** Compact label/value pair for the right side of a PageHeader. */
export function HeaderStat({ label, value, tone = 'neutral' }) {
  return (
    <div className="px-4 first:pl-0 border-l border-line first:border-l-0">
      <div className="eyebrow">{label}</div>
      <div className={cx('mt-0.5 text-lg font-semibold font-mono tabular-nums', STAT_TONE[tone])}>{value}</div>
    </div>
  );
}

export function HeaderStats({ children }) {
  return <div className="flex items-center">{children}</div>;
}

/** Segmented toggle (e.g. Live / Simulator). */
export function Segmented({ options, value, onChange }) {
  return (
    <div className="inline-flex p-0.5 rounded-lg bg-surface-2 border border-line">
      {options.map((o) => {
        const Icon = o.icon;
        const active = value === o.id;
        return (
          <button
            key={o.id}
            onClick={() => onChange(o.id)}
            className={cx(
              'h-7 px-3 rounded-md text-xs font-medium flex items-center gap-1.5 transition-colors',
              active ? 'bg-surface-3 text-white shadow-sm ring-1 ring-white/5' : 'text-slate-400 hover:text-slate-200'
            )}
          >
            {Icon && <Icon className="w-3.5 h-3.5" />}
            {o.label}
          </button>
        );
      })}
    </div>
  );
}
