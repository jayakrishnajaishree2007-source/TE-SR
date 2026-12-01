import React, { useMemo, useState } from 'react';
import { ROUTER_NODES, HOST_NODES, TOPOLOGY_LINKS, GROUP_COLOR, isWanLink, getLinkIdsForPath, ADJACENCY_MAP } from '../data/topologyData';
import InspectionDrawer from './InspectionDrawer';
import EnterpriseMap from './EnterpriseMap';

export default function TopologyCanvas({
  source = '',
  setSource,
  destination = '',
  setDestination,
  nodePath = [],
  pathMode = 'AUTO',
  setPathMode,
  onNodeClick,
  onClearSelection,
  isRunning = false,
  telemetryState
}) {
  const [inspectionSelection, setInspectionSelection] = useState(null);

  const isLive = telemetryState?.isLive;
  const prediction = telemetryState?.prediction || 'LOW';

  // Strict Authoritative Effective Path from nodePath
  const effectivePath = useMemo(() => {
    if (Array.isArray(nodePath) && nodePath.length >= 2) {
      return nodePath;
    }
    if (isLive && telemetryState?.path && Array.isArray(telemetryState.path) && telemetryState.path.length >= 2) {
      return telemetryState.path;
    }
    return [];
  }, [nodePath, isLive, telemetryState?.path]);

  // Strict Link IDs for the effective path ONLY
  const linkPathIds = useMemo(() => {
    if (!effectivePath || effectivePath.length < 2) return [];
    return getLinkIdsForPath(effectivePath);
  }, [effectivePath]);

  // Valid next adjacent nodes for manual path building
  const validNextNodes = useMemo(() => {
    if (!effectivePath || effectivePath.length === 0) return [];
    const lastNode = effectivePath[effectivePath.length - 1];
    return ADJACENCY_MAP[lastNode] || [];
  }, [effectivePath]);

  // Calculate coordinates along selected path for traffic animation dots
  const activeParticles = useMemo(() => {
    if (!isRunning || !effectivePath || effectivePath.length < 2) return [];

    const particles = [];
    for (let i = 0; i < effectivePath.length - 1; i++) {
      const u = ROUTER_NODES.find(n => n.id === effectivePath[i]);
      const v = ROUTER_NODES.find(n => n.id === effectivePath[i + 1]);
      if (u && v) {
        particles.push({
          sx: u.x,
          sy: u.y,
          tx: v.x,
          ty: v.y,
        });
      }
    }
    return particles;
  }, [isRunning, effectivePath]);

  const handleNodeClickInternal = (nodeId) => {
    if (isRunning) return;
    if (onNodeClick) {
      onNodeClick(nodeId);
    }
  };

  return (
    <div className="glass-panel p-6 rounded-2xl border border-slate-800 space-y-4 relative overflow-hidden font-mono shadow-2xl">
      
      {/* Top Header of Topology Canvas */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-3">
        <div className="space-y-0.5">
          <h3 className="text-sm font-bold text-slate-100 uppercase tracking-wider flex items-center space-x-2">
            <span>Enterprise Network · 10 Routers + 7 Hosts · Flow Injection Canvas</span>
            {isRunning && (
              <span className="px-2 py-0.5 rounded text-[9.5px] font-bold bg-emerald-950 text-emerald-300 border border-emerald-800 animate-pulse">
                TRAFFIC LIVE
              </span>
            )}
          </h3>
          <p className="text-[11px] text-slate-400 font-sans">
            Interactive network topology. Selected Flow: <strong className="text-emerald-400">{source || 'None'}</strong> → <strong className="text-purple-400">{destination || 'None'}</strong>
          </p>
        </div>

        <div className="flex items-center space-x-2">
          {source && destination && (
            <span className="text-[11px] font-bold text-cyan-300 bg-slate-950 px-2.5 py-1 rounded-lg border border-slate-800">
              {source} → {destination}
            </span>
          )}
          
          <button
            onClick={onClearSelection}
            disabled={isRunning || (!source && !destination)}
            className="px-2.5 py-1 rounded-lg bg-slate-900 hover:bg-slate-800 text-slate-300 text-[10.5px] font-bold border border-slate-800 transition disabled:opacity-40"
          >
            Clear Flow
          </button>
        </div>
      </div>

      {/* Enterprise topology map (live IS-IS + telemetry); click routers or hosts to pick endpoints */}
      <EnterpriseMap
        apiBase="http://localhost:8000"
        activePath={effectivePath}
        source={source}
        destination={destination}
        isLive={!!(isRunning && isLive)}
        throughputMbps={telemetryState?.features?.throughput_mbps || 0}
        utilizationPct={telemetryState?.features?.link_utilization_pct || 0}
        prediction={prediction}
        validNext={pathMode === 'MANUAL' ? validNextNodes : []}
        onNodeClick={handleNodeClickInternal}
        onHostClick={handleNodeClickInternal}
        onLinkClick={(l) => setInspectionSelection({ type: 'LINK', id: l.id, source: l.source, target: l.target })}
      />

      {/* (live flow badge is drawn by EnterpriseMap) */}

      {/* Render Inspection Drawer */}
      <InspectionDrawer
        selection={inspectionSelection}
        onClose={() => setInspectionSelection(null)}
        telemetryState={telemetryState}
        onSelectAsSource={(id) => {
          if (!isRunning && setSource) setSource(id);
        }}
        onSelectAsDestination={(id) => {
          if (!isRunning && setDestination) setDestination(id);
        }}
      />

    </div>
  );
}
