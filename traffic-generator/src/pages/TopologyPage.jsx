import React from 'react';
import { Server, Radio, ArrowRight, RefreshCw } from 'lucide-react';
import TopologyCanvas from '../components/TopologyCanvas';
import { ROUTER_NODES, HOST_NODES, TOPOLOGY_NAME } from '../data/topologyData';

export default function TopologyPage({
  source,
  setSource,
  destination,
  setDestination,
  nodePath,
  pathMode,
  setPathMode,
  handleNodeClick,
  handleClearSelection,
  isRunning,
  telemetryState
}) {
  return (
    <div className="space-y-6 font-mono text-xs text-slate-100">
      
      {/* Header Bar */}
      <div className="glass-panel p-5 rounded-2xl border border-slate-800 flex flex-wrap items-center justify-between gap-4 shadow-xl">
        <div className="flex items-center space-x-3">
          <div className="p-2.5 rounded-xl bg-cyan-950/80 border border-cyan-800/50 text-cyan-400">
            <Server className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-sm font-bold text-slate-100 uppercase tracking-wider">
              {TOPOLOGY_NAME === 'isp' ? 'ISP Backbone' : 'Enterprise Network'} Topology Map ({ROUTER_NODES.length} routers, {HOST_NODES.length} hosts)
            </h2>
            <div className="text-[10px] text-slate-400">
              Interactive Node & Link Inspection: Click any router or trunk link for telemetry drawer
            </div>
          </div>
        </div>

        <div className="flex items-center space-x-3">
          <div className="flex bg-slate-950 p-1 rounded-xl border border-slate-800">
            <button
              onClick={() => setPathMode('AUTO')}
              disabled={isRunning}
              className={`px-3 py-1.5 text-xs font-bold rounded-lg transition ${
                pathMode === 'AUTO' ? 'bg-cyan-500 text-slate-950 font-extrabold shadow-sm' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              AUTO PATH
            </button>
            <button
              onClick={() => setPathMode('MANUAL')}
              disabled={isRunning}
              className={`px-3 py-1.5 text-xs font-bold rounded-lg transition ${
                pathMode === 'MANUAL' ? 'bg-purple-500 text-slate-950 font-extrabold shadow-sm' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              MANUAL PATH
            </button>
          </div>

          <button
            onClick={handleClearSelection}
            disabled={isRunning}
            className="px-3 py-1.5 rounded-xl font-bold bg-slate-950 hover:bg-slate-900 text-slate-400 border border-slate-800 transition flex items-center space-x-1.5 disabled:opacity-50"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            <span>Reset</span>
          </button>
        </div>
      </div>

      {/* Selected Route Banner */}
      <div className="glass-panel p-4 rounded-2xl border border-slate-800 flex items-center justify-between">
        <div className="flex items-center space-x-2">
          <span className="text-slate-400 font-bold uppercase">Source:</span>
          <span className="text-emerald-400 font-bold text-sm">{source || 'None'}</span>
          <ArrowRight className="w-4 h-4 text-slate-500 mx-2" />
          <span className="text-slate-400 font-bold uppercase">Destination:</span>
          <span className="text-purple-400 font-bold text-sm">{destination || 'None'}</span>
        </div>

        <div className="text-slate-300 font-bold text-xs truncate max-w-md">
          Path: <span className="text-cyan-300">{nodePath.length > 0 ? nodePath.join(' → ') : 'Select Source & Dest'}</span>
        </div>
      </div>

      {/* Full-Page Topology Canvas */}
      <div className="w-full">
        <TopologyCanvas
          source={source}
          destination={destination}
          nodePath={nodePath}
          pathMode={pathMode}
          setPathMode={setPathMode}
          onNodeClick={handleNodeClick}
          onClearSelection={handleClearSelection}
          isRunning={isRunning}
          telemetryState={telemetryState}
        />
      </div>

    </div>
  );
}
