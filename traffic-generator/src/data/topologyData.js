// Lab topology for the Traffic Generator. Starts as the enterprise lab (R1..R10) and is replaced at startup by
// whatever the backend runs (GET /topology: enterprise or the ISP backbone) - see initTopology(), called from
// main.jsx before the first render. The exports are live ES-module bindings, so importers see the loaded data.

export let TOPOLOGY_NAME = 'enterprise';
export let TOPOLOGY_TITLE = 'Enterprise network (HQ, data center, WAN branches)';
export let DEFAULT_FLOW = ['R1', 'R7'];
export let QUICK_PAIRS = null;   // null = the enterprise quick pairs in TrafficControlPanel

export let ROUTER_NODES = [
  { id: 'R1', label: 'R1 (Internet Edge)', role: 'Internet Edge', roleKey: 'internet-edge', site: 'hq-dmz', group: 'internet-edge', x: 470, y: 45, loopback: '10.0.0.1' },
  { id: 'R2', label: 'R2 (Core-1 HQ)', role: 'Core-1 (HQ core)', roleKey: 'core-1', site: 'hq', group: 'core', x: 470, y: 135, loopback: '10.0.0.2' },
  { id: 'R3', label: 'R3 (HQ Dist A)', role: 'HQ Distribution A', roleKey: 'hq-dist-a', site: 'hq', group: 'hq-distribution', x: 250, y: 230, loopback: '10.0.0.3' },
  { id: 'R4', label: 'R4 (HQ Dist B)', role: 'HQ Distribution B', roleKey: 'hq-dist-b', site: 'hq', group: 'hq-distribution', x: 470, y: 230, loopback: '10.0.0.4' },
  { id: 'R5', label: 'R5 (DC Edge B)', role: 'DC Edge B (server pod B)', roleKey: 'dc-edge-b', site: 'datacenter', group: 'dc-edge', x: 470, y: 335, loopback: '10.0.0.5' },
  { id: 'R6', label: 'R6 (DC Edge A)', role: 'DC Edge A (server pod A)', roleKey: 'dc-edge-a', site: 'datacenter', group: 'dc-edge', x: 250, y: 335, loopback: '10.0.0.6' },
  { id: 'R7', label: 'R7 (Core-2 DC)', role: 'Core-2 (DC core)', roleKey: 'core-2', site: 'datacenter', group: 'core', x: 470, y: 445, loopback: '10.0.0.7' },
  { id: 'R8', label: 'R8 (WAN Agg)', role: 'WAN Aggregation', roleKey: 'wan-agg', site: 'hq', group: 'wan', x: 730, y: 230, loopback: '10.0.0.8' },
  { id: 'R9', label: 'R9 (Branch-A)', role: 'Branch-A WAN Router', roleKey: 'branch-a', site: 'branch-a', group: 'wan', x: 650, y: 335, loopback: '10.0.0.9' },
  { id: 'R10', label: 'R10 (Branch-B)', role: 'Branch-B WAN Router', roleKey: 'branch-b', site: 'branch-b', group: 'wan', x: 840, y: 335, loopback: '10.0.0.10' },
];

// End hosts (alpine + iperf3). Traffic between hosts crosses the real IS-IS lab links.
export let HOST_NODES = [
  { id: 'inet-host', label: 'Internet host', role: 'Internet', router: 'R1', ip: '198.51.100.10', subnet: '198.51.100.0/24', x: 690, y: 45 },
  { id: 'hq-users-a', label: 'HQ users floor A', role: 'HQ users', router: 'R3', ip: '10.10.1.10', subnet: '10.10.1.0/24', x: 85, y: 230 },
  { id: 'hq-users-b', label: 'HQ users floor B', role: 'HQ users', router: 'R4', ip: '10.10.2.10', subnet: '10.10.2.0/24', x: 590, y: 282 },
  { id: 'dc-srv-a', label: 'DC servers pod A (app)', role: 'DC servers', router: 'R6', ip: '10.20.1.10', subnet: '10.20.1.0/24', x: 85, y: 335 },
  { id: 'dc-srv-b', label: 'DC servers pod B (db)', role: 'DC servers', router: 'R5', ip: '10.20.2.10', subnet: '10.20.2.0/24', x: 360, y: 462 },
  { id: 'br-a-users', label: 'Branch-A users', role: 'Branch users', router: 'R9', ip: '10.10.11.10', subnet: '10.10.11.0/24', x: 650, y: 420 },
  { id: 'br-b-users', label: 'Branch-B users', role: 'Branch users', router: 'R10', ip: '10.10.12.10', subnet: '10.10.12.0/24', x: 840, y: 420 },
];

export let GROUP_COLOR = {
  'internet-edge': '#d946ef', core: '#6366f1', 'hq-distribution': '#0ea5e9', 'dc-edge': '#10b981', wan: '#f59e0b',
};
export const isWanLink = (l) => (l.type || '').startsWith('wan') || l.type === 'branch-metro';

export let TOPOLOGY_LINKS = [
  { id: 'L1', source: 'R1', target: 'R2', cost: 10, type: 'edge-uplink', capacity: 1000 },
  { id: 'L2', source: 'R2', target: 'R3', cost: 10, type: 'distribution-uplink', capacity: 1000 },
  { id: 'L3', source: 'R3', target: 'R6', cost: 20, type: 'dci', capacity: 1000 },
  { id: 'L4', source: 'R6', target: 'R7', cost: 10, type: 'dc-uplink', capacity: 1000 },
  { id: 'L5', source: 'R2', target: 'R4', cost: 10, type: 'distribution-uplink', capacity: 1000 },
  { id: 'L6', source: 'R4', target: 'R5', cost: 20, type: 'dci', capacity: 1000 },
  { id: 'L7', source: 'R5', target: 'R7', cost: 10, type: 'dc-uplink', capacity: 1000 },
  { id: 'L8', source: 'R2', target: 'R8', cost: 10, type: 'core-wan', capacity: 1000 },
  { id: 'L9', source: 'R8', target: 'R9', cost: 100, type: 'wan-mpls', capacity: 100 },
  { id: 'L10', source: 'R7', target: 'R9', cost: 150, type: 'wan-vpn', capacity: 50 },
  { id: 'L11', source: 'R8', target: 'R10', cost: 100, type: 'wan-mpls', capacity: 100 },
  { id: 'L12', source: 'R7', target: 'R10', cost: 150, type: 'wan-vpn', capacity: 50 },
  { id: 'L13', source: 'R3', target: 'R4', cost: 10, type: 'campus-cross', capacity: 1000 },
  { id: 'L14', source: 'R5', target: 'R6', cost: 10, type: 'dc-cross', capacity: 1000 },
  { id: 'L15', source: 'R9', target: 'R10', cost: 250, type: 'branch-metro', capacity: 50 },
];

const buildAdj = () => TOPOLOGY_LINKS.reduce((acc, l) => {
  (acc[l.source] = acc[l.source] || []).push(l.target);
  (acc[l.target] = acc[l.target] || []).push(l.source);
  return acc;
}, {});
const buildCost = () => TOPOLOGY_LINKS.reduce((acc, l) => {
  acc[`${l.source}|${l.target}`] = l.cost;
  acc[`${l.target}|${l.source}`] = l.cost;
  return acc;
}, {});
export let ADJACENCY_MAP = buildAdj();
let LINK_COST = buildCost();
let NO_TRANSIT = new Set();
let EXTERNAL = new Set();

const ISP_GROUP_COLOR = { core: '#6366f1', pe: '#10b981', agg: '#0ea5e9', border: '#d946ef', rr: '#94a3b8', external: '#f59e0b', ixp: '#14b8a6' };

// Replace the tables with the backend's topology (enterprise or ISP). Safe to call once at startup.
export async function initTopology(apiBase = 'http://localhost:8000') {
  try {
    const r = await fetch(`${apiBase}/topology`);
    if (!r.ok) return false;
    const d = await r.json();
    TOPOLOGY_NAME = d.name || 'enterprise';
    TOPOLOGY_TITLE = d.title || TOPOLOGY_TITLE;
    if (TOPOLOGY_NAME === 'enterprise') return true;   // the static tables above already match
    ROUTER_NODES = (d.nodes || []).filter(n => n.group !== 'ixp').map(n => ({
      id: n.id, label: n.label, role: n.role, roleKey: n.role_key, site: n.site, group: n.group,
      x: n.x, y: n.y, loopback: n.loopback, sid: n.sid, asn: n.asn }));
    HOST_NODES = (d.hosts || []).filter(h => !h.vrf).map(h => ({
      id: h.id, label: h.label, role: h.role, router: h.router, ip: h.ip, subnet: h.subnet, x: h.x, y: h.y }));
    TOPOLOGY_LINKS = (d.links || []).map(l => ({ id: l.id, source: l.source, target: l.target, cost: l.metric,
      type: l.type, capacity: l.capacity_mbps, isis: l.isis !== false }));
    GROUP_COLOR = ISP_GROUP_COLOR;
    ADJACENCY_MAP = buildAdj();
    LINK_COST = buildCost();
    NO_TRANSIT = new Set((d.nodes || []).filter(n => n.role_key === 'route-reflector').map(n => n.id));
    EXTERNAL = new Set((d.nodes || []).filter(n => ['external', 'ixp'].includes(n.group)).map(n => n.id));
    if (d.demo_intent) DEFAULT_FLOW = ['sub-n1', 'cdn-a'];
    QUICK_PAIRS = [
      { src: 'sub-n1', dst: 'cdn-a', label: 'North subscribers → CDN (IXP peering)' },
      { src: 'sub-s1', dst: 'inet-a', label: 'South subscribers → Internet (TRANSIT-A)' },
      { src: 'sub-n2', dst: 'sub-s2', label: 'North → South subscribers (long-haul)' },
      { src: 'sub-c1', dst: 'cust-a-srv', label: 'Central subscribers → CUST-A' },
    ];
    return true;
  } catch (e) {
    return false;
  }
}

export function isHost(id) {
  return HOST_NODES.some(h => h.id === id);
}

export function endpointRouter(id) {
  const h = HOST_NODES.find(x => x.id === id);
  return h ? h.router : id;
}

// Metric-weighted shortest path (same metrics as IS-IS). Hosts map to their attached router;
// the result is router-only so it can be drawn on the router canvas. Ties: fewer hops, then name.
export function findShortestPath(startNode, endNode) {
  if (!startNode || !endNode) return [];
  const s = endpointRouter(startNode);
  const e = endpointRouter(endNode);
  if (s === e) return [s];

  const best = { [s]: [0, 1, [s]] };
  const settled = new Set();
  while (true) {
    let cur = null;
    for (const [node, val] of Object.entries(best)) {
      if (settled.has(node)) continue;
      if (!cur || val[0] < best[cur][0] || (val[0] === best[cur][0] && (val[1] < best[cur][1] ||
          (val[1] === best[cur][1] && val[2].join(',') < best[cur][2].join(','))))) cur = node;
    }
    if (!cur) break;
    if (cur === e) return best[cur][2];
    settled.add(cur);
    const [cost, hops, path] = best[cur];
    for (const nb of ADJACENCY_MAP[cur] || []) {
      if (settled.has(nb) || best[cur][2].includes(nb)) continue;
      if (NO_TRANSIT.has(nb) && nb !== e) continue;                       // route reflectors: no transit
      if (!EXTERNAL.has(nb) && EXTERNAL.has(cur) && best[cur][2].some(x => !EXTERNAL.has(x))) continue;  // no AS re-entry
      const cand = [cost + LINK_COST[`${cur}|${nb}`], hops + 1, [...path, nb]];
      const old = best[nb];
      if (!old || cand[0] < old[0] || (cand[0] === old[0] && cand[1] < old[1])) best[nb] = cand;
    }
  }
  return [s, e];
}

export function pathCost(nodePath) {
  let c = 0;
  for (let i = 0; i < (nodePath || []).length - 1; i++) c += LINK_COST[`${nodePath[i]}|${nodePath[i + 1]}`] || 0;
  return c;
}

export function getLinkIdsForPath(nodePath) {
  if (!nodePath || nodePath.length < 2) return [];
  const linkIds = [];
  for (let i = 0; i < nodePath.length - 1; i++) {
    const u = nodePath[i];
    const v = nodePath[i + 1];
    const foundLink = TOPOLOGY_LINKS.find(
      l => (l.source === u && l.target === v) || (l.source === v && l.target === u)
    );
    if (foundLink) {
      linkIds.push(foundLink.id);
    }
  }
  return linkIds;
}
