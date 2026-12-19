import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  ChevronRight, ChevronLeft, RotateCcw, Network, Route, TrendingUp, ShieldCheck,
  Scissors, Trophy, Loader2, CheckCircle2, Maximize2, Minimize2, Gauge, ListChecks,
} from 'lucide-react';
import IspBackboneMap from '../components/IspBackboneMap';
import DemoTopology from '../components/DemoTopology';
import { useLabTopology } from '../data/labTopology';
import { intentApi } from '../services/intentApi';

/*
 * LiveDemo - a guided, click-through presentation of predictive SR traffic steering on the running ISP lab.
 *
 *   1 The network      22-router ISP backbone, IS-IS + SR-MPLS, live link load on the map
 *   2 Validate         the proposed SR route is checked against the network's policies and the intent's
 *                      limits; a router put in maintenance makes it REJECTED, a compliant route is found
 *   3 Steer            an intent is translated, given an SR path and deployed as an MPLS label stack
 *   4 Assure           the assurance loop asks every 10 s "policy still satisfied?"; a link of the path is
 *                      congested, the ML SLA-breach risk crosses its alarm, the answer turns NO and the
 *                      intent is re-evaluated before the SLA breaks (SLA compliance shown live)
 *   5 Predict          a slow fault (packet loss) on a link of that path; the forecaster's risk climbs
 *   6 Steer away       the assurance loop moves the intent before the SLA breaks; then the link really dies
 *   7 Sudden failure   a link on the new path is cut with no warning; reactive fallback for comparison
 *   8 Recap            lead time, reroute times, faults cleared
 *
 * Everything is real: faults go through /api/lab/faults (undone automatically), the risk comes from
 * /api/forecast/links, the path and labels from /api/workflow/deployments.
 */

const DEMO_TEXT = 'Route voice traffic from Central subscribers to South subscribers 1 with low latency, max latency 30 ms';
const DEMO_NAME = 'Live demo: voice Central to South';
const LS_KEY = 'sr_live_demo_intent';
const SLOW_LOSS_PCT = 3;
const FAULT_SECONDS = 300;
const LOAD_PCT = 110;          // congestion step: TCP load at 110% of the link's capacity

const STAGES = [
  { id: 'network', label: 'The network', icon: Network },
  { id: 'validate', label: 'Validate policies', icon: ListChecks },
  { id: 'steer', label: 'Steer with SR', icon: Route },
  { id: 'assure', label: 'Assure the SLA', icon: Gauge },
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
      'Every link is shaped to a real capacity, and its loss, delay and load are measured live from the routers.',
      'A link health model trained on this lab’s own telemetry watches every link for warning signs (rising loss, delay, flaps) and estimates whether a degrading link will fail within the next 30 seconds.',
    ],
    next: 'Check a route against policies',
  },
  validate: {
    title: 'Every route is checked before it is deployed',
    say: [
      'The operator types an intent in plain English; the path engine proposes an SR route for it.',
      'Before anything reaches the routers, the route is checked against the network’s own policies (loop-free, label depth, hop limit, maintenance windows, bandwidth reservations) and the intent’s limits.',
      'An operator puts a router of that route in maintenance: the same route is now rejected, and the engine finds one that passes.',
    ],
    next: 'Deploy the intent',
  },
  steer: {
    title: 'Segment Routing steers the traffic',
    say: [
      'The operator types an intent in plain English. It is translated, an SR path is chosen that meets the 30 ms latency target, and it is pushed to the routers.',
      'The head-end router pushes a stack of MPLS labels (segment IDs). Each label names a router to go through, so the packet follows this exact path, not just the IGP shortest path.',
    ],
    next: 'Watch the assurance loop',
  },
  assure: {
    title: 'Is the policy still satisfied?',
    say: [
      'Every 10 seconds the assurance loop re-checks the deployed policy: links up, traffic on the SR path, labels in place, delay and loss within the intent’s limits.',
      'An ML model trained on this lab compares the path’s headroom with the intent’s own limits and estimates the chance its SLA breaks soon.',
      'Now a link on the path is flooded with traffic. When that risk crosses the alarm, the loop answers NO and re-evaluates the intent while the SLA is still met.',
      'An anomaly watch also flags unusual telemetry, but it only warns: it never moves traffic by itself.',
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
      'The old link is repaired. Now a link on the new path is cut instantly, like a fibre cut. There is no warning, so no model can predict it.',
      'TI-LFA switches packets to a precomputed backup path; the side panel shows how long packets actually stopped, measured live.',
      'BFD and IS-IS converge, and the assurance loop then moves the intent to the next fallback path.',
      'Compare this reactive reroute with the proactive one: the proactive one happened before anything broke.',
      'The assurance loop samples every 10 s and confirms a violation twice before acting, so expect the policy move about 20-30 s after the cut.',
    ],
    next: 'Show the recap',
  },
  recap: {
    title: 'Predict, then steer',
    say: [
      'The faults have been cleared and the lab is healthy again.',
      'Congested links: the SLA risk model moves the intent before its SLA breaks. Links that degrade first: traffic moves before they fail. Sudden cuts: TI-LFA keeps packets flowing, with no prediction.',
    ],
    next: null,
  },
};

// Short talking points shown beside the map: one line each, the presenter fills in the rest.
const POINTS = {
  network: ['22 FRR routers in three PoPs: North, Central and South', 'IS-IS with Segment Routing over MPLS', 'An ML model watches each link for signs of degrading'],
  validate: ['The path engine proposes a route; nothing is deployed yet', 'It is checked against network policies and the intent’s own limits', 'A router in maintenance: the route is rejected, a compliant one is chosen'],
  steer: ['Only the approved route is deployed', 'It meets the intent’s 30 ms latency target', 'The head end pushes MPLS labels, so packets follow this exact path'],
  assure: ['Every 10 s the loop asks: is the policy still satisfied?', 'An ML model estimates the chance this intent’s SLA breaks soon', 'High risk turns the answer to NO, and the intent is re-evaluated before the SLA breaks'],
  predict: ['3% packet loss on a link of the path, like a dirty optic', 'The link is still up and the SLA is still met', 'Once the degrading link’s risk crosses the alarm, the intent is moved'],
  reroute: ['Only the head end got a new label stack', 'No signalling and no state in the core', 'Now let the old link fail: the traffic has already left'],
  cut: ['A fibre cut gives no warning: nothing can predict it', 'TI-LFA keeps packets flowing within milliseconds', 'Later the controller moves the policy to the best path'],
  recap: ['Congestion: the SLA risk model moves traffic before the SLA breaks', 'Degrading links: traffic moves before they fail', 'Sudden cuts: TI-LFA keeps packets flowing, no prediction needed'],
};

const now = () => Date.now();
const fmtS = (ms) => (ms == null ? '-' : ms < 1000 ? `${Math.round(ms)} ms` : `${(ms / 1000).toFixed(ms < 10000 ? 1 : 0)} s`);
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

// ---------------------------------------------------------------- look: calm, warm, minimal
// One warm-neutral canvas, ink-coloured text, hairline borders and a single clay accent.
// Status colours are muted and only used where they carry meaning (risk, down, healthy).
const C = {
  canvas: '#090d16', card: 'rgba(15, 23, 42, 0.75)', sunk: 'rgba(30, 41, 59, 0.6)', line: 'rgba(51, 65, 85, 0.6)', lineStrong: '#334155',
  ink: '#f1f5f9', body: '#cbd5e1', muted: '#94a3b8', faint: '#64748b',
  accent: '#38bdf8', accentSoft: 'rgba(56, 189, 248, 0.12)', accentLine: 'rgba(56, 189, 248, 0.35)', onAccent: '#04111d',
  good: '#34d399', goodSoft: 'rgba(52, 211, 153, 0.12)', warn: '#fbbf24', warnSoft: 'rgba(251, 191, 36, 0.12)', bad: '#f43f5e', badSoft: 'rgba(244, 63, 94, 0.12)',
};
const SERIF = `'Manrope', 'Inter', -apple-system, 'Segoe UI', sans-serif`;  // headings use the demo font

function RiskChart({ series, threshold, marks, startLabel = 'fault injected' }) {
  const W = 520, H = 160, P = { l: 34, r: 10, t: 12, b: 22 };
  const t0 = series.length ? series[0].t : now();
  const t1 = Math.max(t0 + 60000, series.length ? series[series.length - 1].t : now());
  const x = (t) => P.l + ((t - t0) / (t1 - t0)) * (W - P.l - P.r);
  const y = (p) => P.t + (1 - p) * (H - P.t - P.b);
  const line = (k) => series.map((s, i) => `${i ? 'L' : 'M'}${x(s.t).toFixed(1)},${y(s[k] || 0).toFixed(1)}`).join(' ');
  const area = series.length ? `${line('p')} L${x(series[series.length - 1].t)},${y(0)} L${x(series[0].t)},${y(0)} Z` : '';
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full h-auto" role="img" aria-label="Predicted failure probability over time">
      {[0, 0.5, 1].map(g => (
        <g key={g}>
          <line x1={P.l} x2={W - P.r} y1={y(g)} y2={y(g)} stroke={C.line} />
          <text x={P.l - 6} y={y(g) + 3} textAnchor="end" fontSize="9.5" fill={C.faint}>{Math.round(g * 100)}%</text>
        </g>
      ))}
      {threshold != null && (
        <g>
          <line x1={P.l} x2={W - P.r} y1={y(threshold)} y2={y(threshold)} stroke={C.warn} strokeDasharray="4 4" opacity="0.8" />
          <text x={W - P.r} y={y(threshold) - 5} textAnchor="end" fontSize="9.5" fill={C.warn}>alarm threshold</text>
        </g>
      )}
      {(marks || []).filter(m => m.t >= t0).map((m, i) => (
        <g key={m.label}>
          <line x1={x(m.t)} x2={x(m.t)} y1={P.t} y2={H - P.b} stroke={m.color} strokeDasharray="2 3" />
          <text x={x(m.t) + 4} y={P.t + 10 + i * 12} fontSize="9.5" fill={m.color}>{m.label}</text>
        </g>
      ))}
      {series.length > 0 && (
        <>
          <path d={area} fill={C.accent} opacity="0.08" />
          <path d={line('p')} fill="none" stroke={C.accent} strokeWidth="2" strokeLinejoin="round" />
          <circle cx={x(series[series.length - 1].t)} cy={y(series[series.length - 1].p || 0)} r="3.5" fill={C.accent} />
        </>
      )}
      <text x={P.l} y={H - 5} fontSize="9.5" fill={C.faint}>{startLabel}</text>
      <text x={W - P.r} y={H - 5} textAnchor="end" fontSize="9.5" fill={C.faint}>{Math.round((t1 - t0) / 1000)} s</text>
    </svg>
  );
}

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

const Eyebrow = ({ children }) => (
  <div className="text-[11px] font-medium tracking-[0.08em] uppercase" style={{ color: C.muted }}>{children}</div>
);

const Card = ({ children, className = '', style }) => (
  <div className={`rounded-2xl border p-5 ${className}`} style={{ background: C.card, borderColor: C.line, ...style }}>{children}</div>
);

// The predicted probability of failure as one large number and a quiet bar with the threshold marked.
function RiskMeter({ p, threshold, link, outlook, label }) {
  const isDown = /^down$/i.test(outlook || '');   // a dead link has no 'chance to fail': say it is down
  const v = useCountUp(isDown ? 100 : p == null ? 0 : p * 100, 700);
  const hot = isDown || (threshold != null && v >= threshold * 100);
  const tone = hot ? C.bad : v >= 40 ? C.warn : C.good;
  return (
    <div>
      <Eyebrow>{label || (isDown ? `Link ${link} is down` : `Chance degrading link ${link || '-'} fails within 30 s`)}</Eyebrow>
      <div className="flex items-baseline gap-3 mt-2">
        <div className="text-[56px] leading-none" style={{ fontFamily: SERIF, color: tone }}>{isDown ? 'Down' : <>{Math.round(v)}<span className="text-3xl">%</span></>}</div>
        {outlook && (
          <span className="text-xs font-medium px-2.5 py-1 rounded-full" style={{ background: hot ? C.badSoft : C.goodSoft, color: hot ? C.bad : C.good }}>
            {outlook.replace(/_/g, ' ').toLowerCase()}
          </span>
        )}
      </div>
      <div className="relative h-2 rounded-full mt-4" style={{ background: C.sunk }}>
        <div className="absolute inset-y-0 left-0 rounded-full transition-all duration-500" style={{ width: `${Math.min(100, v)}%`, background: tone }} />
        {threshold != null && <div className="absolute -top-1 -bottom-1 w-px" style={{ left: `${threshold * 100}%`, background: C.ink, opacity: 0.5 }} />}
      </div>
      {threshold != null && (
        <div className="relative text-[11px] mt-1.5 h-4" style={{ color: C.muted }}>
          <span className="absolute -translate-x-1/2" style={{ left: `${threshold * 100}%` }}>alarm at {Math.round(threshold * 100)}%</span>
        </div>
      )}
    </div>
  );
}

// A packet as the head end sends it: one MPLS label per segment, then the IP header and the voice payload.
function PacketStack({ policy, path }) {
  if (!policy) return <div className="text-sm" style={{ color: C.muted }}>Waiting for the SR policy…</div>;
  const labels = (policy.pushed && policy.pushed.length ? policy.pushed : policy.labels) || [];
  const segs = policy.segments || [];
  const sidOf = (r) => { const i = segs.indexOf(r); return i >= 0 ? (policy.labels || [])[i] : null; };
  const cell = 'demo-label shrink-0 rounded-lg border px-3 py-2 text-center';
  return (
    <div>
      <div className="flex items-stretch gap-1.5 overflow-x-auto pb-1">
        {labels.map((l, i) => (
          <div key={`${l}-${i}`} className={cell} style={{ animationDelay: `${i * 140}ms`, background: C.accentSoft, borderColor: C.accentLine }}>
            <div className="text-[10px]" style={{ color: C.accent }}>{i === 0 ? 'top label' : 'label'}</div>
            <div className="text-lg font-semibold font-mono" style={{ color: C.ink }}>{l}</div>
          </div>
        ))}
        <div className={cell} style={{ animationDelay: `${labels.length * 140}ms`, background: C.sunk, borderColor: C.line }}>
          <div className="text-[10px]" style={{ color: C.muted }}>IP header</div>
          <div className="text-sm font-mono mt-1" style={{ color: C.body }}>10.100.4 → 10.100.6</div>
        </div>
        <div className={`${cell} flex-1 min-w-[90px]`} style={{ animationDelay: `${(labels.length + 1) * 140}ms`, background: C.sunk, borderColor: C.line }}>
          <div className="text-[10px]" style={{ color: C.muted }}>payload</div>
          <div className="text-sm mt-1" style={{ color: C.body }}>voice (RTP)</div>
        </div>
      </div>
      <div className="mt-4 flex flex-wrap items-center gap-1">
        {(path || []).map((r, i) => {
          const sid = sidOf(r);
          return (
            <React.Fragment key={r}>
              {i > 0 && <ChevronRight className="w-3.5 h-3.5" style={{ color: C.faint }} />}
              <span className="px-2 py-0.5 rounded-md text-sm" style={sid != null
                ? { background: C.accentSoft, color: C.ink, fontWeight: 600 }
                : { color: C.body }}>
                {r}{sid != null && <span className="ml-1.5 text-[11px] font-mono" style={{ color: C.accent }}>{sid}</span>}
              </span>
            </React.Fragment>
          );
        })}
      </div>
      <div className="mt-2 text-xs" style={{ color: C.muted }}>Highlighted routers are named by a label. The hops in between follow IS-IS.</div>
    </div>
  );
}

function PathRow({ tone, title, path, labels }) {
  const old = tone === 'old';
  return (
    <div className="py-3" style={{ borderTop: `1px solid ${C.line}` }}>
      <div className="text-xs" style={{ color: old ? C.bad : C.good }}>{title}</div>
      <div className={`mt-1.5 text-[15px] ${old ? 'line-through' : ''}`} style={{ color: old ? C.muted : C.ink, textDecorationColor: C.bad }}>
        {(path || []).join('  →  ')}
      </div>
      {labels?.length > 0 && <div className="mt-1 text-xs font-mono" style={{ color: C.muted }}>labels {labels.join(' · ')}</div>}
    </div>
  );
}

function BigKpi({ label, ms, hint, tone }) {
  const v = useCountUp(ms == null ? null : ms / 1000, 1100);
  return (
    <div className="py-1">
      <div className="text-xs" style={{ color: C.muted }}>{label}</div>
      <div className="mt-1 leading-none" style={{ fontFamily: SERIF, color: ms != null ? tone : C.lineStrong, fontSize: 44 }}>
        {ms != null && v != null ? <>{v.toFixed(v < 10 ? 1 : 0)}<span className="text-2xl ml-1">s</span></> : '–'}
      </div>
      <div className="text-xs mt-2 leading-snug" style={{ color: C.muted }}>{hint}</div>
    </div>
  );
}

// Policy Validation report of one route: the verdict and every rule behind it.
function ValidationPanel({ report, maint, present }) {
  if (!report) return <div className="text-sm" style={{ color: C.muted }}>Computing a route and checking it…</div>;
  const ok = report.approved;
  const rules = (report.checks || []).filter(c => c.state !== 'SKIP');
  const tone = (st) => (st === 'PASS' ? C.good : st === 'WARN' ? C.warn : st === 'FAIL' ? C.bad : C.faint);
  return (
    <div>
      <Eyebrow>Policy validation</Eyebrow>
      <div className="flex items-baseline gap-3 mt-2">
        <div key={report.verdict} className="demo-fade text-[44px] leading-none font-semibold" style={{ fontFamily: SERIF, color: ok ? C.good : C.bad }}>
          {ok ? 'Approved' : 'Rejected'}
        </div>
      </div>
      <div className="mt-2 text-[15px]" style={{ color: C.ink }}>{(report.path || []).join('  →  ')}</div>
      <div className="text-xs mt-1" style={{ color: ok ? C.muted : C.bad }}>{report.summary}</div>
      {maint && <div className="text-xs mt-1" style={{ color: C.warn }}>{maint} is in a maintenance window</div>}
      <ul className={`mt-4 space-y-1.5 ${present ? 'text-[14px]' : 'text-[13px]'}`}>
        {rules.map(c => (
          <li key={c.id} className="flex items-start gap-2" title={c.detail}>
            <span className="mt-[6px] w-1.5 h-1.5 rounded-full shrink-0" style={{ background: tone(c.state) }} />
            <span style={{ color: c.state === 'FAIL' ? C.ink : C.body }}>
              {c.label}
              {c.state === 'FAIL' && <span className="block text-xs" style={{ color: C.bad }}>{c.detail}</span>}
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

const CHECK_NAMES = {
  adjacency: 'Links up', path: 'On SR path', labels: 'Labels', sla: 'Delay & loss', utilization: 'Load',
  forecast: 'Link forecast', sla_risk: 'SLA risk (ML)', anomaly: 'Anomaly watch', ml_risk: 'Congestion (ML)', bgp: 'BGP',
};
const STATE_TONE = { SATISFIED: 'good', AT_RISK: 'warn', VIOLATED: 'bad', UNKNOWN: 'faint' };

// One assurance cycle: the loop's answer, every check behind it, and the SLA it has kept so far.
function AssurancePanel({ latest, report, present }) {
  if (!latest) return <div className="text-sm" style={{ color: C.muted }}>Waiting for the first assurance cycle (every 10 s)…</div>;
  const yes = !!latest.satisfied;
  const checks = (latest.checks || []).filter(c => CHECK_NAMES[c.check]);
  const an = latest.sla_ml?.anomaly;
  return (
    <div>
      <Eyebrow>Policy still satisfied?</Eyebrow>
      <div className="flex items-baseline gap-3 mt-2">
        <div key={yes ? 'y' : 'n'} className="demo-fade text-[56px] leading-none font-semibold" style={{ fontFamily: SERIF, color: yes ? C.good : C.bad }}>{yes ? 'YES' : 'NO'}</div>
        <span className="text-xs" style={{ color: C.faint }}>cycle {String(latest.ts || '').slice(11, 19)} · every 10 s</span>
      </div>
      {!yes && latest.trigger && (
        <div className="text-sm mt-2" style={{ color: C.warn }}>Re-evaluating the intent{latest.trigger === 'predicted' ? ' before the SLA breaks' : ''}</div>
      )}
      <div className="flex flex-wrap gap-1.5 mt-4">
        {checks.map(c => {
          const tone = STATE_TONE[c.state] || 'faint';
          return (
            <span key={c.check} title={c.detail} className="inline-flex items-center gap-1.5 px-2 py-1 rounded-md text-xs"
                  style={{ background: tone === 'good' ? C.goodSoft : tone === 'warn' ? C.warnSoft : tone === 'bad' ? C.badSoft : C.sunk, color: C.body }}>
              <span className="w-1.5 h-1.5 rounded-full" style={{ background: C[tone] || C.faint }} />{CHECK_NAMES[c.check]}
            </span>
          );
        })}
      </div>
      {an && (
        <div className="text-xs mt-3" style={{ color: an.links?.length ? C.warn : C.faint }}>
          Anomaly watch: {an.links?.length ? `unusual telemetry on ${an.links.join(', ')} (warns only, never moves traffic)` : 'every hop looks normal'}
        </div>
      )}
      {report?.compliance_pct != null && (
        <div className="flex items-baseline justify-between gap-3 mt-4 pt-4" style={{ borderTop: `1px solid ${C.line}` }}>
          <span className="text-sm" style={{ color: C.muted }}>SLA met during the demo</span>
          <span className={`tabular-nums font-semibold ${present ? 'text-3xl' : 'text-2xl'}`} style={{ color: report.compliance_pct >= 99 ? C.good : C.warn }}>
            {report.compliance_pct}%
          </span>
        </div>
      )}
      {report?.violations != null && (
        <div className="text-xs mt-1" style={{ color: C.faint }}>
          {report.violations} SLA violation{report.violations === 1 ? '' : 's'} · {report.samples} cycles checked
        </div>
      )}
    </div>
  );
}

const HEADLINE = {
  network: 'A live ISP backbone of 22 routers',
  validate: 'Every route is checked before it is deployed',
  steer: 'SR labels pin the voice traffic to its path',
  assure: 'Is the policy still satisfied?',
  predict: 'The link degrades, and the model notices',
  reroute: 'Traffic moved before the link failed',
  cut: 'A sudden cut, and the fallback steps in',
  recap: 'Predict, then steer',
};

export default function LiveDemo() {
  const [present, setPresent] = useState(false);
  const [detailed, setDetailed] = useState(true);  // the dashboard's own ISP backbone map
  const topo = useLabTopology('/api');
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
  const [reached, setReached] = useState(0);            // furthest step shown, so Back never strands the presenter
  useEffect(() => { setReached(r => Math.max(r, stage)); }, [stage]);
  const ahead = stage < reached;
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
  const [outage, setOutage] = useState(null);           // data-plane failover measured by host-to-host pings during the cut
  const [assure, setAssure] = useState(null);           // latest assurance cycle of the demo intent
  const [aHist, setAHist] = useState([]);               // recent assurance cycles (for the SLA risk chart)
  const [slaRep, setSlaRep] = useState(null);           // SLA report of the demo intent since the demo started
  const [pv, setPv] = useState(null);                   // policy validation: { first, rejected, final, router }
  const maintRef = useRef(null);                        // maintenance params before the demo changed them

  const lastDep = useRef({ dep: null, t: 0 });
  const dep = useMemo(() => {
    const d = deps.find(x => x.intent_id === intentId) || null;
    if (d) { lastDep.current = { dep: d, t: now() }; return d; }
    const l = lastDep.current;
    return l.dep && l.dep.intent_id === intentId && now() - l.t < 45000 ? l.dep : null;
  }, [deps, intentId]);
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
    const load = () => intentApi.assurance(intentId).then(r => {
      setEvents(r.events || []);
      if (r.latest) setAssure(r.latest);
      if (r.history?.length) setAHist(r.history);
    }).catch(() => {});
    load();
    const t = setInterval(load, 3000);
    return () => clearInterval(t);
  }, [intentId]);

  // SLA compliance of the demo intent since the demo started (shown in the assurance step and the recap)
  const wantSla = ['assure', 'recap'].includes(STAGES[stage].id);
  useEffect(() => {
    if (!intentId || !wantSla) return undefined;
    const load = () => {
      const win = Math.max(60, Math.ceil((now() - (m.tStart || now())) / 1000) + 20);
      intentApi.sla(intentId, win).then(setSlaRep).catch(() => {});
    };
    load();
    const t = setInterval(load, 5000);
    return () => clearInterval(t);
  }, [intentId, wantSla, m.tStart]);

  useEffect(() => {
    if (!outage?.running) return undefined;
    const t = setInterval(() => intentApi.outageProbe().then(r => { if (!r.running && r.result) setOutage({ running: false, result: r.result }); }).catch(() => {}), 2000);
    return () => clearInterval(t);
  }, [outage?.running]);

  // leaving the page (tab switch, reload, closing the browser) ends the demo: clear faults, withdraw the demo intent
  const depIdRef = useRef(null);
  depIdRef.current = dep?.intent_id || null;
  useEffect(() => {
    const cleanup = () => {
      const id = depIdRef.current;
      try {
        fetch('/api/lab/faults', { method: 'DELETE', keepalive: true });
        if (id) fetch(`/api/intents/${id}/withdraw`, { method: 'POST', keepalive: true });
        if (maintRef.current) {
          fetch('/api/network-policies', { method: 'PUT', keepalive: true, headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ changes: [{ id: 'maintenance', params: maintRef.current }], by: 'live demo' }) });
        }
      } catch { /* best effort */ }
    };
    window.addEventListener('pagehide', cleanup);
    return () => { window.removeEventListener('pagehide', cleanup); cleanup(); };
  }, []);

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
    // earliest matching event; a REEVALUATED event is stamped when the reroute finished, so clamp to the reroute
    const hit = events.filter(e => /^(ASSURANCE|REEVALUATED)_/.test(e.event) && (e.detail || '').includes(`trouble on ${watch.target}`)
      && Date.parse(e.ts) >= m.tFault - 1000).sort((a, b) => Date.parse(a.ts) - Date.parse(b.ts))[0];
    if (hit) {
      setM(x => (x.tPredicted ? x : { ...x, tPredicted: Math.min(Date.parse(hit.ts), x.tRerouted || Infinity) }));  // backend clock may lag the browser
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
    if (S === 'predict' && m.tFault && !m.tRerouted && dep && watch.target && !dep.links.includes(watch.target)) {  // once only, so Back still works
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

  // assurance step: the ML risk crossing its alarm, the loop answering NO, the intent leaving the loaded link
  useEffect(() => {
    if (!m.tLoad || !assure || !(assure.t > (watch.aSeen || 0))) return;
    if (assure.sla_ml?.at_risk && !m.tBreach) {
      mark('tBreach');
      say(`SLA breach risk ${pct(assure.sla_ml.p_breach)} (alarm at ${pct(assure.sla_ml.threshold)})${assure.sla_ml.drivers?.length ? `: ${assure.sla_ml.drivers.slice(0, 2).join('; ')}` : ''}`, 'warn');
    }
    if (assure.satisfied === false && !m.tNo) {
      mark('tNo');
      say('Policy still satisfied? NO: the intent is re-evaluated', 'warn');
    }
  }, [assure, m.tLoad]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (m.tLoad && !m.tAssureMoved && dep && watch.aTarget && !dep.links.includes(watch.aTarget)) {
      mark('tAssureMoved');
      say(`Re-evaluated: ${dep.path.join(' → ')} (off ${watch.aTarget}), SLA still met`, 'good');
    }
  }, [dep, watch.aTarget, m.tLoad, m.tAssureMoved]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => { const t = setInterval(() => setTick(x => x + 1), 1000); return () => clearInterval(t); }, []);
  // the assurance loop will not move an intent twice within its cooldown: wait it out before the sudden cut
  const cutWait = m.tRerouted ? Math.max(0, Math.ceil((m.tRerouted + cooldown * 1000 + 3000 - now()) / 1000)) : 0;
  // same for the slow fault after the assurance step's move (the forecaster needs ~2 cycles anyway, so less wait)
  const assureWait = m.tAssureMoved ? Math.max(0, Math.ceil((m.tAssureMoved + cooldown * 1000 - 15000 - now()) / 1000)) : 0;
  const S0 = STAGES[stage].id;
  const loadPending = S0 === 'assure' && !!m.tLoad && !m.tAssureMoved && now() - m.tLoad < 90000;
  const waitS = S0 === 'reroute' ? cutWait : S0 === 'assure' ? assureWait : 0;
  const nextBlocked = loadPending || waitS > 0;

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
    // the demo withdraws its intent when it ends: bring the same one back rather than piling up new ones
    const stored = mine.find(i => i.id === intentId && i.name === DEMO_NAME) || mine.find(i => i.name === DEMO_NAME);
    if (stored) {
      try {
        setIntentId(stored.id); try { localStorage.setItem(LS_KEY, stored.id); } catch { /* private mode */ }
        // the validation step already computed and approved a route: deploy that one, not a fresh computation
        if (!(pv?.final?.approved && stored.id === intentId)) {
          say(`Intent: "${DEMO_TEXT}"`);
          await intentApi.computePath(stored.id);
        }
        await intentApi.deploy(stored.id);
        say('Deployed as SR-MPLS policy on the head ends', 'good');
        return;
      } catch { /* fall through and create a fresh one */ }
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

  // ---- policy validation step: propose a route (nothing deployed), validate it, then a maintenance window
  const ensureIntent = async () => {
    const mine = (await intentApi.list({ limit: 100 }).catch(() => ({ items: [] }))).items || [];
    const stored = mine.find(i => i.id === intentId && i.name === DEMO_NAME) || mine.find(i => i.name === DEMO_NAME);
    let id = stored?.id;
    if (!id) {
      say(`Intent: "${DEMO_TEXT}"`);
      id = (await intentApi.submit(DEMO_TEXT, DEMO_NAME))?.intents?.[0]?.id;
      if (!id) throw new Error('The backend did not create an intent.');
    }
    setIntentId(id); try { localStorage.setItem(LS_KEY, id); } catch { /* private mode */ }
    return id;
  };
  const proposeRoute = () => run('Computing and checking a route…', async () => {
    const id = await ensureIntent();
    const deployed = deps.some(d => d.intent_id === id);
    if (!deployed) await intentApi.computePath(id);
    const r = await intentApi.validateRoute(id);
    setPv({ first: r, final: r });
    say(`Route ${r.path.join(' → ')}: ${r.verdict.toLowerCase().replace(/_/g, ' ')}`, r.approved ? 'good' : 'bad');
  });
  const setMaintenance = (params) => intentApi.updateNetworkPolicies([{ id: 'maintenance', params }], 'live demo');
  const startMaintenance = () => run('Starting a maintenance window…', async () => {
    const path = pv?.final?.path || [];
    const core = path.filter(r => /^P\d/.test(r));
    const router = core[Math.floor(core.length / 2)] || path[Math.floor(path.length / 2)];
    if (!router) throw new Error('No route to check yet.');
    if (!maintRef.current) {
      const rule = ((await intentApi.networkPolicies()).rules || []).find(r => r.id === 'maintenance');
      maintRef.current = rule?.params || { routers: [], links: [] };
    }
    await setMaintenance({ routers: [...new Set([...(maintRef.current.routers || []), router])], links: maintRef.current.links || [] });
    const r = await intentApi.validateRoute(intentId, path);
    setPv(x => ({ ...x, router, rejected: r, final: r }));
    say(`${router} put in maintenance: route ${path.join(' → ')} ${r.approved ? 'still approved' : 'rejected'}`, r.approved ? 'info' : 'bad');
  });
  const findCompliant = () => run('Finding a compliant route…', async () => {
    await intentApi.computePath(intentId);
    const r = await intentApi.validateRoute(intentId);
    setPv(x => ({ ...x, final: r }));
    say(`Compliant route ${r.path.join(' → ')}: ${r.verdict.toLowerCase().replace(/_/g, ' ')}`, r.approved ? 'good' : 'bad');
  });
  const endMaintenance = async () => {
    if (!maintRef.current) return;
    const before = maintRef.current;
    maintRef.current = null;
    await setMaintenance(before).catch(() => {});
    if (pv?.router) say(`Maintenance on ${pv.router} is over`, 'info');
  };

  const addLoad = () => run('Congesting a link…', async () => {
    const link = pickLink(dep);
    if (!link) throw new Error('The intent has no link to load yet; wait for its deployment to show.');
    setWatch(w => ({ ...w, aTarget: link, aOldPath: dep.path, aOldPolicies: dep.sr_policies, aSeen: assure?.t || 0 }));
    await intentApi.startFault({ link, kind: 'congest', level: LOAD_PCT, seconds: 180 });
    mark('tLoad');
    say(`Heavy traffic on ${link} (${LOAD_PCT}% of its capacity): queues build and delay climbs, the SLA is still met`, 'warn');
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
    setOutage({ running: true });
    const probing = await intentApi.startOutageProbe(dep.path[0], dep.path[dep.path.length - 1], 15).then(() => true).catch(() => false);
    if (probing) await new Promise(r => setTimeout(r, 1500));       // a clean baseline before the cut
    else setOutage(null);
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
    if (dep) await intentApi.withdraw(dep.intent_id).catch(() => {});   // nothing of the demo stays on the network
    setStage(0); setReached(0); setOutage(null); setM({}); setSeriesBy({}); setLog([]); setWatch({ target: null, cut: null, oldPath: null, cutPath: null });
    lastDep.current = { dep: null, t: 0 };
    setAssure(null); setAHist([]); setSlaRep(null); setPv(null);
    await endMaintenance();
  });

  const go = async (i) => {
    const next = STAGES[i]?.id;
    if (!next) return;
    if (!m.tStart) mark('tStart');
    setStage(i);
    if (next === 'validate' && !pv) await proposeRoute();
    if (next === 'steer' && !dep) await deployIntent();
    if (next === 'steer') await endMaintenance();
    else if (next === 'steer' && !log.length) say(`Using the deployed demo intent on ${dep.path.join(' → ')}`, 'good');
    if (next === 'predict' && !m.tFault) {
      if (watch.aTarget) await intentApi.clearFault(watch.aTarget).catch(() => {});   // the congestion step is over
      await injectSlow();
    }
    if (next === 'cut' && !m.tCut) await cutNew();
    if (next === 'recap') await clearAll();
  };

  // keyboard: right arrow / space = next, left = back (presenter clickers send these)
  useEffect(() => {
    const onKey = (e) => {
      if (['INPUT', 'TEXTAREA', 'SELECT'].includes(e.target.tagName) || busy) return;
      if (e.key === 'ArrowRight' || e.key === 'PageDown') { e.preventDefault(); if (ahead) setStage(stage + 1); else if (S === 'validate' && pvAction) pvAction.fn(); else if (S === 'assure' && !m.tLoad) addLoad(); else if (NARRATION[S].next && !nextBlocked) go(stage + 1); }
      if (e.key === 'ArrowLeft' || e.key === 'PageUp') { e.preventDefault(); setStage(s => Math.max(0, s - 1)); }
      if (e.key === 'f' || e.key === 'F') { e.preventDefault(); togglePresent(); }
      if (e.key === 'Escape' && present) { setPresent(false); if (document.fullscreenElement) document.exitFullscreen().catch(() => {}); }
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
  const pvAction = S === 'validate' && pv?.first && !pv.rejected ? { label: 'Put a router in maintenance', fn: startMaintenance }
    : S === 'validate' && pv?.rejected && !pv.final?.approved ? { label: 'Find a compliant route', fn: findCompliant } : null;
  const shownPath = S === 'network' ? [] : S === 'validate' ? (pv?.final?.path || []) : (dep?.path || []);
  const showAOld = S === 'assure' && m.tAssureMoved && watch.aOldPath && dep && !sameList(watch.aOldPath, dep.path);
  const altPath = S === 'validate' ? (pv?.rejected && pv.final?.approved && !sameList(pv.rejected.path, pv.final.path) ? pv.rejected.path : [])
    : S === 'cut' && watch.cutPath && dep && !sameList(watch.cutPath, dep.path) ? watch.cutPath
    : showOld ? watch.oldPath : showAOld ? watch.aOldPath : [];
  const aSeries = aHist.filter(h => h.sla_ml && h.t * 1000 >= (m.tStart || 0) - 30000).map(h => ({ t: h.t * 1000, p: h.sla_ml.p_breach || 0 }));
  const aMarks = (() => {
    const out = [];
    const after = aHist.filter(h => h.t > (watch.aSeen || 0) && m.tLoad);
    const first = (f) => after.find(f);
    const r = first(h => h.sla_ml?.at_risk); if (r) out.push({ t: r.t * 1000, label: 'risk alarm', color: C.warn });
    const mv = first(h => h.reevaluation); if (mv) out.push({ t: mv.t * 1000 + 1, label: 'NO → re-evaluated', color: C.good });
    return out;
  })();
  const aFwdOld = (watch.aOldPolicies || []).find(p => p.direction === 'forward') || watch.aOldPolicies?.[0];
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
  const status = downFault ? { text: `${downFault.link} is down`, dot: C.bad }
    : risky ? { text: 'Failure predicted', dot: C.warn }
    : faults.length ? { text: `${faults[0].link} is ${faults[0].kind === 'congest' ? 'congested' : 'degrading'}`, dot: C.warn }
    : S === 'validate' && pv?.router && maintRef.current ? { text: `${pv.router} in maintenance`, dot: C.warn }
    : dep ? { text: 'SLA protected', dot: C.good }
    : { text: 'Lab ready', dot: C.good };
  const big = present ? 'text-[17px]' : 'text-[15px]';

  // the measured timings, shown as short rows once they exist
  const timings = [
    ...(m.tLoad ? [
      { label: 'Load → SLA risk alarm', ms: m.tBreach ? m.tBreach - m.tLoad : null, tone: C.warn },
      { label: 'Load → policy re-evaluated', ms: m.tAssureMoved ? m.tAssureMoved - m.tLoad : null, tone: C.good },
    ] : []),
    { label: 'Fault → predicted', ms: m.tPredicted && m.tFault ? m.tPredicted - m.tFault : null, tone: C.warn },
    { label: 'Fault → steered away', ms: m.tRerouted && m.tFault ? m.tRerouted - m.tFault : null, tone: C.good },
    { label: 'Steered ahead of failure', ms: lead, tone: C.accent },
    { label: 'Sudden cut → packets flowing', ms: outage?.result?.longest_gap_ms ?? null, tone: C.good },
    { label: 'Controller re-optimised policy', ms: m.tReactive && m.tCut ? m.tReactive - m.tCut : null, tone: C.ink },
  ];

  // live state of each link for the clean map: injected faults, and forecast risk on the links that matter
  const linkState = {};
  const care = new Set([...(dep?.links || []), watch.target, watch.cut].filter(Boolean));
  Object.entries(forecast?.links || {}).forEach(([id, r]) => {
    if (!care.has(id)) return;
    if (['FAIL_PREDICTED', 'DEGRADE_PREDICTED'].includes(r.outlook) || (thr != null && r.p_fail >= thr)) {
      linkState[id] = { risk: true, label: `${id} · ${pct(r.p_fail)} risk` };
    }
  });
  faults.forEach(f => {
    const r = forecast?.links?.[f.link];
    linkState[f.link] = { ...(linkState[f.link] || {}), fault: f.kind,
      label: f.kind === 'down' ? `${f.link} down` : f.kind === 'congest' ? `${f.link} · congested`
        : `${f.link} · ${f.level}% loss${r ? ` · ${pct(r.p_fail)} risk` : ''}` };
  });
  const hostFor = (router) => (topo.hosts || []).find(h => h.router === router && !h.vrf);
  const srcHost = dep?.path?.length ? hostFor(dep.path[0]) : null;
  const dstHost = dep?.path?.length ? hostFor(dep.path[dep.path.length - 1]) : null;

  const shell = present ? 'fixed inset-0 z-[80] overflow-y-auto px-8 py-6' : 'max-w-[1800px] mx-auto pb-10';
  const ghost = 'inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-sm transition-colors disabled:opacity-40 hover:bg-slate-800/70';
  const showChart = ['predict', 'reroute', 'cut', 'recap'].includes(S) && series.length > 1;

  const topBar = (compact) => (
    <div className="demo-font">
      <header className={`flex flex-wrap items-center gap-x-8 gap-y-3 ${compact ? 'px-6 py-3 border-b' : ''}`} style={compact ? { borderColor: C.line, background: 'rgba(9, 13, 22, 0.92)' } : undefined}>
        <h1 className="text-xl font-semibold tracking-tight">{compact ? HEADLINE[S] : 'Predict, then steer'}</h1>
        <ol className="flex flex-1 min-w-[520px] items-center gap-1">
          {STAGES.map((s, i) => {
            const done = i < stage, on = i === stage;
            return (
              <li key={s.id} className="flex-1">
                <button onClick={() => (i <= reached ? setStage(i) : null)} disabled={i > reached || !!busy} className="w-full text-left">
                  <div className="h-[3px] rounded-full transition-colors duration-500" style={{ background: on ? C.accent : done ? C.muted : C.line }} />
                  <div className="mt-1.5 flex items-center gap-1.5 text-xs whitespace-nowrap" style={{ color: on ? C.ink : done ? C.muted : C.faint, fontWeight: on ? 600 : 400 }}>
                    {done ? <CheckCircle2 className="w-3 h-3 shrink-0" style={{ color: C.good }} /> : <span className="tabular-nums">{i + 1}</span>}
                    {s.label}
                  </div>
                </button>
              </li>
            );
          })}
        </ol>
        <div className="flex items-center gap-1">
          <span className="inline-flex items-center gap-2 mr-2 text-sm" style={{ color: C.body }}>
            <span className="w-2 h-2 rounded-full demo-breath" style={{ background: status.dot }} />{status.text}
          </span>
          {!compact && <button onClick={togglePresent} className={ghost} style={{ color: C.muted }} title={present ? 'Exit (Esc)' : 'Present (F)'}>
            {present ? <Minimize2 className="w-4 h-4" /> : <Maximize2 className="w-4 h-4" />}
          </button>}
          <button onClick={reset} disabled={!!busy} className={ghost} style={{ color: C.muted }} title="Reset">
            <RotateCcw className="w-4 h-4" />
          </button>
          <button onClick={() => setStage(s => Math.max(0, s - 1))} disabled={stage === 0 || !!busy} className={ghost} style={{ color: C.muted }} title="Back">
            <ChevronLeft className="w-4 h-4" />
          </button>
          {ahead ? (
            <button onClick={() => setStage(stage + 1)}
                    className="ml-1 inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-semibold transition-opacity hover:opacity-90"
                    style={{ background: C.accent, color: C.onAccent }}>
              Next<ChevronRight className="w-4 h-4" />
            </button>
          ) : pvAction ? (
            <button onClick={pvAction.fn} disabled={!!busy}
                    className="ml-1 inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-semibold transition-opacity hover:opacity-90 disabled:opacity-50"
                    style={{ background: C.accent, color: C.onAccent }}>
              {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : null}{busy || pvAction.label}
              {!busy && <ChevronRight className="w-4 h-4" />}
            </button>
          ) : S === 'assure' && !m.tLoad ? (
            <button onClick={addLoad} disabled={!!busy || !dep}
                    className="ml-1 inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-semibold transition-opacity hover:opacity-90 disabled:opacity-50"
                    style={{ background: C.accent, color: C.onAccent }}>
              {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : null}{busy || 'Congest a link on the path'}
              {!busy && <ChevronRight className="w-4 h-4" />}
            </button>
          ) : loadPending ? (
            <span className="ml-1 inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm" style={{ background: C.sunk, color: C.body }}>
              <Loader2 className="w-4 h-4 animate-spin" />Waiting for the assurance loop…
            </span>
          ) : n.next ? (
            <button onClick={() => go(stage + 1)} disabled={!!busy || nextBlocked}
                    className="ml-1 inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-semibold transition-opacity hover:opacity-90 disabled:opacity-50"
                    style={{ background: C.accent, color: C.onAccent }}>
              {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : null}
              {busy || (waitS > 0 ? `${n.next} in ${waitS} s` : n.next)}
              {!busy && <ChevronRight className="w-4 h-4" />}
            </button>
          ) : S === 'predict' ? (
            <span className="ml-1 inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm" style={{ background: C.sunk, color: C.body }}>
              <Loader2 className="w-4 h-4 animate-spin" />Waiting for the reroute…
            </span>
          ) : null}
        </div>
      </header>
      {compact && (m.tFault || m.tLoad) && (
        <div className="flex flex-wrap gap-x-8 gap-y-1 px-6 py-2 text-sm border-b" style={{ borderColor: C.line, background: 'rgba(9, 13, 22, 0.92)' }}>
          {liveRisk && <span style={{ color: C.muted }}>Risk on {watched}<span className="ml-2 font-semibold tabular-nums" style={{ color: thr != null && liveRisk.p_fail >= thr ? C.bad : C.ink }}>{pct(liveRisk.p_fail)}</span></span>}
          {timings.map(t => (
            <span key={t.label} style={{ color: C.muted }}>{t.label}
              <span className="ml-2 font-semibold tabular-nums" style={{ color: t.ms != null ? t.tone : C.lineStrong }}>{t.ms != null ? fmtS(t.ms) : '–'}</span>
            </span>
          ))}
        </div>
      )}
    </div>
  );

  return (
    <div ref={rootRef} className={`${shell} demo-root`} style={{ background: present ? C.canvas : 'transparent', color: C.ink }}>
      <style>{`
        @import url('https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700&display=swap');
        .demo-root, .demo-font { font-family: 'Manrope', 'Inter', -apple-system, 'Segoe UI', sans-serif; -webkit-font-smoothing: antialiased }
        @keyframes demoPop { from { transform: translateY(6px); opacity: 0 } to { transform: none; opacity: 1 } }
        .demo-label { animation: demoPop .45s ease-out both }
        @keyframes demoFade { from { opacity: 0; transform: translateY(4px) } to { opacity: 1; transform: none } }
        .demo-fade { animation: demoFade .4s ease-out both }
        @keyframes demoBreath { 0%,100% { opacity: 1 } 50% { opacity: .35 } }
        .demo-breath { animation: demoBreath 2s ease-in-out infinite }
      `}</style>

      {topBar(false)}

      {error && <div className="mt-4 px-4 py-2.5 rounded-lg text-sm" style={{ background: C.badSoft, color: C.bad }}>{error}</div>}

      <div className="mt-5 grid grid-cols-1 xl:grid-cols-[minmax(0,1fr)_360px] gap-5">
        {/* MAP: the main thing on every step */}
        <Card className="!p-0 overflow-hidden relative">
          <div className="flex flex-wrap items-baseline gap-x-6 gap-y-1 px-6 pt-5 pr-36">
            <div key={`hl-${S}`} className={`demo-fade font-semibold tracking-tight ${present ? 'text-3xl' : 'text-2xl'}`}>{HEADLINE[S]}</div>
            {shownPath.length > 0 && (
              <div className="text-sm" style={{ color: C.muted }}>
                {S === 'validate' ? 'Proposed route' : 'SR path'} <span className="ml-1.5 font-medium" style={{ color: C.ink }}>{shownPath.join(' → ')}</span>
                {altPath.length > 0 && <span className="ml-3 line-through" style={{ color: C.faint }}>{altPath.join(' → ')}</span>}
              </div>
            )}
          </div>
          <button onClick={() => setDetailed(v => !v)}
                  className="absolute top-5 right-5 z-10 text-xs px-2.5 py-1 rounded-md border hover:bg-slate-800/70"
                  style={{ borderColor: C.line, color: C.faint, background: C.card }}>
            {detailed ? 'Simple map' : 'Detailed map'}
          </button>
          {detailed ? (
            <IspBackboneMap apiBase="/api" activePath={shownPath} altPath={altPath} showAlt={altPath.length > 0}
                            isLive dataplaneMode={dataplane} focusPath={false} showZones showMetrics fullscreenOverlay={topBar(true)}
                            riskLinks={Object.fromEntries(Object.entries(linkState).filter(([, v]) => v.fault !== 'down').map(([k, v]) => [k, v.label]))} />
          ) : (
            <div className="px-2 pb-1">
              <DemoTopology path={shownPath} oldPath={altPath} linkState={linkState}
                            srcHost={S === 'network' ? null : srcHost} dstHost={S === 'network' ? null : dstHost}
                            sids={fwd?.labels || []} />
            </div>
          )}
        </Card>

        {/* SIDE: short talking points, then only the numbers that matter for this step */}
        <div className="space-y-4">
          <Card key={`pts-${S}`} className="demo-fade">
            <Eyebrow>Step {stage + 1} · {STAGES[stage].label}</Eyebrow>
            <ul className="mt-3 space-y-2.5">
              {POINTS[S].map((t, i) => (
                <li key={i} className={`demo-fade flex gap-2.5 leading-snug ${present ? 'text-[16px]' : 'text-[14.5px]'}`} style={{ color: C.body, animationDelay: `${100 + i * 90}ms` }}>
                  <span className="mt-[7px] w-1.5 h-1.5 rounded-full shrink-0" style={{ background: C.accent }} />{t}
                </li>
              ))}
            </ul>
          </Card>
          {S === 'network' && (
            <Card className="demo-fade">
              <div className="grid grid-cols-2 gap-x-4 gap-y-5">
                {[
                  { k: '22', l: 'routers' },
                  { k: '3', l: 'PoPs' },
                  { k: `${forecast?.model?.horizon_s || 30} s`, l: 'forecast horizon' },
                  { k: dataplane === 'sr-mpls' ? 'SR-MPLS' : (dataplane || 'SR'), l: 'dataplane' },
                ].map(x => (
                  <div key={x.l}>
                    <div className="text-3xl font-semibold tracking-tight">{x.k}</div>
                    <div className="text-xs mt-1" style={{ color: C.muted }}>{x.l}</div>
                  </div>
                ))}
              </div>
            </Card>
          )}

          {S === 'steer' && (
            <Card className="demo-fade">
              <Eyebrow>Labels pushed at {fwd?.headend || 'the head end'}</Eyebrow>
              <div className="mt-3"><PacketStack policy={fwd} path={dep?.path} /></div>
            </Card>
          )}

          {S === 'validate' && (
            <Card className="demo-fade">
              <ValidationPanel report={pv?.final} maint={maintRef.current ? pv?.router : null} present={present} />
              {pv?.rejected && pv.final?.approved && (
                <div className="mt-4 pt-3 text-xs" style={{ borderTop: `1px solid ${C.line}`, color: C.muted }}>
                  Rejected first: <span className="line-through">{pv.rejected.path.join(' → ')}</span>
                  <span className="block mt-0.5" style={{ color: C.bad }}>{(pv.rejected.failed || []).map(f => f.detail || f.label || f).join('; ')}</span>
                </div>
              )}
            </Card>
          )}

          {S === 'assure' && (
            <>
              <Card className="demo-fade">
                <AssurancePanel latest={assure} report={slaRep} present={present} />
              </Card>
              <Card className="demo-fade">
                <RiskMeter p={assure?.sla_ml?.p_breach} threshold={assure?.sla_ml?.threshold}
                           label="Chance this intent’s SLA breaks soon (ML)"
                           outlook={assure?.sla_ml ? (assure.sla_ml.at_risk ? 'at risk' : 'ok') : null} />
                {assure?.sla_ml?.at_risk && assure.sla_ml.drivers?.length > 0 && (
                  <ul className="mt-3 space-y-1">
                    {assure.sla_ml.drivers.slice(0, 3).map(d => <li key={d} className="text-xs" style={{ color: C.body }}>· {d}</li>)}
                  </ul>
                )}
                {!assure?.sla_ml && assure && <div className="text-sm mt-3" style={{ color: C.warn }}>SLA risk model not available.</div>}
                {aSeries.length > 1 && (
                  <div className="mt-4">
                    <RiskChart series={aSeries} threshold={assure?.sla_ml?.threshold} marks={aMarks} startLabel="demo start" />
                  </div>
                )}
              </Card>
              {m.tAssureMoved && (
                <Card className="demo-fade">
                  <PathRow tone="old" title={`Before · ${watch.aTarget} congested`} path={watch.aOldPath} labels={aFwdOld?.pushed || aFwdOld?.labels} />
                  <PathRow tone="new" title="After · re-evaluated, SLA still met" path={dep?.path} labels={fwd?.pushed || fwd?.labels} />
                </Card>
              )}
            </>
          )}

          {S === 'recap' && slaRep?.compliance_pct != null && (
            <Card className="demo-fade">
              <div className="flex items-baseline justify-between gap-3">
                <span className="text-sm" style={{ color: C.muted }}>SLA met during the demo</span>
                <span className="tabular-nums font-semibold text-3xl" style={{ color: slaRep.compliance_pct >= 99 ? C.good : C.warn }}>{slaRep.compliance_pct}%</span>
              </div>
              <div className="text-xs mt-1" style={{ color: C.faint }}>
                {slaRep.samples} assurance cycles · {slaRep.violations} violation{slaRep.violations === 1 ? '' : 's'} · {slaRep.reroutes ?? slaRep.moves?.length ?? 0} policy moves
              </div>
              {(slaRep.episodes || []).filter(e => e.start * 1000 >= (m.tStart || 0) - 1000).map(e => (
                <div key={e.start} className="text-xs mt-1.5" style={{ color: C.muted }}>
                  Violated {Math.round(e.duration_sec)} s: {e.root_cause?.reason || e.root_cause?.check || 'unknown cause'}
                  {m.tCut && e.start * 1000 >= m.tCut - 15000 ? ' (the sudden cut)' : ''}
                </div>
              ))}
            </Card>
          )}

          {S === 'cut' && (
            <Card className="demo-fade">
              <Eyebrow>Packets stopped for</Eyebrow>
              <div className="text-[56px] leading-none mt-2 tabular-nums" style={{ fontFamily: SERIF, color: outage?.result?.ok ? C.good : C.muted }}>
                {outage?.result?.ok ? <>{outage.result.longest_gap_ms}<span className="text-3xl"> ms</span></> : outage?.running ? <span className="text-3xl">measuring…</span> : <span className="text-3xl">–</span>}
              </div>
              <div className="text-sm mt-3" style={{ color: C.body }}>TI-LFA switched to a precomputed backup path. No prediction involved.</div>
              <div className="text-xs mt-1" style={{ color: C.faint }}>Measured live: a ping every 10 ms between the two subscriber sites.</div>
              <div className="text-sm mt-4 pt-4" style={{ borderTop: `1px solid ${C.line}`, color: C.muted }}>
                Controller moved the SR policy{' '}
                <span className="font-semibold tabular-nums" style={{ color: C.ink }}>{m.tReactive && m.tCut ? `${fmtS(m.tReactive - m.tCut)} later` : 'next'}</span>
                <div className="text-xs mt-1" style={{ color: C.faint }}>That is re-optimisation onto the best path, not an outage: traffic was already flowing.</div>
              </div>
            </Card>
          )}

          {S === 'predict' && (
            <Card className="demo-fade">
              <RiskMeter p={liveRisk?.p_fail} threshold={thr} link={watched} outlook={liveRisk?.outlook} />
              {liveRisk?.now && (
                <div className="grid grid-cols-3 gap-3 mt-5 pt-4" style={{ borderTop: `1px solid ${C.line}` }}>
                  {[['Loss', `${liveRisk.now.loss_pct}%`], ['RTT', `×${liveRisk.now.rtt_x_baseline}`], ['Load', `${liveRisk.now.utilization_pct}%`]].map(([k, v]) => (
                    <div key={k}>
                      <div className="text-xs" style={{ color: C.muted }}>{k}</div>
                      <div className="text-lg mt-0.5 tabular-nums">{v}</div>
                    </div>
                  ))}
                </div>
              )}
              {S === 'predict' && (
                <button onClick={worsen} disabled={!!busy || !watch.target} className={`${ghost} mt-4 -ml-2.5 text-xs`} style={{ color: C.faint }}>
                  Raise loss to 8%
                </button>
              )}
              {!forecast?.model?.available && <div className="text-sm mt-3" style={{ color: C.warn }}>Forecaster not available.</div>}
            </Card>
          )}

          {S === 'reroute' && (
            <Card className="demo-fade">
              <PathRow tone="old" title={`Before · ${watch.target} at risk`} path={watch.oldPath} labels={oldFwd?.pushed || oldFwd?.labels} />
              <PathRow tone="new" title="After · new label stack" path={dep?.path} labels={fwd?.pushed || fwd?.labels} />
              <button onClick={killOld} disabled={!!busy || !!m.tKill}
                      className="mt-3 w-full inline-flex justify-center items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium border transition-colors hover:bg-rose-500/10 disabled:opacity-60"
                      style={{ borderColor: 'rgba(244, 63, 94, 0.4)', color: C.bad }}>
                <Scissors className="w-4 h-4" />{m.tKill ? `${watch.target} down, traffic unaffected` : `Take ${watch.target} down`}
              </button>
            </Card>
          )}

          {showChart && (
            <Card className="demo-fade">
              <Eyebrow>Risk on {watched}</Eyebrow>
              <div className="mt-2">
                <RiskChart series={series} threshold={thr}
                           marks={[
                             m.tPredicted && { t: m.tPredicted, label: 'predicted', color: C.warn },
                             m.tRerouted && { t: m.tRerouted, label: 'steered', color: C.good },
                             m.tKill && { t: m.tKill, label: 'link down', color: C.bad },
                             m.tReactive && { t: m.tReactive, label: 'rerouted', color: C.good },
                           ].filter(Boolean)} />
              </div>
            </Card>
          )}

          {(m.tFault || (m.tLoad && S !== 'assure')) && (
            <Card className="demo-fade">
              <div className={S === 'recap' ? 'space-y-5' : 'space-y-3'}>
                {timings.map(t => (
                  <div key={t.label} className="flex items-baseline justify-between gap-3">
                    <span className="text-sm" style={{ color: C.muted }}>{t.label}</span>
                    <span className={`tabular-nums font-semibold ${S === 'recap' ? 'text-3xl' : 'text-lg'}`} style={{ color: t.ms != null ? t.tone : C.lineStrong }}>
                      {t.ms != null ? fmtS(t.ms) : '–'}
                    </span>
                  </div>
                ))}
              </div>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}
