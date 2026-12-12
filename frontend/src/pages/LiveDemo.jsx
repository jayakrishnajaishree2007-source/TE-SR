import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  Presentation, Play, ChevronRight, ChevronLeft, RotateCcw, Network, Route, TrendingUp, ShieldCheck,
  Scissors, Trophy, Loader2, Zap, Clock, Tag, AlertTriangle, CheckCircle2, Radio, Maximize2, Minimize2,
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
      {(marks || []).filter(m => m.t >= t0).map((m, i) => (
        <g key={m.label}>
          <line x1={x(m.t)} x2={x(m.t)} y1={P.t} y2={H - P.b} stroke={m.color} strokeDasharray="3 3" />
          <text x={x(m.t) + 3} y={P.t + 9 + i * 11} fontSize="9" fill={m.color}>{m.label}</text>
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

// ---------------------------------------------------------------- presentation widgets

function useCountUp(target, ms = 900) {
  const [v, setV] = useState(target);
  const from = useRef(target);
  useEffect(() => {
    if (target == null || Number.isNaN(target)) { setV(target); return undefined; }
    const start = performance.now(), a = from.current ?? 0;
    let raf;
    const step = (t) => {
      const k = Math.min(1, (t - start) / ms), e = 1 - Math.pow(1 - k, 3);
      setV(a + (target - a) * e);
      if (k < 1) raf = requestAnimationFrame(step); else from.current = target;
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [target, ms]);
  return v;
}

// Semicircle gauge of the predicted probability of failure, with the alarm threshold marked.
function RiskGauge({ p, threshold, link, outlook }) {
  const v = useCountUp(p == null ? 0 : p * 100, 700);
  const R = 92, cx = 120, cy = 112;
  const ang = (x) => Math.PI * (1 - Math.max(0, Math.min(100, x)) / 100);
  const pt = (x, r = R) => [cx + r * Math.cos(ang(x)), cy - r * Math.sin(ang(x))];
  const arc = (x) => { const [x1, y1] = pt(0); const [x2, y2] = pt(x); return `M${x1},${y1} A${R},${R} 0 0 1 ${x2},${y2}`; };
  const hot = threshold != null && v >= threshold * 100;
  const color = v >= 75 ? '#f43f5e' : v >= 40 ? '#fbbf24' : '#34d399';
  const [nx, ny] = pt(v, R - 24);
  const [tx1, ty1] = pt((threshold ?? 0) * 100, R - 16);
  const [tx2, ty2] = pt((threshold ?? 0) * 100, R + 14);
  return (
    <div className="relative">
      <svg viewBox="0 0 240 140" className="w-full max-w-[340px] mx-auto block" role="img" aria-label={`Predicted failure probability ${Math.round(v)}%`}>
        <defs>
          <linearGradient id="gaugeGrad" x1="0" x2="1">
            <stop offset="0%" stopColor="#34d399" /><stop offset="55%" stopColor="#fbbf24" /><stop offset="100%" stopColor="#f43f5e" />
          </linearGradient>
          <filter id="gaugeGlow"><feGaussianBlur stdDeviation="4" /></filter>
        </defs>
        <path d={arc(100)} fill="none" stroke="#1e293b" strokeWidth="16" strokeLinecap="round" />
        {v > 0.5 && <path d={arc(v)} fill="none" stroke="url(#gaugeGrad)" strokeWidth="16" strokeLinecap="round" />}
        {hot && <path d={arc(v)} fill="none" stroke={color} strokeWidth="16" strokeLinecap="round" opacity="0.5" filter="url(#gaugeGlow)" className="demo-pulse" />}
        {threshold != null && <line x1={tx1} y1={ty1} x2={tx2} y2={ty2} stroke="#fbbf24" strokeWidth="2.5" strokeDasharray="3 2" />}
        <line x1={cx} y1={cy} x2={nx} y2={ny} stroke="#e2e8f0" strokeWidth="3" strokeLinecap="round" style={{ transition: 'all .3s' }} />
        <circle cx={cx} cy={cy} r="7" fill="#0f172a" stroke="#e2e8f0" strokeWidth="2.5" />
        <text x={cx} y={cy - 32} textAnchor="middle" fontSize="34" fontWeight="800" fill={color} fontFamily="Outfit, sans-serif">{Math.round(v)}%</text>
        <text x="22" y="134" fontSize="9" fill="#64748b">0%</text>
        <text x="218" y="134" fontSize="9" fill="#64748b" textAnchor="end">100%</text>
      </svg>
      <div className="text-center -mt-1">
        <div className="text-[11px] uppercase tracking-[0.2em] text-slate-500 font-bold">P(fail in next 30 s) · link {link || '-'}</div>
        {outlook && (
          <div className={`inline-flex mt-2 px-3 py-1 rounded-full text-xs font-bold border ${hot ? 'bg-rose-500/15 border-rose-500/50 text-rose-200 demo-pulse' : 'bg-emerald-500/10 border-emerald-500/30 text-emerald-300'}`}>
            {outlook.replace(/_/g, ' ').toLowerCase()}
          </div>
        )}
        {S !== 'recap' && kpis}
      </div>
    </div>
  );
}

// A packet as the head end sends it: one MPLS label per segment, then the IP header and the voice payload.
function PacketStack({ policy, path }) {
  if (!policy) return <div className="text-sm text-slate-500">Waiting for the SR policy…</div>;
  const labels = (policy.pushed && policy.pushed.length ? policy.pushed : policy.labels) || [];
  const segs = policy.segments || [];
  const sidOf = (r) => { const i = segs.indexOf(r); return i >= 0 ? (policy.labels || [])[i] : null; };
  return (
    <div>
      <div className="flex items-stretch gap-1.5 overflow-x-auto pb-1">
        {labels.map((l, i) => (
          <div key={`${l}-${i}`} className="demo-label shrink-0 rounded-xl border border-indigo-400/50 bg-gradient-to-b from-indigo-500/30 to-indigo-500/10 px-3 py-2 text-center shadow-lg shadow-indigo-900/30"
               style={{ animationDelay: `${i * 160}ms` }}>
            <div className="text-[9px] uppercase tracking-widest text-indigo-300/80 font-bold">{i === 0 ? 'top label' : 'label'}</div>
            <div className="text-xl font-extrabold font-mono text-indigo-100">{l}</div>
          </div>
        ))}
        <div className="demo-label shrink-0 rounded-xl border border-sky-400/40 bg-sky-500/10 px-3 py-2 text-center" style={{ animationDelay: `${labels.length * 160}ms` }}>
          <div className="text-[9px] uppercase tracking-widest text-sky-300/80 font-bold">IP header</div>
          <div className="text-sm font-bold font-mono text-sky-100 mt-1">10.100.4 → 10.100.6</div>
        </div>
        <div className="demo-label shrink-0 flex-1 min-w-[90px] rounded-xl border border-emerald-400/30 bg-emerald-500/10 px-3 py-2 text-center" style={{ animationDelay: `${(labels.length + 1) * 160}ms` }}>
          <div className="text-[9px] uppercase tracking-widest text-emerald-300/80 font-bold">payload</div>
          <div className="text-sm font-bold text-emerald-100 mt-1">voice (RTP)</div>
        </div>
      </div>
      <div className="mt-4 flex flex-wrap items-center gap-1.5">
        {(path || []).map((r, i) => {
          const sid = sidOf(r);
          return (
            <React.Fragment key={r}>
              {i > 0 && <ChevronRight className="w-4 h-4 text-cyan-500/70" />}
              <span className={`px-2.5 py-1 rounded-lg border text-sm font-bold ${sid != null ? 'border-indigo-400/50 bg-indigo-500/10 text-indigo-100' : 'border-slate-700 bg-slate-900/60 text-slate-300'}`}>
                {r}{sid != null && <span className="ml-1.5 text-[11px] font-mono text-indigo-300">{sid}</span>}
              </span>
            </React.Fragment>
          );
        })}
      </div>
      <div className="mt-2 text-xs text-slate-500">Highlighted routers are named by a label; the hops in between follow IS-IS.</div>
    </div>
  );
}

function PathRow({ tone, title, path, broken, labels }) {
  const c = tone === 'old' ? { ring: 'border-rose-500/40 bg-rose-500/5', chip: 'border-rose-400/40 text-rose-200', head: 'text-rose-300' }
    : { ring: 'border-emerald-500/40 bg-emerald-500/5', chip: 'border-emerald-400/40 text-emerald-100', head: 'text-emerald-300' };
  return (
    <div className={`rounded-xl border p-3 ${c.ring}`}>
      <div className={`text-[11px] uppercase tracking-wider font-bold ${c.head}`}>{title}</div>
      <div className="flex flex-wrap items-center gap-1 mt-2">
        {(path || []).map((r, i) => (
          <React.Fragment key={`${r}-${i}`}>
            {i > 0 && <span className={`w-5 h-0.5 ${tone === 'old' && broken && broken.includes(`${path[i - 1]}-${r}`) ? 'bg-rose-500 demo-pulse' : tone === 'old' ? 'bg-rose-400/40' : 'bg-emerald-400 demo-flow'}`} />}
            <span className={`px-2 py-0.5 rounded-md border text-sm font-bold bg-slate-950/60 ${c.chip}`}>{r}</span>
          </React.Fragment>
        ))}
      </div>
      {labels?.length > 0 && <div className="mt-2 text-xs font-mono text-slate-400">labels {labels.join(' · ')}</div>}
    </div>
  );
}

function BigKpi({ icon: Icon, label, ms, hint, tone, glow }) {
  const v = useCountUp(ms == null ? null : ms / 1000, 1100);
  return (
    <div className={`relative overflow-hidden rounded-2xl border p-5 bg-slate-950/70 ${ms != null ? glow : 'border-slate-800'}`}>
      {ms != null && <div className={`absolute -top-10 -right-10 w-32 h-32 rounded-full blur-3xl opacity-30 ${tone.replace('text-', 'bg-')}`} />}
      <div className="flex items-center gap-2 text-[11px] uppercase tracking-[0.15em] text-slate-400 font-bold"><Icon className="w-4 h-4" />{label}</div>
      <div className={`mt-2 font-extrabold font-['Outfit',sans-serif] leading-none ${ms != null ? `text-5xl ${tone}` : 'text-4xl text-slate-700'}`}>
        {ms != null && v != null ? <>{v.toFixed(v < 10 ? 1 : 0)}<span className="text-2xl ml-1 opacity-80">s</span></> : <span className="demo-shimmer">--</span>}
      </div>
      <div className="text-xs text-slate-400 mt-2">{hint}</div>
    </div>
  );
}

const HEADLINE = {
  network: { text: 'Live ISP backbone, 22 routers', tone: 'from-cyan-300 to-sky-400' },
  steer: { text: 'SR labels pin the voice traffic to its path', tone: 'from-indigo-300 to-fuchsia-300' },
  predict: { text: 'The model sees the failure coming', tone: 'from-amber-200 to-rose-400' },
  reroute: { text: 'Traffic moved before the link failed', tone: 'from-emerald-200 to-cyan-300' },
  cut: { text: 'Sudden cut, so the fallback steps in', tone: 'from-rose-300 to-orange-300' },
  recap: { text: 'Predict, then steer', tone: 'from-fuchsia-300 to-cyan-300' },
};

export default function LiveDemo() {
  const [present, setPresent] = useState(false);
  const rootRef = useRef(null);
  const togglePresent = () => {
    setPresent(p => {
      const next = !p;
      try {
        if (next && document.documentElement.requestFullscreen) document.documentElement.requestFullscreen().catch(() => {});
        if (!next && document.fullscreenElement) document.exitFullscreen().catch(() => {});
      } catch { /* fullscreen not allowed */ }
      return next;
    });
  };
  useEffect(() => {
    const onFs = () => { if (!document.fullscreenElement) setPresent(false); };
    document.addEventListener('fullscreenchange', onFs);
    return () => document.removeEventListener('fullscreenchange', onFs);
  }, []);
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
    setWatch(w => ({ ...w, target: link, oldPath: dep.path, oldPolicies: dep.sr_policies }));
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
    else if (next === 'steer' && !log.length) say(`Using the deployed demo intent on ${dep.path.join(' → ')}`, 'good');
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
      if (e.key === 'f' || e.key === 'F') { e.preventDefault(); togglePresent(); }
      if (e.key === 'Escape' && present) setPresent(false);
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
  const fwd = (dep?.sr_policies || []).find(p => p.direction === 'forward') || dep?.sr_policies?.[0];
  const oldFwd = (watch.oldPolicies || []).find(p => p.direction === 'forward') || watch.oldPolicies?.[0];

  const downFault = faults.find(f => f.kind === 'down');
  const risky = liveRisk && thr != null && liveRisk.p_fail >= thr;
  const status = downFault ? { text: `${downFault.link} down`, cls: 'bg-rose-500/15 border-rose-500/50 text-rose-200', dot: 'bg-rose-500' }
    : risky ? { text: 'Failure predicted', cls: 'bg-amber-500/15 border-amber-500/50 text-amber-200', dot: 'bg-amber-400' }
    : faults.length ? { text: `${faults[0].link} degrading`, cls: 'bg-amber-500/10 border-amber-500/30 text-amber-200', dot: 'bg-amber-400' }
    : dep ? { text: 'SLA protected', cls: 'bg-emerald-500/10 border-emerald-500/40 text-emerald-200', dot: 'bg-emerald-400' }
    : { text: 'Lab ready', cls: 'bg-cyan-500/10 border-cyan-500/30 text-cyan-200', dot: 'bg-cyan-400' };
  const hl = HEADLINE[S];
  const big = present ? 'text-[15px]' : 'text-[13.5px]';

  const kpis = m.tFault ? (
          <div className={`demo-fade grid gap-4 ${S === 'recap' ? 'grid-cols-2' : 'grid-cols-1 sm:grid-cols-2 xl:grid-cols-4'}`}>
            <BigKpi icon={AlertTriangle} label="Fault to prediction" ms={m.tPredicted ? m.tPredicted - m.tFault : null}
                    hint={m.tPredicted ? 'risk flagged while the link was still up' : 'watching the forecaster…'} tone="text-amber-300" glow="border-amber-500/40" />
            <BigKpi icon={ShieldCheck} label="Fault to proactive steer" ms={m.tRerouted ? m.tRerouted - m.tFault : null}
                    hint="new SR label stack, before the SLA broke" tone="text-emerald-300" glow="border-emerald-500/40" />
            <BigKpi icon={Clock} label="Steered ahead of failure" ms={lead}
                    hint={lead != null ? `${watch.target} died after the traffic had left` : 'take the old link down to measure'} tone="text-cyan-300" glow="border-cyan-500/40" />
            <BigKpi icon={Scissors} label="Sudden cut to reroute" ms={m.tReactive && m.tCut ? m.tReactive - m.tCut : null}
                    hint="reactive fallback, nothing could predict it" tone="text-rose-300" glow="border-rose-500/40" />
          </div>
        ) : null;

  const shell = present ? 'fixed inset-0 z-[80] overflow-y-auto bg-[#04070f] p-6 lg:p-8' : 'max-w-[1600px] mx-auto pb-12';

  return (
    <div ref={rootRef} className={`${shell} font-sans`}>
      <style>{`
        @keyframes demoPop { from { transform: translateY(10px) scale(.85); opacity: 0 } to { transform: none; opacity: 1 } }
        .demo-label { animation: demoPop .5s cubic-bezier(.2,.9,.3,1.3) both }
        @keyframes demoFade { from { opacity: 0; transform: translateY(6px) } to { opacity: 1; transform: none } }
        .demo-fade { animation: demoFade .45s ease-out both }
        @keyframes demoPulse { 0%,100% { opacity: 1 } 50% { opacity: .45 } }
        .demo-pulse { animation: demoPulse 1.2s ease-in-out infinite }
        @keyframes demoShimmer { 0% { opacity: .25 } 50% { opacity: .6 } 100% { opacity: .25 } }
        .demo-shimmer { animation: demoShimmer 1.6s ease-in-out infinite }
        @keyframes demoFlow { from { background-position: 0 0 } to { background-position: 20px 0 } }
        .demo-flow { background-image: linear-gradient(90deg, #34d399 50%, transparent 50%); background-size: 10px 2px; animation: demoFlow .6s linear infinite }
        @keyframes demoGlowBar { from { background-position: 0% 50% } to { background-position: 200% 50% } }
        .demo-bar { background: linear-gradient(90deg, #22d3ee, #c084fc, #f472b6, #22d3ee); background-size: 200% 100%; animation: demoGlowBar 3s linear infinite }
        .demo-grid-bg { background-image: radial-gradient(circle at 1px 1px, rgba(148,163,184,.08) 1px, transparent 0); background-size: 22px 22px }
      `}</style>

      <div className="space-y-5">
        {/* HERO */}
        <div className="relative overflow-hidden rounded-3xl border border-slate-800 bg-gradient-to-br from-slate-950 via-[#0b1024] to-[#140a24] px-6 py-5 demo-grid-bg">
          <div className="absolute -top-24 -left-16 w-72 h-72 rounded-full bg-cyan-500/10 blur-3xl" />
          <div className="absolute -bottom-24 right-10 w-80 h-80 rounded-full bg-fuchsia-500/10 blur-3xl" />
          <div className="relative flex flex-col xl:flex-row xl:items-center justify-between gap-5">
            <div>
              <div className="flex flex-wrap items-center gap-2 mb-2">
                <span className="px-2.5 py-0.5 rounded-md text-[10.5px] font-bold tracking-[0.2em] bg-fuchsia-500/10 text-fuchsia-300 border border-fuchsia-500/30">LIVE ON THE LAB</span>
                <span className="px-2.5 py-0.5 rounded-md text-[10.5px] font-bold tracking-[0.15em] bg-slate-900/80 text-slate-300 border border-slate-700">ML FORECAST · SR-MPLS · CLOSED LOOP</span>
              </div>
              <h1 className={`font-extrabold tracking-tight font-['Outfit',sans-serif] bg-gradient-to-r from-cyan-200 via-white to-fuchsia-200 bg-clip-text text-transparent ${present ? 'text-5xl' : 'text-4xl'}`}>
                Predict, then steer
              </h1>
              <p className="text-slate-400 text-sm mt-1.5 max-w-2xl">
                A trained model forecasts link failures 30 seconds ahead, and Segment Routing moves the traffic before users notice.
              </p>
            </div>
            <div className="flex flex-col items-start xl:items-end gap-3">
              <span className={`inline-flex items-center gap-2 px-4 py-2 rounded-full border text-sm font-bold ${status.cls}`}>
                <span className={`w-2.5 h-2.5 rounded-full ${status.dot} demo-pulse`} />{status.text}
              </span>
              <div className="flex flex-wrap items-center gap-2">
                <button onClick={togglePresent} className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border border-cyan-500/40 text-cyan-200 hover:bg-cyan-500/10 text-xs font-semibold">
                  {present ? <Minimize2 className="w-3.5 h-3.5" /> : <Maximize2 className="w-3.5 h-3.5" />}{present ? 'Exit (Esc)' : 'Present (F)'}
                </button>
                <button onClick={reset} disabled={!!busy} className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border border-slate-700 text-slate-300 hover:bg-slate-800 text-xs disabled:opacity-50">
                  <RotateCcw className="w-3.5 h-3.5" />Reset
                </button>
                <button onClick={() => setStage(s => Math.max(0, s - 1))} disabled={stage === 0 || !!busy}
                        className="inline-flex items-center gap-1 px-3 py-2 rounded-xl border border-slate-700 text-slate-300 hover:bg-slate-800 text-xs disabled:opacity-40">
                  <ChevronLeft className="w-3.5 h-3.5" />Back
                </button>
                {n.next ? (
                  <button onClick={() => go(stage + 1)} disabled={!!busy || (S === 'reroute' && cutWait > 0)}
                          className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-gradient-to-r from-fuchsia-600 to-violet-600 hover:from-fuchsia-500 hover:to-violet-500 text-white text-sm font-bold shadow-lg shadow-fuchsia-900/50 border border-fuchsia-400/40 disabled:opacity-60">
                    {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : stage === 0 ? <Play className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
                    {busy || (S === 'reroute' && cutWait > 0 ? `${n.next} (ready in ${cutWait} s)` : n.next)}
                  </button>
                ) : S === 'predict' ? (
                  <span className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-amber-500/10 border border-amber-500/30 text-amber-200 text-sm font-semibold">
                    <Loader2 className="w-4 h-4 animate-spin" />Assurance loop deciding…
                  </span>
                ) : null}
              </div>
            </div>
          </div>
        </div>

        {/* STEPPER */}
        <div className="relative px-2">
          <div className="absolute left-8 right-8 top-[19px] h-1 rounded-full bg-slate-800" />
          <div className="absolute left-8 top-[19px] h-1 rounded-full demo-bar transition-all duration-700"
               style={{ width: `calc((100% - 4rem) * ${stage / (STAGES.length - 1)})` }} />
          <ol className="relative grid grid-cols-6">
            {STAGES.map((s, i) => {
              const done = i < stage, on = i === stage;
              return (
                <li key={s.id} className="flex flex-col items-center">
                  <button onClick={() => (i <= stage ? setStage(i) : null)} disabled={i > stage}
                          className={`w-10 h-10 rounded-full flex items-center justify-center border-2 transition ${on ? 'bg-fuchsia-600 border-fuchsia-300 text-white shadow-[0_0_24px_rgba(217,70,239,.6)] scale-110' : done ? 'bg-emerald-500/20 border-emerald-400 text-emerald-200' : 'bg-slate-950 border-slate-700 text-slate-500'}`}>
                    {done ? <CheckCircle2 className="w-5 h-5" /> : <s.icon className="w-5 h-5" />}
                  </button>
                  <span className={`mt-2 text-[11px] font-bold text-center ${on ? 'text-fuchsia-200' : done ? 'text-emerald-300' : 'text-slate-500'}`}>{s.label}</span>
                </li>
              );
            })}
          </ol>
        </div>

        {error && <div className="glass-panel p-3 rounded-xl border border-rose-500/40 text-rose-300 text-xs">{error}</div>}

        <div className="grid grid-cols-1 xl:grid-cols-5 gap-5">
          {/* MAP */}
          <div className="xl:col-span-3 relative rounded-2xl border border-slate-800 bg-slate-950/70 overflow-hidden">
            <div key={`hl-${S}`} className="demo-fade flex flex-wrap items-center justify-between gap-3 px-5 py-3.5 border-b border-slate-800 bg-gradient-to-r from-slate-950 to-slate-900/60">
              <div>
                <div className="text-[10px] uppercase tracking-[0.25em] text-slate-500 font-bold">Step {stage + 1} of {STAGES.length}</div>
                <div className={`font-extrabold font-['Outfit',sans-serif] bg-gradient-to-r ${hl.tone} bg-clip-text text-transparent ${present ? 'text-3xl' : 'text-2xl'}`}>{hl.text}</div>
              </div>
              {dep && (
                <div className="rounded-xl border border-cyan-500/30 bg-cyan-500/5 px-3 py-1.5 text-xs text-slate-300">
                  <div className="text-[10px] uppercase tracking-widest text-cyan-400 font-bold">SR path</div>
                  <div className="font-bold text-cyan-100 text-sm">{dep.path.join(' → ')}</div>
                  {altPath.length > 0 && <div className="text-purple-300 mt-0.5 line-through decoration-rose-400/70">{altPath.join(' → ')}</div>}
                </div>
              )}
            </div>
            <div>
              <IspBackboneMap apiBase="/api" activePath={dep?.path || []} altPath={altPath} showAlt={altPath.length > 0}
                              isLive dataplaneMode={dataplane} focusPath={!!dep && S !== 'network'} showZones showMetrics />
            </div>
          </div>

          {/* STORY + LIVE WIDGET */}
          <div className="xl:col-span-2 space-y-5">
            <div key={S} className="demo-fade relative overflow-hidden rounded-2xl border border-fuchsia-500/30 p-5 bg-gradient-to-br from-fuchsia-500/10 via-slate-950/80 to-slate-950/80">
              <h2 className={`font-bold text-slate-50 font-['Outfit',sans-serif] ${present ? 'text-2xl' : 'text-xl'}`}>{n.title}</h2>
              <ul className="mt-3 space-y-2.5">
                {n.say.map((s, i) => (
                  <li key={i} className={`demo-fade flex gap-2.5 leading-relaxed text-slate-300 ${big}`} style={{ animationDelay: `${150 + i * 120}ms` }}>
                    <span className="mt-2 w-1.5 h-1.5 rounded-full bg-fuchsia-400 shrink-0" />{s}
                  </li>
                ))}
              </ul>
              {S === 'predict' && (
                <button onClick={worsen} disabled={!!busy || !watch.target}
                        className="mt-4 text-xs px-3 py-1.5 rounded-lg border border-amber-500/40 text-amber-200 hover:bg-amber-500/10 disabled:opacity-50">
                  Taking long? Raise the loss to 8%
                </button>
              )}
              {S === 'reroute' && (
                <button onClick={killOld} disabled={!!busy || !!m.tKill}
                        className="mt-4 inline-flex items-center gap-2 text-sm px-4 py-2 rounded-xl bg-gradient-to-r from-rose-600 to-orange-600 hover:from-rose-500 hover:to-orange-500 text-white font-bold shadow-lg shadow-rose-900/40 disabled:opacity-50">
                  <Scissors className="w-4 h-4" />{m.tKill ? `${watch.target} is down, and nobody noticed` : `Let it fail: take ${watch.target} down`}
                </button>
              )}
            </div>

            {S === 'recap' && kpis}

            {S === 'network' && (
              <div className="demo-fade grid grid-cols-2 gap-3">
                {[
                  { k: '22', l: 'FRR routers', i: Network, c: 'text-cyan-300' },
                  { k: '3', l: 'PoPs: North, Central, South', i: Radio, c: 'text-indigo-300' },
                  { k: `${forecast?.model?.horizon_s || 30} s`, l: 'forecast horizon', i: TrendingUp, c: 'text-amber-300' },
                  { k: dataplane === 'sr-mpls' ? 'SR-MPLS' : (dataplane || 'SR'), l: 'live dataplane', i: Tag, c: 'text-fuchsia-300' },
                ].map(x => (
                  <div key={x.l} className="rounded-2xl border border-slate-800 bg-slate-950/70 p-4">
                    <x.i className={`w-5 h-5 ${x.c}`} />
                    <div className={`mt-2 text-3xl font-extrabold font-['Outfit',sans-serif] ${x.c}`}>{x.k}</div>
                    <div className="text-xs text-slate-400 mt-0.5">{x.l}</div>
                  </div>
                ))}
              </div>
            )}

            {S === 'steer' && (
              <div className="demo-fade rounded-2xl border border-indigo-500/30 bg-slate-950/70 p-5">
                <div className="flex items-center justify-between mb-3">
                  <span className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-indigo-200"><Tag className="w-4 h-4" />Packet leaving {fwd?.headend || 'the head end'}</span>
                  <span className="text-[11px] text-slate-500">color {fwd?.color ?? '-'} · {dep?.status || 'checking'}</span>
                </div>
                <PacketStack policy={fwd} path={dep?.path} />
              </div>
            )}

            {['predict', 'cut'].includes(S) && (
              <div className="demo-fade rounded-2xl border border-rose-500/25 bg-slate-950/70 p-5">
                <RiskGauge p={liveRisk?.p_fail} threshold={thr} link={watched} outlook={liveRisk?.outlook} />
                {liveRisk?.now && (
                  <div className="grid grid-cols-3 gap-2 mt-4 text-center">
                    {[['loss', `${liveRisk.now.loss_pct}%`], ['RTT', `×${liveRisk.now.rtt_x_baseline}`], ['load', `${liveRisk.now.utilization_pct}%`]].map(([k, v]) => (
                      <div key={k} className="rounded-lg bg-slate-900/70 border border-slate-800 py-1.5">
                        <div className="text-[10px] uppercase tracking-wider text-slate-500">{k}</div>
                        <div className="text-base font-bold text-slate-200 font-mono">{v}</div>
                      </div>
                    ))}
                  </div>
                )}
                {S === 'cut' && <div className="mt-3 text-xs text-slate-400">BFD detects the cut in about 1 s and IS-IS keeps packets flowing while the SR policy is recomputed.</div>}
                {!forecast?.model?.available && <div className="text-xs text-amber-300 mt-2">Forecaster not available on this backend.</div>}
              </div>
            )}

            {S === 'reroute' && (
              <div className="demo-fade rounded-2xl border border-emerald-500/30 bg-slate-950/70 p-5 space-y-3">
                <div className="text-xs font-bold uppercase tracking-wider text-emerald-200 flex items-center gap-2"><ShieldCheck className="w-4 h-4" />Before and after</div>
                <PathRow tone="old" title={`Before: through ${watch.target} (predicted to fail)`} path={watch.oldPath} labels={oldFwd?.pushed || oldFwd?.labels} />
                <PathRow tone="new" title="After: new SR label stack, no state in the core" path={dep?.path} labels={fwd?.pushed || fwd?.labels} />
              </div>
            )}

            {['predict', 'reroute', 'cut', 'recap'].includes(S) && (
              <div className="demo-fade rounded-2xl border border-slate-800 bg-slate-950/70 p-5">
                <div className="flex items-center justify-between mb-2">
                  <span className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-slate-300"><TrendingUp className="w-4 h-4 text-rose-400" />Risk on {watched || '…'} over time</span>
                  {liveRisk && <span className="text-xs font-mono text-rose-300">P(fail) {pct(liveRisk.p_fail)}</span>}
                </div>
                <RiskChart series={series} threshold={thr}
                           marks={[
                             m.tPredicted && { t: m.tPredicted, label: 'predicted', color: '#fbbf24' },
                             m.tRerouted && { t: m.tRerouted, label: 'steered', color: '#34d399' },
                             m.tKill && { t: m.tKill, label: 'link down', color: '#f43f5e' },
                             m.tReactive && { t: m.tReactive, label: 'rerouted', color: '#34d399' },
                           ].filter(Boolean)} />
              </div>
            )}

            <div className="rounded-2xl border border-slate-800 bg-slate-950/70 p-5">
              <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-slate-300 mb-3"><Radio className="w-4 h-4 text-cyan-400" />What the network did</div>
              {!timeline.length && <div className="text-xs text-slate-500">Press {NARRATION.network.next} to begin.</div>}
              <ol className="relative space-y-2 max-h-52 overflow-y-auto pr-1 border-l border-slate-800 ml-1.5 pl-4">
                {timeline.map((e, i) => (
                  <li key={`${e.t}-${i}`} className="demo-fade relative text-xs">
                    <span className={`absolute -left-[21px] top-1 w-2.5 h-2.5 rounded-full ring-4 ring-slate-950 ${toneDot[e.tone]}`} />
                    <span className="text-slate-500 font-mono mr-2">{since(e.t)}</span>
                    <span className={`${toneCls[e.tone]} ${e.backend ? 'opacity-80' : 'font-semibold'}`}>{e.text}</span>
                  </li>
                ))}
              </ol>
            </div>
          </div>
        </div>

        {S !== 'recap' && kpis}
      </div>
    </div>
  );
}
