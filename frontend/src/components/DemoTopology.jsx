import React, { useMemo } from 'react';
import { useLabTopology } from '../data/labTopology';

/*
 * DemoTopology - a calm, presentation-first drawing of the ISP backbone for the Live Demo.
 *
 * Quiet on purpose, in the dashboard's own dark palette: soft regions, hairline links, plain router nodes,
 * and one sky accent for the SR path. Colour is only spent on meaning: the path (accent), predicted risk (amber),
 * a link that is down (red) and the previous path (grey dashes).
 */

const W = 1200, H = 620;
const INK = '#f1f5f9', BODY = '#cbd5e1', MUTED = '#94a3b8', FAINT = '#64748b';
const LINE = '#334155', LINE_CORE = '#475569', REGION_FILL = 'rgba(30, 41, 59, 0.35)', CARD = '#0f172a';
const ACCENT = '#38bdf8', ACCENT_SOFT = '#0c2a3d', WARN = '#fbbf24', BAD = '#f43f5e';

const REGION = {
  nor: { x: 30, w: 350, label: 'North PoP' },
  cen: { x: 410, w: 380, label: 'Central PoP' },
  sou: { x: 820, w: 350, label: 'South PoP' },
};
const POS = {
  BR1: [210, 110], RR1: [535, 110], RR2: [665, 110], BR2: [990, 110],
  P3: [135, 230], P4: [285, 300], P1: [530, 230], P2: [670, 300], P5: [915, 230], P6: [1065, 300],
  AGG1: [75, 440], AGG2: [160, 440], AGG3: [245, 440], PE3: [330, 440],
  AGG4: [460, 440], AGG5: [550, 440], PE1: [645, 440], PE2: [735, 440],
  AGG6: [865, 440], AGG7: [950, 440], AGG8: [1035, 440], PE4: [1120, 440],
};
const BEND = { C8: -105, C9: 110 };
// Role is shown by size and a short tag, not by colour.
const ROLE = {
  'core-p': { r: 22, tag: 'P', name: 'Core' },
  pe: { r: 17, tag: 'PE', name: 'Provider edge' },
  'metro-agg': { r: 14, tag: '', name: 'Aggregation' },
  border: { r: 18, tag: 'BR', name: 'Internet border' },
  'route-reflector': { r: 15, tag: 'RR', name: 'Route reflector' },
};

function geom(a, b, bend = 0) {
  if (!bend) return { d: `M${a[0]},${a[1]} L${b[0]},${b[1]}`, mx: (a[0] + b[0]) / 2, my: (a[1] + b[1]) / 2, c: null };
  const mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2;
  const dx = b[0] - a[0], dy = b[1] - a[1], len = Math.hypot(dx, dy) || 1;
  const cx = mx + (-dy / len) * bend * 2, cy = my + (dx / len) * bend * 2;
  return { d: `M${a[0]},${a[1]} Q${cx},${cy} ${b[0]},${b[1]}`, mx: 0.25 * a[0] + 0.5 * cx + 0.25 * b[0], my: 0.25 * a[1] + 0.5 * cy + 0.25 * b[1], c: [cx, cy] };
}

// One continuous SVG path through a router sequence, following each link's own curve.
function routeD(path, linkOf) {
  let d = '';
  for (let i = 0; i < path.length - 1; i++) {
    const a = POS[path[i]], b = POS[path[i + 1]];
    if (!a || !b) continue;
    const l = linkOf(path[i], path[i + 1]);
    let bend = l ? (BEND[l.id] || 0) : 0;
    if (l && l.source !== path[i]) bend = -bend;
    const g = geom(a, b, bend);
    d += i === 0 ? `M${a[0]},${a[1]} ` : '';
    d += g.c ? `Q${g.c[0]},${g.c[1]} ${b[0]},${b[1]} ` : `L${b[0]},${b[1]} `;
  }
  return d.trim();
}

function Pill({ x, y, text, color }) {
  const w = Math.max(64, text.length * 8 + 24);
  return (
    <g transform={`translate(${x},${y})`}>
      <rect x={-w / 2} y="-14" width={w} height="28" rx="14" fill={CARD} stroke={color} strokeOpacity="0.55" />
      <text y="5" textAnchor="middle" fontSize="14" fontWeight="500" fill={color}>{text}</text>
    </g>
  );
}

export default function DemoTopology({ path = [], oldPath = [], linkState = {}, srcHost, dstHost, sids = [], className = '' }) {
  const topo = useLabTopology('/api');
  const nodes = useMemo(() => topo.nodes.filter(n => POS[n.id]), [topo]);
  const links = useMemo(() => topo.links.filter(l => POS[l.source] && POS[l.target]), [topo]);
  const linkOf = (u, v) => links.find(l => (l.source === u && l.target === v) || (l.source === v && l.target === u));
  const onPath = new Set(), onOld = new Set();
  path.forEach((r, i) => { if (i) { const l = linkOf(path[i - 1], r); if (l) onPath.add(l.id); } });
  oldPath.forEach((r, i) => { if (i) { const l = linkOf(oldPath[i - 1], r); if (l) onOld.add(l.id); } });
  const hop = (id) => path.indexOf(id);
  const sidSet = new Set(sids);
  const has = path.length > 1;
  const d = has ? routeD(path, linkOf) : '';
  const dOld = oldPath.length > 1 ? routeD(oldPath, linkOf) : '';
  const hosts = [srcHost && { ...srcHost, kind: 'From' }, dstHost && { ...dstHost, kind: 'To' }].filter(Boolean);

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className={`w-full h-auto block ${className}`} role="img" aria-label="ISP backbone topology with the SR path"
         style={{ fontFamily: "'Inter', -apple-system, 'Segoe UI', sans-serif" }}>
      <style>{`
        @keyframes dtBreath { 0%,100% { opacity: .9 } 50% { opacity: .45 } }
        .dt-breath { animation: dtBreath 1.8s ease-in-out infinite }
        @keyframes dtDash { to { stroke-dashoffset: -24 } }
        .dt-dash { animation: dtDash 1.4s linear infinite }
        .dt-node { transition: opacity .4s }
      `}</style>

      {/* PoP regions */}
      {Object.entries(REGION).map(([k, r]) => (
        <g key={k}>
          <rect x={r.x} y={30} width={r.w} height={H - 90} rx="20" fill={REGION_FILL} />
          <text x={r.x + 20} y={56} fontSize="16" fontWeight="500" fill={MUTED}>{r.label}</text>
        </g>
      ))}

      {/* links */}
      {links.map(l => {
        const g = geom(POS[l.source], POS[l.target], BEND[l.id] || 0);
        const st = linkState[l.id] || {};
        const core = /core|long/.test(l.type || '');
        const down = st.fault === 'down';
        const risk = !down && (st.risk || st.fault === 'loss');
        const dim = has && !onPath.has(l.id) && !onOld.has(l.id) && !down && !risk;
        return (
          <g key={l.id}>
            <path d={g.d} fill="none" stroke={core ? LINE_CORE : LINE} strokeWidth={core ? 2 : 1.3} strokeLinecap="round" opacity={dim ? 0.5 : 1} />
            {risk && <path d={g.d} fill="none" stroke={WARN} strokeWidth="3" strokeDasharray="8 4" className="dt-dash" />}
            {down && <>
              <path d={g.d} fill="none" stroke={BAD} strokeWidth="2.5" strokeDasharray="3 6" strokeLinecap="round" />
              <g transform={`translate(${g.mx},${g.my})`}>
                <circle r="11" fill={CARD} stroke={BAD} strokeWidth="1.5" />
                <path d="M-4,-4 L4,4 M4,-4 L-4,4" stroke={BAD} strokeWidth="2" strokeLinecap="round" />
              </g>
            </>}
            {(risk || down) && <Pill x={g.mx} y={g.my + (down ? 28 : -20)} text={st.label || `${l.id} ${down ? 'down' : 'at risk'}`} color={down ? BAD : WARN} />}
          </g>
        );
      })}

      {/* previous path */}
      {dOld && <path d={dOld} fill="none" stroke={FAINT} strokeWidth="2.5" strokeDasharray="6 6" strokeLinecap="round" />}

      {/* SR path with packets */}
      {has && (
        <g key={d}>
          <path d={d} fill="none" stroke={ACCENT} strokeWidth="10" opacity="0.12" strokeLinecap="round" strokeLinejoin="round" />
          <path d={d} fill="none" stroke={ACCENT} strokeWidth="3.5" strokeLinecap="round" strokeLinejoin="round" />
          {[0, 0.75, 1.5, 2.25].map(t => (
            <circle key={t} r="4.5" fill={CARD} stroke={ACCENT} strokeWidth="2">
              <animateMotion dur="3s" begin={`${t}s`} repeatCount="indefinite" path={d} />
            </circle>
          ))}
        </g>
      )}

      {/* subscriber sites of the intent */}
      {hosts.map(h => {
        const r = POS[h.router];
        if (!r) return null;
        const y = 525;
        const name = h.label || h.id || '';
        const w = Math.max(130, name.length * 8.5 + 32);
        return (
          <g key={h.id}>
            <path d={`M${r[0]},${r[1] + 16} L${r[0]},${y - 20}`} stroke={ACCENT} strokeWidth="1.5" strokeDasharray="2 4" />
            <g transform={`translate(${r[0]},${y})`}>
              <rect x={-w / 2} y="-24" width={w} height="48" rx="10" fill={CARD} stroke={LINE_CORE} />
              <text y="-5" textAnchor="middle" fontSize="12.5" fill={MUTED}>{h.kind}</text>
              <text y="13" textAnchor="middle" fontSize="15" fontWeight="600" fill={INK}>{name}</text>
            </g>
          </g>
        );
      })}

      {/* routers */}
      {nodes.map(n => {
        const [x, y] = POS[n.id];
        const role = ROLE[n.role_key] || ROLE['metro-agg'];
        const i = hop(n.id), on = i >= 0;
        const r = role.r;
        return (
          <g key={n.id} className="dt-node" transform={`translate(${x},${y})`} opacity={has && !on ? 0.6 : 1}>
            <circle r={r} fill={on ? ACCENT_SOFT : CARD} stroke={on ? ACCENT : LINE_CORE} strokeWidth={on ? 2.2 : 1.4} />
            {role.tag && <text y="3.8" textAnchor="middle" fontSize={r > 18 ? 12.5 : 11} fontWeight="600" fill={on ? ACCENT : MUTED}>{role.tag}</text>}
            <text y={r + 19} textAnchor="middle" fontSize="15.5" fontWeight={on ? 600 : 500} fill={on ? INK : BODY}>{n.id}</text>
            {n.sid && (on || n.role_key === 'core-p') && (
              <text y={r + 35} textAnchor="middle" fontSize="12.5" fontFamily="'JetBrains Mono', ui-monospace, monospace"
                    fill={sidSet.has(n.sid) ? ACCENT : FAINT} fontWeight={sidSet.has(n.sid) ? 600 : 400}>SID {n.sid}</text>
            )}
            {on && (
              <g transform={`translate(${r * 0.75},${-r * 0.75})`}>
                <circle r="8.5" fill={ACCENT} />
                <text y="3.5" textAnchor="middle" fontSize="10" fontWeight="700" fill="#04111d">{i + 1}</text>
              </g>
            )}
          </g>
        );
      })}

      {/* legend */}
      <g transform={`translate(34, ${H - 22})`} fontSize="14" fill={MUTED}>
        <g><line x1="0" x2="24" y1="-4" y2="-4" stroke={ACCENT} strokeWidth="3.5" strokeLinecap="round" /><text x="32" y="0">SR path</text></g>
        <g transform="translate(125,0)"><line x1="0" x2="24" y1="-4" y2="-4" stroke={FAINT} strokeWidth="2.5" strokeDasharray="5 5" /><text x="32" y="0">Previous path</text></g>
        <g transform="translate(285,0)"><line x1="0" x2="24" y1="-4" y2="-4" stroke={WARN} strokeWidth="3" strokeDasharray="6 3" /><text x="32" y="0">Predicted risk</text></g>
        <g transform="translate(440,0)"><line x1="0" x2="24" y1="-4" y2="-4" stroke={BAD} strokeWidth="2.5" strokeDasharray="3 5" /><text x="32" y="0">Link down</text></g>
        <text x="1132" y="0" textAnchor="end" fill={FAINT}>P core · PE edge · BR border · RR reflector</text>
      </g>
    </svg>
  );
}
