import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  Globe, Shield, Router, Network, Layers, Server, Database, Users, Building2, Cloud, Share2, Radio,
  ZoomIn, ZoomOut, Maximize2, Expand, Minimize, Activity, Cpu, GitBranch,
} from 'lucide-react';
import { useLabTopology } from '../data/labTopology';

/*
 * IspBackboneMap - presentation-grade view of the ISP backbone lab (TOPOLOGY=isp).
 *
 * Layout: three PoP columns (North / Central / South) x network tiers (external & peering, border,
 * control plane, core, edge, subscribers). Router role -> shape: P = hexagon, PE = square, AGG = circle,
 * BR = diamond, RR = dashed ring, external AS = cloud pill, IXP = fabric bar.
 *
 * Live data (all optional, the view degrades gracefully when the backend or lab is down):
 *   GET {apiBase}/isis/topology      link / host state (IS-IS adjacency view)            every 10 s
 *   GET {apiBase}/workflow/telemetry per-link utilisation, Mb/s, RTT (assurance sampler)   every 5 s
 * Path overlay comes from props (activePath / altPath), the same contract as EnterpriseMap.
 */

const VB = { x: -150, y: 0, w: 1790, h: 960 };

const C = {
  bg: '#060a13', text: '#e2e8f0', muted: '#94a3b8', dim: '#64748b', line: '#1e293b',
  accent: '#38bdf8', success: '#34d399', danger: '#f43f5e', warning: '#fbbf24', purple: '#c084fc',
};
const ROLE = {
  'core-p':          { color: '#818cf8', label: 'Core P router',      icon: Router },
  pe:                { color: '#34d399', label: 'Provider edge (PE)', icon: Network },
  'metro-agg':       { color: '#38bdf8', label: 'Metro aggregation',  icon: Layers },
  border:            { color: '#e879f9', label: 'Internet border',    icon: Shield },
  'route-reflector': { color: '#94a3b8', label: 'Route reflector',    icon: Radio },
  transit:           { color: '#fbbf24', label: 'Transit provider',   icon: Cloud },
  customer:          { color: '#fb923c', label: 'Business customer',  icon: Building2 },
  peer:              { color: '#fbbf24', label: 'Content peer',       icon: Globe },
  ixp:               { color: '#2dd4bf', label: 'IXP fabric',         icon: Share2 },
};
const HOST_ICON = { subscribers: Users, 'vpn-site': Building2, customer: Server, internet: Globe, content: Database };
const POP = {
  nor: { label: 'NORTH POP', x: 40, w: 520, color: '#38bdf8' },
  cen: { label: 'CENTRAL POP', x: 580, w: 480, color: '#818cf8' },
  sou: { label: 'SOUTH POP', x: 1080, w: 520, color: '#34d399' },
};
const TIERS = [
  { y: 70, label: 'EXTERNAL' }, { y: 245, label: 'BORDER' }, { y: 300, label: 'CONTROL PLANE' },
  { y: 420, label: 'CORE (P)' }, { y: 600, label: 'EDGE (PE · AGG)' }, { y: 715, label: 'SUBSCRIBERS' },
  { y: 845, label: 'CUSTOMERS' },
];
// Hand-placed positions (the backend's x/y are a fallback for nodes not listed here)
const POS = {
  'TRANSIT-A': [250, 70], 'PEER-A': [820, 70], 'TRANSIT-B': [1390, 70], IXP: [820, 150],
  BR1: [330, 245], BR2: [1310, 245], RR1: [700, 300], RR2: [940, 300],
  P3: [250, 390], P4: [450, 455], P1: [710, 390], P2: [930, 455], P5: [1190, 390], P6: [1390, 455],
  AGG1: [120, 600], AGG2: [230, 600], AGG3: [340, 600], PE3: [470, 600],
  AGG4: [640, 600], AGG5: [750, 600], PE1: [870, 600], PE2: [990, 600],
  AGG6: [1130, 600], AGG7: [1240, 600], AGG8: [1350, 600], PE4: [1490, 600],
  'CUST-A': [670, 845],
};
const HOST_POS = {
  'inet-a': [70, 70], 'inet-b': [1570, 70], 'cdn-a': [1010, 70],
  'sub-n1': [120, 715], 'sub-n2': [340, 715], 'sub-c1': [640, 715], 'ent-1': [920, 715],
  'sub-s1': [1130, 715], 'sub-s2': [1350, 715], 'ent-2': [1490, 715], 'cust-a-srv': [870, 845],
};
const BEND = { C8: -130, C9: 110, X5: -100, X4: 0 };

const capWidth = (mbps) => (mbps >= 1000 ? 5 : mbps >= 400 ? 4 : mbps >= 100 ? 2.6 : 1.6);
const LINK_COLOR = {
  'core-intra': '#a5b4fc', 'core-inter': '#818cf8', 'long-haul': '#fbbf24', 'agg-uplink': '#7dd3fc',
  'pe-uplink': '#6ee7b7', 'border-uplink': '#f0abfc', 'rr-uplink': '#64748b', 'ebgp-transit': '#c084fc',
  'ebgp-customer': '#fb923c', internet: '#475569', 'ixp-port': '#2dd4bf',
};
const LINK_DASH = { 'long-haul': '14 7', 'rr-uplink': '2 6', 'ebgp-transit': '9 6', 'ebgp-customer': '9 6', internet: '3 7', 'ixp-port': '2 5' };
const utilColor = (u) => (u == null ? null : u >= 90 ? '#f43f5e' : u >= 70 ? '#fb923c' : u >= 40 ? '#fbbf24' : '#34d399');

function curve(a, b, bend = 0, t = 0.5) {
  const mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2;
  const dx = b.x - a.x, dy = b.y - a.y, len = Math.hypot(dx, dy) || 1;
  const cx = mx + (-dy / len) * bend, cy = my + (dx / len) * bend;
  const d = bend ? `M${a.x},${a.y} Q${cx},${cy} ${b.x},${b.y}` : `M${a.x},${a.y} L${b.x},${b.y}`;
  const u = 1 - t;
  return { d, lx: u * u * a.x + 2 * u * t * cx + t * t * b.x, ly: u * u * a.y + 2 * u * t * cy + t * t * b.y };
}
const hexPts = (r) => Array.from({ length: 6 }, (_, i) => {
  const a = (Math.PI / 3) * i + Math.PI / 6;
  return `${(r * Math.cos(a)).toFixed(1)},${(r * Math.sin(a)).toFixed(1)}`;
}).join(' ');

function Shape({ roleKey, r, fill, stroke, sw, dash }) {
  if (roleKey === 'core-p') return <polygon points={hexPts(r + 4)} fill={fill} stroke={stroke} strokeWidth={sw} strokeDasharray={dash} />;
  if (roleKey === 'pe') return <rect x={-r} y={-r} width={r * 2} height={r * 2} rx={Math.max(2, r * 0.3)} fill={fill} stroke={stroke} strokeWidth={sw} strokeDasharray={dash} />;
  if (roleKey === 'border') return <rect x={-r * 0.95} y={-r * 0.95} width={r * 1.9} height={r * 1.9} rx="6" transform="rotate(45)" fill={fill} stroke={stroke} strokeWidth={sw} strokeDasharray={dash} />;
  if (roleKey === 'route-reflector') return <circle r={r - 3} fill={fill} stroke={stroke} strokeWidth={sw} strokeDasharray={dash || '3 3'} />;
  return <circle r={r} fill={fill} stroke={stroke} strokeWidth={sw} strokeDasharray={dash} />;
}

function usePoll(url, ms, onFail) {
  const [data, setData] = useState(null);
  useEffect(() => {
    let alive = true;
    const load = () => fetch(url).then(r => (r.ok ? r.json() : null)).then(d => {
      if (!alive) return;
      if (d) setData(d); else if (onFail) onFail();
    }).catch(() => { if (alive && onFail) onFail(); });
    load();
    const id = setInterval(load, ms);
    return () => { alive = false; clearInterval(id); };
  }, [url, ms]);
  return data;
}

export default function IspBackboneMap({
  activePath = [], altPath = [], showAlt = false, source = '', destination = '',
  isLive = false, throughputMbps = 0, prediction = 'LOW', dataplaneMode = null,
  apiBase = '/api', onNodeClick, onLinkClick, className = '', focusPath = false, showMetrics = true, showZones = true,
  fullscreenOverlay = null, // optional: shown above the map while it is full screen (Live Demo puts its step progress here)
  riskLinks = {}, // optional: { linkId: 'label' } drawn as a dashed amber warning (Live Demo uses it for forecast risk and injected loss)
}) {
  const topo = useLabTopology(apiBase);
  const wrapRef = useRef(null);
  const svgRef = useRef(null);
  const drag = useRef(null);
  const [view, setView] = useState(VB);
  const [hover, setHover] = useState(null);
  const [full, setFull] = useState(false);

  const [isisFailed, setIsisFailed] = useState(false);
  const isis = usePoll(`${apiBase}/isis/topology`, 10000, () => setIsisFailed(true));
  const tele = usePoll(`${apiBase}/workflow/telemetry`, 5000);

  // ---------------------------------------------------------------- model
  const nodes = useMemo(() => topo.nodes.map(n => {
    const p = POS[n.id] || [n.x, n.y];
    return { ...n, x: p[0], y: p[1], rk: n.role_key, r: n.role_key === 'core-p' ? 22 : n.role_key === 'route-reflector' ? 17 : n.role_key === 'border' ? 21 : 19 };
  }), [topo]);
  const nodeById = useMemo(() => Object.fromEntries(nodes.map(n => [n.id, n])), [nodes]);
  const hosts = useMemo(() => topo.hosts.map(h => {
    const p = HOST_POS[h.id] || [h.x, h.y + 100];
    return { ...h, x: p[0], y: p[1] };
  }), [topo]);
  const hostById = useMemo(() => Object.fromEntries(hosts.map(h => [h.id, h])), [hosts]);
  const links = topo.links;
  const linkBetween = useCallback((u, v) => links.find(l => (l.source === u && l.target === v) || (l.source === v && l.target === u)), [links]);

  // ---------------------------------------------------------------- live state
  const linkState = useMemo(() => Object.fromEntries((isis?.links || []).map(l => [l.id, l.state])), [isis]);
  const hostState = useMemo(() => Object.fromEntries((isis?.hosts || []).map(h => [h.id, h.state])), [isis]);
  const util = useMemo(() => tele?.links || {}, [tele]);
  const liveOk = !!isis;
  const isisLinks = links.filter(l => l.isis !== false);
  const upCount = isisLinks.filter(l => linkState[l.id] === 'UP').length;
  const downCount = isisLinks.filter(l => linkState[l.id] === 'DOWN').length;
  const hottest = useMemo(() => {
    let best = null;
    Object.values(util).forEach(l => { if (l && l.utilization_pct != null && (!best || l.utilization_pct > best.utilization_pct)) best = l; });
    return best;
  }, [util]);

  // ---------------------------------------------------------------- path overlay
  const routerPath = useMemo(() => (activePath || []).filter(p => nodeById[p]), [activePath, nodeById]);
  const pathLinks = useMemo(() => {
    const out = [];
    for (let i = 0; i < routerPath.length - 1; i++) {
      const l = linkBetween(routerPath[i], routerPath[i + 1]);
      if (l) out.push({ l, from: routerPath[i] });
    }
    return out;
  }, [routerPath, linkBetween]);
  const pathIds = new Set(pathLinks.map(x => x.l.id));
  const altIds = useMemo(() => {
    const s = new Set();
    if (!showAlt) return s;
    for (let i = 0; i < (altPath || []).length - 1; i++) { const l = linkBetween(altPath[i], altPath[i + 1]); if (l) s.add(l.id); }
    return s;
  }, [altPath, showAlt, linkBetween]);
  const hasPath = routerPath.length >= 2;
  const pathColor = prediction === 'HIGH' ? C.danger : prediction === 'MEDIUM' ? C.warning : '#22d3ee';
  // Endpoints: the named host, else the first host behind the path's first / last router (intent paths are router lists)
  const srcHost = hostById[source] || (hasPath ? hosts.find(h => h.router === routerPath[0]) : null);
  const dstHost = hostById[destination] || (hasPath ? hosts.find(h => h.router === routerPath[routerPath.length - 1]) : null);
  const segList = routerPath.slice(1).map(id => nodeById[id]?.sid).filter(Boolean);

  const geo = (l) => curve(nodeById[l.source], nodeById[l.target], BEND[l.id] || 0, BEND[l.id] ? 0.5 : 0.5);
  const directed = (l, from) => (from === l.source ? curve(nodeById[l.source], nodeById[l.target], BEND[l.id] || 0).d
    : curve(nodeById[l.target], nodeById[l.source], -(BEND[l.id] || 0)).d);
  const flowSegments = useMemo(() => {
    const seg = [];
    if (srcHost && nodeById[srcHost.router] && routerPath[0] === srcHost.router) seg.push(`M${srcHost.x},${srcHost.y} L${nodeById[srcHost.router].x},${nodeById[srcHost.router].y}`);
    pathLinks.forEach(({ l, from }) => seg.push(directed(l, from)));
    if (dstHost && nodeById[dstHost.router] && routerPath[routerPath.length - 1] === dstHost.router) seg.push(`M${nodeById[dstHost.router].x},${nodeById[dstHost.router].y} L${dstHost.x},${dstHost.y}`);
    return seg;
  }, [pathLinks, srcHost, dstHost, routerPath, nodeById]); // eslint-disable-line react-hooks/exhaustive-deps
  const flowD = flowSegments.join(' ');
  const tput = Math.max(0, Number(throughputMbps) || 0);
  const flowDur = isLive ? Math.max(1.4, 4.2 - tput / 40) : 3.6;

  // ---------------------------------------------------------------- zoom / pan / fullscreen
  useEffect(() => {
    const svg = svgRef.current;
    if (!svg) return undefined;
    const onWheel = (e) => {
      e.preventDefault();
      const r = svg.getBoundingClientRect();
      setView(v => {
        const k = e.deltaY > 0 ? 1.12 : 1 / 1.12;
        const w = Math.min(VB.w * 1.5, Math.max(VB.w / 4, v.w * k)), h = w * (VB.h / VB.w);
        const px = v.x + ((e.clientX - r.left) / r.width) * v.w, py = v.y + ((e.clientY - r.top) / r.height) * v.h;
        return { x: px - (px - v.x) * (w / v.w), y: py - (py - v.y) * (h / v.h), w, h };
      });
    };
    svg.addEventListener('wheel', onWheel, { passive: false });
    return () => svg.removeEventListener('wheel', onWheel);
  }, []);
  const zoom = (k) => setView(v => {
    const w = Math.min(VB.w * 1.5, Math.max(VB.w / 4, v.w * k)), h = w * (VB.h / VB.w);
    return { x: v.x + (v.w - w) / 2, y: v.y + (v.h - h) / 2, w, h };
  });
  const onDown = (e) => { if (e.button === 0) drag.current = { sx: e.clientX, sy: e.clientY, v: view }; };
  const onMove = (e) => {
    if (!drag.current) return;
    const r = svgRef.current.getBoundingClientRect();
    const { sx, sy, v } = drag.current;
    setView({ ...v, x: v.x - ((e.clientX - sx) / r.width) * v.w, y: v.y - ((e.clientY - sy) / r.height) * v.h });
  };
  const onUp = () => { drag.current = null; };
  useEffect(() => {
    const fn = () => setFull(document.fullscreenElement === wrapRef.current);
    document.addEventListener('fullscreenchange', fn);
    return () => document.removeEventListener('fullscreenchange', fn);
  }, []);
  const toggleFull = () => {
    if (document.fullscreenElement) document.exitFullscreen?.();
    else wrapRef.current?.requestFullscreen?.().catch(() => {});
  };

  // ---------------------------------------------------------------- tooltip
  const tip = useMemo(() => {
    if (!hover) return null;
    if (hover.kind === 'node') {
      const n = nodeById[hover.id];
      const adj = links.filter(l => l.source === n.id || l.target === n.id);
      const role = ROLE[n.rk] || { color: C.muted, label: n.role };
      return { x: n.x, y: n.y, color: role.color, title: `${n.id} · ${role.label}`,
        rows: [['Site', n.site === 'external' ? `AS${n.asn}` : (POP[n.site]?.label || n.site || '—')],
          ...(n.loopback ? [['Loopback', `${n.loopback}/32`]] : []), ...(n.sid ? [['SR node SID', String(n.sid)]] : []),
          ...(n.asn ? [['AS', String(n.asn)]] : []),
          ['Adjacencies', `${adj.filter(l => l.isis !== false && linkState[l.id] === 'UP').length}/${adj.filter(l => l.isis !== false).length} IS-IS up`]] };
    }
    if (hover.kind === 'host') {
      const h = hostById[hover.id];
      return { x: h.x, y: h.y, color: C.warning, title: h.label,
        rows: [['IP', h.ip], ['Subnet', h.subnet], ['Attached to', h.router], ...(h.vrf ? [['VRF', h.vrf]] : []),
          ['Container', hostState[h.id] || (liveOk ? 'not deployed' : '—')]] };
    }
    const l = links.find(x => x.id === hover.id);
    const g = geo(l);
    const u = util[l.id];
    return { x: g.lx, y: g.ly, color: LINK_COLOR[l.type] || C.muted, title: `${l.id} · ${l.meaning || l.type}`,
      rows: [['Endpoints', `${l.source} ↔ ${l.target}`], [l.isis === false ? 'Policy metric' : 'IS-IS metric', String(l.metric ?? l.cost)],
        ['Capacity', `${l.capacity || ''} (lab ${l.capacity_mbps} Mb/s)`],
        ['State', l.isis === false ? 'eBGP / L2 (not IS-IS)' : (linkState[l.id] || 'unknown')],
        ...(u && u.utilization_pct != null ? [['Utilisation', `${u.utilization_pct.toFixed(1)}% · ${(u.mbps || 0).toFixed(1)} Mb/s`]] : []),
        ...(u && u.rtt_ms != null ? [['RTT', `${u.rtt_ms} ms`]] : [])] };
  }, [hover, linkState, hostState, util, liveOk]); // eslint-disable-line react-hooks/exhaustive-deps
  const tipStyle = tip ? {
    left: `${Math.min(76, Math.max(1, ((tip.x - view.x) / view.w) * 100 + 2))}%`,
    top: `${Math.min(70, Math.max(1, ((tip.y - view.y) / view.h) * 100 + 3))}%`,
  } : null;

  const hopIndex = (id) => routerPath.indexOf(id);
  const dimNode = (id) => hasPath && focusPath && hopIndex(id) < 0;
  const mode = dataplaneMode === 'sr-mpls' ? 'SR-MPLS' : 'Policy routing';

  // ---------------------------------------------------------------- render
  return (
    <div ref={wrapRef}
         className={`ispmap relative w-full overflow-hidden border border-slate-800/80 ${full ? 'h-screen flex flex-col rounded-none' : 'rounded-2xl'} ${className}`}
         style={{ background: `radial-gradient(1400px 700px at 50% -10%, #12203a 0%, ${C.bg} 62%)` }}>
      <style>{`
        @keyframes isp-in { from { opacity: 0; transform: scale(.6); } to { opacity: 1; transform: scale(1); } }
        @keyframes isp-flow { to { stroke-dashoffset: -40; } }
        @keyframes isp-pulse { 0%,100% { opacity: .25 } 50% { opacity: .65 } }
        .ispmap .isp-node { animation: isp-in .55s cubic-bezier(.2,.9,.3,1.2) both; transform-box: fill-box; transform-origin: center; }
        .ispmap .isp-flow { animation: isp-flow linear infinite; }
        .ispmap .isp-pulse { animation: isp-pulse 2.4s ease-in-out infinite; }
        @media (prefers-reduced-motion: reduce) { .ispmap .isp-node, .ispmap .isp-flow, .ispmap .isp-pulse { animation: none; } }
      `}</style>
      {full && fullscreenOverlay}

      {/* Title bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 px-5 py-3 border-b border-slate-800/70 bg-slate-950/40">
        <div>
          <div className={`font-bold tracking-wide text-slate-100 font-['Outfit',sans-serif] ${full ? 'text-2xl' : 'text-base'}`}>
            ISP Backbone · AS65000
          </div>
          <div className={`text-slate-400 ${full ? 'text-sm' : 'text-[11px]'}`}>
            3 PoPs · {nodes.filter(n => ROLE[n.rk] && !['transit', 'customer', 'peer', 'ixp'].includes(n.rk)).length} routers · IS-IS L2 underlay · iBGP route reflection · eBGP transit, peering &amp; IXP
          </div>
        </div>
        <div className={`flex flex-wrap items-center gap-2 font-mono ${full ? 'text-sm' : 'text-[11px]'}`}>
          <Chip icon={Activity} color={liveOk ? (downCount ? C.danger : C.success) : C.dim}
                label="IS-IS" value={liveOk ? `${upCount}/${isisLinks.length} up` : isisFailed ? 'offline' : 'connecting…'} pulse={liveOk && !downCount} />
          <Chip icon={Cpu} color={hottest && hottest.utilization_pct >= 70 ? C.warning : C.accent}
                label="Hottest link" value={hottest && hottest.utilization_pct != null ? `${hottest.id} ${Math.min(100, hottest.utilization_pct).toFixed(0)}%` : '—'} />
          <Chip icon={GitBranch} color="#a78bfa" label="Dataplane" value={mode} />
          {hasPath && <Chip icon={Network} color={pathColor} label={isLive ? 'Flow' : 'Path'} value={`${routerPath[0]} → ${routerPath[routerPath.length - 1]} · ${routerPath.length - 1} hops`} />}
        </div>
      </div>

      <div className={`relative ${full ? 'flex-1 min-h-0' : ''}`}>
        <svg ref={svgRef} viewBox={`${view.x} ${view.y} ${view.w} ${view.h}`}
             className={`block select-none w-full ${full ? 'h-full' : 'h-auto'}`}
             style={{ cursor: drag.current ? 'grabbing' : 'grab', aspectRatio: full ? undefined : `${VB.w} / ${VB.h}` }}
             preserveAspectRatio="xMidYMid meet"
             onMouseDown={onDown} onMouseMove={onMove} onMouseUp={onUp} onMouseLeave={() => { onUp(); setHover(null); }}>
          <defs>
            <pattern id="isp-grid" width="30" height="30" patternUnits="userSpaceOnUse">
              <circle cx="1" cy="1" r="1" fill="#1e293b" />
            </pattern>
            <filter id="isp-glow" x="-60%" y="-60%" width="220%" height="220%">
              <feGaussianBlur stdDeviation="6" result="b" /><feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge>
            </filter>
            <filter id="isp-blur" x="-60%" y="-60%" width="220%" height="220%"><feGaussianBlur stdDeviation="4" /></filter>
            <radialGradient id="isp-node" cx="50%" cy="30%" r="75%">
              <stop offset="0%" stopColor="#1e293b" /><stop offset="100%" stopColor="#070c16" />
            </radialGradient>
            {Object.entries(POP).map(([id, p]) => (
              <linearGradient key={id} id={`isp-pop-${id}`} x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={p.color} stopOpacity="0.10" /><stop offset="100%" stopColor={p.color} stopOpacity="0.015" />
              </linearGradient>
            ))}
          </defs>
          <rect x={VB.x - VB.w} y={-VB.h} width={VB.w * 3} height={VB.h * 3} fill="url(#isp-grid)" opacity="0.6" />

          {/* Tier rails */}
          {showZones && TIERS.map(t => (
            <g key={t.label}>
              <line x1={VB.x + 10} x2={1620} y1={t.y} y2={t.y} stroke="#1e293b" strokeDasharray="2 8" />
              <text x={VB.x + 14} y={t.y + 4} fill="#475569" fontSize="10.5" fontWeight="700" letterSpacing="2" fontFamily="ui-monospace, monospace">{t.label}</text>
            </g>
          ))}

          {/* External band, PoP panels, customer band */}
          {showZones && (
            <g>
              <rect x="20" y="22" width="1600" height="160" rx="22" fill="#fbbf24" fillOpacity="0.035" stroke="#fbbf24" strokeOpacity="0.25" strokeDasharray="3 7" />
              <text x="40" y="44" fill="#fbbf24" fillOpacity="0.8" fontSize="12" fontWeight="800" letterSpacing="3" fontFamily="ui-monospace, monospace">INTERNET · TRANSIT · PEERING</text>
              {Object.entries(POP).map(([id, p]) => {
                const n = nodes.filter(x => x.site === id).length;
                return (
                  <g key={id}>
                    <rect x={p.x} y="200" width={p.w} height="565" rx="24" fill={`url(#isp-pop-${id})`} stroke={p.color} strokeOpacity="0.35" />
                    <rect x={p.x} y="200" width={p.w} height="4" rx="2" fill={p.color} opacity="0.7" />
                    <text x={p.x + 20} y="226" fill={p.color} fontSize="14" fontWeight="800" letterSpacing="3.5" fontFamily="ui-monospace, monospace">{p.label}</text>
                    <text x={p.x + p.w - 20} y="226" textAnchor="end" fill={C.dim} fontSize="11" fontFamily="ui-monospace, monospace">{n} routers</text>
                  </g>
                );
              })}
              <rect x="560" y="785" width="440" height="120" rx="22" fill="#fb923c" fillOpacity="0.035" stroke="#fb923c" strokeOpacity="0.28" strokeDasharray="3 7" />
              <text x="580" y="806" fill="#fb923c" fillOpacity="0.85" fontSize="12" fontWeight="800" letterSpacing="3" fontFamily="ui-monospace, monospace">ENTERPRISE CUSTOMER (eBGP)</text>
            </g>
          )}

          {/* Host access drops */}
          {hosts.map(h => {
            const r = nodeById[h.router];
            if (!r) return null;
            const on = srcHost?.id === h.id || dstHost?.id === h.id;
            return <line key={`hl-${h.id}`} x1={h.x} y1={h.y} x2={r.x} y2={r.y} stroke={on ? pathColor : '#334155'}
                         strokeWidth={on ? 3 : 1.4} strokeDasharray={on ? null : '2 5'} opacity={hasPath && !on && focusPath ? 0.2 : 0.9} />;
          })}

          {/* Links */}
          {links.map(l => {
            const a = nodeById[l.source], b = nodeById[l.target];
            if (!a || !b) return null;
            const g = geo(l);
            const st = linkState[l.id];
            const down = st === 'DOWN';
            const u = util[l.id]?.utilization_pct;
            const onP = pathIds.has(l.id), onAlt = altIds.has(l.id);
            const w = capWidth(l.capacity_mbps);
            const base = utilColor(u != null && u >= 1 ? u : null) || LINK_COLOR[l.type] || C.muted;
            const stroke = down ? C.danger : onP ? pathColor : onAlt ? C.purple : base;
            const op = down ? 1 : hasPath && !onP && !onAlt ? (focusPath ? 0.12 : 0.45) : 0.9;
            const showU = u != null && u >= 5 && !down;
            return (
              <g key={l.id} className="cursor-pointer" onClick={(e) => { e.stopPropagation(); onLinkClick && onLinkClick(l); }}
                 onMouseEnter={() => setHover({ kind: 'link', id: l.id })} onMouseLeave={() => setHover(null)}>
                <path d={g.d} stroke="transparent" strokeWidth="18" fill="none" />
                {onP && <path d={g.d} stroke={pathColor} strokeWidth={w + 12} fill="none" opacity="0.35" filter="url(#isp-blur)" className="isp-pulse" />}
                <path d={g.d} fill="none" stroke={stroke} strokeWidth={onP ? w + 2 : w} strokeLinecap="round" opacity={op}
                      strokeDasharray={down ? '6 6' : onAlt ? '10 7' : LINK_DASH[l.type]} />
                {/* traffic flow on loaded links */}
                {u != null && u >= 1 && !down && (
                  <path d={g.d} fill="none" stroke="#f8fafc" strokeWidth={Math.max(1.2, w * 0.45)} strokeLinecap="round"
                        strokeDasharray="2 18" opacity={hasPath && !onP && focusPath ? 0.15 : 0.75} className="isp-flow"
                        style={{ animationDuration: `${Math.max(0.5, 3.2 - u / 35)}s` }} />
                )}
                {!down && riskLinks[l.id] && (
                  <g pointerEvents="none">
                    <path d={g.d} fill="none" stroke={C.warning} strokeWidth={w + 8} opacity="0.25" filter="url(#isp-blur)" />
                    <path d={g.d} fill="none" stroke={C.warning} strokeWidth={w + 1.5} strokeDasharray="9 5" strokeLinecap="round" className="isp-flow" />
                    <g transform={`translate(${g.lx},${g.ly - 20})`}>
                      <rect x={-(riskLinks[l.id].length * 3.3 + 12)} y="-10" width={riskLinks[l.id].length * 6.6 + 24} height="20" rx="10" fill="#1a1405" stroke={C.warning} strokeWidth="1.2" />
                      <text y="4" textAnchor="middle" fontSize="11" fontWeight="700" fill={C.warning}>{riskLinks[l.id]}</text>
                    </g>
                  </g>
                )}
                {down && (
                  <g transform={`translate(${g.lx},${g.ly})`}>
                    <circle r="10" fill="#1f0a12" stroke={C.danger} strokeWidth="1.5" />
                    <path d="M-4,-4 L4,4 M4,-4 L-4,4" stroke={C.danger} strokeWidth="2.2" strokeLinecap="round" />
                  </g>
                )}
                {showU && showMetrics && (
                  <g transform={`translate(${g.lx},${g.ly})`}>
                    <rect x="-20" y="-9" width="40" height="18" rx="9" fill="#0b1220" stroke={utilColor(u)} strokeWidth="1.2" />
                    <text y="4" textAnchor="middle" fontSize="10" fontWeight="700" fill={utilColor(u)} fontFamily="ui-monospace, monospace">{Math.min(100, u).toFixed(0)}%</text>
                  </g>
                )}
              </g>
            );
          })}

          {/* Flow particles along the highlighted path */}
          {hasPath && flowD && (
            <g pointerEvents="none">
              <path d={flowD} fill="none" stroke="#ecfeff" strokeWidth="2.4" strokeDasharray="3 14" strokeLinecap="round" opacity="0.9"
                    className="isp-flow" style={{ animationDuration: `${flowDur / 3}s` }} />
              {/* Packets travel the whole route end to end. The group is keyed by the route, so when the SR path is
                  steered the old packets are removed and new ones start on the new path at once (SMIL keeps an
                  animation on its old path if only the attribute changes). */}
              <g key={flowD}>
                {Array.from({ length: 5 }, (_, i) => {
                  const dur = flowDur * Math.max(1, flowSegments.length) / 2.2;
                  return (
                    <circle key={i} r="5" fill="#f0fdff" filter="url(#isp-glow)" opacity="0">
                      <animateMotion dur={`${dur}s`} repeatCount="indefinite" path={flowD} begin={`${(i * dur) / 5}s`} />
                      <set attributeName="opacity" to="1" begin={`${(i * dur) / 5}s`} />
                    </circle>
                  );
                })}
              </g>
            </g>
          )}

          {/* Hosts */}
          {hosts.map(h => {
            const isSrc = srcHost?.id === h.id, isDst = dstHost?.id === h.id;
            const st = hostState[h.id];
            const up = !liveOk || st === 'RUNNING';
            const col = isSrc ? C.success : isDst ? C.purple : up ? '#fcd34d' : '#475569';
            const Icon = HOST_ICON[h.role] || Users;
            const W = 140;
            const label = h.label.length > 20 ? `${h.label.slice(0, 19)}…` : h.label;
            return (
              <g key={h.id} transform={`translate(${h.x},${h.y})`} className="cursor-pointer" opacity={hasPath && focusPath && !isSrc && !isDst ? 0.35 : 1}
                 onMouseEnter={() => setHover({ kind: 'host', id: h.id })} onMouseLeave={() => setHover(null)}>
                <g className="isp-node" style={{ animationDelay: '0.9s' }}>
                  {(isSrc || isDst) && <rect x={-W / 2 - 5} y="-23" width={W + 10} height="46" rx="14" fill={col} opacity="0.25" filter="url(#isp-blur)" />}
                  <rect x={-W / 2} y="-18" width={W} height="36" rx="11" fill="#0a1120" stroke={col} strokeWidth={isSrc || isDst ? 2.2 : 1}
                        strokeOpacity={isSrc || isDst ? 1 : 0.6} strokeDasharray={up ? null : '3 3'} />
                  <Icon x={-W / 2 + 9} y={-9} width={18} height={18} color={col} strokeWidth={1.8} />
                  <text x={-W / 2 + 33} y="-2" fill={col} fontSize="10.5" fontWeight="700" fontFamily="Inter, system-ui, sans-serif">{label}</text>
                  <text x={-W / 2 + 33} y="11" fill={C.muted} fontSize="9.5" fontFamily="ui-monospace, monospace">{h.ip}</text>
                  {(isSrc || isDst) && (
                    <g transform="translate(0,-29)">
                      <rect x="-28" y="-9" width="56" height="17" rx="8.5" fill={col} />
                      <text y="3.5" textAnchor="middle" fontSize="9" fontWeight="800" fill="#06101e" fontFamily="ui-monospace, monospace">{isSrc ? 'SOURCE' : 'DEST'}</text>
                    </g>
                  )}
                </g>
              </g>
            );
          })}

          {/* Routers, external ASes, IXP */}
          {nodes.map(n => {
            const role = ROLE[n.rk] || { color: C.muted, icon: Router };
            const Icon = role.icon;
            const hop = hopIndex(n.id);
            const onP = hop >= 0;
            const isSrc = source === n.id || hop === 0, isDst = destination === n.id || (hasPath && hop === routerPath.length - 1);
            const ring = isSrc ? C.success : isDst ? C.purple : onP ? pathColor : role.color;
            const tierDelay = { transit: 0, peer: 0, customer: 0.8, ixp: 0.1, border: 0.2, 'route-reflector': 0.3, 'core-p': 0.4, pe: 0.6, 'metro-agg': 0.6 }[n.rk] || 0.5;
            const ext = ['transit', 'customer', 'peer'].includes(n.rk);
            return (
              <g key={n.id} transform={`translate(${n.x},${n.y})`} className="cursor-pointer" opacity={dimNode(n.id) ? 0.3 : 1}
                 onClick={(e) => { e.stopPropagation(); onNodeClick && onNodeClick(n.id); }}
                 onMouseEnter={() => setHover({ kind: 'node', id: n.id })} onMouseLeave={() => setHover(null)}>
                <g className="isp-node" style={{ animationDelay: `${tierDelay}s` }}>
                  {onP && <circle r={n.r + 14} fill={ring} opacity="0.3" filter="url(#isp-blur)" className="isp-pulse" />}
                  {n.rk === 'ixp' ? (
                    <g>
                      <rect x="-130" y="-17" width="260" height="34" rx="17" fill="url(#isp-node)" stroke={ring} strokeWidth={onP ? 2.6 : 1.8} />
                      {[-112, -96, 96, 112].map(x => <rect key={x} x={x - 5} y="-4" width="10" height="8" rx="2" fill={role.color} opacity="0.55" />)}
                      <text y="4.5" textAnchor="middle" fill={role.color} fontSize="12.5" fontWeight="800" letterSpacing="2.5" fontFamily="ui-monospace, monospace">IXP · PEERING FABRIC</text>
                    </g>
                  ) : ext ? (
                    <g>
                      <rect x="-74" y="-21" width="148" height="42" rx="21" fill="url(#isp-node)" stroke={ring} strokeWidth={onP ? 2.6 : 1.6} />
                      <Icon x={-64} y={-10} width={20} height={20} color={role.color} strokeWidth={1.8} />
                      <text x="-38" y="-2" fill={C.text} fontSize="12.5" fontWeight="800" fontFamily="Inter, system-ui, sans-serif">{n.id}</text>
                      <text x="-38" y="12" fill={role.color} fontSize="10" fontWeight="600" fontFamily="ui-monospace, monospace">AS{n.asn}</text>
                    </g>
                  ) : (
                    <g>
                      <Shape roleKey={n.rk} r={n.r} fill="url(#isp-node)" stroke={ring} sw={onP || isSrc || isDst ? 3 : 2} />
                      <Icon x={-9} y={-9} width={18} height={18} color={role.color} strokeWidth={1.9} />
                      <text y={n.r + 18} textAnchor="middle" fill={C.text} fontSize="13" fontWeight="800" paintOrder="stroke" stroke="#060a13" strokeWidth="4" fontFamily="Inter, system-ui, sans-serif">{n.id}</text>
                      {n.sid && <text y={n.r + 31} textAnchor="middle" fill={role.color} fontSize="9.5" fontWeight="600" paintOrder="stroke" stroke="#060a13" strokeWidth="3.5" fontFamily="ui-monospace, monospace">SID {n.sid}</text>}
                    </g>
                  )}
                  {onP && (
                    <g transform={`translate(${n.rk === 'ixp' ? 140 : ext ? 80 : n.r + 8},${n.rk === 'ixp' || ext ? 0 : -n.r - 6})`}>
                      <circle r="10" fill={ring} />
                      <text y="3.8" textAnchor="middle" fontSize="11" fontWeight="900" fill="#06101e" fontFamily="ui-monospace, monospace">{hop + 1}</text>
                    </g>
                  )}
                </g>
              </g>
            );
          })}
        </svg>

        {/* Segment list card */}
        {hasPath && segList.length > 0 && (
          <div className={`absolute right-4 bottom-4 max-w-[60%] rounded-xl bg-slate-950/90 border px-3.5 py-2.5 backdrop-blur ${full ? 'text-sm' : 'text-[11px]'}`}
               style={{ borderColor: `${pathColor}66` }}>
            <div className="uppercase tracking-widest text-[9.5px] font-bold mb-1.5" style={{ color: pathColor }}>
              {mode === 'SR-MPLS' ? 'SR-MPLS segment list (pushed at headend)' : 'SR segment list · enforced by policy routing'}
            </div>
            <div className="flex flex-wrap items-center gap-1.5 font-mono">
              <span className="text-emerald-300 font-bold">{routerPath[0]}</span>
              {routerPath.slice(1).map(id => (
                <React.Fragment key={id}>
                  <span className="text-slate-600">→</span>
                  <span className="px-1.5 py-0.5 rounded-md bg-slate-900 border border-slate-700 text-slate-200">
                    {id}{nodeById[id]?.sid ? <span className="text-cyan-300">·{nodeById[id].sid}</span> : null}
                  </span>
                </React.Fragment>
              ))}
            </div>
          </div>
        )}

        {/* Zoom + present controls */}
        <div className="absolute top-3 right-3 flex flex-col gap-1.5">
          {[[full ? Minimize : Expand, toggleFull, full ? 'Exit presentation' : 'Present full screen'],
            [ZoomIn, () => zoom(1 / 1.25), 'Zoom in'], [ZoomOut, () => zoom(1.25), 'Zoom out'], [Maximize2, () => setView(VB), 'Fit']].map(([I, fn, t]) => (
            <button key={t} title={t} onClick={fn}
                    className="w-9 h-9 rounded-lg bg-slate-900/90 border border-slate-700 text-slate-300 hover:text-white hover:border-cyan-400 flex items-center justify-center">
              <I className="w-4 h-4" />
            </button>
          ))}
        </div>

        {/* Tooltip */}
        {tip && (
          <div className="absolute z-30 pointer-events-none min-w-[230px] max-w-[320px] rounded-xl bg-slate-950/95 border shadow-2xl px-3 py-2.5 text-[11.5px] text-slate-200"
               style={{ ...tipStyle, borderColor: tip.color }}>
            <div className="font-bold mb-1.5" style={{ color: tip.color }}>{tip.title}</div>
            {tip.rows.map(([k, v]) => (
              <div key={k} className="flex justify-between gap-4"><span className="text-slate-500">{k}</span><span className="font-mono text-right">{v}</span></div>
            ))}
          </div>
        )}
      </div>

      {/* Legend */}
      <div className={`flex flex-wrap items-center gap-x-5 gap-y-2 px-5 py-3 border-t border-slate-800/70 bg-slate-950/60 text-slate-300 ${full ? 'text-sm' : 'text-[11px]'}`}>
        {['core-p', 'pe', 'metro-agg', 'border', 'route-reflector'].map(k => (
          <span key={k} className="flex items-center gap-2">
            <svg width="22" height="22" viewBox="-13 -13 26 26"><Shape roleKey={k} r={8} fill="#0b1220" stroke={ROLE[k].color} sw={2} /></svg>
            {ROLE[k].label}
          </span>
        ))}
        <span className="w-px h-5 bg-slate-700" />
        {[['100G', 5], ['40G', 4], ['10G', 2.6]].map(([t, w]) => (
          <span key={t} className="flex items-center gap-1.5"><svg width="30" height="8"><line x1="2" y1="4" x2="28" y2="4" stroke="#a5b4fc" strokeWidth={w} strokeLinecap="round" /></svg>{t}</span>
        ))}
        <span className="flex items-center gap-1.5"><svg width="30" height="8"><line x1="2" y1="4" x2="28" y2="4" stroke="#c084fc" strokeWidth="2.6" strokeDasharray="6 4" /></svg>eBGP</span>
        <span className="w-px h-5 bg-slate-700" />
        <span className="flex items-center gap-2">Load
          <span className="h-2 w-24 rounded-full" style={{ background: 'linear-gradient(90deg,#34d399 0%,#34d399 40%,#fbbf24 40%,#fbbf24 70%,#fb923c 70%,#fb923c 90%,#f43f5e 90%)' }} />
          <span className="text-slate-500 font-mono">0 · 40 · 70 · 90%</span>
        </span>
        <span className="flex items-center gap-1.5"><span className="w-6 h-1.5 rounded-full" style={{ background: pathColor, boxShadow: `0 0 8px ${pathColor}` }} />Selected path</span>
        <span className="flex items-center gap-1.5"><svg width="30" height="8"><line x1="2" y1="4" x2="28" y2="4" stroke={C.purple} strokeWidth="2.6" strokeDasharray="7 5" /></svg>Backup path</span>
        <span className="flex items-center gap-1.5 text-rose-300">✕ link down</span>
      </div>
    </div>
  );
}

function Chip({ icon: Icon, color, label, value, pulse }) {
  return (
    <span className="flex items-center gap-2 rounded-lg bg-slate-950/80 border px-2.5 py-1.5" style={{ borderColor: `${color}55` }}>
      <span className="relative flex w-2 h-2">
        {pulse && <span className="absolute inline-flex w-full h-full rounded-full opacity-60 animate-ping" style={{ background: color }} />}
        <span className="relative inline-flex w-2 h-2 rounded-full" style={{ background: color }} />
      </span>
      <Icon className="w-3.5 h-3.5" style={{ color }} />
      <span className="text-slate-500">{label}</span>
      <span className="text-slate-100 font-semibold">{value}</span>
    </span>
  );
}
