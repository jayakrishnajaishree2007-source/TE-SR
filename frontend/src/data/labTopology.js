// The lab topology the backend is running (GET /api/topology): enterprise (R1..R10) or the ISP backbone.
// One fetch per page load, shared by every component (module cache). Falls back to the static enterprise
// definition (enterpriseTopology.js) while the backend is unreachable.
import { useEffect, useState } from 'react';
import { NODES as ENT_NODES, LINKS as ENT_LINKS, HOSTS as ENT_HOSTS } from './enterpriseTopology';

const FALLBACK = {
  name: 'enterprise', title: 'Enterprise network (HQ, data center, WAN branches)', live: false, pops: null,
  nodes: ENT_NODES.map(n => ({ ...n, role_key: n.role, group: n.group, site: n.site })),
  links: ENT_LINKS.map(l => ({ ...l, metric: l.cost ?? l.metric, isis: true })),
  hosts: ENT_HOSTS,
};

let cache = null;
let inflight = null;
const listeners = new Set();

export function decorate(t) {
  const nodeById = Object.fromEntries(t.nodes.map(n => [n.id, n]));
  const hostById = Object.fromEntries(t.hosts.map(h => [h.id, h]));
  const adj = {};
  t.links.forEach(l => {
    (adj[l.source] = adj[l.source] || []).push({ to: l.target, m: l.metric ?? l.cost ?? 10, id: l.id });
    (adj[l.target] = adj[l.target] || []).push({ to: l.source, m: l.metric ?? l.cost ?? 10, id: l.id });
  });
  const external = new Set(t.nodes.filter(n => ['external', 'ixp'].includes(n.group)).map(n => n.id));
  const noTransit = new Set(t.nodes.filter(n => n.role_key === 'route-reflector').map(n => n.id));
  const routerOf = (id) => (hostById[id] ? hostById[id].router : id);
  const isL2 = (id) => nodeById[id]?.group === 'ixp';
  // metric-weighted shortest path with the backend's transit rules (no RR transit, no AS re-entry)
  const shortestPath = (a, b) => {
    const s = routerOf(a), e = routerOf(b);
    if (!nodeById[s] || !nodeById[e]) return [];
    if (s === e) return [s];
    const heap = [[0, [s]]];
    const done = new Set();
    while (heap.length) {
      heap.sort((x, y) => x[0] - y[0] || x[1].length - y[1].length);
      const [c, p] = heap.shift();
      const n = p[p.length - 1];
      if (n === e) return p;
      if (done.has(n)) continue;
      done.add(n);
      for (const { to, m } of adj[n] || []) {
        if (done.has(to) || p.includes(to)) continue;
        if (noTransit.has(to) && to !== e) continue;
        if (!external.has(to) && external.has(n) && p.some(x => !external.has(x))) continue;
        heap.push([c + m, [...p, to]]);
      }
    }
    return [];
  };
  const linkBetween = (u, v) => t.links.find(l => (l.source === u && l.target === v) || (l.source === v && l.target === u));
  const routers = t.nodes.filter(n => !isL2(n.id)).map(n => n.id);
  const endpoints = [...t.hosts.filter(h => !h.vrf).map(h => h.id), ...routers];
  return { ...t, nodeById, hostById, adj, routerOf, isL2, shortestPath, linkBetween, routers, endpoints,
           isIsp: t.name === 'isp' };
}

export function loadLabTopology(apiBase = '/api') {
  if (cache) return Promise.resolve(cache);
  if (!inflight) {
    inflight = fetch(`${apiBase}/topology`)
      .then(r => (r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`))))
      .then(d => {
        cache = decorate({ name: d.name || 'enterprise', title: d.title, nodes: d.nodes || [], links: d.links || [],
                           hosts: d.hosts || [], pops: d.pops || null, demo_intent: d.demo_intent || null, live: true });
        listeners.forEach(fn => fn(cache));
        return cache;
      })
      .catch(() => { inflight = null; return null; });
  }
  return inflight;
}

export const FALLBACK_TOPOLOGY = decorate(FALLBACK);

export function useLabTopology(apiBase = '/api') {
  const [topo, setTopo] = useState(cache || FALLBACK_TOPOLOGY);
  useEffect(() => {
    let alive = true;
    const fn = (t) => alive && setTopo(t);
    listeners.add(fn);
    loadLabTopology(apiBase).then(t => t && fn(t));
    return () => { alive = false; listeners.delete(fn); };
  }, [apiBase]);
  return topo;
}
