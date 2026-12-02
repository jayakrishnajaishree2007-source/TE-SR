import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  Globe, Shield, Router, Network, Layers, Server, Database, Users, Laptop, Building2, Cloud, Share2, Radio,
  ZoomIn, ZoomOut, Maximize2,
} from 'lucide-react';

/*
 * EnterpriseMap - shared NOC topology renderer for the TE-SR lab.
 * Same file in frontend/src/components and traffic-generator/src/components.
 * Topology: GET {apiBase}/topology once -> enterprise layout (R1..R10, fixed below) or the ISP backbone
 * (POP zones, P/AGG/PE/BR/RR, external ASes, IXP fabric, hosts; positions from backend/topologies/isp.py).
 * Live data: GET {apiBase}/isis/topology (link/host state, adjacency, loopbacks) every 15 s.
 */

const ENT_VB = { w: 1200, h: 760 };

// Palette follows the app theme (tailwind noc.*)
const C = {
  bg: '#090d16', accent: '#38bdf8', danger: '#f43f5e', warning: '#fbbf24', success: '#34d399',
  purple: '#a855f7', text: '#e2e8f0', muted: '#94a3b8', dim: '#64748b', line: '#334155',
};
export const GROUP_COLOR = {
  'internet-edge': '#e879f9', core: '#818cf8', 'hq-distribution': '#38bdf8', 'dc-edge': '#34d399', wan: '#fbbf24',
};

const ZONES = [
  { id: 'internet', label: 'INTERNET / DMZ', x: 250, y: 18, w: 520, h: 112, color: '#e879f9' },
  { id: 'core', label: 'CORE', x: 250, y: 150, w: 520, h: 112, color: '#818cf8' },
  { id: 'hq', label: 'HQ CAMPUS', x: 170, y: 282, w: 650, h: 150, color: '#38bdf8' },
  { id: 'dc', label: 'DATA CENTER', x: 170, y: 452, w: 650, h: 290, color: '#34d399' },
  { id: 'wan', label: 'WAN', x: 845, y: 150, w: 335, h: 282, color: '#fbbf24' },
  { id: 'branch', label: 'BRANCHES', x: 845, y: 452, w: 335, h: 290, color: '#fb923c' },
];

const NODES = [
  { id: 'R1', role: 'Internet Edge', group: 'internet-edge', icon: Shield, x: 600, y: 74, label: 'right', loopback: '10.0.0.1' },
  { id: 'R2', role: 'Core-1 (HQ)', group: 'core', icon: Router, x: 600, y: 206, label: 'left', loopback: '10.0.0.2' },
  { id: 'R3', role: 'HQ Distribution A', group: 'hq-distribution', icon: Layers, x: 470, y: 350, label: 'left', loopback: '10.0.0.3' },
  { id: 'R4', role: 'HQ Distribution B', group: 'hq-distribution', icon: Layers, x: 730, y: 350, label: 'right', loopback: '10.0.0.4' },
  { id: 'R6', role: 'DC Edge A', group: 'dc-edge', icon: Network, x: 470, y: 520, label: 'left', loopback: '10.0.0.6' },
  { id: 'R5', role: 'DC Edge B', group: 'dc-edge', icon: Network, x: 730, y: 520, label: 'right', loopback: '10.0.0.5' },
  { id: 'R7', role: 'Core-2 (DC)', group: 'core', icon: Router, x: 600, y: 668, label: 'left', badgeBelow: true, loopback: '10.0.0.7' },
  { id: 'R8', role: 'WAN Aggregation', group: 'wan', icon: Cloud, x: 1000, y: 272, label: 'right', loopback: '10.0.0.8' },
  { id: 'R9', role: 'Branch-A', group: 'wan', icon: Building2, x: 935, y: 520, label: 'left', loopback: '10.0.0.9' },
  { id: 'R10', role: 'Branch-B', group: 'wan', icon: Building2, x: 1095, y: 520, label: 'right', loopback: '10.0.0.10' },
];

const HOSTS = [
  { id: 'inet-host', label: 'Internet', router: 'R1', ip: '198.51.100.10', subnet: '198.51.100.0/24', icon: Globe, x: 440, y: 74 },
  { id: 'hq-users-a', label: 'HQ users A', router: 'R3', ip: '10.10.1.10', subnet: '10.10.1.0/24', icon: Users, x: 255, y: 350 },
  { id: 'hq-users-b', label: 'HQ users B', router: 'R4', ip: '10.10.2.10', subnet: '10.10.2.0/24', icon: Users, x: 600, y: 404 },
  { id: 'dc-srv-a', label: 'App servers', router: 'R6', ip: '10.20.1.10', subnet: '10.20.1.0/24', icon: Server, x: 255, y: 520 },
  { id: 'dc-srv-b', label: 'DB servers', router: 'R5', ip: '10.20.2.10', subnet: '10.20.2.0/24', icon: Database, x: 600, y: 574 },
  { id: 'br-a-users', label: 'Branch-A users', router: 'R9', ip: '10.10.11.10', subnet: '10.10.11.0/24', icon: Laptop, x: 935, y: 672 },
  { id: 'br-b-users', label: 'Branch-B users', router: 'R10', ip: '10.10.12.10', subnet: '10.10.12.0/24', icon: Laptop, x: 1095, y: 672 },
];

// type -> stroke style; width from capacity
const LINK_STYLE = {
  'edge-uplink': { color: '#a5b4fc', dash: null, label: 'Edge uplink' },
  'distribution-uplink': { color: '#7dd3fc', dash: null, label: 'Distribution uplink' },
  'core-wan': { color: '#a5b4fc', dash: null, label: 'Core ↔ WAN' },
  'dc-uplink': { color: '#6ee7b7', dash: null, label: 'DC uplink' },
  dci: { color: '#2dd4bf', dash: '14 4', label: 'DC interconnect' },
  'campus-cross': { color: '#7dd3fc', dash: null, label: 'Campus cross-link' },
  'dc-cross': { color: '#6ee7b7', dash: null, label: 'DC cross-link' },
  'wan-mpls': { color: '#fbbf24', dash: '10 6', label: 'MPLS WAN' },
  'wan-vpn': { color: '#c084fc', dash: '1 7', label: 'Internet VPN (backup)' },
  'branch-metro': { color: '#fb923c', dash: '12 5 2 5', label: 'Metro (backup)' },
};

const LINKS = [
  { id: 'L1', source: 'R1', target: 'R2', cost: 10, type: 'edge-uplink', capacity: 1000, si: 'eth1', ti: 'eth1' },
  { id: 'L2', source: 'R2', target: 'R3', cost: 10, type: 'distribution-uplink', capacity: 1000, si: 'eth2', ti: 'eth1' },
  { id: 'L3', source: 'R3', target: 'R6', cost: 20, type: 'dci', capacity: 1000, si: 'eth2', ti: 'eth1' },
  { id: 'L4', source: 'R6', target: 'R7', cost: 10, type: 'dc-uplink', capacity: 1000, si: 'eth2', ti: 'eth1', labelT: 0.74 },
  { id: 'L5', source: 'R2', target: 'R4', cost: 10, type: 'distribution-uplink', capacity: 1000, si: 'eth3', ti: 'eth1' },
  { id: 'L6', source: 'R4', target: 'R5', cost: 20, type: 'dci', capacity: 1000, si: 'eth2', ti: 'eth1' },
  { id: 'L7', source: 'R5', target: 'R7', cost: 10, type: 'dc-uplink', capacity: 1000, si: 'eth2', ti: 'eth2', labelT: 0.74 },
  { id: 'L8', source: 'R2', target: 'R8', cost: 10, type: 'core-wan', capacity: 1000, si: 'eth4', ti: 'eth1', bend: -40 },
  { id: 'L9', source: 'R8', target: 'R9', cost: 100, type: 'wan-mpls', capacity: 100, si: 'eth2', ti: 'eth1' },
  { id: 'L10', source: 'R9', target: 'R7', cost: 150, type: 'wan-vpn', capacity: 50, si: 'eth2', ti: 'eth3', bend: -60, labelT: 0.4 },
  { id: 'L11', source: 'R8', target: 'R10', cost: 100, type: 'wan-mpls', capacity: 100, si: 'eth3', ti: 'eth1' },
  { id: 'L12', source: 'R10', target: 'R7', cost: 150, type: 'wan-vpn', capacity: 50, si: 'eth2', ti: 'eth4', bend: -110, labelT: 0.62 },
  { id: 'L13', source: 'R3', target: 'R4', cost: 10, type: 'campus-cross', capacity: 1000, si: 'eth3', ti: 'eth3' },
  { id: 'L14', source: 'R5', target: 'R6', cost: 10, type: 'dc-cross', capacity: 1000, si: 'eth3', ti: 'eth3' },
  { id: 'L15', source: 'R9', target: 'R10', cost: 250, type: 'branch-metro', capacity: 50, si: 'eth3', ti: 'eth3' },
];

const ENT_LEGEND = [['Core / uplink 1G', '#a5b4fc', null, 3.6], ['DC interconnect', '#2dd4bf', '14 4', 3.6],
  ['MPLS WAN 100M', '#fbbf24', '10 6', 2.6], ['Internet VPN 50M', '#c084fc', '1 7', 1.9], ['Metro 50M', '#fb923c', '12 5 2 5', 1.9]];

const ENTERPRISE = {
  name: 'enterprise', VB: ENT_VB, ZONES, NODES, HOSTS, LINKS, LINK_STYLE, GROUP_COLOR, legend: ENT_LEGEND,
  nodeR: 26, hostW: 124, title: 'IS-IS live',
  widthFor: (cap) => (cap >= 1000 ? 3.6 : cap >= 100 ? 2.6 : 1.9),
};

// ------------------------------------------------------------------ ISP model
const ISP_GROUP_COLOR = {
  core: '#818cf8', pe: '#34d399', agg: '#38bdf8', border: '#e879f9', rr: '#94a3b8', external: '#fbbf24', ixp: '#2dd4bf',
};
const ISP_LINK_STYLE = {
  'core-intra': { color: '#a5b4fc', dash: null, label: 'Core intra-POP 100G' },
  'core-inter': { color: '#818cf8', dash: null, label: 'Core inter-POP 100G' },
  'long-haul': { color: '#fbbf24', dash: '12 6', label: 'Long-haul 40G' },
  'agg-uplink': { color: '#7dd3fc', dash: null, label: 'Metro uplink 10G' },
  'pe-uplink': { color: '#6ee7b7', dash: null, label: 'PE uplink 40G' },
  'border-uplink': { color: '#f0abfc', dash: null, label: 'Border uplink 100G' },
  'rr-uplink': { color: '#64748b', dash: '2 5', label: 'RR control plane' },
  'ebgp-transit': { color: '#c084fc', dash: '8 5', label: 'eBGP transit' },
  'ebgp-customer': { color: '#fb923c', dash: '8 5', label: 'eBGP customer' },
  internet: { color: '#64748b', dash: '3 6', label: 'Internet (external)' },
  'ixp-port': { color: '#2dd4bf', dash: '1 5', label: 'IXP port' },
};
const ISP_ICON = { 'core-p': Router, pe: Network, 'metro-agg': Layers, border: Shield, 'route-reflector': Radio,
  transit: Cloud, customer: Building2, peer: Globe, ixp: Share2 };
const ISP_HOST_ICON = { subscribers: Users, 'vpn-site': Building2, customer: Server, internet: Globe, content: Database };
const POP_COLOR = { nor: '#38bdf8', cen: '#818cf8', sou: '#34d399' };
const SX = (x) => 60 + x * 1.08, SY = (y) => 70 + y * 1.0;

function buildIspModel(t) {
  const nodes = t.nodes.map(n => ({
    id: n.id, role: n.role_key === 'ixp' ? 'IXP fabric' : (n.role || '').replace(/\s*\(.*\)\s*/, '').replace(/^(P\d|PE\d|AGG\d|BR\d|RR\d) /, ''),
    group: n.group, icon: ISP_ICON[n.role_key] || Router, x: SX(n.x), y: SY(n.y), label: 'below',
    loopback: n.loopback, sid: n.sid, asn: n.asn, site: n.site, roleKey: n.role_key,
  }));
  const hosts = t.hosts.map(h => ({ id: h.id, label: h.label, router: h.router, ip: h.ip, subnet: h.subnet,
    icon: ISP_HOST_ICON[h.role] || Users, x: SX(h.x), y: SY(h.y), vrf: h.vrf }));
  const links = t.links.map(l => ({ id: l.id, source: l.source, target: l.target, cost: l.metric, type: l.type,
    capacity: l.capacity_mbps, capLabel: l.capacity, isis: l.isis !== false, si: l.src_intf, ti: l.tgt_intf,
    bend: l.type === 'long-haul' ? (l.id === 'C8' ? -120 : -90) : 0, labelT: l.type === 'long-haul' ? 0.3 : 0.5 }));
  const zones = Object.entries(t.pops || {}).map(([id, p]) => ({ id, label: p.label.toUpperCase(),
    x: SX(p.x[0]), y: SY(140), w: SX(p.x[1]) - SX(p.x[0]), h: SY(492) - SY(140), color: POP_COLOR[id] || '#818cf8', top: true }));
  zones.unshift({ id: 'ext', label: 'TRANSIT · PEERING · IXP', x: SX(0), y: SY(-45), w: SX(1010) - SX(0), h: SY(130) - SY(-45), color: '#fbbf24', top: true });
  zones.push({ id: 'cust', label: 'CUSTOMERS', x: SX(320), y: SY(570), w: SX(520) - SX(320), h: SY(735) - SY(570), color: '#fb923c', top: true });
  return {
    name: 'isp', VB: { w: 1240, h: 820, x0: 0, y0: 0 }, ZONES: zones, NODES: nodes, HOSTS: hosts, LINKS: links,
    LINK_STYLE: ISP_LINK_STYLE, GROUP_COLOR: ISP_GROUP_COLOR, nodeR: 19, hostW: 112, title: 'IS-IS · SR-MPLS · BGP live',
    widthFor: (cap) => (cap >= 1000 ? 3.6 : cap >= 400 ? 3.0 : cap >= 100 ? 2.2 : 1.4),
    legend: [['Core 100G', '#818cf8', null, 3.6], ['Long-haul 40G', '#fbbf24', '12 6', 3.0], ['PE 40G', '#6ee7b7', null, 3.0],
      ['Metro 10G', '#7dd3fc', null, 2.2], ['eBGP', '#c084fc', '8 5', 2.2], ['IXP port', '#2dd4bf', '1 5', 2.2]],
  };
}

const _topoCache = {};
function useMapModel(apiBase) {
  const [model, setModel] = useState(_topoCache[apiBase] || ENTERPRISE);
  useEffect(() => {
    let alive = true;
    if (_topoCache[apiBase]) { setModel(_topoCache[apiBase]); return undefined; }
    fetch(`${apiBase}/topology`).then(r => (r.ok ? r.json() : null)).then(d => {
      if (!d || !alive) return;
      const m = d.name === 'isp' ? buildIspModel(d) : ENTERPRISE;
      _topoCache[apiBase] = m;
      setModel(m);
    }).catch(() => {});
    return () => { alive = false; };
  }, [apiBase]);
  return model;
}

// Quadratic curve between two points; bend = perpendicular offset of the control point
function geometry(a, b, bend = 0, t = 0.5) {
  const mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2;
  const dx = b.x - a.x, dy = b.y - a.y, len = Math.hypot(dx, dy) || 1;
  const cx = mx + (-dy / len) * bend, cy = my + (dx / len) * bend;
  const d = bend ? `M${a.x},${a.y} Q${cx},${cy} ${b.x},${b.y}` : `M${a.x},${a.y} L${b.x},${b.y}`;
  // label point at parameter t on the curve
  const u = 1 - t;
  const lx = u * u * a.x + 2 * u * t * cx + t * t * b.x;
  const ly = u * u * a.y + 2 * u * t * cy + t * t * b.y;
  return { d, lx, ly };
}
function directedPath(nodeById, link, from) {
  const a = nodeById[link.source], b = nodeById[link.target];
  return from === link.source ? geometry(a, b, link.bend || 0).d : geometry(b, a, -(link.bend || 0)).d;
}

function NodeGlyph({ Icon, color, size = 22 }) {
  return <Icon x={-size / 2} y={-size / 2} width={size} height={size} color={color} strokeWidth={1.8} />;
}

export default function EnterpriseMap({
  activePath = [], altPath = [], showAlt = false, source = '', destination = '',
  isLive = false, throughputMbps = 0, utilizationPct = 0, prediction = 'LOW',
  bottleneckLinkId = null, congested = false, validNext = [],
  apiBase = '/api', onNodeClick, onLinkClick, onHostClick, className = '', showBadge = true,
  showZones = true, showMetrics = true, focusPath = false,
}) {
  const model = useMapModel(apiBase);
  const { VB, ZONES: zones, NODES: nodes, HOSTS: hosts, LINKS: links, LINK_STYLE: linkStyle, GROUP_COLOR: groupColor } = model;
  const nodeById = useMemo(() => Object.fromEntries(nodes.map(n => [n.id, n])), [nodes]);
  const hostById = useMemo(() => Object.fromEntries(hosts.map(h => [h.id, h])), [hosts]);
  const linkBetween = useCallback((u, v) => links.find(l => (l.source === u && l.target === v) || (l.source === v && l.target === u)), [links]);
  const widthFor = model.widthFor;
  const R = model.nodeR, HW = model.hostW;
  const [live, setLive] = useState({ links: {}, hosts: {}, profiles: {}, ok: false });
  const [view, setView] = useState({ x: 0, y: 0, w: VB.w, h: VB.h });
  useEffect(() => { setView({ x: 0, y: 0, w: VB.w, h: VB.h }); }, [VB.w, VB.h]);
  const [hover, setHover] = useState(null);
  const svgRef = useRef(null);
  const drag = useRef(null);

  // ---- live state from the backend ----
  useEffect(() => {
    let alive = true;
    const load = async () => {
      try {
        const r = await fetch(`${apiBase}/isis/topology`);
        if (!r.ok) return;
        const d = await r.json();
        if (!alive) return;
        setLive({
          links: Object.fromEntries((d.links || []).map(l => [l.id, l.state])),
          hosts: Object.fromEntries((d.hosts || []).map(h => [h.id, h.state])),
          profiles: Object.fromEntries((d.nodes || []).map(n => [n.id, n.profile || {}])),
          ok: true,
        });
      } catch (e) { /* keep last state */ }
    };
    load();
    const id = setInterval(load, 15000);
    return () => { alive = false; clearInterval(id); };
  }, [apiBase]);

  // ---- zoom / pan ----
  const toSvg = useCallback((evt) => {
    const svg = svgRef.current;
    const r = svg.getBoundingClientRect();
    return { x: view.x + ((evt.clientX - r.left) / r.width) * view.w, y: view.y + ((evt.clientY - r.top) / r.height) * view.h };
  }, [view]);
  useEffect(() => {
    const svg = svgRef.current;
    if (!svg) return undefined;
    const onWheel = (e) => {
      e.preventDefault();
      const r = svg.getBoundingClientRect();
      setView(v => {
        const k = e.deltaY > 0 ? 1.12 : 1 / 1.12;
        const w = Math.min(VB.w * 1.6, Math.max(VB.w / 4, v.w * k));
        const h = w * (VB.h / VB.w);
        const px = v.x + ((e.clientX - r.left) / r.width) * v.w;
        const py = v.y + ((e.clientY - r.top) / r.height) * v.h;
        return { x: px - (px - v.x) * (w / v.w), y: py - (py - v.y) * (h / v.h), w, h };
      });
    };
    svg.addEventListener('wheel', onWheel, { passive: false });
    return () => svg.removeEventListener('wheel', onWheel);
  }, [VB.w, VB.h]);
  const zoom = (k) => setView(v => {
    const w = Math.min(VB.w * 1.6, Math.max(VB.w / 4, v.w * k)), h = w * (VB.h / VB.w);
    return { x: v.x + (v.w - w) / 2, y: v.y + (v.h - h) / 2, w, h };
  });
  const fit = () => setView({ x: 0, y: 0, w: VB.w, h: VB.h });
  const onDown = (e) => { if (e.button === 0) drag.current = { sx: e.clientX, sy: e.clientY, v: view }; };
  const onMove = (e) => {
    if (!drag.current) return;
    const r = svgRef.current.getBoundingClientRect();
    const { sx, sy, v } = drag.current;
    setView({ ...v, x: v.x - ((e.clientX - sx) / r.width) * v.w, y: v.y - ((e.clientY - sy) / r.height) * v.h });
  };
  const onUp = () => { drag.current = null; };

  // ---- path state ----
  const routerPath = useMemo(() => (activePath || []).filter(p => nodeById[p]), [activePath, nodeById]);
  const activeLinks = useMemo(() => {
    const out = [];
    for (let i = 0; i < routerPath.length - 1; i++) {
      const l = linkBetween(routerPath[i], routerPath[i + 1]);
      if (l) out.push({ link: l, from: routerPath[i] });
    }
    return out;
  }, [routerPath, linkBetween]);
  const activeIds = new Set(activeLinks.map(a => a.link.id));
  const altIds = useMemo(() => {
    const s = new Set();
    if (!showAlt) return s;
    for (let i = 0; i < (altPath || []).length - 1; i++) {
      const l = linkBetween(altPath[i], altPath[i + 1]);
      if (l) s.add(l.id);
    }
    return s;
  }, [altPath, showAlt, linkBetween]);
  const hasPath = routerPath.length >= 2;
  const pathColor = isLive ? (prediction === 'HIGH' ? C.danger : prediction === 'MEDIUM' ? C.warning : C.accent) : C.accent;
  const srcHost = hostById[source], dstHost = hostById[destination];
  const onPathNode = (id) => routerPath.includes(id);

  // particles: density/speed scale with throughput
  const tput = Math.max(0, Number(throughputMbps) || 0);
  const particleCount = isLive ? Math.min(4, 1 + Math.floor(tput / 120)) : 0;
  const particleDur = Math.max(0.7, 2.6 - tput / 350);

  const segments = useMemo(() => {
    const seg = [];
    if (srcHost && routerPath[0] === srcHost.router) {
      const r = nodeById[srcHost.router];
      seg.push({ id: `hs-${srcHost.id}`, d: `M${srcHost.x},${srcHost.y} L${r.x},${r.y}` });
    }
    activeLinks.forEach(({ link, from }) => seg.push({ id: link.id, d: directedPath(nodeById, link, from) }));
    if (dstHost && routerPath[routerPath.length - 1] === dstHost.router) {
      const r = nodeById[dstHost.router];
      seg.push({ id: `hd-${dstHost.id}`, d: `M${r.x},${r.y} L${dstHost.x},${dstHost.y}` });
    }
    return seg;
  }, [activeLinks, srcHost, dstHost, routerPath, nodeById]);

  // ---- tooltip content ----
  const tip = useMemo(() => {
    if (!hover) return null;
    if (hover.kind === 'node') {
      const n = nodeById[hover.id];
      const prof = live.profiles[n.id] || {};
      const adj = links.filter(l => l.source === n.id || l.target === n.id).map(l => ({
        id: l.id, intf: l.source === n.id ? l.si : l.ti, peer: l.source === n.id ? l.target : l.source,
        state: l.isis === false ? 'eBGP/L2' : (live.links[l.id] || 'UNKNOWN'),
      }));
      const lan = hosts.find(h => h.router === n.id);
      return {
        x: n.x, y: n.y, title: `${n.id} · ${n.role}`, color: groupColor[n.group],
        rows: [
          ...(n.loopback ? [['Loopback', `${n.loopback}/32`]] : []),
          ...(prof.net ? [['IS-IS NET', prof.net]] : model.name === 'enterprise' ? [['IS-IS NET', `49.0001.0000.0000.${String(n.id.slice(1)).padStart(4, '0')}.00`]] : []),
          ...(n.sid ? [['SR node SID', String(n.sid)]] : []), ...(n.asn ? [['AS', String(n.asn)]] : []),
          ['Site', prof.site || n.site || '—'], ...(lan ? [['LAN', `${lan.subnet} (${lan.id})`]] : []),
          ...(isLive && onPathNode(n.id) ? [['Live utilization', `${Number(utilizationPct).toFixed(1)}% · ${tput.toFixed(0)} Mb/s`]] : []),
        ],
        adj,
      };
    }
    if (hover.kind === 'host') {
      const h = hostById[hover.id];
      return {
        x: h.x, y: h.y, title: `${h.id} · ${h.label}`, color: C.warning,
        rows: [['IP', h.ip], ['Subnet', h.subnet], ['Gateway', `${h.router} (${h.subnet.replace('0/24', '1')})`],
          ['Container', live.hosts[h.id] || (live.ok ? 'NOT DEPLOYED' : '—')]],
      };
    }
    const l = links.find(x => x.id === hover.id);
    const g = geometry(nodeById[l.source], nodeById[l.target], l.bend || 0);
    const st = linkStyle[l.type] || { label: l.type, color: C.muted };
    return {
      x: g.lx, y: g.ly, title: `${l.id} · ${st.label}`, color: st.color,
      rows: [['Endpoints', `${l.source}:${l.si} ↔ ${l.target}:${l.ti}`],
        [l.isis === false ? 'Path metric' : 'IS-IS metric', String(l.cost)],
        ['Capacity', l.capLabel ? `${l.capLabel} (lab ${l.capacity} Mb/s)` : `${l.capacity} Mb/s`],
        ['State', l.isis === false ? 'not in IS-IS (eBGP / L2)' : (live.links[l.id] || 'UNKNOWN')],
        ...(isLive && activeIds.has(l.id) ? [['Live utilization', `${Number(utilizationPct).toFixed(1)}% · ${tput.toFixed(0)} Mb/s`]] : [])],
    };
  }, [hover, live, isLive, utilizationPct, tput, model]); // eslint-disable-line react-hooks/exhaustive-deps

  const tipStyle = tip ? (() => {
    const px = ((tip.x - view.x) / view.w) * 100, py = ((tip.y - view.y) / view.h) * 100;
    return { left: `${Math.min(78, Math.max(1, px + 2))}%`, top: `${Math.min(70, Math.max(1, py + 3))}%` };
  })() : null;

  return (
    <div className={`relative w-full rounded-2xl overflow-hidden border border-slate-800/80 ${className}`}
         style={{ background: 'radial-gradient(1200px 600px at 50% 0%, #101a2e 0%, #090d16 60%)' }}>
      <svg ref={svgRef} viewBox={`${view.x} ${view.y} ${view.w} ${view.h}`} className="w-full h-auto block select-none"
           style={{ cursor: drag.current ? 'grabbing' : 'grab', aspectRatio: `${VB.w} / ${VB.h}` }}
           onMouseDown={onDown} onMouseMove={onMove} onMouseUp={onUp} onMouseLeave={() => { onUp(); setHover(null); }}>
        <defs>
          <pattern id="em-grid" width="24" height="24" patternUnits="userSpaceOnUse">
            <path d="M24 0 L0 0 0 24" fill="none" stroke="#1e293b" strokeWidth="0.5" opacity="0.45" />
          </pattern>
          <filter id="em-glow" x="-50%" y="-50%" width="200%" height="200%">
            <feGaussianBlur stdDeviation="5" result="b" />
            <feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge>
          </filter>
          <filter id="em-soft" x="-50%" y="-50%" width="200%" height="200%">
            <feGaussianBlur stdDeviation="2.2" />
          </filter>
          <radialGradient id="em-node" cx="50%" cy="35%" r="70%">
            <stop offset="0%" stopColor="#1e293b" />
            <stop offset="100%" stopColor="#0b1220" />
          </radialGradient>
        </defs>
        <rect x={-VB.w} y={-VB.h} width={VB.w * 3} height={VB.h * 3} fill="url(#em-grid)" />

        {/* Zones */}
        {showZones && zones.map(z => (
          <g key={z.id} className="transition-opacity duration-300">
            <rect x={z.x} y={z.y} width={z.w} height={z.h} rx="16" fill={z.color} fillOpacity="0.045"
                  stroke={z.color} strokeOpacity="0.28" strokeWidth="1" strokeDasharray="2 6" />
            <text x={z.x + 14} y={z.top ? z.y + 18 : z.y + z.h - 12} fill={z.color} fillOpacity="0.85" fontSize="11" fontWeight="700"
                  letterSpacing="2.5" fontFamily="ui-monospace, monospace">{z.label}</text>
          </g>
        ))}

        {/* Host LAN drops */}
        {hosts.map(h => {
          const r = nodeById[h.router];
          if (!r) return null;
          const onFlow = (srcHost && srcHost.id === h.id) || (dstHost && dstHost.id === h.id);
          return <line key={`hl-${h.id}`} x1={h.x} y1={h.y} x2={r.x} y2={r.y} stroke={onFlow ? pathColor : '#475569'}
                       strokeWidth={onFlow ? 2.4 : 1.2} strokeDasharray={onFlow ? null : '2 4'} opacity={hasPath && !onFlow ? 0.35 : 0.8} />;
        })}

        {/* Links */}
        {links.map(l => {
          const st = linkStyle[l.type] || { color: C.muted, dash: null };
          const a = nodeById[l.source], b = nodeById[l.target];
          if (!a || !b) return null;
          const g = geometry(a, b, l.bend || 0, l.labelT || 0.5);
          const state = live.links[l.id];
          const down = state === 'DOWN';
          const isAct = activeIds.has(l.id);
          const isAlt = altIds.has(l.id);
          const isBott = congested && l.id === bottleneckLinkId;
          const w = widthFor(l.capacity);
          const stroke = down ? C.danger : isBott ? C.danger : isAct ? pathColor : isAlt ? C.purple : st.color;
          const dimOp = focusPath ? 0.14 : 0.4;
          const op = down ? 1 : hasPath ? (isAct || isAlt ? 1 : dimOp) : 0.8;
          const showPill = showMetrics || isAct || isAlt || down;
          return (
            <g key={l.id} className="cursor-pointer transition-opacity duration-300"
               onClick={(e) => { e.stopPropagation(); onLinkClick && onLinkClick(l); }}
               onMouseEnter={() => setHover({ kind: 'link', id: l.id })} onMouseLeave={() => setHover(null)}>
              <path d={g.d} stroke="transparent" strokeWidth="18" fill="none" />
              {(isAct || isAlt) && <path d={g.d} stroke={stroke} strokeWidth={w + 7} fill="none" opacity="0.25" filter="url(#em-soft)" />}
              <path d={g.d} fill="none" stroke={stroke} strokeWidth={isAct ? w + 1.6 : w}
                    strokeDasharray={isAlt ? '8 6' : down ? '6 5' : st.dash || undefined} strokeLinecap="round" opacity={op}>
                {down && <animate attributeName="opacity" values="1;0.25;1" dur="1.2s" repeatCount="indefinite" />}
              </path>
              {/* metric pill */}
              {showPill && (
                <g transform={`translate(${g.lx}, ${g.ly})`} opacity={hasPath && !isAct && !isAlt && !down ? (focusPath ? 0.2 : 0.7) : 1}>
                  <rect x={model.name === 'isp' ? -19 : -24} y="-8" width={model.name === 'isp' ? 38 : 48} height="16" rx="8" fill="#0b1220" stroke={down ? C.danger : isAct ? pathColor : '#334155'} strokeWidth="1" />
                  <text y="3.5" textAnchor="middle" fontSize={model.name === 'isp' ? 8.5 : 9.5} fontFamily="ui-monospace, monospace"
                        fill={down ? '#fda4af' : isAct ? '#e0f2fe' : C.muted}>{down ? `${l.id} DOWN` : l.isis === false ? l.id : `${l.id}·${l.cost}`}</text>
                </g>
              )}
            </g>
          );
        })}

        {/* Traffic particles along the active path, in the direction of traffic */}
        {particleCount > 0 && segments.map(sg => (
          <g key={`p-${sg.id}`}>
            <path d={sg.d} fill="none" stroke={pathColor} strokeWidth="2" strokeDasharray="4 14" opacity="0.9">
              <animate attributeName="stroke-dashoffset" from="36" to="0" dur={`${particleDur / 2}s`} repeatCount="indefinite" />
            </path>
            {Array.from({ length: particleCount }).map((_, i) => (
              <circle key={i} r="4.2" fill="#f0f9ff" filter="url(#em-glow)">
                <animateMotion dur={`${particleDur}s`} repeatCount="indefinite" path={sg.d} begin={`${(i * particleDur) / particleCount}s`} />
              </circle>
            ))}
          </g>
        ))}

        {/* Hosts */}
        {hosts.map(h => {
          const isSrc = source === h.id, isDst = destination === h.id;
          const state = live.hosts[h.id];
          const up = state === 'RUNNING' || !live.ok;
          const col = isSrc ? C.success : isDst ? C.purple : up ? '#fcd34d' : '#475569';
          const dimmed = hasPath && !isSrc && !isDst;
          return (
            <g key={`h-${h.id}`} transform={`translate(${h.x}, ${h.y})`} className="cursor-pointer" opacity={dimmed ? 0.75 : 1}
               onClick={(e) => { e.stopPropagation(); (onHostClick || onNodeClick) && (onHostClick || onNodeClick)(h.id); }}
               onMouseEnter={() => setHover({ kind: 'host', id: h.id })} onMouseLeave={() => setHover(null)}>
              {(isSrc || isDst) && <rect x={-HW / 2 - 4} y="-22" width={HW + 8} height="44" rx="12" fill={col} opacity="0.18" filter="url(#em-soft)" />}
              <rect x={-HW / 2} y="-19" width={HW} height="38" rx="10" fill="#0b1220" stroke={col} strokeWidth={isSrc || isDst ? 2 : 1}
                    strokeDasharray={up ? null : '3 3'} />
              <g transform={`translate(${-HW / 2 + 18}, 0)`}><NodeGlyph Icon={h.icon} color={col} size={18} /></g>
              <text x={-HW / 2 + 32} y="-3" fill={col} fontSize={model.name === 'isp' ? 9.5 : 10.5} fontWeight="700" fontFamily="Inter, system-ui, sans-serif">{h.label.length > 17 ? `${h.label.slice(0, 16)}…` : h.label}</text>
              <text x={-HW / 2 + 32} y="10" fill={C.muted} fontSize="9" fontFamily="ui-monospace, monospace">{h.ip}{up ? '' : ' · down'}{h.vrf ? ` · vrf ${h.vrf}` : ''}</text>
              {(isSrc || isDst) && (
                <g transform="translate(0, -28)">
                  <rect x="-24" y="-8" width="48" height="15" rx="7" fill={col} />
                  <text y="3.5" textAnchor="middle" fontSize="8.5" fontWeight="800" fill="#0b1220" fontFamily="ui-monospace, monospace">{isSrc ? 'SOURCE' : 'DEST'}</text>
                </g>
              )}
            </g>
          );
        })}

        {/* Routers */}
        {nodes.map(n => {
          const col = groupColor[n.group] || C.muted;
          const isSrc = source === n.id, isDst = destination === n.id;
          const onP = onPathNode(n.id);
          const isNext = validNext.includes(n.id) && !onP;
          const ring = isSrc ? C.success : isDst ? C.purple : onP ? pathColor : col;
          const dimmed = hasPath && !onP && !isSrc && !isDst && !isNext;
          const side = n.label || 'below';
          const anchor = side === 'right' ? 'start' : side === 'left' ? 'end' : 'middle';
          const lt = side === 'right' ? `translate(${R + 10}, -4)` : side === 'left' ? `translate(${-R - 10}, -4)` : `translate(0, ${R + 14})`;
          return (
            <g key={n.id} transform={`translate(${n.x}, ${n.y})`} className="cursor-pointer transition-opacity duration-300" opacity={dimmed ? (focusPath ? 0.25 : 0.72) : 1}
               onClick={(e) => { e.stopPropagation(); onNodeClick && onNodeClick(n.id); }}
               onMouseEnter={() => setHover({ kind: 'node', id: n.id })} onMouseLeave={() => setHover(null)}>
              {(onP || isSrc || isDst) && <circle r={R + 8} fill={ring} opacity="0.22" filter="url(#em-soft)">
                {isLive && <animate attributeName="r" values={`${R + 4};${R + 11};${R + 4}`} dur="2.4s" repeatCount="indefinite" />}
              </circle>}
              {n.roleKey === 'ixp' ? (
                <rect x={-R * 2.2} y={-R * 0.8} width={R * 4.4} height={R * 1.6} rx="8" fill="url(#em-node)" stroke={ring}
                      strokeWidth={onP ? 2.6 : 1.6} />
              ) : (
                <circle r={R} fill="url(#em-node)" stroke={ring} strokeWidth={onP || isSrc || isDst ? 2.6 : 1.6}
                        strokeDasharray={isNext ? '4 3' : null} />
              )}
              {n.roleKey !== 'ixp' && <circle r={R - 5} fill="none" stroke={col} strokeOpacity="0.25" strokeWidth="1" />}
              <NodeGlyph Icon={n.icon} color={col} size={model.name === 'isp' ? 17 : 22} />
              <g transform={lt}>
                <text textAnchor={anchor} fill={C.text} fontSize={model.name === 'isp' ? 11.5 : 13} fontWeight="800"
                      fontFamily="Inter, system-ui, sans-serif">{n.id}</text>
                <text y={model.name === 'isp' ? 12 : 14} textAnchor={anchor} fill={col} fontSize={model.name === 'isp' ? 8.5 : 10} fontWeight="600"
                      fontFamily="Inter, system-ui, sans-serif">{model.name === 'isp' && n.sid ? `SID ${n.sid}` : n.role}</text>
              </g>
              {(isSrc || isDst) && (
                <g transform={n.badgeBelow ? 'translate(0, 40)' : 'translate(0, -38)'}>
                  <rect x="-26" y="-8" width="52" height="15" rx="7" fill={isSrc ? C.success : C.purple} />
                  <text y="3.5" textAnchor="middle" fontSize="8.5" fontWeight="800" fill="#0b1220" fontFamily="ui-monospace, monospace">
                    {isSrc ? 'SOURCE' : 'DEST'}
                  </text>
                </g>
              )}
            </g>
          );
        })}
      </svg>

      {/* Zoom controls */}
      <div className="absolute top-3 right-3 flex flex-col gap-1.5">
        {[[ZoomIn, () => zoom(1 / 1.25), 'Zoom in'], [ZoomOut, () => zoom(1.25), 'Zoom out'], [Maximize2, fit, 'Fit to screen']].map(([I, fn, t]) => (
          <button key={t} title={t} onClick={fn}
                  className="w-8 h-8 rounded-lg bg-slate-900/90 border border-slate-700 text-slate-300 hover:text-white hover:border-sky-500 flex items-center justify-center">
            <I className="w-4 h-4" />
          </button>
        ))}
      </div>

      {/* Legend */}
      <div className="flex flex-wrap items-center gap-x-5 gap-y-1.5 px-4 py-2.5 border-t border-slate-800/80 bg-slate-950/70 text-[10.5px] text-slate-300">
        <span className="font-bold text-slate-500 uppercase tracking-wider text-[9.5px]">Legend</span>
        {Object.entries(groupColor).map(([g, c]) => (
          <span key={g} className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full" style={{ background: c }} />{g}</span>
        ))}
        <span className="w-px h-4 bg-slate-700" />
        {model.legend.map(([t, c, d, w]) => (
          <span key={t} className="flex items-center gap-1.5">
            <svg width="34" height="8"><line x1="2" y1="4" x2="32" y2="4" stroke={c} strokeWidth={w} strokeDasharray={d || undefined} strokeLinecap="round" /></svg>{t}
          </span>
        ))}
        <span className="w-px h-4 bg-slate-700" />
        <span className="text-slate-500">pill = link · IS-IS metric · red pulse = link down · scroll to zoom · drag to pan</span>
      </div>

      {/* Live badge */}
      {showBadge && <div className="absolute top-3 left-3 flex items-center gap-2 rounded-lg bg-slate-950/85 border border-slate-800 px-2.5 py-1.5 text-[10px] font-mono">
        <span className={`w-2 h-2 rounded-full ${live.ok ? 'bg-emerald-400' : 'bg-slate-500'} ${isLive ? 'animate-pulse' : ''}`} />
        <span className="text-slate-300">{live.ok ? model.title : 'connecting…'}</span>
        {isLive && <span className="text-sky-300">· {tput.toFixed(0)} Mb/s flowing</span>}
      </div>}

      {/* Tooltip */}
      {tip && (
        <div className="absolute z-30 pointer-events-none min-w-[220px] max-w-[300px] rounded-xl bg-slate-950/95 border shadow-2xl px-3 py-2.5 text-[11px] text-slate-200"
             style={{ ...tipStyle, borderColor: tip.color }}>
          <div className="font-bold mb-1.5" style={{ color: tip.color }}>{tip.title}</div>
          {tip.rows.map(([k, v]) => (
            <div key={k} className="flex justify-between gap-3"><span className="text-slate-500">{k}</span><span className="font-mono text-right">{v}</span></div>
          ))}
          {tip.adj && (
            <div className="mt-1.5 pt-1.5 border-t border-slate-800 space-y-0.5">
              {tip.adj.map(a => (
                <div key={a.id} className="flex justify-between gap-3 font-mono">
                  <span className="text-slate-400">{a.intf} → {a.peer}</span>
                  <span className={a.state === 'UP' ? 'text-emerald-400' : a.state === 'DOWN' ? 'text-rose-400' : 'text-slate-500'}>{a.id} {a.state}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
