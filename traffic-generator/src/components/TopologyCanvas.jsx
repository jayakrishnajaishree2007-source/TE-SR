import React, { useMemo, useState } from 'react';
import { ROUTER_NODES, TOPOLOGY_LINKS, getLinkIdsForPath, ADJACENCY_MAP } from '../data/topologyData';
import InspectionDrawer from './InspectionDrawer';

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
            <span>Containerlab 10-Router Flow Injection Canvas</span>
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

      {/* SVG Topology Rendering Canvas */}
      <svg 
        viewBox="0 0 940 500" 
        className="w-full h-auto bg-[#040711] rounded-2xl border border-slate-800/80 select-none shadow-inner"
      >
        <defs>
          <filter id="glow-cyan" x="-20%" y="-20%" width="140%" height="140%">
            <feGaussianBlur stdDeviation="4" result="blur" />
            <feComposite in="SourceGraphic" in2="blur" operator="over" />
          </filter>
          <filter id="glow-rose" x="-20%" y="-20%" width="140%" height="140%">
            <feGaussianBlur stdDeviation="5" result="blur" />
            <feComposite in="SourceGraphic" in2="blur" operator="over" />
          </filter>
        </defs>

        {/* Render Physical Topology Links */}
        {TOPOLOGY_LINKS.map((link) => {
          const sNode = ROUTER_NODES.find(n => n.id === link.source);
          const tNode = ROUTER_NODES.find(n => n.id === link.target);
          if (!sNode || !tNode) return null;

          const isSelectedLink = linkPathIds.includes(link.id);
          const midX = (sNode.x + tNode.x) / 2;
          const midY = (sNode.y + tNode.y) / 2;

          let strokeColor = '#1e293b';
          let strokeWidth = 2.5;
          let glowClass = '';

          if (isSelectedLink) {
            if (isRunning && isLive) {
              if (prediction === 'HIGH') {
                strokeColor = '#f43f5e';
                strokeWidth = 5;
                glowClass = 'drop-shadow-[0_0_12px_rgba(244,63,94,0.9)]';
              } else if (prediction === 'MEDIUM') {
                strokeColor = '#f59e0b';
                strokeWidth = 5;
                glowClass = 'drop-shadow-[0_0_12px_rgba(245,158,11,0.9)]';
              } else {
                strokeColor = '#38bdf8';
                strokeWidth = 4.5;
                glowClass = 'drop-shadow-[0_0_10px_rgba(56,189,248,0.8)]';
              }
            } else {
              strokeColor = '#38bdf8';
              strokeWidth = 4;
              glowClass = 'drop-shadow-[0_0_8px_rgba(56,189,248,0.6)]';
            }
          }

          return (
            <g 
              key={link.id} 
              onClick={() => setInspectionSelection({ type: 'LINK', id: link.id, source: link.source, target: link.target })}
              className="cursor-pointer group transition-all duration-300"
            >
              {/* Invisible Click Target */}
              <line
                x1={sNode.x}
                y1={sNode.y}
                x2={tNode.x}
                y2={tNode.y}
                stroke="transparent"
                strokeWidth="16"
                className="cursor-pointer"
              />

              {/* Visible Link Line */}
              <line
                x1={sNode.x}
                y1={sNode.y}
                x2={tNode.x}
                y2={tNode.y}
                stroke={strokeColor}
                strokeWidth={strokeWidth}
                className={`transition-all duration-300 ${glowClass} group-hover:stroke-cyan-300 group-hover:stroke-[5px]`}
                opacity={isSelectedLink ? 1 : 0.5}
              />

              {/* Utilization Badge on Active Path when Live */}
              {isSelectedLink && isRunning && isLive && telemetryState?.features && (
                <g transform={`translate(${midX}, ${midY})`}>
                  <rect
                    x="-24"
                    y="-11"
                    width="48"
                    height="20"
                    rx="6"
                    fill="#0a0f1d"
                    stroke={prediction === 'HIGH' ? '#f43f5e' : '#38bdf8'}
                    strokeWidth="1"
                  />
                  <text
                    x="0"
                    y="3"
                    textAnchor="middle"
                    fill={prediction === 'HIGH' ? '#f43f5e' : '#38bdf8'}
                    fontSize="9.5"
                    fontFamily="monospace"
                    fontWeight="bold"
                  >
                    {Math.round(telemetryState.features.link_utilization_pct || 0)}%
                  </text>
                </g>
              )}
            </g>
          );
        })}

        {/* Animated Flow Packet Dots along Selected Path during Active Traffic */}
        {activeParticles.map((particle, idx) => (
          <circle
            key={idx}
            r="5"
            fill={prediction === 'HIGH' ? '#f43f5e' : (prediction === 'MEDIUM' ? '#f59e0b' : '#38bdf8')}
            filter={prediction === 'HIGH' ? 'url(#glow-rose)' : 'url(#glow-cyan)'}
          >
            <animate
              attributeName="cx"
              from={particle.sx}
              to={particle.tx}
              dur="1.0s"
              repeatCount="indefinite"
            />
            <animate
              attributeName="cy"
              from={particle.sy}
              to={particle.ty}
              dur="1.0s"
              repeatCount="indefinite"
            />
          </circle>
        ))}

        {/* Render Router Nodes */}
        {ROUTER_NODES.map((node) => {
          const isSource = source === node.id;
          const isDest = destination === node.id;
          const isInPath = effectivePath.includes(node.id);
          const isValidNext = pathMode === 'MANUAL' && validNextNodes.includes(node.id) && !isInPath;

          return (
            <g
              key={node.id}
              transform={`translate(${node.x}, ${node.y})`}
              onClick={() => handleNodeClickInternal(node.id)}
              className="cursor-pointer group"
            >
              {/* Outer Glow Ring */}
              <circle
                r={isSource || isDest ? 28 : (isInPath ? 24 : 22)}
                fill={
                  isSource 
                    ? 'rgba(16, 185, 129, 0.25)' 
                    : isDest 
                    ? 'rgba(168, 85, 247, 0.25)' 
                    : (isInPath ? 'rgba(56, 189, 248, 0.15)' : 'rgba(30, 41, 59, 0.3)')
                }
                stroke={
                  isSource 
                    ? '#10b981' 
                    : isDest 
                    ? '#a855f7' 
                    : (isValidNext ? '#38bdf8' : (isInPath ? '#38bdf8' : '#475569'))
                }
                strokeWidth={isSource || isDest ? 3 : (isValidNext ? 2 : 1.5)}
                strokeDasharray={isValidNext ? '3 3' : 'none'}
                className={`transition-all duration-300 group-hover:scale-110 ${isValidNext ? 'animate-pulse' : ''}`}
              />

              {/* Inner Router Icon Container */}
              <circle
                r="16"
                fill="#0a0f1d"
                stroke={isSource ? '#10b981' : (isDest ? '#a855f7' : (isInPath ? '#38bdf8' : '#334155'))}
                strokeWidth="2"
              />

              {/* Router Symbol */}
              <circle 
                r="9" 
                fill="none" 
                stroke={isSource ? '#10b981' : (isDest ? '#a855f7' : (isInPath ? '#38bdf8' : '#64748b'))} 
                strokeWidth="1.5" 
                strokeDasharray="3 3" 
              />
              <circle 
                r="4" 
                fill={isSource ? '#10b981' : (isDest ? '#a855f7' : (isInPath ? '#38bdf8' : '#475569'))} 
              />

              {/* Node Label */}
              <text
                y="36"
                textAnchor="middle"
                fill={isSource ? '#34d399' : (isDest ? '#c084fc' : (isInPath ? '#f8fafc' : '#94a3b8'))}
                fontSize="11"
                fontFamily="sans-serif"
                fontWeight="bold"
                className="drop-shadow-md"
              >
                {node.id}
              </text>

              {/* Source / Dest Badge */}
              {isSource && (
                <g transform="translate(0, -32)">
                  <rect x="-26" y="-9" width="52" height="16" rx="4" fill="#065f46" stroke="#10b981" strokeWidth="1" />
                  <text x="0" y="3" textAnchor="middle" fill="#34d399" fontSize="8.5" fontFamily="monospace" fontWeight="bold">SOURCE</text>
                </g>
              )}

              {isDest && (
                <g transform="translate(0, -32)">
                  <rect x="-22" y="-9" width="44" height="16" rx="4" fill="#581c87" stroke="#a855f7" strokeWidth="1" />
                  <text x="0" y="3" textAnchor="middle" fill="#c084fc" fontSize="8.5" fontFamily="monospace" fontWeight="bold">DEST</text>
                </g>
              )}
            </g>
          );
        })}
      </svg>

      {/* Live Overlay Banner when Traffic is Running */}
      {isRunning && (
        <div className="absolute top-4 left-4 glass-panel p-3.5 rounded-xl border border-cyan-500/50 text-xs font-mono z-20 shadow-2xl animate-fade-in flex items-center space-x-3">
          <span className="w-2.5 h-2.5 rounded-full bg-emerald-400 animate-pulse"></span>
          <div>
            <div className="font-bold text-cyan-300">LIVE TRAFFIC FLOW ({source} → {destination})</div>
            <div className="text-[10px] text-slate-400">
              Forwarding Path: {effectivePath.join(' → ')} | {telemetryState?.rate_mbps || 0} Mbps
            </div>
          </div>
        </div>
      )}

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
