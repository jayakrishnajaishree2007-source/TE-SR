import React, { useState, useMemo, useEffect } from 'react';
import { useLiveTelemetry } from '../context/LiveTelemetryContext';
import { Server, Zap, Eye, Layers, Tag, Focus, ChevronRight, Info } from 'lucide-react';
import InspectionDrawer from './InspectionDrawer';
import EnterpriseMap from './EnterpriseMap';
import IspBackboneMap from './IspBackboneMap';
import { useLabTopology } from '../data/labTopology';

export default function NetworkTopology() {
  const telemetry = useLiveTelemetry();
  const topo = useLabTopology();
  const LINKS = topo.links;
  const findShortestPath = topo.shortestPath;
  const [defaultFlow, setDefaultFlow] = useState(null);
  const [inspectionSelection, setInspectionSelection] = useState(null);
  const [intentDeps, setIntentDeps] = useState([]);
  const [selectedIntentId, setSelectedIntentId] = useState(null);
  const [dataplane, setDataplane] = useState(null);

  // Interactive canvas overlay toggles
  const [showZones, setShowZones] = useState(true);
  const [showMetrics, setShowMetrics] = useState(true);
  const [focusPath, setFocusPath] = useState(false);

  useEffect(() => {
    fetch('/api/sr-policy/status').then(r => (r.ok ? r.json() : null))
      .then(d => d && setDefaultFlow([d.source, d.destination])).catch(() => {});
  }, []);

  useEffect(() => {
    let alive = true;
    const load = async () => {
      try {
        const r = await fetch('/api/workflow/deployments');
        if (r.ok && alive) {
          const data = await r.json();
          setIntentDeps(data.deployments || []);
          setDataplane(data.dataplane || null);
        }
      } catch (e) { /* workflow API not available */ }
    };
    load();
    const id = setInterval(load, 5000);
    return () => { alive = false; clearInterval(id); };
  }, []);

  const intentDep = useMemo(() => {
    if (!intentDeps.length) return null;
    if (selectedIntentId) {
      const match = intentDeps.find(d => d.intent_id === selectedIntentId);
      if (match) return match;
    }
    return intentDeps[intentDeps.length - 1];
  }, [intentDeps, selectedIntentId]);

  const isLive = telemetry.isLive && telemetry.features;
  const prediction = telemetry.prediction || telemetry.predictedCongestion || 'LOW';
  const isCongestedIn15M = isLive && (prediction === 'HIGH' || prediction === 'MEDIUM');
  const currentUtil = isLive ? (telemetry.features.link_utilization_pct || 0) : 0;

  // A deployed intent policy takes the highlight when no traffic job is running.
  const showIntent = !!intentDep && !isLive;
  const activeSrc = showIntent ? intentDep.path[0] : (telemetry.source || defaultFlow?.[0] || topo.endpoints[0]);
  const activeDst = showIntent ? intentDep.path[intentDep.path.length - 1] : (telemetry.destination || defaultFlow?.[1] || topo.endpoints[1]);

  // only animate something real: a deployed intent or a running traffic job, never a placeholder path
  const hasFlow = showIntent || !!isLive;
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
  }, [activePathNodes, LINKS]);

  const bottleneckLinkId = useMemo(() => {
    if (!activeLinkIds || activeLinkIds.length === 0) return null;
    return activeLinkIds[Math.floor(activeLinkIds.length / 2)];
  }, [activeLinkIds]);

  const routerCount = topo.nodes.filter(n => !['external', 'ixp'].includes(n.group)).length;

  return (
    <div className="glass-panel p-5 rounded-2xl space-y-4 font-mono text-xs text-slate-100 relative">

      {/* Topology Header & Live Status */}
      <div className="flex flex-wrap items-center justify-between border-b border-slate-800/80 pb-3.5 gap-3">
        <div className="flex items-center space-x-3">
          <div className="p-2.5 rounded-xl bg-cyan-500/10 border border-cyan-500/25 shadow-inner">
            <Server className="w-5 h-5 text-cyan-400" />
          </div>
          <div>
            <h2 className="text-sm font-bold text-slate-100 uppercase tracking-wider flex items-center gap-2 font-['Outfit',sans-serif]">
              <span>
                {topo.isIsp ? 'ISP Backbone' : 'Enterprise Network Topology'} · {routerCount} routers · {topo.hosts.length} hosts
                {topo.isIsp ? ' · 4 ext AS · IXP' : ''}
              </span>
              {isLive && (
                <span className="px-2 py-0.5 rounded-md text-[9.5px] font-bold bg-emerald-500/15 text-emerald-300 border border-emerald-500/40 animate-pulse">
                  FLOW ACTIVE
                </span>
              )}
              {showIntent && (
                <span className="px-2 py-0.5 rounded-md text-[9.5px] font-bold bg-indigo-500/15 text-indigo-300 border border-indigo-500/40">
                  INTENT OVERLAY
                </span>
              )}
            </h2>
            <div className="text-[11px] text-slate-400 mt-0.5">
              Flow: <strong className="text-emerald-400">{activeSrc}</strong> → <strong className="text-purple-400">{activeDst}</strong>
              <span className="text-slate-600 mx-1.5">|</span>
              <span className="text-slate-400">Hops:</span> <span className="text-cyan-300">{activePathNodes.length}</span>
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {/* View Filter Controls */}
          <div className="flex items-center bg-slate-950/80 p-1 rounded-xl border border-slate-800/90 gap-1">
            <button
              onClick={() => setShowZones(z => !z)}
              className={`px-2.5 py-1 rounded-lg text-[10.5px] flex items-center gap-1.5 transition-all duration-200 ${
                showZones ? 'bg-slate-800 text-cyan-300 border border-cyan-500/30' : 'text-slate-400 hover:text-slate-200 border border-transparent'
              }`}
              title="Toggle domain/POP zone boundaries"
            >
              <Layers className="w-3 h-3" />
              Zones
            </button>
            <button
              onClick={() => setShowMetrics(m => !m)}
              className={`px-2.5 py-1 rounded-lg text-[10.5px] flex items-center gap-1.5 transition-all duration-200 ${
                showMetrics ? 'bg-slate-800 text-cyan-300 border border-cyan-500/30' : 'text-slate-400 hover:text-slate-200 border border-transparent'
              }`}
              title="Toggle all IS-IS link metric pills"
            >
              <Tag className="w-3 h-3" />
              Metrics
            </button>
            <button
              onClick={() => setFocusPath(f => !f)}
              className={`px-2.5 py-1 rounded-lg text-[10.5px] flex items-center gap-1.5 transition-all duration-200 ${
                focusPath ? 'bg-indigo-500/20 text-indigo-300 border border-indigo-500/40' : 'text-slate-400 hover:text-slate-200 border border-transparent'
              }`}
              title="Dim non-path links and nodes to highlight active path"
            >
              <Focus className="w-3 h-3" />
              Focus Path
            </button>
          </div>

          {isLive ? (
            <div className="flex items-center space-x-2 bg-slate-950/90 px-3 py-1.5 rounded-xl border border-slate-800">
              <span className="text-slate-400">Stage:</span>
              <span className="text-amber-400 font-bold">{telemetry.currentStage || 1}/{telemetry.totalStages || 8} ({telemetry.rateMbps || 0}M)</span>
              <span className="text-slate-600">|</span>
              <span className="text-slate-400">Util:</span>
              <span className="text-emerald-400 font-bold">{currentUtil.toFixed(1)}%</span>
              <span className="text-slate-600">|</span>
              <span className={`px-2 py-0.5 rounded font-bold uppercase text-[10px] ${
                prediction === 'HIGH'
                  ? 'bg-rose-950 text-rose-300 border border-rose-700 animate-pulse'
                  : prediction === 'MEDIUM'
                  ? 'bg-amber-950 text-amber-300 border border-amber-700'
                  : 'bg-emerald-950 text-emerald-300 border border-emerald-700'
              }`}>
                {prediction}
              </span>
            </div>
          ) : (
            <div className="flex items-center space-x-2 bg-slate-950/90 px-3 py-1.5 rounded-xl border border-slate-800 text-slate-400 text-[10.5px]">
              <span className="w-2 h-2 rounded-full bg-emerald-400/70" />
              <span>STANDBY · <strong className="text-cyan-300">{activeSrc} → {activeDst}</strong></span>
            </div>
          )}
        </div>
      </div>

      {/* Hop-by-hop Active Path & SID Breadcrumb */}
      {activePathNodes.length > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 rounded-xl bg-slate-950/60 border border-slate-800/80">
          <div className="flex flex-wrap items-center gap-1">
            <span className="text-[10px] uppercase tracking-wider text-slate-500 font-semibold mr-1.5 flex items-center gap-1">
              <Eye className="w-3 h-3 text-cyan-400" />
              Active Path
            </span>
            {activePathNodes.map((hop, idx) => {
              const nodeMeta = topo.nodeById?.[hop];
              const isEndpoint = idx === 0 || idx === activePathNodes.length - 1;
              return (
                <React.Fragment key={`${hop}-${idx}`}>
                  {idx > 0 && <ChevronRight className="w-3 h-3 text-slate-600" />}
                  <button
                    onClick={() => setInspectionSelection({ type: 'NODE', id: hop })}
                    className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md border text-[10.5px] transition-all duration-200 hover:-translate-y-0.5 ${
                      idx === 0
                        ? 'bg-emerald-500/10 border-emerald-500/35 text-emerald-300'
                        : idx === activePathNodes.length - 1
                        ? 'bg-purple-500/10 border-purple-500/35 text-purple-300'
                        : 'bg-cyan-500/10 border-cyan-500/25 text-cyan-200 hover:border-cyan-400/50'
                    }`}
                    title={`Inspect ${hop}${nodeMeta?.sid ? ` (SID ${nodeMeta.sid})` : ''}`}
                  >
                    <span className="font-bold">{hop}</span>
                    {nodeMeta?.sid && !isEndpoint && (
                      <span className="text-[9px] text-slate-400 font-normal">:{nodeMeta.sid}</span>
                    )}
                  </button>
                </React.Fragment>
              );
            })}
          </div>
          <span className="text-[10px] text-slate-500 flex items-center gap-1 font-sans">
            <Info className="w-3 h-3" />
            Click any router, hop, or link to inspect telemetry
          </span>
        </div>
      )}

      {/* Live Deployed Intent Policies */}
      {intentDeps.length > 0 && (
        <div className="p-3 bg-indigo-950/35 rounded-xl border border-indigo-500/35 text-indigo-100 text-xs space-y-2">
          {intentDeps.map(d => {
            const isSelected = intentDep?.intent_id === d.intent_id;
            return (
              <button
                key={d.intent_id}
                onClick={() => setSelectedIntentId(d.intent_id)}
                className={`w-full text-left flex flex-wrap items-center gap-2 px-2.5 py-1.5 rounded-lg border transition-all duration-200 ${
                  isSelected
                    ? 'bg-indigo-500/15 border-indigo-400/50'
                    : 'bg-slate-950/40 border-transparent hover:border-indigo-500/30'
                }`}
              >
                <span className="px-2 py-0.5 rounded text-[9.5px] font-bold bg-indigo-900/80 border border-indigo-500/70">
                  INTENT POLICY
                </span>
                <strong className="text-slate-100">{d.path.join(' → ')}</strong>
                <span className="text-indigo-300">{d.src.join(', ')} → {d.dst.join(', ')} · table {d.table}</span>
                <span className={`px-2 py-0.5 rounded text-[9.5px] font-bold border ${
                  d.status === 'SATISFIED'
                    ? 'text-emerald-300 border-emerald-600/70 bg-emerald-500/10'
                    : d.status === 'AT_RISK'
                    ? 'text-amber-300 border-amber-600/70 bg-amber-500/10'
                    : d.status === 'VIOLATED'
                    ? 'text-rose-300 border-rose-600/70 bg-rose-500/10'
                    : 'text-slate-300 border-slate-600'
                }`}>
                  {d.status || 'ASSURING'}
                </span>
                <span className="text-[10px] text-slate-400 ml-auto">
                  {d.mechanism === 'sr-mpls'
                    ? `SR-MPLS · ${(d.sr_policies || []).filter(p => p.direction === 'forward').map(p => `${p.headend} pushes [${(p.pushed || []).join(', ') || 'implicit-null'}] → ${p.egress}`).join('; ')}`
                    : dataplane?.mpls_kernel === false ? 'policy routing (no MPLS kernel)' : 'policy routing on every hop'}
                </span>
              </button>
            );
          })}
        </div>
      )}

      {/* Alternate Detour Banner if Early Warning is Active */}
      {(isCongestedIn15M || telemetry.earlyWarningActive) && alternatePathNodes.length > 0 && (
        <div className="p-3 bg-purple-950/40 rounded-xl border border-purple-500/40 flex flex-wrap items-center justify-between gap-2 text-purple-200 text-xs">
          <div className="flex items-center space-x-2">
            <Zap className="w-4 h-4 text-purple-400 animate-pulse" />
            <span>
              <strong>Early Warning Active ({prediction} Congestion Forecast):</strong> Proactive Alternate Detour:{' '}
              <strong className="text-purple-300">{alternatePathNodes.join(' → ')}</strong>
            </span>
          </div>
          <span className="px-2 py-0.5 bg-purple-900/80 rounded text-[9.5px] font-bold border border-purple-500">
            SR-TE PREPARED
          </span>
        </div>
      )}

      {/* Topology Map Canvas */}
      {topo.isIsp ? (
      <IspBackboneMap
        apiBase="/api"
        activePath={hasFlow ? activePathNodes : []}
        altPath={hasFlow ? alternatePathNodes : []}
        showAlt={!!(isCongestedIn15M || telemetry.earlyWarningActive)}
        source={activeSrc}
        destination={activeDst}
        isLive={!!isLive}
        throughputMbps={isLive ? (telemetry.features.throughput_mbps || 0) : 0}
        prediction={prediction}
        dataplaneMode={dataplane?.mode}
        showZones={showZones}
        showMetrics={showMetrics}
        focusPath={focusPath}
        onNodeClick={(id) => setInspectionSelection({ type: 'NODE', id })}
        onLinkClick={(l) => setInspectionSelection({ type: 'LINK', id: l.id, source: l.source, target: l.target })}
      />
      ) : (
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
        showZones={showZones}
        showMetrics={showMetrics}
        focusPath={focusPath}
        onNodeClick={(id) => setInspectionSelection({ type: 'NODE', id })}
        onLinkClick={(l) => setInspectionSelection({ type: 'LINK', id: l.id, source: l.source, target: l.target })}
        onHostClick={() => {}}
      />
      )}

      {/* Inspection Drawer */}
      <InspectionDrawer
        selection={inspectionSelection}
        onClose={() => setInspectionSelection(null)}
        telemetryState={telemetry}
      />
    </div>
  );
}
