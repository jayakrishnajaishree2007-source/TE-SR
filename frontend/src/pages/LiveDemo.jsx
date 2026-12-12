import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  Presentation, Play, ChevronRight, ChevronLeft, RotateCcw, Network, Route, TrendingUp, ShieldCheck,
  Scissors, Trophy, Loader2, Zap, Clock, Tag, AlertTriangle, CheckCircle2, Radio,
} from 'lucide-react';
import IspBackboneMap from '../components/IspBackboneMap';
import { intentApi } from '../services/intentApi';

/*
 * LiveDemo - a guided, click-through presentation of predictive SR traffic steering on the running ISP lab.
 *
 *   1 The network      22-router ISP backbone, IS-IS + SR-MPLS, live link load on the map
 *   2 Steer            an intent is translated, given an SR path and deployed as an MPLS label stack
 *   3 Predict          a slow fault (packet loss) on a link of that path; the forecaster's risk climbs
 *   4 Steer away       the assurance loop moves the intent before the SLA breaks; then the link really dies
 *   5 Sudden failure   a link on the new path is cut with no warning; reactive fallback for comparison
 *   6 Recap            lead time, reroute times, faults cleared
 *
 * Everything is real: faults go through /api/lab/faults (undone automatically), the risk comes from
 * /api/forecast/links, the path and labels from /api/workflow/deployments.
 */

const DEMO_TEXT = 'Route voice traffic from Central subscribers to South subscribers 1 with low latency, max latency 30 ms';
const DEMO_NAME = 'Live demo: voice Central to South';
const LS_KEY = 'sr_live_demo_intent';
const SLOW_LOSS_PCT = 3;
const FAULT_SECONDS = 300;

const STAGES = [
  { id: 'network', label: 'The network', icon: Network },
  { id: 'steer', label: 'Steer with SR', icon: Route },
  { id: 'predict', label: 'Predict trouble', icon: TrendingUp },
  { id: 'reroute', label: 'Steer away early', icon: ShieldCheck },
  { id: 'cut', label: 'Sudden failure', icon: Scissors },
  { id: 'recap', label: 'Recap', icon: Trophy },
];

const NARRATION = {
  network: {
    title: 'A live ISP backbone',
    say: [
      '22 FRR routers in three PoPs (North, Central, South), running IS-IS with Segment Routing over MPLS.',
      'Every link is shaped to a real capacity, and the colours on the map are live utilisation from the routers.',
      'A link health model trained on this lab’s own telemetry predicts, for every link, whether it will fail or degrade in the next 30 seconds.',
    ],
    next: 'Deploy an intent',
  },
  steer: {
    title: 'Segment Routing steers the traffic',
    say: [
      'The operator types an intent in plain English. It is translated, an SR path is chosen that meets the 30 ms latency target, and it is pushed to the routers.',
      'The head-end router pushes a stack of MPLS labels (segment IDs). Each label names a router to go through, so the packet follows this exact path, not just the IGP shortest path.',
    ],
    next: 'Inject a slow fault',
  },
  predict: {
    title: 'The forecaster sees it coming',
    say: [
      `A link on the path starts dropping ${SLOW_LOSS_PCT}% of packets, like a dirty optic. Nothing is down yet, and the SLA is still met.`,
      'Watch the predicted probability of failure for that link climb past the threshold on the chart.',
      'When trouble is predicted twice in a row, the assurance loop recomputes the path, before any SLA breaks.',
    ],
    next: null,
  },
  reroute: {
    title: 'Traffic moved before the link died',
    say: [
      'Segment Routing only needed a new label stack at the head end: no signalling, no state in the core.',
      'The dashed line is the old path. Now let the prediction come true and take that link down: the intent is no longer on it.',
    ],
    next: 'Cut a link with no warning',
  },
  cut: {
    title: 'And when there is no warning?',
    say: [
      'The old link is repaired. Now a link on the new path is cut instantly, like a fibre cut. No model can predict that.',
      'BFD detects the loss in under a second, IS-IS converges, and the assurance loop moves the intent to the next fallback path.',
      'Compare this reactive reroute with the proactive one: the proactive one happened before anything broke.',
      'The assurance loop samples every 10 s and confirms a violation twice before acting, so expect the policy move about 20-30 s after the cut.',
    ],
    next: 'Show the recap',
  },
  recap: {
    title: 'Predict, then steer',
    say: [
      'The faults have been cleared and the lab is healthy again.',
      'Proactive steering moved the traffic before the failure. Reactive steering is the safety net for what cannot be predicted.',
    ],
    next: null,
  },
};

const now = () => Date.now();
const fmtS = (ms) => (ms == null ? '-' : `${(ms / 1000).toFixed(ms < 10000 ? 1 : 0)} s`);
const pct = (x) => (x == null ? '-' : `${Math.round(x * 100)}%`);
const sameList = (a, b) => (a || []).join('>') === (b || []).join('>');

// The link to break: a core link in the middle of the path (both ends P routers), else the middle link.
function pickLink(dep, exclude = []) {
  const links = (dep?.links || []).filter(l => !exclude.includes(l));
  if (!links.length) return null;
  const core = links.filter(l => /^C\d/.test(l));
  const pool = core.length ? core : links;
  return pool[Math.floor((pool.length - 1) / 2)];
}

function RiskChart({ series, threshold, marks }) {
  const W = 520, H = 170, P = { l: 34, r: 10, t: 10, b: 22 };
  const t0 = series.length ? series[0].t : now();
  const t1 = Math.max(t0 + 60000, series.length ? series[series.length - 1].t : now());
  const x = (t) => P.l + ((t - t0) / (t1 - t0)) * (W - P.l - P.r);
  const y = (p) => P.t + (1 - p) * (H - P.t - P.b);
  const line = (k) => series.map((s, i) => `${i ? 'L' : 'M'}${x(s.t).toFixed(1)},${y(s[k] || 0).toFixed(1)}`).join(' ');
  const area = series.length ? `${line('p')} L${x(series[series.length - 1].t)},${y(0)} L${x(series[0].t)},${y(0)} Z` : '';
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full h-auto" role="img" aria-label="Predicted failure probability over time">
      <defs>
        <linearGradient id="riskfill" x1="0" x2="0" y1="0" y2="1">
          <stop offset="0%" stopColor="#f43f5e" stopOpacity="0.45" />
          <stop offset="100%" stopColor="#f43f5e" stopOpacity="0" />
        </linearGradient>
      </defs>
      {[0, 0.25, 0.5, 0.75, 1].map(g => (
        <g key={g}>
          <line x1={P.l} x2={W - P.r} y1={y(g)} y2={y(g)} stroke="#1e293b" />
          <text x={P.l - 6} y={y(g) + 3} textAnchor="end" fontSize="9" fill="#64748b">{Math.round(g * 100)}%</text>
        </g>
      ))}
      {threshold != null && (
        <g>
          <line x1={P.l} x2={W - P.r} y1={y(threshold)} y2={y(threshold)} stroke="#fbbf24" strokeDasharray="5 4" />
          <text x={W - P.r} y={y(threshold) - 4} textAnchor="end" fontSize="9" fill="#fbbf24">alarm threshold</text>
        </g>
      )}
      {(marks || []).filter(m => m.t >= t0).map(m => (
        <g key={m.label}>
          <line x1={x(m.t)} x2={x(m.t)} y1={P.t} y2={H - P.b} stroke={m.color} strokeDasharray="3 3" />
          <text x={x(m.t) + 3} y={P.t + 9} fontSize="9" fill={m.color}>{m.label}</text>
        </g>
      ))}
      {series.length > 0 && (
        <>
          <path d={area} fill="url(#riskfill)" />
          <path d={line('p_degrade')} fill="none" stroke="#fbbf24" strokeWidth="1.5" opacity="0.7" />
          <path d={line('p')} fill="none" stroke="#f43f5e" strokeWidth="2.5" strokeLinejoin="round" />
          <circle cx={x(series[series.length - 1].t)} cy={y(series[series.length - 1].p || 0)} r="4" fill="#f43f5e" className="animate-pulse" />
        </>
      )}
      <text x={P.l} y={H - 6} fontSize="9" fill="#64748b">fault</text>
      <text x={W - P.r} y={H - 6} textAnchor="end" fontSize="9" fill="#64748b">{Math.round((t1 - t0) / 1000)} s</text>
    </svg>
  );
}

function Kpi({ icon: Icon, label, value, hint, tone = 'text-cyan-300' }) {
  return (
    <div className="glass-panel rounded-2xl border border-slate-800 p-4">
      <div className="flex items-center gap-2 text-[10.5px] uppercase tracking-wider text-slate-500 font-bold">
        <Icon className="w-3.5 h-3.5" />{label}
      </div>
      <div className={`text-2xl font-bold mt-1 font-['Outfit',sans-serif] ${tone}`}>{value}</div>
      {hint && <div className="text-[11px] text-slate-500 mt-0.5">{hint}</div>}
    </div>
  );
}

function LabelStack({ policies }) {
  if (!policies?.length) return <div className="text-[11px] text-slate-500">Waiting for the SR policy…</div>;
  return (
    <div className="space-y-2">
      {policies.map((p, i) => {
        const labels = p.labels || p.pushed || p.segments || [];
        return (
          <div key={i} className="text-[11px]">
            <div className="text-slate-400 mb-1">
              <span className="text-slate-200 font-semibold">{p.headend}</span> pushes
              {p.direction && <span className="text-slate-500"> ({p.direction})</span>}
              {p.color != null && <span className="text-slate-500"> · color {p.color}</span>}
            </div>
            <div className="flex flex-wrap items-center gap-1">
              {(Array.isArray(labels) ? labels : [labels]).map((l, j) => (
                <span key={j} className="demo-label px-2 py-0.5 rounded-md bg-indigo-500/15 border border-indigo-400/40 text-indigo-200 font-mono font-bold"
                      style={{ animationDelay: `${j * 120}ms` }}>
                  {typeof l === 'object' ? (l.label ?? l.sid ?? JSON.stringify(l)) : l}
                </span>
              ))}
              <span className="text-slate-500 ml-1">→ {p.endpoint || p.egress}</span>
            </div>
          </div>
        );
      })}
    </div>
  );
}

export default function LiveDemo() {
  const [stage, setStage] = useState(0);
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState(null);
  const [intentId, setIntentId] = useState(() => { try { return localStorage.getItem(LS_KEY) || ''; } catch { return ''; } });
  const [deps, setDeps] = useState([]);
  const [dataplane, setDataplane] = useState(null);
  const [cooldown, setCooldown] = useState(45);
  const [tick, setTick] = useState(0);
  const [forecast, setForecast] = useState(null);
  const [faults, setFaults] = useState([]);
  const [events, setEvents] = useState([]);
  const [log, setLog] = useState([]);
  const [seriesBy, setSeriesBy] = useState({});         // link -> [{t, p, p_degrade}]
  const [m, setM] = useState({});                       // milestones: { tStart, tFault, tPredicted, tRerouted, tKill, tCut, tReactive }
  const [watch, setWatch] = useState({ target: null, cut: null, oldPath: null, cutPath: null });
  const fcBusy = useRef(false);

  const dep = useMemo(() => deps.find(d => d.intent_id === intentId) || null, [deps, intentId]);
  const S = STAGES[stage].id;
  const say = (text, tone = 'info') => setLog(l => [...l, { t: now(), text, tone }]);
  const mark = (k) => setM(x => (x[k] ? x : { ...x, [k]: now() }));

  // ------------------------------------------------------------------ polling
  const loadFast = useCallback(async () => {
    try {
      const [d, f] = await Promise.all([intentApi.deployments(), intentApi.faults().catch(() => ({ active: [] }))]);
      setDeps(d.deployments || []); setDataplane(d.dataplane?.mode || null);
      if (d.config?.cooldown_sec != null) setCooldown(Number(d.config.cooldown_sec)); setFaults(f.active || []);
    } catch (e) { setError(e.message); }
  }, []);
  const loadForecast = useCallback(async () => {
    if (fcBusy.current) return;
    fcBusy.current = true;
    try { setForecast(await intentApi.forecastLinks()); } catch { /* forecaster optional */ } finally { fcBusy.current = false; }
  }, []);
  useEffect(() => {
    loadFast(); loadForecast();
    const a = setInterval(loadFast, 2500);
    const b = setInterval(loadForecast, 4000);
    return () => { clearInterval(a); clearInterval(b); };
  }, [loadFast, loadForecast]);
  useEffect(() => {
    if (!intentId) return undefined;
    const load = () => intentApi.assurance(intentId).then(r => setEvents(r.events || [])).catch(() => {});
    load();
    const t = setInterval(load, 4000);
    return () => clearInterval(t);
  }, [intentId]);

  // record the risk of the watched link while a fault is on
  const watched = S === 'cut' ? (watch.cut || watch.target) : watch.target;
  const series = seriesBy[watched] || [];
  useEffect(() => {
    if (!m.tFault || S === 'recap') return;
    setSeriesBy(all => {
      const out = { ...all };
      for (const [link, from] of [[watch.target, m.tFault], [watch.cut, m.tCut]]) {
        const r = link && from && forecast?.links?.[link];
        if (!r) continue;
        const s = out[link] || [];
        const last = s[s.length - 1];
        if (last && now() - last.t < 1500) continue;
        out[link] = [...s, { t: now(), p: r.p_fail || 0, p_degrade: r.p_degrade || 0 }].slice(-200);
      }
      return out;
    });
  }, [forecast, watch, m.tFault, m.tCut, S]);

  // the assurance loop's own forecast alarm for the target link counts as the prediction too
  useEffect(() => {
    if (!m.tFault || m.tPredicted || !watch.target) return;
    const hit = events.find(e => /^ASSURANCE_/.test(e.event) && (e.detail || '').includes(`trouble on ${watch.target}`)
      && Date.parse(e.ts) >= m.tFault - 1000);
    if (hit) {
      setM(x => (x.tPredicted ? x : { ...x, tPredicted: Date.parse(hit.ts) }));
    }
  }, [events, m.tFault, m.tPredicted, watch.target]); // eslint-disable-line react-hooks/exhaustive-deps

  // milestones driven by live data
  const tgt = watch.target ? forecast?.links?.[watch.target] : null;
  useEffect(() => {
    if (m.tFault && !m.tKill && tgt && ['FAIL_PREDICTED', 'DEGRADE_PREDICTED'].includes(tgt.outlook) && !m.tPredicted) {
      mark('tPredicted');
      say(`Forecaster flags ${watch.target}: P(fail) ${pct(tgt.p_fail)}, outlook ${tgt.outlook.replace('_', ' ').toLowerCase()}`, 'warn');
    }
  }, [tgt, m.tFault, m.tKill, m.tPredicted]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (S === 'predict' && m.tFault && dep && watch.target && !dep.links.includes(watch.target)) {
      mark('tRerouted');
      say(`Proactive reroute: ${dep.path.join(' → ')} (off ${watch.target})`, 'good');
      setStage(STAGES.findIndex(s => s.id === 'reroute'));
    }
    if (S === 'cut' && m.tCut && watch.cut && !m.tReactive && (!dep || !dep.links.includes(watch.cut))) {
      mark('tReactive');
      say(dep ? `Reactive reroute: ${dep.path.join(' → ')} (off ${watch.cut})`
              : `No SR fallback left: policy withdrawn, IS-IS carries the traffic around ${watch.cut}`, 'good');
    }
  }, [S, dep, watch, m.tFault, m.tCut, m.tReactive]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => { const t = setInterval(() => setTick(x => x + 1), 1000); return () => clearInterval(t); }, []);
  // the assurance loop will not move an intent twice within its cooldown: wait it out before the sudden cut
  const cutWait = m.tRerouted ? Math.max(0, Math.ceil((m.tRerouted + cooldown * 1000 + 3000 - now()) / 1000)) : 0;

  // ------------------------------------------------------------------ actions
  const run = async (label, fn) => {
    setBusy(label); setError(null);
    try { await fn(); await loadFast(); } catch (e) { setError(e.message); say(`Error: ${e.message}`, 'bad'); } finally { setBusy(null); }
  };

  const deployIntent = () => run('Deploying the intent…', async () => {
    const d0 = (await intentApi.deployments()).deployments || [];
    const mine = (await intentApi.list({ limit: 100 }).catch(() => ({ items: [] }))).items || [];
    const existing = d0.find(d => d.intent_id === intentId) ||
      d0.find(d => mine.some(i => i.id === d.intent_id && i.name === DEMO_NAME));
    if (existing) {
      setIntentId(existing.intent_id); try { localStorage.setItem(LS_KEY, existing.intent_id); } catch { /* private mode */ }
      say('Demo intent already deployed, reusing it'); return;
    }
    say(`Intent: "${DEMO_TEXT}"`);
    const sub = await intentApi.submit(DEMO_TEXT, DEMO_NAME);
    const id = sub?.intents?.[0]?.id;
    if (!id) throw new Error('The backend did not create an intent.');
    setIntentId(id); try { localStorage.setItem(LS_KEY, id); } catch { /* private mode */ }
    say('Translated; computing the SR path with live telemetry');
    await intentApi.computePath(id);
    await intentApi.deploy(id);
    say('Deployed as SR-MPLS policy on the head ends', 'good');
  });

  const injectSlow = () => run('Injecting a slow fault…', async () => {
    const link = pickLink(dep);
    if (!link) throw new Error('The intent has no link to break yet; wait for its deployment to show.');
    setWatch(w => ({ ...w, target: link, oldPath: dep.path }));
    await intentApi.startFault({ link, kind: 'loss', level: SLOW_LOSS_PCT, seconds: FAULT_SECONDS });
    mark('tFault');
    say(`${SLOW_LOSS_PCT}% packet loss on ${link} (slowly failing optic)`, 'warn');
  });

  const worsen = () => run('Making it worse…', async () => {
    await intentApi.startFault({ link: watch.target, kind: 'loss', level: 8, seconds: FAULT_SECONDS });
    say(`Loss on ${watch.target} raised to 8%`, 'warn');
  });

  const killOld = () => run('Taking the old link down…', async () => {
    await intentApi.startFault({ link: watch.target, kind: 'down', seconds: 25 });
    mark('tKill');
    say(`${watch.target} goes down (back in 25 s). The intent was already moved off it.`, 'bad');
  });

  const cutNew = () => run('Cutting a link…', async () => {
    if (watch.target && faults.some(f => f.link === watch.target)) {
      await intentApi.clearFault(watch.target);
      say(`${watch.target} repaired and back up`, 'good');
      await new Promise(r => setTimeout(r, 4000));
    }
    const link = pickLink(dep, [watch.target]);
    if (!link) throw new Error('No other link on the current path to cut.');
    setWatch(w => ({ ...w, cut: link, cutPath: dep.path }));
    await intentApi.startFault({ link, kind: 'down', seconds: 120 });
    mark('tCut');
    say(`${link} cut with no warning`, 'bad');
    say('Packets keep flowing: BFD sees the loss in about 1 s and IS-IS routes around it; the SR policy is recomputed next', 'info');
  });

  const clearAll = () => run('Clearing faults…', async () => {
    await intentApi.clearFault();
    say('All faults cleared, lab healthy', 'good');
  });

  const reset = () => run('Resetting…', async () => {
    await intentApi.clearFault().catch(() => {});
    setStage(0); setM({}); setSeriesBy({}); setLog([]); setWatch({ target: null, cut: null, oldPath: null, cutPath: null });
  });

  const go = async (i) => {
    const next = STAGES[i]?.id;
    if (!next) return;
    if (!m.tStart) mark('tStart');
    setStage(i);
    if (next === 'steer' && !dep) await deployIntent();
    if (next === 'predict' && !m.tFault) await injectSlow();
    if (next === 'cut' && !m.tCut) await cutNew();
    if (next === 'recap') await clearAll();
  };

  // keyboard: right arrow / space = next, left = back (presenter clickers send these)
  useEffect(() => {
    const onKey = (e) => {
      if (['INPUT', 'TEXTAREA', 'SELECT'].includes(e.target.tagName) || busy) return;
      if (e.key === 'ArrowRight' || e.key === 'PageDown') { e.preventDefault(); if (NARRATION[S].next) go(stage + 1); }
      if (e.key === 'ArrowLeft' || e.key === 'PageUp') { e.preventDefault(); setStage(s => Math.max(0, s - 1)); }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  });

  // ------------------------------------------------------------------ view
  const n = NARRATION[S];
  const t0 = m.tStart || (log[0]?.t) || now();
  const since = (t) => (t ? `t+${Math.round((t - t0) / 1000)} s` : '');
  const thr = forecast?.model?.thresholds?.FAIL;
  const showOld = (S === 'reroute' || S === 'cut' || S === 'recap') && watch.oldPath && dep && !sameList(watch.oldPath, dep.path);
  const altPath = S === 'cut' && watch.cutPath && dep && !sameList(watch.cutPath, dep.path) ? watch.cutPath : showOld ? watch.oldPath : [];
  const liveRisk = watched && forecast?.links?.[watched];
  const backendEvents = events
    .map(e => ({ ...e, ms: Date.parse(e.ts) }))
    .filter(e => !Number.isNaN(e.ms) && e.ms >= t0 - 5000 && /ASSURANCE_|REEVALUATED_/.test(e.event))
    .map(e => ({ t: e.ms, text: `${e.event.replace(/_/g, ' ').toLowerCase()}${e.detail ? `: ${e.detail}` : ''}`, tone: /VIOLATED/.test(e.event) ? 'bad' : /REROUTED/.test(e.event) ? 'good' : /RISK/.test(e.event) ? 'warn' : 'info', backend: true }));
  const timeline = [...log, ...backendEvents].sort((a, b) => b.t - a.t).slice(0, 40);
  const toneCls = { info: 'text-slate-300', warn: 'text-amber-300', bad: 'text-rose-300', good: 'text-emerald-300' };
  const toneDot = { info: 'bg-slate-500', warn: 'bg-amber-400', bad: 'bg-rose-500', good: 'bg-emerald-400' };
  void tick;
  const lead = m.tRerouted && m.tKill ? m.tKill - m.tRerouted : null;

  return (
    <div className="space-y-5 max-w-[1500px] mx-auto font-sans pb-12">
      <style>{`
        @keyframes demoPop { from { transform: translateY(6px) scale(.9); opacity: 0 } to { transform: none; opacity: 1 } }
        .demo-label { animation: demoPop .45s cubic-bezier(.2,.9,.3,1.3) both }
        @keyframes demoFade { from { opacity: 0; transform: translateY(4px) } to { opacity: 1; transform: none } }
        .demo-fade { animation: demoFade .35s ease-out both }
      `}</style>

      {/* HEADER + STEPPER */}
      <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-4 border-b border-slate-800/80 pb-5">
        <div>
          <div className="flex items-center gap-2 mb-1.5">
            <span className="px-2.5 py-0.5 rounded-md text-[10.5px] font-bold tracking-wider bg-fuchsia-500/10 text-fuchsia-300 border border-fuchsia-500/25">
              LIVE ON THE LAB
            </span>
            {faults.length > 0 && (
              <span className="px-2 py-0.5 rounded-md text-[10.5px] font-bold bg-rose-500/10 text-rose-300 border border-rose-500/30 flex items-center gap-1">
                <Zap className="w-3 h-3" />{faults.map(f => `${f.link} ${f.kind}`).join(', ')}
              </span>
            )}
          </div>
          <h1 className="text-2xl font-bold text-slate-100 font-['Outfit',sans-serif] tracking-tight flex items-center gap-2.5">
            <Presentation className="w-6 h-6 text-fuchsia-400" />
            Predict, then steer
          </h1>
          <p className="text-slate-400 text-xs mt-0.5 max-w-2xl">
            Traffic prediction and Segment Routing traffic steering, step by step on the running ISP lab. Use Next or the right arrow key.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button onClick={reset} disabled={!!busy} className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border border-slate-700 text-slate-300 hover:bg-slate-800 text-xs disabled:opacity-50">
            <RotateCcw className="w-3.5 h-3.5" />Reset
          </button>
          <button onClick={() => setStage(s => Math.max(0, s - 1))} disabled={stage === 0 || !!busy}
                  className="inline-flex items-center gap-1 px-3 py-2 rounded-xl border border-slate-700 text-slate-300 hover:bg-slate-800 text-xs disabled:opacity-40">
            <ChevronLeft className="w-3.5 h-3.5" />Back
          </button>
          {n.next ? (
            <button onClick={() => go(stage + 1)} disabled={!!busy || (S === 'reroute' && cutWait > 0)}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-fuchsia-600 hover:bg-fuchsia-500 text-white text-xs font-semibold shadow-lg shadow-fuchsia-900/40 border border-fuchsia-400/30 disabled:opacity-60">
              {busy ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : stage === 0 ? <Play className="w-3.5 h-3.5" /> : <ChevronRight className="w-3.5 h-3.5" />}
              {busy || (S === 'reroute' && cutWait > 0 ? `${n.next} (ready in ${cutWait} s)` : n.next)}
            </button>
          ) : S === 'predict' ? (
            <span className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-amber-500/10 border border-amber-500/30 text-amber-200 text-xs">
              <Loader2 className="w-3.5 h-3.5 animate-spin" />Waiting for the assurance loop to steer…
            </span>
          ) : null}
        </div>
      </div>

      <ol className="grid grid-cols-3 md:grid-cols-6 gap-2">
        {STAGES.map((s, i) => {
          const done = i < stage, on = i === stage;
          return (
            <li key={s.id}>
              <button onClick={() => (i <= stage ? setStage(i) : null)} disabled={i > stage}
                      className={`w-full flex items-center gap-2 px-3 py-2 rounded-xl border text-[11px] font-semibold transition ${on ? 'bg-fuchsia-500/15 border-fuchsia-400/50 text-fuchsia-100' : done ? 'bg-emerald-500/5 border-emerald-500/30 text-emerald-300' : 'border-slate-800 text-slate-500'}`}>
                {done ? <CheckCircle2 className="w-3.5 h-3.5 shrink-0" /> : <s.icon className="w-3.5 h-3.5 shrink-0" />}
                <span className="truncate">{i + 1}. {s.label}</span>
              </button>
            </li>
          );
        })}
      </ol>

      {error && <div className="glass-panel p-3 rounded-xl border border-rose-500/40 text-rose-300 text-xs">{error}</div>}

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-5">
        {/* MAP */}
        <div className="xl:col-span-2 glass-panel rounded-2xl border border-slate-800 overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 border-b border-slate-800 text-[11px]">
            <span className="text-slate-300 font-bold uppercase tracking-wider">ISP backbone, live</span>
            <span className="flex items-center gap-3 text-slate-400">
              {dep && <span><span className="inline-block w-3 h-0.5 bg-cyan-400 align-middle mr-1" />SR path {dep.path.join(' → ')}</span>}
              {altPath.length > 0 && <span><span className="inline-block w-3 border-t border-dashed border-purple-400 align-middle mr-1" />previous path</span>}
            </span>
          </div>
          <div className="h-[560px]">
            <IspBackboneMap apiBase="/api" activePath={dep?.path || []} altPath={altPath} showAlt={altPath.length > 0}
                            isLive dataplaneMode={dataplane} focusPath={!!dep && S !== 'network'} showZones showMetrics className="h-full" />
          </div>
        </div>

        {/* NARRATION */}
        <div className="space-y-5">
          <div key={S} className="demo-fade glass-panel rounded-2xl border border-fuchsia-500/30 p-5 bg-gradient-to-br from-fuchsia-500/5 to-transparent">
            <div className="text-[10.5px] font-bold uppercase tracking-wider text-fuchsia-300">Step {stage + 1} of {STAGES.length}</div>
            <h2 className="text-lg font-bold text-slate-100 font-['Outfit',sans-serif] mt-1">{n.title}</h2>
            <ul className="mt-3 space-y-2">
              {n.say.map((s, i) => (
                <li key={i} className="flex gap-2 text-[12.5px] leading-relaxed text-slate-300">
                  <span className="mt-2 w-1.5 h-1.5 rounded-full bg-fuchsia-400 shrink-0" />{s}
                </li>
              ))}
            </ul>
            {S === 'predict' && (
              <button onClick={worsen} disabled={!!busy || !watch.target}
                      className="mt-4 text-[11px] px-3 py-1.5 rounded-lg border border-amber-500/40 text-amber-200 hover:bg-amber-500/10 disabled:opacity-50">
                Taking long? Raise the loss to 8%
              </button>
            )}
            {S === 'reroute' && (
              <button onClick={killOld} disabled={!!busy || !!m.tKill}
                      className="mt-4 inline-flex items-center gap-1.5 text-[11px] px-3 py-1.5 rounded-lg bg-rose-600/80 hover:bg-rose-500 text-white font-semibold disabled:opacity-50">
                <Scissors className="w-3.5 h-3.5" />{m.tKill ? `${watch.target} is down` : `Let it fail: take ${watch.target} down`}
              </button>
            )}
          </div>

          {(S === 'steer' || S === 'network') && dep && (
            <div className="demo-fade glass-panel rounded-2xl border border-slate-800 p-5">
              <div className="flex items-center gap-2 text-[11px] font-bold uppercase text-slate-300 mb-3"><Tag className="w-4 h-4 text-indigo-300" />SR-MPLS label stack</div>
              <LabelStack policies={dep.sr_policies} />
              <div className="mt-3 text-[11px] text-slate-500">Dataplane: {dep.mechanism || 'sr-mpls'} · status {dep.status || 'checking'}</div>
            </div>
          )}

          {['predict', 'reroute', 'cut', 'recap'].includes(S) && (
            <div className="demo-fade glass-panel rounded-2xl border border-slate-800 p-5">
              <div className="flex items-center justify-between mb-2">
                <span className="flex items-center gap-2 text-[11px] font-bold uppercase text-slate-300"><TrendingUp className="w-4 h-4 text-rose-400" />Predicted risk on {watched || '…'}</span>
                {liveRisk && <span className="text-[11px] font-mono text-rose-300">P(fail) {pct(liveRisk.p_fail)}</span>}
              </div>
              <RiskChart series={series} threshold={thr}
                         marks={[
                           m.tPredicted && { t: m.tPredicted, label: 'predicted', color: '#fbbf24' },
                           m.tRerouted && { t: m.tRerouted, label: 'steered', color: '#34d399' },
                           m.tKill && { t: m.tKill, label: 'link down', color: '#f43f5e' },
                           m.tReactive && { t: m.tReactive, label: 'rerouted', color: '#34d399' },
                         ].filter(Boolean)} />
              {liveRisk?.now && (
                <div className="text-[11px] text-slate-500 mt-1 font-mono">
                  now: util {liveRisk.now.utilization_pct}% · loss {liveRisk.now.loss_pct}% · RTT ×{liveRisk.now.rtt_x_baseline}
                </div>
              )}
              {!forecast?.model?.available && <div className="text-[11px] text-amber-300 mt-1">Forecaster not available on this backend.</div>}
            </div>
          )}

          <div className="glass-panel rounded-2xl border border-slate-800 p-5">
            <div className="flex items-center gap-2 text-[11px] font-bold uppercase text-slate-300 mb-3"><Radio className="w-4 h-4 text-cyan-400" />Timeline</div>
            {!timeline.length && <div className="text-[11px] text-slate-500">Press {NARRATION.network.next} to begin.</div>}
            <ol className="space-y-1.5 max-h-56 overflow-y-auto pr-1">
              {timeline.map((e, i) => (
                <li key={`${e.t}-${i}`} className="demo-fade flex gap-2 text-[11px]">
                  <span className={`mt-1.5 w-1.5 h-1.5 rounded-full shrink-0 ${toneDot[e.tone]}`} />
                  <span className="text-slate-500 font-mono w-14 shrink-0">{since(e.t)}</span>
                  <span className={`${toneCls[e.tone]} ${e.backend ? 'italic' : ''}`}>{e.text}</span>
                </li>
              ))}
            </ol>
          </div>
        </div>
      </div>

      {/* KPIs */}
      {m.tFault && (
        <div className="demo-fade grid grid-cols-2 lg:grid-cols-4 gap-4">
          <Kpi icon={AlertTriangle} label="Fault to prediction" value={fmtS(m.tPredicted && m.tPredicted - m.tFault)}
               hint={m.tPredicted ? 'while the link was still up' : 'watching the forecaster…'} tone="text-amber-300" />
          <Kpi icon={ShieldCheck} label="Fault to proactive steer" value={fmtS(m.tRerouted && m.tRerouted - m.tFault)}
               hint="new SR label stack, before the SLA broke" tone="text-emerald-300" />
          <Kpi icon={Clock} label="Steered ahead of failure" value={lead != null ? fmtS(lead) : '-'}
               hint={lead != null ? `${watch.target} died after the traffic had left` : 'take the old link down to measure'} tone="text-cyan-300" />
          <Kpi icon={Scissors} label="Sudden cut to reroute" value={fmtS(m.tReactive && m.tCut && m.tReactive - m.tCut)}
               hint="reactive fallback, no warning possible" tone="text-rose-300" />
        </div>
      )}
    </div>
  );
}
