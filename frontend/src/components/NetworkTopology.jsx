import React, { useState, useMemo, useEffect } from 'react';
import { useLiveTelemetry } from '../context/LiveTelemetryContext';
import { Server, Activity, AlertTriangle, Zap } from 'lucide-react';
import InspectionDrawer from './InspectionDrawer';
import EnterpriseMap from './EnterpriseMap';
import { useLabTopology } from '../data/labTopology';

export default function NetworkTopology() {
  const telemetry = useLiveTelemetry();
  const topo = useLabTopology();
  const LINKS = topo.links;
  const findShortestPath = topo.shortestPath;
  const [defaultFlow, setDefaultFlow] = useState(null);
  useEffect(() => {
    fetch('/api/sr-policy/status').then(r => (r.ok ? r.json() : null))
      .then(d => d && setDefaultFlow([d.source, d.destination])).catch(() => {});
  }, []);
  const [inspectionSelection, setInspectionSelection] = useState(null);
  const [liveLinks, setLiveLinks] = useState({});
  const [liveHosts, setLiveHosts] = useState({});

  const [intentDeps, setIntentDeps] = useState([]);
  useEffect(() => {
    let alive = true;
    const load = async () => {
      try {
        const r = await fetch('/api/workflow/deployments');
        if (r.ok && alive) setIntentDeps((await r.json()).deployments || []);
      } catch (e) { /* workflow API not available */ }
    };
    load();
    const id = setInterval(load, 5000);
    return () => { alive = false; clearInterval(id); };
  }, []);
  const intentDep = intentDeps.length ? intentDeps[intentDeps.length - 1] : null;
  const [dataplane, setDataplane] = useState(null);
  useEffect(() => {
    let alive = true;
    fetch('/api/workflow/deployments').then(r => (r.ok ? r.json() : null)).then(d => alive && d && setDataplane(d.dataplane)).catch(() => {});
    return () => { alive = false; };
  }, [intentDeps.length]);

  useEffect(() => {
    let alive = true;
    const load = async () => {
      try {
        const r = await fetch('/api/isis/topology');
        if (!r.ok) return;
        const d = await r.json();
        if (!alive) return;
        setLiveLinks(Object.fromEntries((d.links || []).map(l => [l.id, l.state])));
        setLiveHosts(Object.fromEntries((d.hosts || []).map(h => [h.id, h.state])));
      } catch (e) { /* backend not reachable: keep last state */ }
    };
    load();
    const id = setInterval(load, 15000);
    return () => { alive = false; clearInterval(id); };
  }, []);

  const isLive = telemetry.isLive && telemetry.features;
  const prediction = telemetry.prediction || telemetry.predictedCongestion || 'LOW';
  const isCongestedIn15M = isLive && (prediction === 'HIGH' || prediction === 'MEDIUM');

  const currentUtil = isLive
    ? (telemetry.features.link_utilization_pct || 0)
    : 0;

  // A deployed intent policy (policy-routed path) takes the highlight when no traffic job is running.
  const showIntent = !!intentDep && !isLive;
  const activeSrc = showIntent ? intentDep.path[0] : (telemetry.source || defaultFlow?.[0] || topo.endpoints[0]);
  const activeDst = showIntent ? intentDep.path[intentDep.path.length - 1] : (telemetry.destination || defaultFlow?.[1] || topo.endpoints[1]);

  // Strict Authoritative Active Path dynamically synced with injected flow
  const activePathNodes = useMemo(() => {
    if (showIntent) return intentDep.path;
    if (telemetry.primaryPath && Array.isArray(telemetry.primaryPath) && telemetry.primaryPath.length >= 2) {
      return telemetry.primaryPath;
    }
    if (telemetry.path && Array.isArray(telemetry.path) && telemetry.path.length >= 2) {
      return telemetry.path;
    }
    return findShortestPath(activeSrc, activeDst);
  }, [showIntent, intentDep, telemetry.primaryPath, telemetry.path, activeSrc, activeDst, findShortestPath]);

  // Dynamically computed alternate/reroute path from candidate paths or optimal detour
  const alternatePathNodes = useMemo(() => {
    if (telemetry.alternatePath && Array.isArray(telemetry.alternatePath) && telemetry.alternatePath.length >= 2) {
      return telemetry.alternatePath;
    }
    if (telemetry.optimalPath?.path && Array.isArray(telemetry.optimalPath.path) && telemetry.optimalPath.path.length >= 2) {
      return telemetry.optimalPath.path;
    }
    return [];
  }, [telemetry.alternatePath, telemetry.optimalPath]);

  const activeLinkIds = useMemo(() => {
    const ids = [];
    for (let i = 0; i < activePathNodes.length - 1; i++) {
      const u = activePathNodes[i];
      const v = activePathNodes[i + 1];
      const l = LINKS.find(
        (lk) => (lk.source === u && lk.target === v) || (lk.source === v && lk.target === u)
      );
      if (l) ids.push(l.id);
    }
    return ids;
  }, [activePathNodes]);

  const alternateLinkIds = useMemo(() => {
    if (!isCongestedIn15M && !telemetry.earlyWarningActive) return [];
    const ids = [];
    for (let i = 0; i < alternatePathNodes.length - 1; i++) {
      const u = alternatePathNodes[i];
      const v = alternatePathNodes[i + 1];
      const l = LINKS.find(
        (lk) => (lk.source === u && lk.target === v) || (lk.source === v && lk.target === u)
      );
      if (l) ids.push(l.id);
    }
    return ids;
  }, [alternatePathNodes, isCongestedIn15M, telemetry.earlyWarningActive]);

  // Dynamically calculate the highest-stressed link along the active path
  const bottleneckLinkId = useMemo(() => {
    if (!activeLinkIds || activeLinkIds.length === 0) return null;
    const midIdx = Math.floor(activeLinkIds.length / 2);
    return activeLinkIds[midIdx];
  }, [activeLinkIds]);

  const isBottleneckNode = (nodeId) => {
    if (!bottleneckLinkId || !isCongestedIn15M) return false;
    const bLink = LINKS.find(l => l.id === bottleneckLinkId);
    return bLink ? (bLink.source === nodeId || bLink.target === nodeId) : false;
  };

  return (
    <div className="glass-panel p-6 rounded-2xl border border-slate-800 space-y-4 font-mono text-xs text-slate-100 shadow-2xl relative">
      
      {/* Topology Header */}
      <div className="flex flex-wrap items-center justify-between border-b border-slate-800 pb-3 gap-3">
        <div className="flex items-center space-x-3">
          <div className="p-2 rounded-xl bg-slate-950 border border-slate-800">
            <Server className="w-5 h-5 text-cyan-400" />
          </div>
          <div>
            <h2 className="text-sm font-bold text-slate-100 uppercase tracking-wider flex items-center gap-2">
              <span>{topo.isIsp ? 'ISP Backbone' : 'Enterprise Network Topology'} · {topo.nodes.filter(n => !['external', 'ixp'].includes(n.group)).length} routers · {topo.hosts.length} hosts{topo.isIsp ? ' · 4 external AS · IXP' : ''} (live IS-IS{topo.isIsp ? ' + BGP' : ''})</span>
              {isLive && (
                <span className="px-2 py-0.5 rounded text-[9px] font-bold bg-emerald-950 text-emerald-300 border border-emerald-700 animate-pulse">
                  FLOW ACTIVE
                </span>
              )}
            </h2>
            <div className="text-[10px] text-slate-400">
              Flow: <strong className="text-emerald-400">{activeSrc}</strong> → <strong className="text-purple-400">{activeDst}</strong> | Primary: <span className="text-cyan-300">{activePathNodes.join(' → ')}</span>
            </div>
          </div>
        </div>

        <div className="flex items-center space-x-3">
          {isLive ? (
            <div className="flex items-center space-x-2 bg-slate-950 px-3 py-1.5 rounded-xl border border-slate-800">
              <span className="text-slate-400">Stage:</span>
              <span className="text-amber-400 font-bold">{telemetry.currentStage || 1}/{telemetry.totalStages || 8} ({telemetry.rateMbps || 0}M)</span>
              <span className="text-slate-500">|</span>
              <span className="text-slate-400">Util:</span>
              <span className="text-emerald-400 font-bold">{currentUtil.toFixed(1)}%</span>
              <span className="text-slate-500">|</span>
              <span className="text-slate-400">Forecast:</span>
              <span className={`px-2 py-0.5 rounded font-bold uppercase ${
                prediction === 'HIGH' 
                  ? 'bg-rose-950 text-rose-300 border border-rose-700 animate-pulse' 
                  : prediction === 'MEDIUM'
                  ? 'bg-amber-950 text-amber-300 border border-amber-700'
                  : 'bg-emerald-950 text-emerald-300 border border-emerald-700'
              }`}>
                {prediction} CONGESTION
              </span>
            </div>
          ) : (
            <div className="flex items-center space-x-2 bg-slate-950 px-3 py-1.5 rounded-xl border border-slate-800 text-slate-400 text-[10.5px]">
              <span className="w-2 h-2 rounded-full bg-slate-500" />
              <span>STANDBY • Configured: <strong className="text-cyan-300">{activeSrc} → {activeDst}</strong></span>
            </div>
          )}
        </div>
      </div>

      {intentDeps.length > 0 && (
        <div className="p-3 bg-indigo-950/40 rounded-xl border border-indigo-500/40 text-indigo-100 text-xs space-y-1">
          {intentDeps.map(d => (
            <div key={d.intent_id} className="flex flex-wrap items-center gap-2">
              <span className="px-2 py-0.5 rounded text-[9.5px] font-bold bg-indigo-900/80 border border-indigo-500">INTENT POLICY</span>
              <strong>{d.path.join(' → ')}</strong>
              <span className="text-indigo-300">{d.src.join(', ')} → {d.dst.join(', ')} · table {d.table}</span>
              <span className={`px-2 py-0.5 rounded text-[9.5px] font-bold border ${d.status === 'SATISFIED' ? 'text-emerald-300 border-emerald-600' : d.status === 'AT_RISK' ? 'text-amber-300 border-amber-600' : d.status === 'VIOLATED' ? 'text-rose-300 border-rose-600' : 'text-slate-300 border-slate-600'}`}>
                {d.status || 'ASSURING'}
              </span>
              <span className="text-[10px] text-slate-400">
                {d.mechanism === 'sr-mpls'
                  ? `SR-MPLS · headend ${(d.sr_policies || []).filter(p => p.direction === 'forward').map(p => `${p.headend} pushes [${(p.pushed || []).join(', ') || 'implicit-null'}] → ${p.egress} (color ${p.color})`).join('; ')}`
                  : dataplane?.mpls_kernel === false ? 'policy routing on every hop (kernel without MPLS forwarding)' : 'policy routing on every hop'}
              </span>
            </div>
          ))}
        </div>
      )}

      {/* Alternate Detour Banner if Early Warning is Active */}
      {(isCongestedIn15M || telemetry.earlyWarningActive) && alternatePathNodes.length > 0 && (
        <div className="p-3 bg-purple-950/40 rounded-xl border border-purple-500/40 flex items-center justify-between text-purple-200 text-xs">
          <div className="flex items-center space-x-2">
            <Zap className="w-4 h-4 text-purple-400 animate-pulse" />
            <span>
              <strong>⚡ Early Warning Active ({prediction} Congestion Forecast):</strong> Proactive Alternate Detour: <strong className="text-purple-300">{alternatePathNodes.join(' → ')}</strong>
            </span>
          </div>
          <span className="px-2 py-0.5 bg-purple-900/80 rounded text-[9.5px] font-bold border border-purple-500">
            SR-TE PREPARED
          </span>
        </div>
      )}

      {/* Enterprise topology map (live IS-IS + telemetry) */}
      <EnterpriseMap
        apiBase="/api"
        activePath={activePathNodes}
        altPath={alternatePathNodes}
        showAlt={!!(isCongestedIn15M || telemetry.earlyWarningActive)}
        source={activeSrc}
        destination={activeDst}
        isLive={!!isLive}
        throughputMbps={isLive ? (telemetry.features.throughput_mbps || 0) : 0}
        utilizationPct={currentUtil}
        prediction={prediction}
        bottleneckLinkId={bottleneckLinkId}
        congested={!!isCongestedIn15M}
        onNodeClick={(id) => setInspectionSelection({ type: 'NODE', id })}
        onLinkClick={(l) => setInspectionSelection({ type: 'LINK', id: l.id, source: l.source, target: l.target })}
        onHostClick={() => {}}
      />

      {/* Render Inspection Drawer */}
      <InspectionDrawer
        selection={inspectionSelection}
        onClose={() => setInspectionSelection(null)}
        telemetryState={telemetry}
      />

    </div>
  );
}
