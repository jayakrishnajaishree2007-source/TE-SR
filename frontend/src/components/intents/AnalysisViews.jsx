import React from 'react';
import { ArrowRight, Ban, MapPin, Radio, Target, Scale, GitMerge, ShieldAlert } from 'lucide-react';
import {
  cx, Pill, PriorityBadge, ValidationBadge, FeasibilityBadge, SeverityIcon, CheckIcon, Field,
  CONSTRAINT_LABELS, humanize,
} from './ui';

const ROLE_STYLE = {
  source: 'bg-emerald-500/15 text-emerald-200 border-emerald-500/40',
  destination: 'bg-cyan-500/15 text-cyan-200 border-cyan-500/40',
  waypoint: 'bg-indigo-500/15 text-indigo-200 border-indigo-500/40',
  excluded: 'bg-rose-500/15 text-rose-200 border-rose-500/40 line-through',
  unassigned: 'bg-slate-700/40 text-slate-300 border-slate-600',
};

/** The request text with router mentions highlighted by role. */
export function HighlightedText({ text, routers = [] }) {
  const spans = [...routers].filter(r => r.end > r.start).sort((a, b) => a.start - b.start);
  if (!spans.length) return <p className="text-xs text-slate-200 leading-relaxed">{text}</p>;
  const out = [];
  let pos = 0;
  spans.forEach((r, i) => {
    if (r.start < pos) return;
    out.push(<span key={`t${i}`}>{text.slice(pos, r.start)}</span>);
    out.push(
      <mark key={`m${i}`} title={`${r.role}${r.cue ? ` (cue: ${r.cue})` : ''}${r.in_topology ? '' : ' — not in topology'}`}
            className={cx('px-1 rounded border font-mono', ROLE_STYLE[r.role], !r.in_topology && 'ring-1 ring-rose-500')}>
        {text.slice(r.start, r.end)}
      </mark>
    );
    pos = r.end;
  });
  out.push(<span key="tail">{text.slice(pos)}</span>);
  return <p className="text-xs text-slate-200 leading-relaxed">{out}</p>;
}

function RouterChip({ name, role, valid = true }) {
  if (!name) return <span className="text-rose-300 font-mono text-xs">missing</span>;
  return <Pill className={cx(ROLE_STYLE[role], !valid && 'ring-1 ring-rose-500')}>{name}{!valid && ' ✕'}</Pill>;
}

export function EntitiesView({ analysis }) {
  const e = analysis.entities;
  const valid = (name) => !name || e.routers.some(r => r.router === name && r.in_topology);
  return (
    <div className="space-y-4">
      <div className="rounded-xl bg-slate-950/60 border border-slate-800 p-3">
        <HighlightedText text={analysis.text} routers={e.routers} />
        <div className="flex flex-wrap gap-2 mt-2 text-[10px] text-slate-500">
          {Object.keys(ROLE_STYLE).map(r => <span key={r} className="flex items-center gap-1"><span className={cx('w-2 h-2 rounded-sm border', ROLE_STYLE[r])} />{r}</span>)}
        </div>
      </div>

      <div className="flex items-center gap-2 flex-wrap">
        <RouterChip name={e.source} role="source" valid={valid(e.source)} />
        {e.waypoints.map(w => (
          <React.Fragment key={w}><ArrowRight className="w-3 h-3 text-slate-500" /><RouterChip name={w} role="waypoint" valid={valid(w)} /></React.Fragment>
        ))}
        <ArrowRight className="w-3 h-3 text-slate-500" />
        <RouterChip name={e.destination} role="destination" valid={valid(e.destination)} />
        {e.excluded.length > 0 && (
          <span className="flex items-center gap-1 ml-2 text-[10px] text-slate-400">
            <Ban className="w-3 h-3 text-rose-400" /> avoid {e.excluded.map(x => <RouterChip key={x} name={x} role="excluded" valid={valid(x)} />)}
          </span>
        )}
        {e.role_inferred && <Pill className="text-amber-300 border-amber-500/30 bg-amber-500/10">direction inferred from word order</Pill>}
      </div>

      <dl className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <Field label="Source">{e.source}</Field>
        <Field label="Destination">{e.destination}</Field>
        <Field label="Application">{e.application?.label}</Field>
        <Field label="Traffic class">{e.application ? humanize(e.application.traffic_class) : null}</Field>
      </dl>
      {e.applications.length > 1 && (
        <p className="text-[11px] text-slate-400">Also mentioned: {e.applications.slice(1).map(a => a.label).join(', ')} (the first one is used).</p>
      )}
    </div>
  );
}

export function ConstraintsView({ analysis }) {
  const n = analysis.normalized_constraints || {};
  const cons = analysis.constraints || [];
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 md:grid-cols-5 gap-2">
        {Object.entries(CONSTRAINT_LABELS).map(([key, meta]) => (
          <div key={key} className={cx('rounded-xl border p-2.5', n[key] != null ? 'border-indigo-500/40 bg-indigo-950/30' : 'border-slate-800 bg-slate-950/40')}>
            <div className="text-[10px] uppercase tracking-wider text-slate-400 font-semibold">{meta.label}</div>
            <div className={cx('font-mono text-sm font-bold mt-0.5', n[key] != null ? 'text-indigo-200' : 'text-slate-600')}>
              {n[key] != null ? `${meta.op} ${n[key]} ${meta.unit}` : 'not set'}
            </div>
          </div>
        ))}
      </div>
      {cons.length > 0 ? (
        <div className="overflow-x-auto">
          <table className="w-full text-[11px]">
            <thead className="text-slate-500 text-left">
              <tr className="border-b border-slate-800">
                <th className="py-1.5 pr-3 font-semibold">From the text</th>
                <th className="py-1.5 pr-3 font-semibold">Metric</th>
                <th className="py-1.5 pr-3 font-semibold">Rule</th>
                <th className="py-1.5 pr-3 font-semibold">Original</th>
                <th className="py-1.5 font-semibold">Notes</th>
              </tr>
            </thead>
            <tbody>
              {cons.map((c, i) => (
                <tr key={i} className="border-b border-slate-800/60 align-top">
                  <td className="py-1.5 pr-3 text-slate-300 italic">“{c.raw_text}”</td>
                  <td className="py-1.5 pr-3 text-slate-200">{humanize(c.metric)}</td>
                  <td className="py-1.5 pr-3 font-mono text-indigo-200 whitespace-nowrap">{c.direction === 'max' ? (c.strict ? '<' : '≤') : (c.strict ? '>' : '≥')} {c.value} {c.unit}</td>
                  <td className="py-1.5 pr-3 font-mono text-slate-400 whitespace-nowrap">{c.raw_value} {c.raw_unit || '(no unit)'}</td>
                  <td className="py-1.5 text-slate-400">{c.notes.join(' ') || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="text-xs text-slate-500">No numeric constraints in this request.</p>
      )}
    </div>
  );
}

const EVIDENCE_COLOR = { explicit: 'bg-indigo-400', constraint: 'bg-cyan-400', application: 'bg-slate-500', admin: 'bg-amber-400' };

export function ClassificationView({ analysis }) {
  const c = analysis.classification;
  const maxScore = Math.max(1, ...c.objectives.map(o => o.score));
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        <div className="rounded-xl border border-slate-800 bg-slate-950/40 p-3">
          <div className="text-[10px] uppercase tracking-wider text-slate-400 font-semibold flex items-center gap-1"><Target className="w-3 h-3" />Intent category</div>
          <div className="font-mono text-sm font-bold text-indigo-200 mt-1">{c.category}</div>
          <div className="text-[11px] text-slate-400">{c.category_name}</div>
          {c.secondary_categories?.length > 0 && <div className="text-[10px] text-slate-500 mt-1">Also: {c.secondary_categories.join(', ')}</div>}
        </div>
        <div className="rounded-xl border border-slate-800 bg-slate-950/40 p-3">
          <div className="text-[10px] uppercase tracking-wider text-slate-400 font-semibold flex items-center gap-1"><Scale className="w-3 h-3" />Confidence</div>
          {c.confidence != null ? (
            <>
              <div className="font-mono text-sm font-bold text-slate-100 mt-1">{Math.round(c.confidence * 100)}%</div>
              <div className="h-1.5 rounded-full bg-slate-800 mt-1 overflow-hidden"><div className="h-full bg-indigo-500" style={{ width: `${c.confidence * 100}%` }} /></div>
            </>
          ) : (
            <div className="text-xs text-slate-400 mt-1">Not calculated</div>
          )}
          <p className="text-[10px] text-slate-500 mt-1.5 leading-snug">{c.confidence_method}</p>
          {c.evidence_basis === 'application_defaults_only' && (
            <Pill className="mt-1.5 text-amber-300 border-amber-500/30 bg-amber-500/10">inferred from application only</Pill>
          )}
        </div>
        <div className="rounded-xl border border-slate-800 bg-slate-950/40 p-3">
          <div className="text-[10px] uppercase tracking-wider text-slate-400 font-semibold flex items-center gap-1"><Radio className="w-3 h-3" />Priority</div>
          <div className="mt-1 flex items-center gap-2"><PriorityBadge level={c.priority.level} /><span className="text-[10px] font-mono text-slate-500">{c.priority.rule}</span></div>
          <p className="text-[11px] text-slate-400 mt-1.5 leading-snug">{c.priority.rationale}</p>
        </div>
      </div>

      <div>
        <h4 className="text-[10px] uppercase tracking-wider text-slate-400 font-semibold mb-2">Objectives and evidence</h4>
        {c.objectives.length === 0 ? (
          <p className="text-xs text-slate-500">No objective found.</p>
        ) : (
          <ul className="space-y-2">
            {c.objectives.map(o => (
              <li key={o.objective} className="rounded-xl border border-slate-800 bg-slate-950/40 p-2.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-slate-100">
                    {o.label}
                    {o.objective === c.primary_objective && <Pill className="ml-2 text-indigo-200 border-indigo-500/40 bg-indigo-500/10">primary</Pill>}
                  </span>
                  <span className="text-[10px] font-mono text-slate-400">score {o.score} → {o.category}</span>
                </div>
                <div className="flex h-1.5 rounded-full bg-slate-800 mt-1.5 overflow-hidden" style={{ width: `${(o.score / maxScore) * 100}%` }}>
                  {o.evidence.map((ev, i) => <div key={i} className={EVIDENCE_COLOR[ev.source]} style={{ width: `${(ev.weight / o.score) * 100}%` }} />)}
                </div>
                <div className="flex flex-wrap gap-1.5 mt-1.5">
                  {o.evidence.map((ev, i) => (
                    <span key={i} className="text-[10px] text-slate-400 flex items-center gap-1">
                      <span className={cx('w-1.5 h-1.5 rounded-full', EVIDENCE_COLOR[ev.source])} />{ev.source}: “{ev.text}”
                    </span>
                  ))}
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>

      {c.conflicts.length > 0 && (
        <div>
          <h4 className="text-[10px] uppercase tracking-wider text-slate-400 font-semibold mb-2 flex items-center gap-1"><GitMerge className="w-3 h-3" />Conflicting objectives</h4>
          <ul className="space-y-1.5">
            {c.conflicts.map((cf, i) => (
              <li key={i} className={cx('text-[11px] p-2 rounded-lg border', cf.type === 'CONTRADICTION' ? 'border-rose-800/60 bg-rose-950/30 text-rose-200' : 'border-amber-800/50 bg-amber-950/20 text-amber-100')}>
                <span className="font-mono font-bold mr-1">{cf.type === 'CONTRADICTION' ? 'Contradiction' : cf.type === 'MIXED' ? 'Mixed goals' : 'Trade-off'}:</span>{cf.message}
              </li>
            ))}
          </ul>
        </div>
      )}
      {c.source === 'admin' && (
        <p className="text-[11px] text-amber-300">Corrected by an administrator: {c.overridden_fields.join(', ')}.</p>
      )}
    </div>
  );
}

export function ValidationReportView({ validation }) {
  const v = validation;
  const groups = ['ERROR', 'WARNING', 'INFO'].map(s => [s, v.issues.filter(i => i.severity === s)]);
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <ValidationBadge status={v.status} />
        <FeasibilityBadge value={v.feasibility} />
        <span className="text-[11px] text-slate-400 font-mono">{v.error_count} error(s) · {v.warning_count} warning(s) · {v.info_count} note(s)</span>
      </div>
      <p className="text-[11px] text-slate-400 leading-snug">
        <ShieldAlert className="w-3 h-3 inline mr-1 text-slate-500" />
        <strong className="text-slate-300">Validity</strong> means the request is well formed and supported.
        <strong className="text-slate-300"> Feasibility</strong> says whether this topology can satisfy a valid request.
      </p>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-1.5">
        {v.checks.map((ch, i) => (
          <div key={i} className="flex items-start gap-2 text-[11px] p-2 rounded-lg bg-slate-950/40 border border-slate-800">
            <CheckIcon passed={ch.passed} />
            <div><div className="text-slate-200 font-semibold">{ch.name}</div><div className="text-slate-400 font-mono break-words">{ch.detail}</div></div>
          </div>
        ))}
      </div>

      {groups.map(([sev, items]) => items.length > 0 && (
        <div key={sev}>
          <h4 className="text-[10px] uppercase tracking-wider text-slate-400 font-semibold mb-1.5">
            {sev === 'ERROR' ? 'Errors (request invalid)' : sev === 'WARNING' ? 'Warnings' : 'Notes'}
          </h4>
          <ul className="space-y-1.5">
            {items.map((iss, i) => (
              <li key={i} className="flex items-start gap-2 p-2.5 rounded-lg bg-slate-950/50 border border-slate-800">
                <SeverityIcon severity={iss.severity} className="w-3.5 h-3.5 mt-0.5 flex-shrink-0" />
                <div className="text-[11px] min-w-0">
                  <div className="text-slate-200">{iss.message}</div>
                  {iss.suggestion && <div className="text-slate-400 mt-0.5">→ {iss.suggestion}</div>}
                  <div className="text-[10px] text-slate-600 font-mono mt-0.5">{iss.code} · {humanize(iss.category)}{iss.field ? ` · ${iss.field}` : ''}</div>
                </div>
              </li>
            ))}
          </ul>
        </div>
      ))}

      {v.feasibility_notes.length > 0 && (
        <div className="text-[11px] text-slate-400 space-y-1">
          <h4 className="text-[10px] uppercase tracking-wider text-slate-400 font-semibold">Feasibility notes</h4>
          {v.feasibility_notes.map((n, i) => <p key={i}><MapPin className="w-3 h-3 inline mr-1 text-slate-500" />{n}</p>)}
        </div>
      )}
    </div>
  );
}

/** Compact card used in the live parse preview. */
export function AnalysisCard({ analysis, index, total }) {
  const e = analysis.entities;
  const c = analysis.classification;
  const v = analysis.validation;
  const n = analysis.normalized_constraints;
  const topIssues = v.issues.filter(i => i.severity !== 'INFO').slice(0, 3);
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-950/50 p-3 space-y-2">
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <span className="text-[10px] font-mono text-slate-500">Request {index + 1} of {total}</span>
        <div className="flex gap-1.5"><ValidationBadge status={v.status} /><FeasibilityBadge value={v.feasibility} /><PriorityBadge level={c.priority.level} /></div>
      </div>
      <HighlightedText text={analysis.text} routers={e.routers} />
      <div className="flex flex-wrap gap-1.5 text-[10px]">
        <Pill className="text-indigo-200 border-indigo-500/40 bg-indigo-500/10">{c.category}</Pill>
        {e.application && <Pill className="text-slate-200 border-slate-600 bg-slate-800/60">{e.application.label}</Pill>}
        {c.objectives.map(o => <Pill key={o.objective} className="text-slate-300 border-slate-700">{o.label}</Pill>)}
        {Object.entries(CONSTRAINT_LABELS).map(([k, m]) => n[k] != null && (
          <Pill key={k} className="text-cyan-200 border-cyan-600/40 bg-cyan-500/10 font-mono">{m.label.replace('Max ', '').replace('Min ', '')} {m.op} {n[k]} {m.unit}</Pill>
        ))}
      </div>
      {topIssues.length > 0 && (
        <ul className="space-y-1">
          {topIssues.map((i, k) => (
            <li key={k} className="flex items-start gap-1.5 text-[11px] text-slate-300"><SeverityIcon severity={i.severity} className="w-3 h-3 mt-0.5 flex-shrink-0" />{i.message}</li>
          ))}
        </ul>
      )}
    </div>
  );
}
