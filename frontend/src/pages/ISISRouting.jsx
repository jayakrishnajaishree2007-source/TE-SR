import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Compass, Play, RefreshCw, AlertTriangle, CheckCircle2, Activity, Server, Globe, Users } from 'lucide-react';

// Live IS-IS view of the enterprise lab. Everything here comes from the backend, which queries the
// FRR routers (vtysh) and the host containers. Vite proxies /api -> http://localhost:8000.
const API = '/api';
const REFRESH_MS = 10000;

// Enterprise tiered layout (viewBox 960 x 600)
const POS = {
  R1: [480, 60], R2: [480, 170], R3: [260, 280], R4: [480, 280], R8: [760, 280],
  R6: [260, 400], R5: [480, 400], R9: [680, 400], R10: [860, 400], R7: [480, 520],
};
const HOST_POS = {
  'inet-host': [700, 60], 'hq-users-a': [90, 280], 'hq-users-b': [480, 335],
  'dc-srv-a': [90, 400], 'dc-srv-b': [480, 455], 'br-a-users': [680, 470], 'br-b-users': [860, 470],
};
const GROUP_STYLE = {
  'internet-edge': 'bg-fuchsia-500/15 text-fuchsia-300 border-fuchsia-500/40',
  core: 'bg-indigo-500/15 text-indigo-300 border-indigo-500/40',
  'hq-distribution': 'bg-sky-500/15 text-sky-300 border-sky-500/40',
  'dc-edge': 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40',
  wan: 'bg-amber-500/15 text-amber-300 border-amber-500/40',
};
const GROUP_FILL = {
  'internet-edge': '#a21caf', core: '#4f46e5', 'hq-distribution': '#0284c7', 'dc-edge': '#059669', wan: '#d97706',
  pe: '#059669', agg: '#0284c7', border: '#a21caf', rr: '#475569',   // ISP backbone groups
};
const LINK_COLOR = { UP: '#22c55e', DEGRADED: '#f59e0b', DOWN: '#ef4444', UNKNOWN: '#64748b' };

function RoleBadge({ group, children }) {
  return (
    <span className={`px-2 py-0.5 rounded-md border text-[10px] font-semibold ${GROUP_STYLE[group] || 'bg-slate-800 text-slate-300 border-slate-700'}`}>
      {children}
    </span>
  );
}

async function getJSON(path) {
  const r = await fetch(`${API}${path}`);
  if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
  return r.json();
}

export default function ISISRouting() {
  const [topo, setTopo] = useState(null);
  const [status, setStatus] = useState(null);
  const [selected, setSelected] = useState('R1');
  const [neighbors, setNeighbors] = useState([]);
  const [routes, setRoutes] = useState([]);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);
  const [lastRefresh, setLastRefresh] = useState(null);
  const [pingSrc, setPingSrc] = useState('br-b-users');
  const [pingDst, setPingDst] = useState('inet-host');
  const [pingRes, setPingRes] = useState(null);
  const [pinging, setPinging] = useState(false);

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      const [t, s] = await Promise.all([getJSON('/isis/topology'), getJSON('/isis/status')]);
      setTopo(t);
      setStatus(s.network);
      setError(null);
      setLastRefresh(new Date().toLocaleTimeString());
    } catch (e) {
      setError(`Backend not reachable: ${e.message}`);
    } finally {
      setLoading(false);
    }
  }, []);

  const loadRouter = useCallback(async (r) => {
    try {
      const [n, rt] = await Promise.all([getJSON(`/isis/neighbors?router=${r}`), getJSON(`/isis/routes?router=${r}`)]);
      setNeighbors(n.neighbors || []);
      setRoutes(rt.routes || []);
    } catch (e) {
      setNeighbors([]);
      setRoutes([]);
    }
  }, []);

  useEffect(() => {
    refresh();
    const id = setInterval(refresh, REFRESH_MS);
    return () => clearInterval(id);
  }, [refresh]);

  useEffect(() => { loadRouter(selected); }, [selected, loadRouter, lastRefresh]);

  const isEnterprise = (topo?.nodes || []).some(n => n.id === 'R1');
  // IS-IS speakers only (the ISP view leaves out eBGP neighbours and the IXP bridge)
  const nodes = (topo?.nodes || []).filter(n => isEnterprise || n.profile);
  const links = topo?.links || [];
  const hosts = (topo?.hosts || []).filter(h => !h.vrf && nodes.some(n => n.id === h.router));
  // positions: fixed enterprise layout, otherwise the backend's coordinates scaled to the 960 x 600 view
  const P = useMemo(() => (isEnterprise ? POS : Object.fromEntries(nodes.map(n => [n.id, [30 + n.x * 0.9, 10 + (n.y - 150) * 1.45]]))), [isEnterprise, nodes]);
  const HP = useMemo(() => (isEnterprise ? HOST_POS : Object.fromEntries(hosts.map(h => [h.id, [30 + h.x * 0.9, 10 + (h.y - 150) * 1.45]]))), [isEnterprise, hosts]);
  useEffect(() => {
    if (nodes.length && !nodes.some(n => n.id === selected)) setSelected(nodes[0].id);
    const eps = [...hosts.map(h => h.id), ...nodes.map(n => n.id)];
    if (eps.length && !eps.includes(pingSrc)) setPingSrc(eps[0]);
    if (eps.length > 1 && !eps.includes(pingDst)) setPingDst(eps[eps.length > 2 ? 2 : 1]);
  }, [nodes, hosts]); // eslint-disable-line react-hooks/exhaustive-deps
  const nodeById = useMemo(() => Object.fromEntries(nodes.map(n => [n.id, n])), [nodes]);
  const sel = nodeById[selected];
  const endpoints = [...hosts.map(h => h.id), ...nodes.map(n => n.id)];

  const runPing = async () => {
    setPinging(true);
    setPingRes(null);
    try {
      const r = await fetch(`${API}/isis/ping`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ source: pingSrc, destination: pingDst, count: 3 }),
      });
      const d = await r.json();
      setPingRes(r.ok ? d : { status: 'ERROR', raw_output: d.detail || 'request failed' });
    } catch (e) {
      setPingRes({ status: 'ERROR', raw_output: e.message });
    } finally {
      setPinging(false);
    }
  };

  const conv = status?.convergence_status || '—';
  const convOk = conv === 'CONVERGED';
  const pathNodes = (pingRes?.isis_path || '').split(' -> ').filter(Boolean);
  const onPath = (a, b) => pathNodes.some((x, i) => i < pathNodes.length - 1 &&
    ((x === a && pathNodes[i + 1] === b) || (x === b && pathNodes[i + 1] === a)));

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center space-x-3">
          <div className="w-10 h-10 rounded-xl bg-indigo-500/10 border border-indigo-500/40 flex items-center justify-center">
            <Compass className="w-5 h-5 text-indigo-400" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-slate-100">IS-IS Routing — {isEnterprise ? 'Enterprise Lab' : 'ISP Backbone'} (live)</h1>
            <p className="text-xs text-slate-400">
              Area CORE 49.0001 · Level-2 · data from FRR via vtysh{lastRefresh ? ` · refreshed ${lastRefresh}` : ''}
            </p>
          </div>
        </div>
        <button onClick={refresh} className="flex items-center space-x-2 px-3 py-2 rounded-lg bg-slate-800 border border-slate-700 text-xs text-slate-200 hover:bg-slate-700">
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} /><span>Refresh</span>
        </button>
      </div>

      {error && (
        <div className="p-3 rounded-lg border border-rose-500/50 bg-rose-950/50 text-rose-300 text-xs flex items-center space-x-2">
          <AlertTriangle className="w-4 h-4" /><span>{error}</span>
        </div>
      )}

      {/* Status cards */}
      {status && (
        <div className="grid grid-cols-2 md:grid-cols-5 gap-3 text-xs">
          <div className={`p-3 rounded-xl border ${convOk ? 'border-emerald-500/40 bg-emerald-950/30' : 'border-amber-500/40 bg-amber-950/30'}`}>
            <div className="text-slate-400">Convergence</div>
            <div className={`text-lg font-bold ${convOk ? 'text-emerald-300' : 'text-amber-300'}`}>{conv}</div>
            <div className="text-slate-500">connectivity {status.connectivity_status}</div>
          </div>
          <div className="p-3 rounded-xl border border-slate-800 bg-slate-900/60">
            <div className="text-slate-400">Adjacencies</div>
            <div className="text-lg font-bold text-slate-100">{status.adjacencies_up} / {status.adjacencies_expected}</div>
            <div className="text-slate-500">links up {status.links_up} / {status.total_links}</div>
          </div>
          <div className="p-3 rounded-xl border border-slate-800 bg-slate-900/60">
            <div className="text-slate-400">Routers answering</div>
            <div className="text-lg font-bold text-slate-100">{status.routers_responding} / {status.total_routers}</div>
            <div className="text-slate-500">{Object.keys(status.errors || {}).length ? `errors: ${Object.keys(status.errors).join(', ')}` : 'no errors'}</div>
          </div>
          <div className="p-3 rounded-xl border border-slate-800 bg-slate-900/60">
            <div className="text-slate-400">Host LAN routes</div>
            <div className="text-lg font-bold text-slate-100">
              {Object.values(status.lan_routes_per_router || {}).filter(v => v === status.lan_routes_expected).length} / {status.total_routers} routers
            </div>
            <div className="text-slate-500">
              default route on {Object.values(status.default_route_per_router || {}).filter(Boolean).length} routers
            </div>
          </div>
          <div className="p-3 rounded-xl border border-slate-800 bg-slate-900/60">
            <div className="text-slate-400">Segment routing</div>
            <div className="text-lg font-bold text-slate-300">{status.segment_routing}</div>
            <div className="text-slate-500">
              {typeof status.sr_dataplane === 'object' && status.sr_dataplane
                ? `intents: ${status.sr_dataplane.mode === 'sr-mpls' ? 'SR-MPLS label push' : 'per-hop policy routing'} · ${status.sr_dataplane.detail}`
                : status.sr_dataplane}
            </div>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 xl:grid-cols-5 gap-6">
        {/* Topology */}
        <div className="xl:col-span-3 rounded-2xl border border-slate-800 bg-slate-900/60 p-4">
          <div className="flex items-center justify-between mb-2 text-xs">
            <span className="font-bold text-slate-200 uppercase tracking-wider">Live topology</span>
            <span className="text-slate-500">click a router · link label = IS-IS metric</span>
          </div>
          <svg viewBox="0 0 960 600" className="w-full h-auto select-none">
            {hosts.map(h => {
              const [hx, hy] = HP[h.id] || [0, 0];
              const [rx, ry] = P[h.router] || [0, 0];
              return <line key={`hl-${h.id}`} x1={hx} y1={hy} x2={rx} y2={ry} stroke="#475569" strokeDasharray="4 4" strokeWidth="1.5" />;
            })}
            {links.map(l => {
              const [x1, y1] = P[l.source] || [0, 0];
              const [x2, y2] = P[l.target] || [0, 0];
              const hot = onPath(l.source, l.target);
              return (
                <g key={l.id}>
                  <line x1={x1} y1={y1} x2={x2} y2={y2} stroke={hot ? '#22d3ee' : LINK_COLOR[l.state] || LINK_COLOR.UNKNOWN}
                        strokeWidth={hot ? 5 : 2.5} strokeDasharray={l.type && l.type.startsWith('wan') || l.type === 'branch-metro' ? '8 5' : undefined} />
                  {(isEnterprise || hot) && <text x={(x1 + x2) / 2} y={(y1 + y2) / 2 - 6} fill="#94a3b8" fontSize="11" textAnchor="middle">
                    {l.id} · {l.metric}
                  </text>}
                </g>
              );
            })}
            {hosts.map(h => {
              const [hx, hy] = HP[h.id] || [0, 0];
              const up = h.state === 'RUNNING';
              return (
                <g key={`h-${h.id}`}>
                  <rect x={hx - 62} y={hy - 15} width="124" height="30" rx="8" fill={up ? '#1e293b' : '#0f172a'}
                        stroke={up ? '#f59e0b' : '#334155'} strokeDasharray={up ? undefined : '3 3'} />
                  <text x={hx} y={hy - 1} fill={up ? '#fcd34d' : '#64748b'} fontSize="11" textAnchor="middle" fontWeight="600">{h.id}</text>
                  <text x={hx} y={hy + 11} fill="#64748b" fontSize="9" textAnchor="middle">{h.ip}{up ? '' : ' · not deployed'}</text>
                </g>
              );
            })}
            {nodes.map(n => {
              const [x, y] = P[n.id] || [0, 0];
              const isSel = n.id === selected;
              return (
                <g key={n.id} onClick={() => setSelected(n.id)} className="cursor-pointer">
                  <circle cx={x} cy={y} r={isEnterprise ? (isSel ? 27 : 23) : (isSel ? 18 : 15)} fill={GROUP_FILL[n.group] || '#334155'} stroke={isSel ? '#f8fafc' : '#0f172a'} strokeWidth="3" />
                  <text x={x} y={y + 4} fill="#fff" fontSize={isEnterprise ? 13 : 9} fontWeight="700" textAnchor="middle">{n.id}</text>
                  {isEnterprise && <text x={x} y={y + 40} fill="#cbd5e1" fontSize="10" textAnchor="middle">{n.role}</text>}
                </g>
              );
            })}
          </svg>
          <div className="flex flex-wrap gap-2 mt-2 text-[10px] text-slate-400">
            {Object.keys(GROUP_STYLE).map(g => <RoleBadge key={g} group={g}>{g}</RoleBadge>)}
            <span className="ml-2">solid = LAN/core · dashed = WAN · green up · red down · cyan = last ping path</span>
          </div>
        </div>

        {/* Selected router */}
        <div className="xl:col-span-2 rounded-2xl border border-slate-800 bg-slate-900/60 p-4 space-y-4 text-xs">
          {sel ? (
            <>
              <div className="flex items-center justify-between">
                <div>
                  <div className="text-lg font-bold text-slate-100">{sel.id}</div>
                  <div className="text-slate-400">{sel.profile?.net}</div>
                </div>
                <RoleBadge group={sel.group}>{sel.role}</RoleBadge>
              </div>
              <div className="grid grid-cols-2 gap-2 text-slate-300">
                <div>Site: <span className="text-slate-100">{sel.site}</span></div>
                <div>Loopback: <span className="text-slate-100 font-mono">{sel.loopback}/32</span></div>
                <div className="col-span-2">LAN: <span className="text-slate-100 font-mono">
                  {sel.profile?.lan ? `${sel.profile.lan.subnet} (${sel.profile.lan.host}, ${sel.profile.lan.interface})` : '—'}
                </span></div>
              </div>
              <div>
                <div className="font-bold text-slate-200 mb-1 flex items-center space-x-1"><Activity className="w-3.5 h-3.5" /><span>Adjacencies</span></div>
                <table className="w-full text-left">
                  <thead className="text-slate-500"><tr><th>Intf</th><th>Neighbor</th><th>IP</th><th>Link</th><th>State</th></tr></thead>
                  <tbody>
                    {neighbors.map((n, i) => (
                      <tr key={`${n.interface}-${n.neighbor}-${i}`} className="border-t border-slate-800">
                        <td className="font-mono">{n.interface}</td><td>{n.neighbor}</td><td className="font-mono">{n.ip_address}</td>
                        <td>{n.link_id}</td>
                        <td className={n.state === 'UP' ? 'text-emerald-400' : 'text-rose-400'}>{n.state}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div>
                <div className="font-bold text-slate-200 mb-1">Routing table (IS-IS + connected)</div>
                <div className="max-h-64 overflow-auto">
                  <table className="w-full text-left">
                    <thead className="text-slate-500 sticky top-0 bg-slate-900"><tr><th>Prefix</th><th>Next hop</th><th>Metric</th><th>Status</th></tr></thead>
                    <tbody>
                      {routes.map((r, i) => (
                        <tr key={`${r.destination}-${i}`} className="border-t border-slate-800">
                          <td className="font-mono">{r.destination}<div className="text-slate-500">{r.tag}</div></td>
                          <td className="font-mono">{r.next_hop}{r.interface ? ` ${r.interface}` : ''}</td>
                          <td>{r.metric}</td>
                          <td className={r.status.startsWith('SELECTED') || r.status.startsWith('ACTIVE') ? 'text-emerald-400' : 'text-slate-500'}>{r.status}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </>
          ) : <div className="text-slate-500">Loading routers…</div>}
        </div>
      </div>

      {/* SPF path / ping tool */}
      <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-4 space-y-3 text-xs">
        <div className="font-bold text-slate-200 uppercase tracking-wider">Live path check (ping over the lab links)</div>
        <div className="flex flex-wrap items-center gap-3">
          <select value={pingSrc} onChange={e => setPingSrc(e.target.value)} className="p-2 bg-slate-950 border border-slate-700 rounded-lg text-slate-100">
            {endpoints.map(e => <option key={`ps-${e}`} value={e}>{e}</option>)}
          </select>
          <span className="text-slate-500">→</span>
          <select value={pingDst} onChange={e => setPingDst(e.target.value)} className="p-2 bg-slate-950 border border-slate-700 rounded-lg text-slate-100">
            {endpoints.map(e => <option key={`pd-${e}`} value={e}>{e}</option>)}
          </select>
          <button onClick={runPing} disabled={pinging || pingSrc === pingDst}
                  className="flex items-center space-x-2 px-3 py-2 rounded-lg bg-indigo-600 text-white font-semibold disabled:opacity-50">
            <Play className="w-4 h-4" /><span>{pinging ? 'Pinging…' : 'Ping & trace path'}</span>
          </button>
          <span className="text-slate-500 flex items-center space-x-1"><Users className="w-3.5 h-3.5" /><Server className="w-3.5 h-3.5" /><Globe className="w-3.5 h-3.5" /><span>hosts use their LAN IP, routers their loopback</span></span>
        </div>
        {pingRes && (
          <div className={`p-3 rounded-lg border ${pingRes.status === 'SUCCESS' ? 'border-emerald-500/40 bg-emerald-950/30' : 'border-rose-500/40 bg-rose-950/30'}`}>
            <div className="flex items-center space-x-2 font-bold">
              {pingRes.status === 'SUCCESS' ? <CheckCircle2 className="w-4 h-4 text-emerald-400" /> : <AlertTriangle className="w-4 h-4 text-rose-400" />}
              <span className="text-slate-100">{pingRes.status}</span>
              {pingRes.destination_ip && <span className="text-slate-400 font-mono">{pingRes.destination_ip}</span>}
              {pingRes.packet_loss_pct !== undefined && <span className="text-slate-400">loss {pingRes.packet_loss_pct}%</span>}
              {pingRes.rtt_avg_ms != null && <span className="text-slate-400">rtt {pingRes.rtt_avg_ms} ms</span>}
            </div>
            {pingRes.isis_path && <div className="mt-1 font-mono text-cyan-300">{pingRes.isis_path}</div>}
            {pingRes.status !== 'SUCCESS' && pingRes.raw_output && <pre className="mt-1 text-slate-400 whitespace-pre-wrap">{pingRes.raw_output}</pre>}
          </div>
        )}
      </div>
    </div>
  );
}
