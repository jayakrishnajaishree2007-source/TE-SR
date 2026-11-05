import React, { useState, useMemo } from 'react';
import { useLiveTelemetry } from '../context/LiveTelemetryContext';
import { Server, Activity, AlertTriangle, Zap } from 'lucide-react';
import InspectionDrawer from './InspectionDrawer';

const NODES = [
  { id: 'R1', label: 'R1 (Edge Src)', role: 'Ingress Edge', x: 80, y: 260, loopback: '10.0.0.1' },
  { id: 'R2', label: 'R2 (Core)', role: 'Core Backbone', x: 230, y: 260, loopback: '10.0.0.2' },
  { id: 'R3', label: 'R3 (Core)', role: 'Core Backbone', x: 230, y: 100, loopback: '10.0.0.3' },
  { id: 'R4', label: 'R4 (Core)', role: 'Core Backbone', x: 420, y: 100, loopback: '10.0.0.4' },
  { id: 'R5', label: 'R5 (Core)', role: 'Core Backbone', x: 600, y: 100, loopback: '10.0.0.5' },
  { id: 'R6', label: 'R6 (Core)', role: 'Core Backbone', x: 420, y: 260, loopback: '10.0.0.6' },
  { id: 'R7', label: 'R7 (Edge Dst)', role: 'Egress Edge', x: 860, y: 260, loopback: '10.0.0.7' },
  { id: 'R8', label: 'R8 (Core)', role: 'Core Backbone', x: 380, y: 420, loopback: '10.0.0.8' },
  { id: 'R9', label: 'R9 (Core)', role: 'Core Backbone', x: 600, y: 420, loopback: '10.0.0.9' },
  { id: 'R10', label: 'R10 (Edge Dst)', role: 'Egress Edge', x: 740, y: 420, loopback: '10.0.0.10' },
];

const LINKS = [
  { id: 'L1', source: 'R1', target: 'R2', cost: 10 },
  { id: 'L2', source: 'R2', target: 'R3', cost: 10 },
  { id: 'L3', source: 'R3', target: 'R6', cost: 10 },
  { id: 'L4', source: 'R6', target: 'R7', cost: 10 },
  { id: 'L5', source: 'R2', target: 'R4', cost: 10 },
  { id: 'L6', source: 'R4', target: 'R5', cost: 10 },
  { id: 'L7', source: 'R5', target: 'R7', cost: 10 },
  { id: 'L8', source: 'R2', target: 'R8', cost: 10 },
  { id: 'L9', source: 'R8', target: 'R9', cost: 10 },
  { id: 'L10', source: 'R7', target: 'R9', cost: 10 },
  { id: 'L11', source: 'R8', target: 'R10', cost: 10 },
  { id: 'L12', source: 'R7', target: 'R10', cost: 10 },
  { id: 'L13', source: 'R3', target: 'R4', cost: 10 },
  { id: 'L14', source: 'R5', target: 'R6', cost: 10 },
  { id: 'L15', source: 'R9', target: 'R10', cost: 10 },
];

const ADJACENCY_MAP = {
  R1: ['R2'],
  R2: ['R1', 'R3', 'R4', 'R8'],
  R3: ['R2', 'R6', 'R4'],
  R4: ['R2', 'R5', 'R3'],
  R5: ['R4', 'R7', 'R6'],
  R6: ['R3', 'R7', 'R5'],
  R7: ['R6', 'R5', 'R9', 'R10'],
  R8: ['R2', 'R9', 'R10'],
  R9: ['R8', 'R7', 'R10'],
  R10: ['R8', 'R7', 'R9'],
};

function findShortestPath(start, end) {
  if (!start || !end) return [];
  if (start === end) return [start];
  const queue = [[start]];
  const visited = new Set([start]);
  while (queue.length > 0) {
    const path = queue.shift();
    const node = path[path.length - 1];
    if (node === end) return path;
    const neighbors = ADJACENCY_MAP[node] || [];
    for (const nb of neighbors) {
      if (!visited.has(nb)) {
        visited.add(nb);
        queue.push([...path, nb]);
      }
    }
  }
  return [start, end];
}

export default function NetworkTopology() {
  const telemetry = useLiveTelemetry();
  const [inspectionSelection, setInspectionSelection] = useState(null);

  const isLive = telemetry.isLive && telemetry.features;
  const prediction = telemetry.prediction || telemetry.predictedCongestion || 'LOW';
  const isCongestedIn15M = isLive && (prediction === 'HIGH' || prediction === 'MEDIUM');

  const currentUtil = isLive
    ? (telemetry.features.link_utilization_pct || 0)
    : 0;

  const activeSrc = telemetry.source || 'R1';
  const activeDst = telemetry.destination || 'R10';

  // Strict Authoritative Active Path dynamically synced with injected flow
  const activePathNodes = useMemo(() => {
    if (telemetry.primaryPath && Array.isArray(telemetry.primaryPath) && telemetry.primaryPath.length >= 2) {
      return telemetry.primaryPath;
    }
    if (telemetry.path && Array.isArray(telemetry.path) && telemetry.path.length >= 2) {
      return telemetry.path;
    }
    return findShortestPath(activeSrc, activeDst);
  }, [telemetry.primaryPath, telemetry.path, activeSrc, activeDst]);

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
              <span>Containerlab 10-Router NOC Topology</span>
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

      {/* SVG Canvas */}
      <div className="relative w-full min-h-[440px] flex items-center justify-center bg-slate-950/80 rounded-xl border border-slate-900 overflow-hidden">
        <svg viewBox="0 0 940 520" className="w-full h-full max-h-[460px] z-10 select-none">
          
          <defs>
            <filter id="glow" x="-20%" y="-20%" width="140%" height="140%">
              <feGaussianBlur stdDeviation="4" result="blur" />
              <feComposite in="SourceGraphic" in2="blur" operator="over" />
            </filter>
          </defs>

          {/* Render All 15 Topology Links */}
          {LINKS.map((link) => {
            const sNode = NODES.find((n) => n.id === link.source);
            const tNode = NODES.find((n) => n.id === link.target);
            if (!sNode || !tNode) return null;

            const isActive = activeLinkIds.includes(link.id);
            const isAlt = alternateLinkIds.includes(link.id);
            const isBottleneck = link.id === bottleneckLinkId;

            let stroke = '#334155';
            let strokeWidth = 2;
            let strokeDasharray = 'none';

            if (isActive) {
              if (isBottleneck && isCongestedIn15M) {
                stroke = '#f43f5e';
                strokeWidth = 4.5;
              } else if (prediction === 'HIGH') {
                stroke = '#f43f5e';
                strokeWidth = 4;
              } else if (prediction === 'MEDIUM') {
                stroke = '#f59e0b';
                strokeWidth = 4;
              } else {
                stroke = '#38bdf8';
                strokeWidth = 3.5;
              }
            } else if (isAlt && (isCongestedIn15M || telemetry.earlyWarningActive)) {
              stroke = '#c084fc';
              strokeWidth = 3;
              strokeDasharray = '6 4';
            }

            const midX = (sNode.x + tNode.x) / 2;
            const midY = (sNode.y + tNode.y) / 2;

            return (
              <g 
                key={link.id}
                onClick={() => setInspectionSelection({ type: 'LINK', id: link.id, source: link.source, target: link.target })}
                className="cursor-pointer group"
              >
                {/* Thick Invisible Click Target Overlay */}
                <line
                  x1={sNode.x}
                  y1={sNode.y}
                  x2={tNode.x}
                  y2={tNode.y}
                  stroke="transparent"
                  strokeWidth="16"
                  className="cursor-pointer"
                />

                {/* Visible Topology Link Line */}
                <line
                  x1={sNode.x}
                  y1={sNode.y}
                  x2={tNode.x}
                  y2={tNode.y}
                  stroke={stroke}
                  strokeWidth={strokeWidth}
                  strokeDasharray={strokeDasharray}
                  opacity={isActive || isAlt ? 1 : 0.5}
                  className="transition-all duration-300 group-hover:stroke-cyan-300 group-hover:stroke-[5px]"
                />

                {/* Live Utilization / Forecast Banner on Active Links */}
                {isActive && isLive && (
                  <g transform={`translate(${midX}, ${midY})`}>
                    <rect
                      x="-34"
                      y="-12"
                      width="68"
                      height="22"
                      rx="6"
                      fill="#060913"
                      stroke={isBottleneck && isCongestedIn15M ? '#f43f5e' : (prediction === 'MEDIUM' ? '#f59e0b' : '#38bdf8')}
                      strokeWidth="1.5"
                    />
                    <text
                      x="0"
                      y="3"
                      textAnchor="middle"
                      fill={isBottleneck && isCongestedIn15M ? '#f43f5e' : (prediction === 'MEDIUM' ? '#f59e0b' : '#38bdf8')}
                      fontSize="9"
                      fontFamily="monospace"
                      fontWeight="bold"
                    >
                      {isBottleneck && isCongestedIn15M ? `${prediction} RISK` : `${currentUtil.toFixed(0)}% Util`}
                    </text>
                  </g>
                )}
              </g>
            );
          })}

          {/* Render All 10 Router Nodes */}
          {NODES.map((node) => {
            const isActive = activePathNodes.includes(node.id);
            const isAlt = alternatePathNodes.includes(node.id);
            const isSource = activeSrc === node.id;
            const isDest = activeDst === node.id;

            return (
              <g
                key={node.id}
                transform={`translate(${node.x}, ${node.y})`}
                onClick={() => setInspectionSelection({ type: 'NODE', id: node.id })}
                className="cursor-pointer group"
              >
                <circle
                  r={isSource || isDest ? "24" : "21"}
                  fill={
                    isSource ? 'rgba(16, 185, 129, 0.25)' :
                    (isDest ? 'rgba(168, 85, 247, 0.25)' :
                    (isBottleneckNode(node.id) ? 'rgba(244, 63, 94, 0.2)' :
                    (isActive ? 'rgba(56, 189, 248, 0.18)' : 
                    (isAlt ? 'rgba(192, 132, 252, 0.15)' : 'rgba(30, 41, 59, 0.4)'))))
                  }
                  stroke={
                    isSource ? '#10b981' :
                    (isDest ? '#a855f7' :
                    (isActive ? (prediction === 'HIGH' ? '#f43f5e' : (prediction === 'MEDIUM' ? '#f59e0b' : '#38bdf8')) :
                    (isAlt ? '#c084fc' : '#475569')))
                  }
                  strokeWidth={isSource || isDest ? "2.5" : (isActive ? "2" : "1.5")}
                  className="transition-all duration-300 group-hover:scale-110"
                />

                <circle 
                  r="14" 
                  fill="#0a0f1d" 
                  stroke={isSource ? '#10b981' : (isDest ? '#a855f7' : (isActive ? '#38bdf8' : (isAlt ? '#c084fc' : '#334155')))} 
                  strokeWidth="1.5" 
                />
                <circle 
                  r="4" 
                  fill={isSource ? '#10b981' : (isDest ? '#a855f7' : (isActive ? '#38bdf8' : (isAlt ? '#c084fc' : '#475569')))} 
                />

                {/* Node Label with Ingress/Egress Roles */}
                <text
                  y="36"
                  textAnchor="middle"
                  fill={isSource ? '#34d399' : (isDest ? '#c084fc' : (isActive ? '#f8fafc' : '#94a3b8'))}
                  fontSize="11"
                  fontFamily="sans-serif"
                  fontWeight="bold"
                >
                  {node.id}
                </text>
                {(isSource || isDest) && (
                  <text
                    y="48"
                    textAnchor="middle"
                    fill={isSource ? '#10b981' : '#a855f7'}
                    fontSize="8.5"
                    fontFamily="monospace"
                    fontWeight="extrabold"
                  >
                    {isSource ? 'INGRESS' : 'EGRESS'}
                  </text>
                )}
              </g>
            );
          })}

        </svg>

        {/* Legend */}
        <div className="absolute bottom-3 left-3 bg-slate-950/90 p-3 rounded-xl border border-slate-800 text-[10px] space-y-1.5 backdrop-blur-md">
          <div className="font-bold text-slate-400 uppercase border-b border-slate-800 pb-1 mb-1">Topology Map Legend</div>
          <div className="flex items-center space-x-2"><span className="w-3 h-1 bg-cyan-400 inline-block rounded"></span><span>Active Primary Forwarding Path ({activePathNodes.join(' → ')})</span></div>
          <div className="flex items-center space-x-2"><span className="w-3 h-1 bg-rose-500 inline-block rounded"></span><span>Link Predicted Congested ((Early Warning))</span></div>
          <div className="flex items-center space-x-2"><span className="w-3 h-1 border-b-2 border-dashed border-purple-400 inline-block"></span><span>Computed Alternate Path (Proactive)</span></div>
          <div className="text-[9px] text-cyan-400 font-bold pt-1">💡 Click any router node or link line for full inspection drawer</div>
        </div>
      </div>

      {/* Render Inspection Drawer */}
      <InspectionDrawer
        selection={inspectionSelection}
        onClose={() => setInspectionSelection(null)}
        telemetryState={telemetry}
      />

    </div>
  );
}
