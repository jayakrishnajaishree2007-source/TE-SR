import React from 'react';
import { 
  Play, 
  Square, 
  RotateCcw, 
  Activity, 
  Sliders, 
  Layers, 
  Cpu, 
  Radio, 
  Sparkles, 
  ArrowRight,
  TrendingUp,
  AlertTriangle,
  Zap,
  CheckCircle2
} from 'lucide-react';
import { ROUTER_NODES, HOST_NODES, pathCost, QUICK_PAIRS } from '../data/topologyData';

export default function TrafficControlPanel({
  source,
  setSource,
  destination,
  setDestination,
  nodePath,
  pathMode,
  setPathMode,
  protocol,
  setProtocol,
  rateMbps,
  setRateMbps,
  durationSec,
  setDurationSec,
  trafficMode,
  setTrafficMode,
  autoPattern,
  setAutoPattern,
  initialRate,
  setInitialRate,
  rateIncrement,
  setRateIncrement,
  stepInterval,
  setStepInterval,
  maxRate,
  setMaxRate,
  customSchedule,
  setCustomSchedule,
  bufferSize,
  setBufferSize,
  startDelaySec,
  setStartDelaySec,
  isRunning,
  isPaused,
  loading,
  jobStatus,
  onStartTraffic,
  onPauseTraffic,
  onResumeTraffic,
  onStopTraffic,
  onClearSelection
}) {
  const routerList = ROUTER_NODES.map(r => r.id);
  const isHostEp = (id) => HOST_NODES.some(h => h.id === id);

  // Enterprise flows: host-to-host traffic crosses the real IS-IS lab links
  const quickPairs = QUICK_PAIRS || [
    { src: 'br-b-users', dst: 'inet-host', label: 'Branch-B users → Internet' },
    { src: 'hq-users-a', dst: 'dc-srv-b', label: 'HQ users → DC DB pod' },
    { src: 'br-a-users', dst: 'dc-srv-a', label: 'Branch-A → DC app (MPLS)' },
    { src: 'R1', dst: 'R10', label: 'R1 → R10 (Internet edge → Branch-B)' }
  ];

  const endpointOptions = (prefix) => (
    <>
      <optgroup label="End hosts (LANs)">
        {HOST_NODES.map(h => (
          <option key={`${prefix}-${h.id}`} value={h.id}>{h.id} · {h.label} ({h.ip} via {h.router})</option>
        ))}
      </optgroup>
      <optgroup label="Routers (loopback)">
        {ROUTER_NODES.map(r => (
          <option key={`${prefix}-${r.id}`} value={r.id}>{r.id} · {r.role}{r.loopback ? ` (${r.loopback})` : ''}</option>
        ))}
      </optgroup>
    </>
  );
  const displayPath = [
    ...(isHostEp(source) ? [source] : []),
    ...(nodePath || []),
    ...(isHostEp(destination) ? [destination] : [])
  ];

  const sameEndpoint = source && destination && source === destination;
  const canStart = source && destination && !sameEndpoint && !loading;

  return (
    <div className="rounded-3xl border border-slate-800 bg-slate-900/60 backdrop-blur p-6 shadow-2xl space-y-6 font-mono text-xs text-slate-100">
      
      {/* Panel Header */}
      <div className="flex items-center justify-between pb-3 border-b border-slate-800">
        <div className="flex items-center space-x-2.5">
          <div className="w-8 h-8 rounded-xl bg-amber-500/10 border border-amber-500/40 flex items-center justify-center">
            <Zap className="w-4 h-4 text-amber-400" />
          </div>
          <div>
            <h2 className="text-sm font-bold text-slate-100 uppercase tracking-wider font-['Outfit',sans-serif]">
              Traffic Injection Control Deck
            </h2>
            <div className="text-[10px] text-slate-400 font-sans">
              Authoritative Endpoints & Progressive Ramp-Up Configuration
            </div>
          </div>
        </div>

        <button
          onClick={onClearSelection}
          disabled={isRunning}
          className="text-[10px] text-slate-400 hover:text-slate-200 hover:underline flex items-center space-x-1 disabled:opacity-50"
        >
          <RotateCcw className="w-3 h-3" />
          <span>Reset Endpoints</span>
        </button>
      </div>

      {/* 1. Quick Pair Chips */}
      <div className="space-y-1.5">
        <div className="text-[10px] text-slate-400 font-sans font-medium flex items-center justify-between">
          <span>Quick Endpoint Pairs:</span>
          <span className="text-[9px] text-amber-400 font-mono">1-Click Fast Setup</span>
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
          {quickPairs.map(qp => (
            <button
              key={`${qp.src}-${qp.dst}`}
              onClick={() => {
                if (!isRunning) {
                  setSource(qp.src);
                  setDestination(qp.dst);
                }
              }}
              disabled={isRunning}
              className={`p-2 rounded-xl text-left border text-[10px] transition-all ${
                source === qp.src && destination === qp.dst
                  ? 'bg-amber-950/80 border-amber-500 text-amber-300 font-bold shadow-md shadow-amber-950/30'
                  : 'bg-slate-950/80 border-slate-800/80 text-slate-300 hover:border-slate-700 disabled:opacity-50'
              }`}
            >
              <div className="font-bold flex items-center justify-between">
                <span>{qp.src} → {qp.dst}</span>
                {source === qp.src && destination === qp.dst && (
                  <CheckCircle2 className="w-3 h-3 text-amber-400" />
                )}
              </div>
              <div className="text-[8.5px] text-slate-500 font-sans truncate">{qp.label}</div>
            </button>
          ))}
        </div>
      </div>

      {/* 2. Endpoint Selectors & Computed Path */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        
        {/* Source Selector */}
        <div className="bg-slate-950/80 rounded-2xl p-4 border border-slate-800/80 space-y-2">
          <label className="text-[10px] text-slate-400 uppercase font-bold flex items-center justify-between">
            <span>Source Endpoint</span>
            <span className="text-emerald-400 text-[9px]">INGRESS CONTAINER</span>
          </label>
          <select
            value={source}
            onChange={(e) => setSource(e.target.value)}
            disabled={isRunning}
            className="w-full p-2.5 bg-slate-900 border border-slate-700 rounded-xl text-xs font-bold text-slate-100 focus:outline-none focus:border-amber-500 font-mono disabled:opacity-50"
          >
            {endpointOptions('src')}
          </select>
        </div>

        {/* Destination Selector */}
        <div className="bg-slate-950/80 rounded-2xl p-4 border border-slate-800/80 space-y-2">
          <label className="text-[10px] text-slate-400 uppercase font-bold flex items-center justify-between">
            <span>Destination Endpoint</span>
            <span className="text-rose-400 text-[9px]">EGRESS CONTAINER</span>
          </label>
          <select
            value={destination}
            onChange={(e) => setDestination(e.target.value)}
            disabled={isRunning}
            className="w-full p-2.5 bg-slate-900 border border-slate-700 rounded-xl text-xs font-bold text-slate-100 focus:outline-none focus:border-amber-500 font-mono disabled:opacity-50"
          >
            {endpointOptions('dst')}
          </select>
        </div>

      </div>

      {/* Same Endpoint Warning */}
      {sameEndpoint && (
        <div className="p-3 bg-rose-950/80 rounded-xl border border-rose-500/50 flex items-center space-x-2 text-rose-300 text-xs">
          <AlertTriangle className="w-4 h-4 flex-shrink-0 text-rose-400" />
          <span>Source and Destination cannot be identical. Please select distinct endpoints.</span>
        </div>
      )}

      {/* Path Display */}
      {nodePath && nodePath.length > 0 && (
        <div className="bg-slate-950/90 rounded-2xl p-3.5 border border-cyan-500/30 flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <span className="text-[10px] text-slate-400 uppercase font-bold">Computed Path:</span>
            <div className="flex items-center space-x-1 font-bold text-cyan-300 font-mono text-xs">
              {displayPath.map((node, i) => (
                <React.Fragment key={node}>
                  <span className={i === 0 ? 'text-emerald-400' : i === displayPath.length - 1 ? 'text-rose-400' : isHostEp(node) ? 'text-amber-300' : 'text-cyan-300'}>
                    {node}
                  </span>
                  {i < displayPath.length - 1 && <span className="text-slate-600 font-normal">→</span>}
                </React.Fragment>
              ))}
            </div>
          </div>
          <span className="text-[9px] text-slate-500 font-sans">{nodePath.length - 1} Hops · IS-IS cost {pathCost(nodePath)}</span>
        </div>
      )}

      {/* 3. Traffic Mode & Progressive Ramp Configuration */}
      <div className="space-y-4 pt-2 border-t border-slate-800/80">
        
        <div className="flex items-center justify-between">
          <div className="text-xs font-bold text-slate-100 uppercase font-['Outfit',sans-serif]">
            Traffic Profile & Growth Dynamics
          </div>
          <div className="flex items-center space-x-1.5">
            {['AUTOMATIC', 'MANUAL'].map(mode => (
              <button
                key={mode}
                onClick={() => setTrafficMode(mode)}
                disabled={isRunning}
                className={`px-3 py-1 rounded-xl text-[10px] font-bold transition-all ${
                  trafficMode === mode
                    ? 'bg-amber-500 text-slate-950 shadow-md shadow-amber-500/20'
                    : 'bg-slate-950 text-slate-400 hover:text-slate-200 border border-slate-800'
                }`}
              >
                {mode === 'AUTOMATIC' ? 'PROGRESSIVE RAMP' : 'STATIC MANUAL'}
              </button>
            ))}
          </div>
        </div>

        {trafficMode === 'AUTOMATIC' ? (
          <div className="bg-slate-950/80 rounded-2xl p-4 border border-slate-800/80 space-y-4">
            
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <div>
                <label className="text-[9.5px] text-slate-400 font-sans block mb-1">Initial Rate</label>
                <div className="flex items-center bg-slate-900 border border-slate-700 rounded-xl px-2.5 py-1.5">
                  <input
                    type="number"
                    value={initialRate}
                    onChange={(e) => setInitialRate(Number(e.target.value))}
                    disabled={isRunning}
                    className="w-full bg-transparent text-slate-100 font-bold font-mono focus:outline-none text-xs"
                  />
                  <span className="text-[9px] text-slate-500 ml-1">M</span>
                </div>
              </div>

              <div>
                <label className="text-[9.5px] text-slate-400 font-sans block mb-1">Step Increment</label>
                <div className="flex items-center bg-slate-900 border border-slate-700 rounded-xl px-2.5 py-1.5">
                  <input
                    type="number"
                    value={rateIncrement}
                    onChange={(e) => setRateIncrement(Number(e.target.value))}
                    disabled={isRunning}
                    className="w-full bg-transparent text-slate-100 font-bold font-mono focus:outline-none text-xs"
                  />
                  <span className="text-[9px] text-slate-500 ml-1">M</span>
                </div>
              </div>

              <div>
                <label className="text-[9.5px] text-slate-400 font-sans block mb-1">Step Interval</label>
                <div className="flex items-center bg-slate-900 border border-slate-700 rounded-xl px-2.5 py-1.5">
                  <input
                    type="number"
                    value={stepInterval}
                    onChange={(e) => setStepInterval(Number(e.target.value))}
                    disabled={isRunning}
                    className="w-full bg-transparent text-slate-100 font-bold font-mono focus:outline-none text-xs"
                  />
                  <span className="text-[9px] text-slate-500 ml-1">sec</span>
                </div>
              </div>

              <div>
                <label className="text-[9.5px] text-slate-400 font-sans block mb-1">Max Ceiling Rate</label>
                <div className="flex items-center bg-slate-900 border border-slate-700 rounded-xl px-2.5 py-1.5">
                  <input
                    type="number"
                    value={maxRate}
                    onChange={(e) => setMaxRate(Number(e.target.value))}
                    disabled={isRunning}
                    className="w-full bg-transparent text-slate-100 font-bold font-mono focus:outline-none text-xs"
                  />
                  <span className="text-[9px] text-slate-500 ml-1">M</span>
                </div>
              </div>
            </div>

            <div className="text-[10px] text-slate-400 font-sans flex items-center justify-between border-t border-slate-900 pt-2">
              <span>Ramp Path: <strong>{initialRate}M</strong> → <strong>{initialRate + rateIncrement}M</strong> → ... → <strong>{maxRate}M</strong> (Total 8 Stages)</span>
              <span className="text-amber-400 font-mono">15s / stage</span>
            </div>

          </div>
        ) : (
          <div className="bg-slate-950/80 rounded-2xl p-4 border border-slate-800/80 space-y-3">
            <div className="flex justify-between items-center text-xs">
              <span className="text-slate-400 font-sans">Static Flow Target Rate:</span>
              <span className="text-base font-bold text-amber-400">{rateMbps} Mbps</span>
            </div>
            <input
              type="range"
              min="50"
              max="1000"
              step="50"
              value={rateMbps}
              onChange={(e) => setRateMbps(Number(e.target.value))}
              disabled={isRunning}
              className="w-full accent-amber-500 cursor-pointer"
            />
          </div>
        )}

      </div>

      {/* 4. Action Button Bar */}
      <div className="pt-2 border-t border-slate-800/80 flex items-center space-x-3">
        {!isRunning ? (
          <button
            onClick={onStartTraffic}
            disabled={!canStart}
            className={`w-full py-3.5 px-6 rounded-2xl font-black text-xs uppercase tracking-wider flex items-center justify-center space-x-2 transition-all shadow-xl ${
              canStart
                ? 'bg-gradient-to-r from-amber-500 via-orange-500 to-amber-600 text-slate-950 hover:brightness-110 shadow-amber-500/30'
                : 'bg-slate-800 text-slate-500 cursor-not-allowed border border-slate-700'
            }`}
          >
            <Play className="w-4 h-4 fill-current" />
            <span>START PROGRESSIVE RAMP ({source} → {destination})</span>
          </button>
        ) : (
          <div className="w-full flex items-center space-x-3">
            {isPaused ? (
              <button
                onClick={onResumeTraffic}
                className="flex-1 py-3 px-4 rounded-2xl bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-bold flex items-center justify-center space-x-2 shadow-lg"
              >
                <Play className="w-4 h-4 fill-current" />
                <span>RESUME TRAFFIC</span>
              </button>
            ) : (
              <button
                onClick={onPauseTraffic}
                className="flex-1 py-3 px-4 rounded-2xl bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold flex items-center justify-center space-x-2 shadow-lg"
              >
                <Play className="w-4 h-4 fill-current" />
                <span>PAUSE TRAFFIC</span>
              </button>
            )}

            <button
              onClick={onStopTraffic}
              className="flex-1 py-3 px-4 rounded-2xl bg-rose-600 hover:bg-rose-500 text-white font-bold flex items-center justify-center space-x-2 shadow-lg transition"
            >
              <Square className="w-4 h-4 fill-current" />
              <span>STOP EXPERIMENT</span>
            </button>
          </div>
        )}
      </div>

    </div>
  );
}
