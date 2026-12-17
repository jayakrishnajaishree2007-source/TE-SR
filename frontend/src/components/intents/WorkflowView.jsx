import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import gsap from 'gsap';
import {
  MessageSquareText, Languages, Activity, Database, BrainCircuit, Route, ShieldCheck, Rocket, Radar,
  HelpCircle, RefreshCw, CheckCircle2, XCircle, ArrowRight, CornerUpLeft, Undo2, Gauge,
  Code2, Eye, Layers, Sparkles,
} from 'lucide-react';
import { intentApi } from '../../services/intentApi';
import EnterpriseMap from '../EnterpriseMap';
import { Spinner, ErrorNote, btn, cx, formatTime } from './ui';
import { VerdictBanner, PolicyCheckList } from './RouteValidation';

const ICONS = {
  input: MessageSquareText,
  translation: Languages,
  telemetry: Activity,
  dataset: Database,
  ml: BrainCircuit,
  path: Route,
  validation: ShieldCheck,
  deployment: Rocket,
  assurance: Radar,
  decision: HelpCircle,
  reevaluation: RefreshCw,
};

const STATE_CLS = {
  DONE: 'border-emerald-500/40 bg-emerald-500/[0.07] text-emerald-200 hover:border-emerald-400/60',
  ACTIVE: 'border-cyan-400/60 bg-cyan-500/10 text-cyan-200 shadow-[0_0_20px_rgba(34,211,238,0.18)]',
  ERROR: 'border-rose-500/50 bg-rose-500/10 text-rose-200 hover:border-rose-400/70',
  PENDING: 'border-slate-800 bg-slate-900/50 text-slate-400 hover:border-slate-700',
};

const STATE_DOT = {
  DONE: 'bg-emerald-400',
  ACTIVE: 'bg-cyan-400 animate-ping',
  ERROR: 'bg-rose-400',
  PENDING: 'bg-slate-600',
};

const CHECK_CLS = {
  SATISFIED: 'text-emerald-300 bg-emerald-500/10 border-emerald-500/30',
  AT_RISK: 'text-amber-300 bg-amber-500/10 border-amber-500/30',
  VIOLATED: 'text-rose-300 bg-rose-500/10 border-rose-500/30',
  UNKNOWN: 'text-slate-400 bg-slate-800/60 border-slate-700',
};
const RISK_CLS = { LOW: 'text-emerald-300', MEDIUM: 'text-amber-300', HIGH: 'text-rose-300' };

const arrow = (p) => (p || []).join(' → ');

function StageCard({ stage, stepNum, summary, active, onClick }) {
  const Icon = ICONS[stage.id] || HelpCircle;
  const st = stage.state || 'PENDING';
  return (
    <button
      type="button"
      onClick={onClick}
      className={cx(
        'wf-stage text-left w-full h-full rounded-xl border p-3 transition-all duration-300 flex flex-col justify-between group',
        'hover:-translate-y-0.5',
        STATE_CLS[st] || STATE_CLS.PENDING,
        active && 'ring-2 ring-cyan-400/70 border-cyan-400/70 bg-slate-900/90 shadow-lg'
      )}
    >
      <div>
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider">
            <span className="text-[9px] font-mono opacity-60">{String(stepNum).padStart(2, '0')}</span>
            <Icon className="w-3.5 h-3.5 shrink-0" />
            <span className="truncate">{stage.label}</span>
          </div>
          <span className={cx('w-2 h-2 rounded-full shrink-0', STATE_DOT[st] || STATE_DOT.PENDING)} title={st} />
        </div>
        <div className="text-[11px] text-slate-300/90 mt-2 leading-snug break-words font-sans">
          {summary}
        </div>
      </div>
      <div className="flex items-center justify-between mt-2.5 pt-1.5 border-t border-white/5 text-[9.5px] font-mono text-slate-500">
        <span>{st}</span>
        {stage.ts ? <span>{formatTime(stage.ts)}</span> : <span>—</span>}
      </div>
    </button>
  );
}

function summarize(s) {
  const o = s.output || {};
  switch (s.id) {
    case 'input':
      return `“${(o.text || '').slice(0, 65)}${(o.text || '').length > 65 ? '…' : ''}”`;
    case 'translation':
      return `${o.source} → ${o.destination} · ${o.category}` +
        (o.excluded?.length ? ` · avoid ${o.excluded.join(',')}` : '') +
        (o.excluded_links?.length ? ` · avoid links ${o.excluded_links.join(',')}` : '');
    case 'telemetry': {
      if (!o.links) return 'Waiting for counter sample';
      const ls = Object.values(o.links);
      const up = ls.filter(l => l.state === 'UP').length;
      const hot = ls.reduce((m, l) => Math.max(m, l.utilization_pct || 0), 0);
      return `${up}/${ls.length} links up · max util ${hot.toFixed(1)}% · ${o.interval_sec ?? '–'}s`;
    }
    case 'dataset':
      return o.features ? `${Object.keys(o.features).length} features (${o.bottleneck_link})` : 'Not built yet';
    case 'ml':
      return Array.isArray(o) && o.length
        ? `${o.length} paths scored · ${o.filter(x => x.congestion === 'HIGH').length} HIGH risk`
        : 'No candidates yet';
    case 'path':
      return o.selected ? `${arrow(o.selected)} (IGP: ${arrow(o.igp_path)})` : (o.status || 'Not computed');
    case 'validation':
      return o.route
        ? `${o.route.verdict.replace(/_/g, ' ').toLowerCase()} · ${o.route.checks?.filter(c => c.state === 'PASS').length || 0} passed`
          + (o.route.failed?.length ? ` · ${o.route.failed.length} failed` : '')
          + (o.route.warnings?.length ? ` · ${o.route.warnings.length} warning(s)` : '')
        : `${o.status || '—'} · ${o.feasibility || '—'} · route not validated yet`;
    case 'deployment':
      return o.live
        ? `${arrow(o.path)} · table ${o.table} · ${o.entries?.length || 0} entries`
        : (o.status ? `${o.status}` : 'Not deployed');
    case 'assurance':
      return o && o.status ? `${o.status} · trace ${arrow(o.trace)}` : 'Not running for this intent';
    case 'decision':
      return o.answer ? `${o.answer} (${o.status})` : 'Awaiting assurance';
    case 'reevaluation':
      return Array.isArray(o) && o.length
        ? `${o.length} run(s) · last: ${o[o.length - 1].outcome}`
        : 'No re-evaluation needed';
    default:
      return '';
  }
}

export default function WorkflowView({ intent, onUpdated }) {
  const [wf, setWf] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(null);
  const [selected, setSelected] = useState('assurance');
  const [showRawJson, setShowRawJson] = useState(false);
  const pipelineRef = useRef(null);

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

  useEffect(() => {
    if (!wf || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const ctx = gsap.context(() => {
      gsap.from('.wf-stage', {
        y: 10,
        opacity: 0,
        duration: 0.35,
        stagger: 0.04,
        ease: 'power2.out',
        clearProps: 'transform,opacity',
      });
    }, pipelineRef);
    return () => ctx.revert();
  }, [intent.id, !!wf]); // eslint-disable-line react-hooks/exhaustive-deps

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
  const phase1 = ['input', 'translation', 'telemetry', 'dataset', 'ml'];
  const phase2 = ['path', 'validation', 'deployment', 'assurance'];
  const sel = stages[selected];

  const history = wf.history || [];
  const satCount = history.filter(h => h.status === 'SATISFIED').length;
  const riskCount = history.filter(h => h.status === 'AT_RISK').length;
  const vioCount = history.filter(h => h.status === 'VIOLATED').length;

  return (
    <div ref={pipelineRef} className="space-y-5 font-mono">
      {error && <ErrorNote error={error} />}

      {/* Action Control Bar */}
      <div className="glass-panel rounded-2xl p-3 flex flex-wrap items-center gap-2">
        <button className={btn.secondary} disabled={!!busy} onClick={() => act('compute', () => intentApi.computePath(intent.id))}>
          <Route className="w-3.5 h-3.5 text-cyan-400" />
          {busy === 'compute' ? 'Computing…' : 'Compute path (live ML)'}
        </button>
        <button className={btn.primary} disabled={!!busy} onClick={() => act('deploy', () => intentApi.deploy(intent.id))}>
          <Rocket className="w-3.5 h-3.5" />
          {busy === 'deploy' ? 'Deploying…' : 'Deploy'}
        </button>
        <button className={btn.secondary} disabled={!!busy || !dep.live} onClick={() => act('assure', () => intentApi.assure(intent.id))}>
          <Radar className="w-3.5 h-3.5 text-emerald-400" />
          Assure now
        </button>
        <button className={btn.secondary} disabled={!!busy || !dep.live} onClick={() => act('reeval', () => intentApi.reevaluate(intent.id))}>
          <RefreshCw className="w-3.5 h-3.5 text-amber-400" />
          {busy === 'reeval' ? 'Re-evaluating…' : 'Re-evaluate now'}
        </button>
        <button className={btn.secondary} disabled={!!busy || !dep.live} onClick={() => act('withdraw', () => intentApi.withdraw(intent.id))}>
          <Undo2 className="w-3.5 h-3.5 text-rose-400" />
          Withdraw
        </button>

        <div className={cx(
          'ml-auto flex items-center gap-2 text-[10.5px] px-3 py-1.5 rounded-xl border',
          wf.assurance_running
            ? 'bg-emerald-500/10 text-emerald-300 border-emerald-500/35'
            : 'bg-slate-950/60 text-slate-400 border-slate-800'
        )}>
          <span className={cx('w-2 h-2 rounded-full', wf.assurance_running ? 'bg-emerald-400 animate-ping' : 'bg-slate-600')} />
          <span>
            Assurance loop {wf.assurance_running ? `running · ${wf.assurance_config?.interval_sec}s` : 'stopped'}
          </span>
        </div>
      </div>

      {/* Spatial 3-Phase Closed-Loop Pipeline */}
      <div className="glass-panel rounded-2xl p-4 space-y-4">
        {/* Phase 1: Observe & Predict */}
        <div className="space-y-2">
          <div className="flex items-center justify-between text-[10px] uppercase tracking-wider text-slate-400 font-semibold px-1">
            <span className="flex items-center gap-1.5">
              <Layers className="w-3.5 h-3.5 text-cyan-400" />
              Phase 1 · Ingest, Observe &amp; ML Prediction
            </span>
            <span className="text-slate-500 font-normal">Stages 01 – 05</span>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 items-stretch">
            {phase1.map((id, i) => stages[id] && (
              <div key={id} className="relative flex items-stretch">
                {i > 0 && (
                  <ArrowRight className="hidden lg:block w-3.5 h-3.5 text-slate-600 absolute -left-2.5 top-1/2 -translate-y-1/2 z-10" />
                )}
                <StageCard
                  stage={stages[id]}
                  stepNum={i + 1}
                  summary={summarize(stages[id])}
                  active={selected === id}
                  onClick={() => setSelected(id)}
                />
              </div>
            ))}
          </div>
        </div>

        {/* Phase 2: Compute & Enforce */}
        <div className="space-y-2 pt-1 border-t border-slate-800/70">
          <div className="flex items-center justify-between text-[10px] uppercase tracking-wider text-slate-400 font-semibold px-1 pt-2">
            <span className="flex items-center gap-1.5">
              <Sparkles className="w-3.5 h-3.5 text-indigo-400" />
              Phase 2 · SR Path Computation, Validation &amp; Assurance
            </span>
            <span className="text-slate-500 font-normal">Stages 06 – 09</span>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 items-stretch">
            {phase2.map((id, i) => stages[id] && (
              <div key={id} className="relative flex items-stretch">
                {i > 0 && (
                  <ArrowRight className="hidden lg:block w-3.5 h-3.5 text-slate-600 absolute -left-2.5 top-1/2 -translate-y-1/2 z-10" />
                )}
                <StageCard
                  stage={stages[id]}
                  stepNum={i + 6}
                  summary={summarize(stages[id])}
                  active={selected === id}
                  onClick={() => setSelected(id)}
                />
              </div>
            ))}
          </div>
        </div>

        {/* Phase 3: Decision Gate & Closed-Loop Branching */}
        <div className="space-y-2 pt-1 border-t border-slate-800/70">
          <div className="flex items-center justify-between text-[10px] uppercase tracking-wider text-slate-400 font-semibold px-1 pt-2">
            <span className="flex items-center gap-1.5">
              <HelpCircle className="w-3.5 h-3.5 text-amber-400" />
              Phase 3 · Policy Decision Gate &amp; Closed-Loop Feedback
            </span>
            <span className="text-slate-500 font-normal">Stages 10 – 11</span>
          </div>
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-3 items-stretch">
            {stages.decision && (
              <StageCard
                stage={stages.decision}
                stepNum={10}
                summary={summarize(stages.decision)}
                active={selected === 'decision'}
                onClick={() => setSelected('decision')}
              />
            )}

            <button
              type="button"
              onClick={() => setSelected('reevaluation')}
              className={cx(
                'wf-stage text-left rounded-xl border p-3 transition-all duration-300 hover:-translate-y-0.5 flex flex-col justify-between',
                answer === 'NO' ? STATE_CLS.ERROR : (reevals.length ? STATE_CLS.DONE : STATE_CLS.PENDING),
                selected === 'reevaluation' && 'ring-2 ring-cyan-400/70 border-cyan-400/70'
              )}
            >
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider">
                  <span className="text-[9px] font-mono opacity-60">11</span>
                  <CornerUpLeft className="w-3.5 h-3.5" />
                  <span>No → Continuous Re-evaluation</span>
                </div>
                <span className="text-[9px] px-1.5 py-0.5 rounded bg-slate-950/60 border border-white/10">LOOP</span>
              </div>
              <div className="text-[11px] text-slate-300 mt-2 font-sans">
                {summarize(stages.reevaluation)}
              </div>
              <div className="text-[9.5px] text-slate-500 mt-2 pt-1.5 border-t border-white/5">
                Feeds new telemetry back to ML + SR Path Computation
              </div>
            </button>

            <div
              className={cx(
                'wf-stage rounded-xl border p-3 flex flex-col justify-between transition-all duration-300',
                wf.final?.state === 'OPTIMIZED_AND_VALIDATED'
                  ? STATE_CLS.DONE
                  : wf.final?.state === 'DEGRADED'
                  ? STATE_CLS.ERROR
                  : STATE_CLS.PENDING
              )}
            >
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider">
                  {wf.final?.state === 'OPTIMIZED_AND_VALIDATED'
                    ? <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                    : <XCircle className="w-3.5 h-3.5" />}
                  <span>Yes → Optimized &amp; Validated Path</span>
                </div>
                <span className="text-[9px] px-1.5 py-0.5 rounded bg-slate-950/60 border border-white/10">FINAL</span>
              </div>
              <div className="text-[11px] text-slate-200 mt-2 break-words">
                {wf.final?.path ? arrow(wf.final.path) : 'Awaiting policy validation'}
              </div>
              <div className="text-[9.5px] text-slate-400 mt-2 pt-1.5 border-t border-white/5">
                {wf.final?.state || 'PENDING'}
              </div>
            </div>
          </div>
        </div>

        {/* Assurance History Telemetry Strip */}
        <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-800/70">
          <div className="flex items-center gap-1.5 flex-wrap">
            <span className="text-[10px] uppercase tracking-wider text-slate-500 font-semibold mr-1">
              Assurance cycles
            </span>
            {history.map((h, i) => (
              <span
                key={i}
                title={`${h.ts} · ${h.status} · ${arrow(h.path)}${h.trigger ? ' · trigger ' + h.trigger : ''}`}
                className={cx(
                  'w-2.5 h-4 rounded-sm transition-transform hover:scale-125 cursor-help',
                  h.status === 'SATISFIED' ? 'bg-emerald-500/80' : h.status === 'AT_RISK' ? 'bg-amber-400/85' : 'bg-rose-500/85',
                  h.trigger && 'ring-1 ring-white'
                )}
              />
            ))}
            {!history.length && <span className="text-[10px] text-slate-600">No assurance cycles recorded yet</span>}
          </div>
          {history.length > 0 && (
            <div className="flex items-center gap-3 text-[10px] text-slate-400">
              <span><strong className="text-emerald-300">{satCount}</strong> satisfied</span>
              {riskCount > 0 && <span><strong className="text-amber-300">{riskCount}</strong> at risk</span>}
              {vioCount > 0 && <span><strong className="text-rose-300">{vioCount}</strong> violated</span>}
            </div>
          )}
        </div>
      </div>

      {/* Split Workspace: Live Path Map + Stage Inspector */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
        {/* Path on the live map */}
        <div className="xl:col-span-7 glass-panel rounded-2xl p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800/80 pb-2.5">
            <div className="text-[11px] font-bold uppercase tracking-wider text-slate-300 flex items-center gap-2 font-['Outfit',sans-serif]">
              <Route className="w-4 h-4 text-cyan-400" />
              <span>Deployed Path</span>
              <span className="text-cyan-300 font-mono normal-case">
                {dep.live ? arrow(dep.path) : '(not deployed)'}
              </span>
            </div>
            <div className="flex items-center gap-2 text-[10px]">
              {prevPath?.length > 0 && (
                <span className="px-2 py-0.5 rounded bg-purple-500/10 border border-purple-500/30 text-purple-300">
                  Prev: {arrow(prevPath)}
                </span>
              )}
              {last?.risk?.congestion_risk && (
                <span className={cx('px-2 py-0.5 rounded border border-slate-700 bg-slate-950/70 font-bold', RISK_CLS[last.risk.congestion_risk])}>
                  ML Risk: {last.risk.congestion_risk}
                </span>
              )}
            </div>
          </div>

          <EnterpriseMap
            apiBase="/api"
            activePath={dep.live ? dep.path : (stages.path?.output?.selected || [])}
            altPath={prevPath || []}
            showAlt={!!prevPath?.length}
            source={dep.path?.[0] || ''}
            destination={dep.path?.[dep.path.length - 1] || ''}
            isLive={!!dep.live}
            utilizationPct={last?.risk?.bottleneck_utilization_pct || 0}
            prediction={last?.risk?.congestion_risk || 'LOW'}
            bottleneckLinkId={last?.risk?.bottleneck_link || null}
            congested={last?.status === 'AT_RISK' || last?.status === 'VIOLATED'}
            showBadge={false}
            onNodeClick={() => {}}
            onLinkClick={() => {}}
            onHostClick={() => {}}
          />
        </div>

        {/* Stage Inspector */}
        <div className="xl:col-span-5 glass-panel rounded-2xl p-4 flex flex-col max-h-[600px]">
          <div className="flex items-center justify-between gap-2 border-b border-slate-800/80 pb-2.5 mb-3 shrink-0">
            <div className="flex items-center gap-2">
              {(() => {
                const Icon = ICONS[sel?.id] || HelpCircle;
                return <Icon className="w-4 h-4 text-cyan-400" />;
              })()}
              <span className="text-xs font-bold uppercase tracking-wider text-slate-200 font-['Outfit',sans-serif]">
                {sel?.label || 'Stage'} Inspector
              </span>
            </div>
            <button
              type="button"
              onClick={() => setShowRawJson(v => !v)}
              className="inline-flex items-center gap-1 px-2 py-1 rounded-lg bg-slate-900 border border-slate-700/80 text-[10px] text-slate-300 hover:text-white hover:border-cyan-500/40 transition"
            >
              {showRawJson ? <Eye className="w-3 h-3 text-cyan-400" /> : <Code2 className="w-3 h-3 text-slate-400" />}
              {showRawJson ? 'Structured' : 'Raw JSON'}
            </button>
          </div>

          <div className="flex-1 overflow-auto text-[11px] space-y-2 pr-1">
            {showRawJson ? (
              <pre className="text-[10.5px] text-slate-300 bg-slate-950/70 p-3 rounded-xl border border-slate-800 whitespace-pre-wrap break-all">
                {JSON.stringify(sel?.output ?? {}, null, 2)}
              </pre>
            ) : (
              <StageDetail stage={sel} />
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

function KV({ k, v }) {
  return (
    <div className="flex gap-2 py-1 border-b border-slate-800/50 last:border-b-0">
      <span className="text-slate-500 w-32 shrink-0">{k}</span>
      <span className="text-slate-200 break-all">{v || '—'}</span>
    </div>
  );
}

function StageDetail({ stage }) {
  if (!stage) return null;
  const o = stage.output;
  if (!o || (Array.isArray(o) && !o.length)) {
    return <div className="text-slate-500 py-6 text-center">No output recorded for this stage yet.</div>;
  }
  switch (stage.id) {
    case 'validation':
      return (
        <div className="space-y-3">
          {o.route ? (
            <>
              <VerdictBanner report={o.route} />
              <PolicyCheckList checks={o.route.checks} />
            </>
          ) : (
            <div className="text-slate-500 text-[11px]">The route is validated when it is deployed (or with "Validate now" on Policy Management).</div>
          )}
          <div className="bg-slate-950/60 rounded-xl p-2.5 border border-slate-800/80">
            <KV k="intent check" v={`${o.status || '–'} · ${o.feasibility || '–'}`} />
            {(o.issues || []).map((i, n) => <KV key={n} k="finding" v={i} />)}
          </div>
        </div>
      );
    case 'ml':
      return (
        <div className="overflow-x-auto">
          <table className="w-full text-[10.5px]">
            <thead>
              <tr className="text-slate-500 text-left border-b border-slate-800">
                <th className="pb-1.5">Path</th>
                <th className="pb-1.5">Bottleneck</th>
                <th className="pb-1.5">Util</th>
                <th className="pb-1.5">Congestion</th>
                <th className="pb-1.5">Failure</th>
              </tr>
            </thead>
            <tbody>
              {o.map((x, i) => (
                <tr key={i} className="border-t border-slate-800/60">
                  <td className="py-1.5 text-slate-200 pr-2">{arrow(x.path)}</td>
                  <td className="py-1.5 pr-2">{x.bottleneck}</td>
                  <td className="py-1.5 pr-2">{x.utilization_pct != null ? `${x.utilization_pct}%` : '–'}</td>
                  <td className={cx('py-1.5 pr-2 font-semibold', RISK_CLS[x.congestion])}>
                    {x.congestion} {x.confidence != null ? `(${x.confidence}%)` : ''}
                  </td>
                  <td className={cx('py-1.5', RISK_CLS[x.failure])}>{x.failure}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
    case 'path':
      return (
        <div className="space-y-3">
          <div className="bg-slate-950/60 rounded-xl p-2.5 border border-slate-800/80">
            <KV k="selected" v={arrow(o.selected)} />
            <KV k="segment list" v={(o.segment_list || []).join(', ')} />
            <KV k="plain IS-IS" v={arrow(o.igp_path)} />
            <KV k="selection" v={o.selection} />
          </div>
          <table className="w-full text-[10.5px]">
            <thead>
              <tr className="text-slate-500 text-left border-b border-slate-800">
                <th className="pb-1.5">Candidate</th>
                <th className="pb-1.5">Metric</th>
                <th className="pb-1.5">Score</th>
                <th className="pb-1.5">OK</th>
              </tr>
            </thead>
            <tbody>
              {(o.candidates || []).map((c, i) => (
                <tr key={i} className={cx('border-t border-slate-800/60', c.selected && 'text-indigo-200 bg-indigo-500/5')}>
                  <td className="py-1.5 pr-2">{c.selected ? '★ ' : ''}{arrow(c.path)}</td>
                  <td className="py-1.5 pr-2">{c.isis_metric}</td>
                  <td className="py-1.5 pr-2">{c.live_score}</td>
                  <td className={cx('py-1.5 font-semibold', c.passed ? 'text-emerald-300' : 'text-rose-300')} title={(c.violations || []).join('; ')}>
                    {c.passed ? 'yes' : 'no'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
    case 'deployment':
      return (
        <div className="space-y-3">
          <div className="bg-slate-950/60 rounded-xl p-2.5 border border-slate-800/80">
            <KV k="status" v={`${o.status || '–'} · ${o.label || ''}`} />
            <KV k="path" v={arrow(o.path)} />
            <KV k="table / mech" v={`${o.table ?? '–'} · ${o.mechanism_note || ''}`} />
            <KV k="traceroute" v={`${arrow(o.verification?.traceroute_routers)} ${o.verification ? (o.verification.matches_policy ? '✓ matches' : '✗ mismatch') : ''}`} />
          </div>
          <div className="space-y-1.5">
            {(o.entries || []).map((e, i) => (
              <div key={i} className="border border-slate-800 bg-slate-950/50 rounded-xl p-2">
                <div className="text-slate-200 mb-1">
                  <b>{e.router}</b> · {e.direction} → {e.next_hop} <span className="text-slate-500">({e.link}, {e.dev})</span>
                </div>
                {e.routes.map((r, j) => <div key={j} className="text-cyan-300/80 text-[10px]">ip route {r}</div>)}
                {e.rules.map((r, j) => <div key={j} className="text-slate-400 text-[10px]">ip rule {r}</div>)}
              </div>
            ))}
          </div>
        </div>
      );
    case 'assurance':
      return (
        <div className="space-y-3">
          <div className="bg-slate-950/60 rounded-xl p-2.5 border border-slate-800/80">
            <KV k="cycle" v={`${o.ts} · ${o.status}`} />
            <KV k="policy path" v={arrow(o.path)} />
            <KV k="traceroute" v={arrow(o.trace)} />
            <KV k="end-to-end ping" v={`RTT ${o.sla?.rtt_avg_ms ?? '–'} ms · loss ${o.sla?.loss_pct}%`} />
          </div>
          <div className="space-y-1.5">
            {(o.checks || []).map((c, i) => (
              <div key={i} className={cx('flex gap-2 items-start border rounded-xl px-2.5 py-1.5', CHECK_CLS[c.state])}>
                <Gauge className="w-3.5 h-3.5 mt-0.5 shrink-0" />
                <b className="w-20 shrink-0">{c.check}</b>
                <span className="w-20 shrink-0">{c.state}</span>
                <span className="text-slate-300">{c.detail}</span>
              </div>
            ))}
          </div>
        </div>
      );
    case 'reevaluation':
      return (
        <div className="space-y-2">
          {[...o].reverse().map((r, i) => (
            <div key={i} className="border border-slate-800 bg-slate-950/50 rounded-xl p-2.5 space-y-1">
              <div className="text-slate-200 flex justify-between">
                <b>{r.outcome}</b>
                <span className="text-slate-500">{formatTime(r.ts)}</span>
              </div>
              <div className="text-cyan-300 text-[10.5px]">{arrow(r.old_path)} ⇒ {arrow(r.new_path)}</div>
              <div className="text-slate-400">{r.trigger} · {r.reason}</div>
              {r.detail && <div className="text-slate-500 text-[10px]">{r.detail}</div>}
            </div>
          ))}
        </div>
      );
    case 'telemetry':
      return (
        <div className="overflow-x-auto">
          <table className="w-full text-[10.5px]">
            <thead>
              <tr className="text-slate-500 text-left border-b border-slate-800">
                <th className="pb-1.5">Link</th>
                <th className="pb-1.5">State</th>
                <th className="pb-1.5">Mbps</th>
                <th className="pb-1.5">Util</th>
                <th className="pb-1.5">RTT</th>
                <th className="pb-1.5">Loss</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(o.links || {}).map(([id, l]) => (
                <tr key={id} className="border-t border-slate-800/60">
                  <td className="py-1 font-semibold">{id}</td>
                  <td className={l.state === 'UP' ? 'text-emerald-300' : 'text-rose-300'}>{l.state}</td>
                  <td>{l.mbps ?? '–'}</td>
                  <td>{l.utilization_pct != null ? `${l.utilization_pct}%` : '–'}</td>
                  <td>{l.rtt_ms ?? '–'}</td>
                  <td>{l.loss_pct ?? '–'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
    default:
      return (
        <pre className="text-[10.5px] text-slate-300 bg-slate-950/70 p-3 rounded-xl border border-slate-800 whitespace-pre-wrap break-all">
          {JSON.stringify(o, null, 2)}
        </pre>
      );
  }
}
