// TE-SR enterprise topology for the dashboard (mirrors backend ENTERPRISE_* / configs/gen_configs.py).
// Tiered layout for a 940 x 520 canvas: internet edge (top) -> Core-1 -> HQ distribution / WAN aggregation
// -> DC edge / branches -> Core-2 (bottom). Router names R1..R10 and links L1..L15 are unchanged.

export const GROUP_COLOR = {
  'internet-edge': '#d946ef',
  core: '#6366f1',
  'hq-distribution': '#0ea5e9',
  'dc-edge': '#10b981',
  wan: '#f59e0b',
};

export const NODES = [
  { id: 'R1', label: 'R1 (Internet Edge)', role: 'Internet Edge', group: 'internet-edge', x: 470, y: 50, loopback: '10.0.0.1' },
  { id: 'R2', label: 'R2 (Core-1 HQ)', role: 'Core-1 (HQ)', group: 'core', x: 470, y: 145, loopback: '10.0.0.2' },
  { id: 'R3', label: 'R3 (HQ Dist A)', role: 'HQ Dist A', group: 'hq-distribution', x: 250, y: 245, loopback: '10.0.0.3' },
  { id: 'R4', label: 'R4 (HQ Dist B)', role: 'HQ Dist B', group: 'hq-distribution', x: 470, y: 245, loopback: '10.0.0.4' },
  { id: 'R8', label: 'R8 (WAN Agg)', role: 'WAN Aggregation', group: 'wan', x: 730, y: 245, loopback: '10.0.0.8' },
  { id: 'R6', label: 'R6 (DC Edge A)', role: 'DC Edge A', group: 'dc-edge', x: 250, y: 355, loopback: '10.0.0.6' },
  { id: 'R5', label: 'R5 (DC Edge B)', role: 'DC Edge B', group: 'dc-edge', x: 470, y: 355, loopback: '10.0.0.5' },
  { id: 'R9', label: 'R9 (Branch-A)', role: 'Branch-A', group: 'wan', x: 650, y: 355, loopback: '10.0.0.9' },
  { id: 'R10', label: 'R10 (Branch-B)', role: 'Branch-B', group: 'wan', x: 840, y: 355, loopback: '10.0.0.10' },
  { id: 'R7', label: 'R7 (Core-2 DC)', role: 'Core-2 (DC)', group: 'core', x: 470, y: 465, loopback: '10.0.0.7' },
];

export const HOSTS = [
  { id: 'inet-host', label: 'Internet', router: 'R1', ip: '198.51.100.10', x: 690, y: 50 },
  { id: 'hq-users-a', label: 'HQ users A', router: 'R3', ip: '10.10.1.10', x: 85, y: 245 },
  { id: 'hq-users-b', label: 'HQ users B', router: 'R4', ip: '10.10.2.10', x: 590, y: 297 },
  { id: 'dc-srv-a', label: 'DC servers A', router: 'R6', ip: '10.20.1.10', x: 85, y: 355 },
  { id: 'dc-srv-b', label: 'DC servers B', router: 'R5', ip: '10.20.2.10', x: 360, y: 488 },
  { id: 'br-a-users', label: 'Branch-A users', router: 'R9', ip: '10.10.11.10', x: 650, y: 440 },
  { id: 'br-b-users', label: 'Branch-B users', router: 'R10', ip: '10.10.12.10', x: 840, y: 440 },
];

export const LINKS = [
  { id: 'L1', source: 'R1', target: 'R2', cost: 10, type: 'edge-uplink' },
  { id: 'L2', source: 'R2', target: 'R3', cost: 10, type: 'distribution-uplink' },
  { id: 'L3', source: 'R3', target: 'R6', cost: 20, type: 'dci' },
  { id: 'L4', source: 'R6', target: 'R7', cost: 10, type: 'dc-uplink' },
  { id: 'L5', source: 'R2', target: 'R4', cost: 10, type: 'distribution-uplink' },
  { id: 'L6', source: 'R4', target: 'R5', cost: 20, type: 'dci' },
  { id: 'L7', source: 'R5', target: 'R7', cost: 10, type: 'dc-uplink' },
  { id: 'L8', source: 'R2', target: 'R8', cost: 10, type: 'core-wan' },
  { id: 'L9', source: 'R8', target: 'R9', cost: 100, type: 'wan-mpls' },
  { id: 'L10', source: 'R7', target: 'R9', cost: 150, type: 'wan-vpn' },
  { id: 'L11', source: 'R8', target: 'R10', cost: 100, type: 'wan-mpls' },
  { id: 'L12', source: 'R7', target: 'R10', cost: 150, type: 'wan-vpn' },
  { id: 'L13', source: 'R3', target: 'R4', cost: 10, type: 'campus-cross' },
  { id: 'L14', source: 'R5', target: 'R6', cost: 10, type: 'dc-cross' },
  { id: 'L15', source: 'R9', target: 'R10', cost: 250, type: 'branch-metro' },
];

export const isWanLink = (l) => (l.type || '').startsWith('wan') || l.type === 'branch-metro';

export const ADJACENCY_MAP = LINKS.reduce((acc, l) => {
  (acc[l.source] = acc[l.source] || []).push(l.target);
  (acc[l.target] = acc[l.target] || []).push(l.source);
  return acc;
}, {});

const COST = LINKS.reduce((acc, l) => {
  acc[`${l.source}|${l.target}`] = l.cost;
  acc[`${l.target}|${l.source}`] = l.cost;
  return acc;
}, {});

export const endpointRouter = (id) => (HOSTS.find(h => h.id === id) || {}).router || id;

// Metric-weighted shortest path (IS-IS metrics); hosts map to their router; router-only result.
export function findShortestPath(start, end) {
  if (!start || !end) return [];
  const s = endpointRouter(start);
  const e = endpointRouter(end);
  if (s === e) return [s];
  const best = { [s]: [0, [s]] };
  const done = new Set();
  for (;;) {
    let cur = null;
    for (const n of Object.keys(best)) {
      if (!done.has(n) && (cur === null || best[n][0] < best[cur][0] ||
          (best[n][0] === best[cur][0] && best[n][1].length < best[cur][1].length))) cur = n;
    }
    if (cur === null) return [s, e];
    if (cur === e) return best[cur][1];
    done.add(cur);
    for (const nb of ADJACENCY_MAP[cur] || []) {
      if (done.has(nb)) continue;
      const c = best[cur][0] + COST[`${cur}|${nb}`];
      if (!best[nb] || c < best[nb][0]) best[nb] = [c, [...best[cur][1], nb]];
    }
  }
}
