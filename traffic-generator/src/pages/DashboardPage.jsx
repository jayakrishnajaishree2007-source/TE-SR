import React from 'react';
import { 
  Activity, 
  Radio, 
  Gauge, 
  Cpu, 
  ArrowRight, 
  Clock, 
  CheckCircle2, 
  Zap, 
  Server,
  TrendingUp,
  Play
} from 'lucide-react';
import TopologyCanvas from '../components/TopologyCanvas';

export default function DashboardPage({
  source,
  destination,
  nodePath,
  pathMode,
  setPathMode,
  handleNodeClick,
  handleClearSelection,
  isRunning,
  telemetryState,
  jobStatus,
  onNavigateToGenerator
}) {
  const isLive = telemetryState?.isLive && !!telemetryState?.features;
  const features = telemetryState?.features;
  const prediction = telemetryState?.prediction || 'LOW';

  const currentRate = telemetryState?.rate_mbps || jobStatus?.rate_mbps || 0;
  const measuredMbps = isLive ? (features?.throughput_mbps || 0) : 0;
  const utilPct = isLive ? (features?.link_utilization_pct || 0) : 0;

  return (
    <div className="space-y-6 font-mono text-xs text-slate-100">
      
      {/* Top Executive KPI Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        
        {/* KPI 1: Active Flow Status */}
        <div className="glass-panel p-4 rounded-2xl border border-slate-800 space-y-2 shadow-lg">
          <div className="flex items-center justify-between text-slate-400 text-[10.5px]">
            <span className="uppercase font-bold">Active Flow State</span>
            <Radio className={`w-3.5 h-3.5 ${isRunning ? 'text-emerald-400 animate-pulse' : 'text-slate-500'}`} />
          </div>
          <div className="flex items-center space-x-2">
            <span className={`w-2.5 h-2.5 rounded-full ${isRunning ? 'bg-emerald-400 animate-pulse' : 'bg-slate-500'}`}></span>
            <span className="text-sm font-bold text-slate-100 uppercase">
              {isRunning ? 'TRAFFIC RUNNING' : 'STANDBY / IDLE'}
            </span>
          </div>
          <div className="text-[10px] text-slate-400 truncate">
            {source && destination ? `${source} → ${destination}` : 'No active flow selected'}
          </div>
        </div>

        {/* KPI 2: Target vs Measured Bandwidth */}
        <div className="glass-panel p-4 rounded-2xl border border-slate-800 space-y-2 shadow-lg">
          <div className="flex items-center justify-between text-slate-400 text-[10.5px]">
            <span className="uppercase font-bold">Bandwidth Rate</span>
            <Gauge className="w-3.5 h-3.5 text-cyan-400" />
          </div>
          <div className="text-base font-bold text-cyan-300">
            {measuredMbps.toFixed(0)} <span className="text-xs text-slate-400 font-normal">/ {currentRate} Mbps</span>
          </div>
          <div className="w-full bg-slate-950 rounded-full h-1.5 overflow-hidden">
            <div className="bg-cyan-400 h-1.5 rounded-full" style={{ width: `${Math.min(100, (measuredMbps / 1000) * 100)}%` }}></div>
          </div>
        </div>

        {/* KPI 3: Link Utilization */}
        <div className="glass-panel p-4 rounded-2xl border border-slate-800 space-y-2 shadow-lg">
          <div className="flex items-center justify-between text-slate-400 text-[10.5px]">
            <span className="uppercase font-bold">Max Link Utilization</span>
            <Activity className="w-3.5 h-3.5 text-amber-400" />
          </div>
          <div className="text-base font-bold text-amber-400">
            {utilPct.toFixed(1)}%
          </div>
          <div className="w-full bg-slate-950 rounded-full h-1.5 overflow-hidden">
            <div className="bg-amber-400 h-1.5 rounded-full" style={{ width: `${Math.min(100, utilPct)}%` }}></div>
          </div>
        </div>

        {/* KPI 4: 15-Min Prediction */}
        <div className="glass-panel p-4 rounded-2xl border border-slate-800 space-y-2 shadow-lg">
          <div className="flex items-center justify-between text-slate-400 text-[10.5px]">
            <span className="uppercase font-bold">15-Min Congestion Forecast</span>
            <Cpu className="w-3.5 h-3.5 text-purple-400" />
          </div>
          <div>
            <span className={`px-2.5 py-1 text-xs rounded-lg font-bold uppercase ${
              prediction === 'HIGH' 
                ? 'bg-rose-950 text-rose-300 border border-rose-800 animate-pulse' 
                : prediction === 'MEDIUM' 
                ? 'bg-amber-950 text-amber-300 border border-amber-800' 
                : 'bg-emerald-950 text-emerald-300 border border-emerald-800'
            }`}>
              {prediction} CONGESTION
            </span>
          </div>
          <div className="text-[10px] text-slate-400">XGBoost 20-Feature Inference</div>
        </div>

      </div>

      {/* Main Grid: Mini Topology Preview (7 cols) + Quick Action & Job Status (5 cols) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        
        {/* Left: Mini Topology Preview */}
        <div className="lg:col-span-7 glass-panel p-5 rounded-2xl border border-slate-800 space-y-3 shadow-xl">
          <div className="flex items-center justify-between border-b border-slate-800 pb-2.5">
            <div className="flex items-center space-x-2 font-bold text-slate-100 uppercase">
              <Server className="w-4 h-4 text-cyan-400" />
              <span>Containerlab Topology Overview (10 Routers)</span>
            </div>
            <button
              onClick={onNavigateToGenerator}
              className="px-3 py-1 bg-amber-950/80 hover:bg-amber-900 text-amber-300 border border-amber-800/60 rounded-lg text-[10px] font-bold transition flex items-center space-x-1"
            >
              <Zap className="w-3 h-3" />
              <span>Launch Control Panel</span>
            </button>
          </div>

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

        {/* Right: Active Flow Context & Recent Jobs */}
        <div className="lg:col-span-5 flex flex-col space-y-6">
          
          {/* Active Flow Context Card */}
          <div className="glass-panel p-5 rounded-2xl border border-slate-800 space-y-4 shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-800 pb-2.5">
              <h3 className="text-xs font-bold text-amber-400 uppercase tracking-wider flex items-center space-x-2">
                <Activity className="w-4 h-4" />
                <span>Active iPerf3 Flow Context</span>
              </h3>
            </div>

            <div className="space-y-2.5">
              <div className="flex justify-between border-b border-slate-900 pb-1.5">
                <span className="text-slate-500">Flow Route:</span>
                <span className="font-bold text-cyan-300">{source || 'R1'} → {destination || 'R10'}</span>
              </div>
              <div className="flex justify-between border-b border-slate-900 pb-1.5">
                <span className="text-slate-500">Path Hops:</span>
                <span className="font-bold text-slate-200">{nodePath.join(' → ')}</span>
              </div>
              <div className="flex justify-between border-b border-slate-900 pb-1.5">
                <span className="text-slate-500">Protocol & Target:</span>
                <span className="font-bold text-amber-300 uppercase">{jobStatus?.protocol || 'TCP'} @ {currentRate} Mbps</span>
              </div>
              <div className="flex justify-between border-b border-slate-900 pb-1.5">
                <span className="text-slate-500">Elapsed Time:</span>
                <span className="font-bold text-slate-200">{jobStatus?.elapsed_sec || 0}s / {jobStatus?.duration_sec || 300}s</span>
              </div>
            </div>

            <div className="pt-2">
              <button
                onClick={onNavigateToGenerator}
                className="w-full py-2.5 px-4 rounded-xl font-bold bg-amber-500 hover:bg-amber-400 text-slate-950 shadow-lg shadow-amber-500/20 transition flex items-center justify-center space-x-2"
              >
                <Play className="w-4 h-4 fill-current" />
                <span>Open Traffic Generator Page</span>
              </button>
            </div>
          </div>

          {/* Quick System Summary */}
          <div className="glass-panel p-5 rounded-2xl border border-slate-800 space-y-3 shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-800 pb-2">
              <span className="text-xs font-bold text-slate-300 uppercase">System Status</span>
              <span className="text-[10px] text-emerald-400 font-bold flex items-center space-x-1">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>
                <span>ONLINE</span>
              </span>
            </div>
            <div className="space-y-1.5 text-[11px] text-slate-400">
              <div className="flex justify-between"><span>FastAPI Backend:</span><span className="text-slate-200 font-bold">http://localhost:8000</span></div>
              <div className="flex justify-between"><span>Website 1 NOC:</span><span className="text-slate-200 font-bold">http://localhost:3000</span></div>
              <div className="flex justify-between"><span>Website 2 Controller:</span><span className="text-slate-200 font-bold">http://localhost:3001</span></div>
            </div>
          </div>

        </div>

      </div>

    </div>
  );
}
