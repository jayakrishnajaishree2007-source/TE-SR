import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  MessageSquareText, Languages, Activity, Database, BrainCircuit, Route, ShieldCheck, Rocket, Radar,
  HelpCircle, RefreshCw, CheckCircle2, XCircle, ArrowDown, ArrowRight, CornerUpLeft, Play, Undo2, Gauge,
} from 'lucide-react';
import { intentApi } from '../../services/intentApi';
import EnterpriseMap from '../EnterpriseMap';
import { Spinner, ErrorNote, btn, cx, formatTime } from './ui';

const ICONS = {
  input: MessageSquareText, translation: Languages, telemetry: Activity, dataset: Database, ml: BrainCircuit,
  path: Route, validation: ShieldCheck, deployment: Rocket, assurance: Radar, decision: HelpCircle,
  reevaluation: RefreshCw,
};

const STATE_CLS = {
  DONE: 'border-emerald-500/50 bg-emerald-500/10 text-emerald-200',
  ACTIVE: 'border-cyan-400/60 bg-cyan-500/10 text-cyan-200 animate-pulse',
  ERROR: 'border-rose-500/60 bg-rose-500/10 text-rose-200',
  PENDING: 'border-slate-700 bg-slate-900/60 text-slate-500',
};
const CHECK_CLS = {
  SATISFIED: 'text-emerald-300 bg-emerald-500/10 border-emerald-500/30',
  AT_RISK: 'text-amber-300 bg-amber-500/10 border-amber-500/30',
  VIOLATED: 'text-rose-300 bg-rose-500/10 border-rose-500/30',
  UNKNOWN: 'text-slate-400 bg-slate-800/60 border-slate-700',
};
const RISK_CLS = { LOW: 'text-emerald-300', MEDIUM: 'text-amber-300', HIGH: 'text-rose-300' };

const arrow = (p) => (p || []).join(' → ');

function StageCard({ stage, summary, active }) {
  const Icon = ICONS[stage.id] || HelpCircle;
  return (
    <div className={cx('rounded-xl border px-3 py-2 h-full transition-all', STATE_CLS[stage.state] || STATE_CLS.PENDING,
                       active && 'ring-1 ring-indigo-400/60')}>
      <div className="flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider">
        <Icon className="w-3.5 h-3.5" />{stage.label}
      </div>
      <div className="text-[10.5px] text-slate-300 mt-1 leading-snug break-words">{summary}</div>
      {stage.ts && <div className="text-[9px] text-slate-500 font-mono mt-1">{formatTime(stage.ts)}</div>}
    </div>
  );
}

function summarize(s) {
  const o = s.output || {};
  switch (s.id) {
    case 'input': return `“${(o.text || '').slice(0, 70)}${(o.text || '').length > 70 ? '…' : ''}”`;
    case 'translation': return `${o.source} → ${o.destination} · ${o.category}` +
      (o.excluded?.length ? ` · avoid ${o.excluded.join(',')}` : '') +
      (o.excluded_links?.length ? ` · avoid links ${o.excluded_links.join(',')}` : '');
    case 'telemetry': {
      if (!o.links) return 'waiting for counter sample';
      const ls = Object.values(o.links);
      const up = ls.filter(l => l.state === 'UP').length;
      const hot = ls.reduce((m, l) => Math.max(m, l.utilization_pct || 0), 0);
      return `${up}/${ls.length} links up · max util ${hot.toFixed(1)}% · every ${o.interval_sec ?? '–'} s`;
    }
    case 'dataset': return o.features ? `${Object.keys(o.features).length} features from ${o.bottleneck_link}` : 'not built yet';
    case 'ml': return Array.isArray(o) && o.length ? `${o.length} paths scored · ${o.filter(x => x.congestion === 'HIGH').length} HIGH risk` : 'no candidates yet';
    case 'path': return o.selected ? `${arrow(o.selected)} (IGP: ${arrow(o.igp_path)})` : (o.status || 'not computed');
    case 'validation': return `${o.status} · ${o.feasibility}`;
    case 'deployment': return o.live ? `${arrow(o.path)} · table ${o.table} · ${o.entries?.length || 0} router entries` :
      (o.status ? `${o.status}` : 'not deployed');
    case 'assurance': return o && o.status ? `${o.status} · trace ${arrow(o.trace)}` : 'not running for this intent';
    case 'decision': return o.answer ? `${o.answer} (${o.status})` : '–';
    case 'reevaluation': return Array.isArray(o) && o.length ? `${o.length} run(s) · last: ${o[o.length - 1].outcome}` : 'no re-evaluation needed';
    default: return '';
  }
}

export default function WorkflowView({ intent, onUpdated }) {
  const [wf, setWf] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(null);
  const [selected, setSelected] = useState('assurance');

  const load = useCallback(async () => {
    try {
      setWf(await intentApi.workflow(intent.id));
      setError(null);
    } catch (e) { setError(e.message); }
  }, [intent.id]);

  useEffect(() => {
    load();
    const id = setInterval(load, 3000);
    return () => clearInterval(id);
  }, [load]);

  const act = async (name, fn) => {
    setBusy(name);
    try {
      const r = await fn();
      if (r && r.id) onUpdated?.(r);
      await load();
    } catch (e) { setError(e.message); } finally { setBusy(null); }
  };

  const stages = useMemo(() => Object.fromEntries((wf?.stages || []).map(s => [s.id, s])), [wf]);
  if (!wf && !error) return <Spinner label="Loading workflow…" />;
  if (!wf) return <ErrorNote error={error} />;

  const dep = stages.deployment?.output || {};
  const last = stages.assurance?.output;
  const answer = stages.decision?.output?.answer;
  const reevals = stages.reevaluation?.output || [];
  const prevPath = reevals.length ? reevals[reevals.length - 1].old_path : [];
  const row1 = ['input', 'translation', 'telemetry', 'dataset', 'ml', 'path'];
  const row2 = ['validation', 'deployment', 'assurance', 'decision'];
  const sel = stages[selected];

  return (
    <div className="space-y-4 font-mono">
      {error && <ErrorNote error={error} />}
      <div className="flex flex-wrap gap-2">
        <button className={btn.secondary} disabled={!!busy} onClick={() => act('compute', () => intentApi.computePath(intent.id))}>
          <Route className="w-3.5 h-3.5" />{busy === 'compute' ? 'Computing…' : 'Compute path (live ML)'}</button>
        <button className={btn.primary} disabled={!!busy} onClick={() => act('deploy', () => intentApi.deploy(intent.id))}>
          <Rocket className="w-3.5 h-3.5" />{busy === 'deploy' ? 'Deploying…' : 'Deploy'}</button>
        <button className={btn.secondary} disabled={!!busy || !dep.live} onClick={() => act('assure', () => intentApi.assure(intent.id))}>
          <Radar className="w-3.5 h-3.5" />Assure now</button>
        <button className={btn.secondary} disabled={!!busy || !dep.live} onClick={() => act('reeval', () => intentApi.reevaluate(intent.id))}>
          <RefreshCw className="w-3.5 h-3.5" />{busy === 'reeval' ? 'Re-evaluating…' : 'Re-evaluate now'}</button>
        <button className={btn.secondary} disabled={!!busy || !dep.live} onClick={() => act('withdraw', () => intentApi.withdraw(intent.id))}>
          <Undo2 className="w-3.5 h-3.5" />Withdraw</button>
        <span className={cx('ml-auto self-center text-[10px] px-2 py-1 rounded border',
          wf.assurance_running ? 'text-emerald-300 border-emerald-500/40' : 'text-slate-400 border-slate-700')}>
          assurance loop {wf.assurance_running ? `running · ${wf.assurance_config?.interval_sec}s` : 'stopped'}
        </span>
      </div>

      {/* Pipeline */}
      <div className="rounded-2xl border border-slate-800 bg-slate-950/60 p-3 space-y-2">
        <div className="grid grid-cols-6 gap-3 items-stretch">
          {row1.map((id, i) => stages[id] && (
            <React.Fragment key={id}>
              <button className="text-left relative" onClick={() => setSelected(id)}>
                {i > 0 && <ArrowRight className="w-3 h-3 absolute -left-3 top-1/2 text-slate-500" />}
                <StageCard stage={stages[id]} summary={summarize(stages[id])} active={selected === id} />
              </button>
            </React.Fragment>
          ))}
        </div>
        <div className="flex justify-end pr-16"><ArrowDown className="w-4 h-4 text-slate-600" /></div>
        <div className="grid grid-cols-4 gap-3 items-stretch" style={{ direction: 'rtl' }}>
          {row2.map((id, i) => stages[id] && (
            <React.Fragment key={id}>
              <button className="text-left relative" style={{ direction: 'ltr' }} onClick={() => setSelected(id)}>
                {i > 0 && <ArrowRight className="w-3 h-3 absolute -right-3 top-1/2 text-slate-500 rotate-180" />}
                <StageCard stage={stages[id]} summary={summarize(stages[id])} active={selected === id} />
              </button>
            </React.Fragment>
          ))}
        </div>
        <div className="grid grid-cols-2 gap-2">
          <button className="text-left" onClick={() => setSelected('reevaluation')}>
            <div className={cx('rounded-xl border px-3 py-2 h-full', answer === 'NO' ? STATE_CLS.ERROR : (reevals.length ? STATE_CLS.DONE : STATE_CLS.PENDING))}>
              <div className="flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider">
                <CornerUpLeft className="w-3.5 h-3.5" />No → Continuous Re-evaluation (new telemetry → back to ML + path computation)
              </div>
              <div className="text-[10.5px] text-slate-300 mt-1">{summarize(stages.reevaluation)}</div>
            </div>
          </button>
          <div className={cx('rounded-xl border px-3 py-2', wf.final?.state === 'OPTIMIZED_AND_VALIDATED' ? STATE_CLS.DONE :
            (wf.final?.state === 'DEGRADED' ? STATE_CLS.ERROR : STATE_CLS.PENDING))}>
            <div className="flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider">
              {wf.final?.state === 'OPTIMIZED_AND_VALIDATED' ? <CheckCircle2 className="w-3.5 h-3.5" /> : <XCircle className="w-3.5 h-3.5" />}
              Yes → Final output: optimized & validated path
            </div>
            <div className="text-[10.5px] text-slate-300 mt-1">{wf.final?.path ? arrow(wf.final.path) : '–'} {wf.final?.state ? `· ${wf.final.state}` : ''}</div>
          </div>
        </div>
        {/* assurance history strip */}
        <div className="flex items-center gap-1 pt-1">
          <span className="text-[9px] text-slate-500 mr-1">assurance cycles</span>
          {(wf.history || []).map((h, i) => (
            <span key={i} title={`${h.ts} ${h.status} ${arrow(h.path)}${h.trigger ? ' · trigger ' + h.trigger : ''}`}
              className={cx('w-2.5 h-4 rounded-sm', h.status === 'SATISFIED' ? 'bg-emerald-500/70' : h.status === 'AT_RISK' ? 'bg-amber-400/80' : 'bg-rose-500/80',
                h.trigger && 'ring-1 ring-white')} />
          ))}
          {!(wf.history || []).length && <span className="text-[9px] text-slate-600">none yet</span>}
        </div>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        {/* Path on the live map */}
        <div className="rounded-2xl border border-slate-800 bg-slate-950/60 p-3">
          <div className="text-[10px] font-bold uppercase tracking-wider text-slate-400 mb-2 flex items-center gap-2">
            <Route className="w-3.5 h-3.5" /> Deployed path {dep.live ? arrow(dep.path) : '(not deployed)'}
            {prevPath?.length ? <span className="text-purple-300 normal-case">· previous {arrow(prevPath)}</span> : null}
          </div>
          <EnterpriseMap apiBase="/api" activePath={dep.live ? dep.path : (stages.path?.output?.selected || [])}
            altPath={prevPath || []} showAlt={!!prevPath?.length} source={dep.path?.[0] || ''}
            destination={dep.path?.[dep.path.length - 1] || ''} isLive={!!dep.live}
            utilizationPct={last?.risk?.bottleneck_utilization_pct || 0}
            prediction={last?.risk?.congestion_risk || 'LOW'} bottleneckLinkId={last?.risk?.bottleneck_link || null}
            congested={last?.status === 'AT_RISK' || last?.status === 'VIOLATED'} showBadge={false}
            onNodeClick={() => {}} onLinkClick={() => {}} onHostClick={() => {}} />
        </div>

        {/* Stage detail */}
        <div className="rounded-2xl border border-slate-800 bg-slate-950/60 p-3 text-[11px] space-y-2 max-h-[520px] overflow-auto">
          <div className="text-[10px] font-bold uppercase tracking-wider text-slate-400">{sel?.label} · details</div>
          <StageDetail stage={sel} />
        </div>
      </div>
    </div>
  );
}

function KV({ k, v }) {
  return <div className="flex gap-2"><span className="text-slate-500 w-36 shrink-0">{k}</span><span className="text-slate-200 break-all">{v}</span></div>;
}

function StageDetail({ stage }) {
  if (!stage) return null;
  const o = stage.output;
  if (!o || (Array.isArray(o) && !o.length)) return <div className="text-slate-500">Nothing yet.</div>;
  switch (stage.id) {
    case 'ml':
      return (
        <table className="w-full text-[10.5px]">
          <thead><tr className="text-slate-500 text-left"><th>path</th><th>bottleneck</th><th>util</th><th>congestion (ML)</th><th>failure</th></tr></thead>
          <tbody>{o.map((x, i) => (
            <tr key={i} className="border-t border-slate-800">
              <td className="py-1 text-slate-200">{arrow(x.path)}</td><td>{x.bottleneck}</td>
              <td>{x.utilization_pct != null ? `${x.utilization_pct}%` : '–'}</td>
              <td className={RISK_CLS[x.congestion]}>{x.congestion} {x.confidence != null ? `(${x.confidence}%)` : ''}</td>
              <td className={RISK_CLS[x.failure]}>{x.failure}</td>
            </tr>))}</tbody>
        </table>);
    case 'path':
      return (<div className="space-y-1">
        <KV k="selected" v={arrow(o.selected)} /><KV k="segment list" v={(o.segment_list || []).join(', ')} />
        <KV k="plain IS-IS" v={arrow(o.igp_path)} /><KV k="selection" v={o.selection} />
        <table className="w-full text-[10.5px] mt-2">
          <thead><tr className="text-slate-500 text-left"><th>candidate</th><th>metric</th><th>live score</th><th>ok</th></tr></thead>
          <tbody>{(o.candidates || []).map((c, i) => (
            <tr key={i} className={cx('border-t border-slate-800', c.selected && 'text-indigo-200')}>
              <td className="py-1">{c.selected ? '★ ' : ''}{arrow(c.path)}</td><td>{c.isis_metric}</td><td>{c.live_score}</td>
              <td className={c.passed ? 'text-emerald-300' : 'text-rose-300'} title={(c.violations || []).join('; ')}>{c.passed ? 'yes' : 'no'}</td>
            </tr>))}</tbody>
        </table></div>);
    case 'deployment':
      return (<div className="space-y-1">
        <KV k="status" v={`${o.status || '–'} · ${o.label || ''}`} /><KV k="path" v={arrow(o.path)} />
        <KV k="table / mechanism" v={`${o.table ?? '–'} · ${o.mechanism_note || ''}`} />
        <KV k="traceroute" v={`${arrow(o.verification?.traceroute_routers)} ${o.verification ? (o.verification.matches_policy ? '✓ matches' : '✗ mismatch') : ''}`} />
        <div className="mt-2 space-y-1">{(o.entries || []).map((e, i) => (
          <div key={i} className="border border-slate-800 rounded-lg p-1.5">
            <div className="text-slate-300"><b>{e.router}</b> · {e.direction} → {e.next_hop} ({e.link}, {e.dev})</div>
            {e.routes.map((r, j) => <div key={j} className="text-slate-400">ip route {r}</div>)}
            {e.rules.map((r, j) => <div key={j} className="text-slate-500">ip rule {r}</div>)}
          </div>))}</div></div>);
    case 'assurance':
      return (<div className="space-y-1">
        <KV k="cycle" v={`${o.ts} · ${o.status}`} /><KV k="policy path" v={arrow(o.path)} /><KV k="traceroute" v={arrow(o.trace)} />
        <KV k="end-to-end ping" v={`RTT ${o.sla?.rtt_avg_ms ?? '–'} ms · loss ${o.sla?.loss_pct}%`} />
        <div className="mt-2 space-y-1">{(o.checks || []).map((c, i) => (
          <div key={i} className={cx('flex gap-2 items-start border rounded-lg px-2 py-1', CHECK_CLS[c.state])}>
            <Gauge className="w-3 h-3 mt-0.5" /><b className="w-20">{c.check}</b><span className="w-20">{c.state}</span><span className="text-slate-300">{c.detail}</span>
          </div>))}</div></div>);
    case 'reevaluation':
      return (<div className="space-y-2">{[...o].reverse().map((r, i) => (
        <div key={i} className="border border-slate-800 rounded-lg p-2">
          <div className="text-slate-200"><b>{r.outcome}</b> · {r.trigger} · {formatTime(r.ts)}</div>
          <div className="text-slate-400">{arrow(r.old_path)} ⇒ {arrow(r.new_path)}</div>
          <div className="text-slate-500">{r.reason}</div><div className="text-slate-500">{r.detail}</div>
        </div>))}</div>);
    case 'telemetry':
      return (<table className="w-full text-[10.5px]">
        <thead><tr className="text-slate-500 text-left"><th>link</th><th>state</th><th>Mbps</th><th>util</th><th>RTT</th><th>loss</th></tr></thead>
        <tbody>{Object.entries(o.links || {}).map(([id, l]) => (
          <tr key={id} className="border-t border-slate-800"><td className="py-0.5">{id}</td>
            <td className={l.state === 'UP' ? 'text-emerald-300' : 'text-rose-300'}>{l.state}</td>
            <td>{l.mbps ?? '–'}</td><td>{l.utilization_pct != null ? `${l.utilization_pct}%` : '–'}</td>
            <td>{l.rtt_ms ?? '–'}</td><td>{l.loss_pct ?? '–'}</td></tr>))}</tbody></table>);
    default:
      return <pre className="text-[10px] text-slate-300 whitespace-pre-wrap break-all">{JSON.stringify(o, null, 1)}</pre>;
  }
}
