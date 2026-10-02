import React from 'react';
import { useLiveTelemetry } from '../context/LiveTelemetryContext';
import { 
  Cpu, 
  Activity, 
  TrendingUp, 
  Zap, 
  ShieldCheck, 
  CheckCircle2, 
  AlertTriangle, 
  Gauge,
  Database,
  ArrowRight,
  Radio
} from 'lucide-react';

export default function AIPrediction() {
  const telemetry = useLiveTelemetry();
  const isLive = telemetry?.isLive;

  const features = telemetry?.features || {};
  const currentDemand = features.traffic_demand_mbps || (isLive ? telemetry?.rateMbps : 0) || 0;
  const measuredThroughput = features.throughput_mbps || 0;
  const currentUtil = features.link_utilization_pct || 0;
  const growthRate = features.traffic_growth_rate_pct || 0;

  const predictedCongestion = telemetry?.prediction || 'LOW';
  const probabilities = telemetry?.probabilities || { LOW: 1.0, MEDIUM: 0.0, HIGH: 0.0 };
  const confidence = Math.round(Math.max(...Object.values(probabilities)) * 100);

  const isProactive = predictedCongestion !== 'LOW' && currentUtil < 70;
  const isHigh = predictedCongestion === 'HIGH';
  const isMed = predictedCongestion === 'MEDIUM';

  return (
    <div className="space-y-6 max-w-7xl mx-auto font-sans pb-12">
      
      {/* HEADER */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-800/80 pb-5">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="px-2 py-0.5 rounded text-[11px] font-bold bg-indigo-500/10 text-indigo-400 border border-indigo-500/20">
              INFERENCE ENGINE
            </span>
            <span className="flex items-center gap-1.5 text-[11px] text-emerald-400 bg-emerald-500/10 px-2 py-0.5 rounded border border-emerald-500/20 font-medium">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-ping"></span>
              Live Telemetry Streaming
            </span>
          </div>
          <h1 className="text-2xl font-bold text-slate-100 font-['Outfit',sans-serif] tracking-tight">
            AI Real-Time Congestion Prediction
          </h1>
          <p className="text-slate-400 text-xs mt-0.5">
            Real-time inference pipeline translating live link telemetry into predictive congestion states for proactive SR-TE steering.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <div className="text-right">
            <span className="text-[10px] text-slate-400 block font-mono">Inference Latency</span>
            <span className="text-lg font-black text-emerald-400 font-mono">0.12 ms</span>
          </div>
        </div>
      </div>

      {/* PROACTIVE WARNING BANNER */}
      {isProactive && (
        <div className="p-4 rounded-2xl bg-gradient-to-r from-amber-950/80 via-slate-900 to-slate-900 border border-amber-500/40 shadow-xl flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-xl bg-amber-500/20 text-amber-300 border border-amber-500/30">
              <AlertTriangle className="w-5 h-5 animate-pulse" />
            </div>
            <div>
              <span className="text-[10px] uppercase font-bold text-amber-400 tracking-wider block">Proactive Trigger Activated</span>
              <h3 className="text-sm font-bold text-slate-100">
                Predictive Congestion Detected ({predictedCongestion}) Prior to Link Saturation
              </h3>
              <p className="text-slate-300 text-xs mt-0.5">
                Current utilization is only {currentUtil.toFixed(1)}%, but rapid acceleration (+{growthRate.toFixed(1)}%) indicates imminent bottleneck.
              </p>
            </div>
          </div>
          <span className="px-3 py-1 rounded-xl bg-amber-500/20 text-amber-300 border border-amber-500/40 text-xs font-mono font-bold whitespace-nowrap">
            SR-TE REROUTE RECOMMENDED
          </span>
        </div>
      )}

      {/* PIPELINE CARDS (STEP 1, 2, 3) */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        
        {/* Step 1: Measured Load */}
        <div className="p-5 rounded-2xl bg-slate-900/60 border border-slate-800 space-y-3 shadow-xl backdrop-blur-sm">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span className="font-bold uppercase tracking-wider flex items-center gap-1.5 text-cyan-400">
              <Activity className="w-3.5 h-3.5" />
              1. Ingress Telemetry
            </span>
            <span className="text-[10px] font-mono text-slate-500">Live Counters</span>
          </div>

          <div className="text-2xl font-bold text-cyan-300 font-mono">
            {measuredThroughput > 0 ? `${measuredThroughput.toFixed(1)} Mbps` : `${currentDemand.toFixed(1)} Mbps`}
          </div>

          <div className="flex justify-between text-xs border-t border-slate-800/80 pt-2 font-mono">
            <span className="text-slate-400">Current Load:</span>
            <span className="text-slate-200 font-bold">{currentUtil.toFixed(1)}%</span>
          </div>
        </div>

        {/* Step 2: Growth Trend */}
        <div className="p-5 rounded-2xl bg-slate-900/60 border border-slate-800 space-y-3 shadow-xl backdrop-blur-sm">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span className="font-bold uppercase tracking-wider flex items-center gap-1.5 text-amber-400">
              <TrendingUp className="w-3.5 h-3.5" />
              2. Growth Acceleration
            </span>
            <span className="text-[10px] font-mono text-slate-500">Δ Demand / Δt</span>
          </div>

          <div className="text-2xl font-bold text-amber-300 font-mono">
            {growthRate > 0 ? `+${growthRate.toFixed(1)}%` : `${growthRate.toFixed(1)}%`}
          </div>

          <div className="flex justify-between text-xs border-t border-slate-800/80 pt-2 font-mono">
            <span className="text-slate-400">Traffic Trend:</span>
            <span className="text-slate-200 font-bold">{growthRate > 20 ? 'RAPID SURGE' : 'STABLE'}</span>
          </div>
        </div>

        {/* Step 3: Forecast State */}
        <div className="p-5 rounded-2xl bg-slate-900/80 border border-indigo-500/40 space-y-3 shadow-xl backdrop-blur-sm">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span className="font-bold uppercase tracking-wider flex items-center gap-1.5 text-indigo-400">
              <Cpu className="w-3.5 h-3.5" />
              3. Forecast Congestion
            </span>
            <span className="text-[10px] font-mono text-indigo-300 font-semibold">Inference</span>
          </div>

          <div className="flex items-center justify-between">
            <span className={`px-3 py-1 rounded-xl font-bold text-sm font-mono border ${
              isHigh ? 'bg-rose-500/20 text-rose-300 border-rose-500/40' :
              (isMed ? 'bg-amber-500/20 text-amber-300 border-amber-500/40' :
              'bg-emerald-500/20 text-emerald-300 border-emerald-500/40')
            }`}>
              {predictedCongestion} CONGESTION
            </span>
            <span className="text-indigo-300 font-mono font-bold text-sm">{confidence}% Prob</span>
          </div>

          <div className="flex justify-between text-xs border-t border-slate-800/80 pt-2 font-mono">
            <span className="text-slate-400">Autonomous Steering:</span>
            <span className={isHigh || isMed ? 'text-amber-400 font-bold' : 'text-emerald-400'}>
              {isHigh || isMed ? 'REROUTING READY' : 'OPTIMAL PATH'}
            </span>
          </div>
        </div>

      </div>

      {/* CLASS PROBABILITY DISTRIBUTION BARS */}
      <div className="p-6 rounded-2xl bg-slate-900/60 border border-slate-800 space-y-4 shadow-xl">
        <div className="flex items-center justify-between border-b border-slate-800 pb-3">
          <h3 className="text-sm font-bold text-slate-200 font-['Outfit',sans-serif]">
            Live Softmax Probability Distribution
          </h3>
          <span className="text-xs text-slate-400 font-mono">3-Class Output</span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          
          <div className="p-4 rounded-xl bg-slate-950/80 border border-slate-800 space-y-2 text-center">
            <span className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider">LOW Congestion</span>
            <div className="text-2xl font-bold text-emerald-400 font-mono">
              {((probabilities?.LOW || 0) * 100).toFixed(1)}%
            </div>
            <div className="w-full bg-slate-800 h-2 rounded-full overflow-hidden">
              <div className="bg-emerald-500 h-full transition-all duration-300" style={{ width: `${(probabilities?.LOW || 0) * 100}%` }} />
            </div>
          </div>

          <div className="p-4 rounded-xl bg-slate-950/80 border border-slate-800 space-y-2 text-center">
            <span className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider">MEDIUM Congestion</span>
            <div className="text-2xl font-bold text-amber-400 font-mono">
              {((probabilities?.MEDIUM || 0) * 100).toFixed(1)}%
            </div>
            <div className="w-full bg-slate-800 h-2 rounded-full overflow-hidden">
              <div className="bg-amber-500 h-full transition-all duration-300" style={{ width: `${(probabilities?.MEDIUM || 0) * 100}%` }} />
            </div>
          </div>

          <div className="p-4 rounded-xl bg-slate-950/80 border border-slate-800 space-y-2 text-center">
            <span className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider">HIGH Congestion</span>
            <div className="text-2xl font-bold text-rose-400 font-mono">
              {((probabilities?.HIGH || 0) * 100).toFixed(1)}%
            </div>
            <div className="w-full bg-slate-800 h-2 rounded-full overflow-hidden">
              <div className="bg-rose-500 h-full transition-all duration-300" style={{ width: `${(probabilities?.HIGH || 0) * 100}%` }} />
            </div>
          </div>

        </div>
      </div>

      {/* 20-FEATURE LIVE TENSOR */}
      <div className="p-6 rounded-2xl bg-slate-900/60 border border-slate-800 space-y-4 shadow-xl">
        <div className="flex items-center justify-between pb-3 border-b border-slate-800">
          <div>
            <h3 className="text-sm font-bold text-slate-200 font-['Outfit',sans-serif]">
              Live 20-Feature Inference Vector
            </h3>
            <p className="text-xs text-slate-400 mt-0.5">
              Exact feature snapshot formatted for the model input tensor.
            </p>
          </div>
          <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-indigo-500/10 text-indigo-400 border border-indigo-500/20 font-mono">
            20/20 Active Features
          </span>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-5 gap-2.5 font-mono text-xs">
          {Object.entries(features).map(([name, val], idx) => (
            <div key={name} className="p-2.5 rounded-lg bg-slate-950/80 border border-slate-800/80 space-y-1">
              <span className="text-[10px] text-slate-500 truncate block" title={name}>
                #{idx + 1} {name}
              </span>
              <span className="font-bold text-cyan-300 block">
                {typeof val === 'number' ? val.toFixed(2) : String(val)}
              </span>
            </div>
          ))}
        </div>
      </div>

    </div>
  );
}
