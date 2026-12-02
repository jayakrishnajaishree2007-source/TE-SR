import React from 'react';
import { Gauge, Radio, Cpu, Activity } from 'lucide-react';

export default function LiveTelemetryPanel({ telemetryState, isRunning }) {
  const isLive = telemetryState?.isLive && !!telemetryState?.features;
  const features = telemetryState?.features;
  const prediction = telemetryState?.prediction;
  const probabilities = telemetryState?.probabilities;

  return (
    <div className="glass-panel p-6 rounded-2xl border border-slate-800 space-y-5 font-mono text-xs">
      
      {/* Header */}
      <div className="flex items-center justify-between border-b border-slate-800 pb-3">
        <h2 className="text-sm font-bold text-purple-400 uppercase tracking-wider flex items-center space-x-2">
          <Radio className="w-4 h-4" />
          <span>Live Network Telemetry & AI Forecast</span>
        </h2>
        <span className={`px-2.5 py-0.5 text-[10px] font-bold rounded-full border ${
          isLive ? 'bg-emerald-950 text-emerald-300 border-emerald-800 animate-pulse' : 'bg-slate-900 text-slate-400 border-slate-800'
        }`}>
          {isLive ? 'REAL NETWORK DATA' : 'IDLE / WAITING'}
        </span>
      </div>

      {!isLive ? (
        <div className="p-6 rounded-xl bg-slate-950 border border-slate-800 text-center space-y-2">
          <Activity className="w-6 h-6 text-slate-600 animate-pulse mx-auto" />
          <div className="text-slate-400 font-bold">No Active iPerf3 Flow Detected</div>
          <div className="text-[10px] text-slate-500 font-sans">
            Select source & destination routers on the topology canvas and click START TRAFFIC to measure live network metrics and XGBoost predictions.
          </div>
        </div>
      ) : (
        <div className="space-y-4">
          
          {/* Measured Throughput Gauge */}
          <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-2">
            <div className="flex justify-between">
              <span className="text-slate-400 font-bold flex items-center space-x-1">
                <Gauge className="w-3.5 h-3.5 text-cyan-400" />
                <span>Measured Throughput</span>
              </span>
              <span className="text-cyan-300 font-bold text-sm">
                {(features.throughput_mbps || 0).toFixed(1)} Mbps
              </span>
            </div>
            <div className="w-full bg-slate-900 h-2.5 rounded-full overflow-hidden border border-slate-800">
              <div 
                className="bg-gradient-to-r from-cyan-500 to-purple-500 h-full rounded-full transition-all duration-500"
                style={{ width: `${Math.min(100, ((features.throughput_mbps || 0) / 1000) * 100)}%` }}
              />
            </div>
          </div>

          {/* Telemetry Metrics Grid */}
          <div className="grid grid-cols-2 gap-2 text-[11px]">
            <div className="p-2.5 rounded-lg bg-slate-950 border border-slate-800/80">
              <div className="text-slate-500">Link Utilization:</div>
              <div className="text-sm font-bold text-amber-400">{(features.link_utilization_pct || 0).toFixed(1)}%</div>
            </div>

            <div className="p-2.5 rounded-lg bg-slate-950 border border-slate-800/80">
              <div className="text-slate-500">Packet Rate:</div>
              <div className="text-sm font-bold text-cyan-300">{(features.packet_rate_pps || 0).toFixed(0)} pps</div>
            </div>

            <div className="p-2.5 rounded-lg bg-slate-950 border border-slate-800/80">
              <div className="text-slate-500">RTT Latency:</div>
              <div className="text-sm font-bold text-emerald-400">{(features.rtt_ms || 0).toFixed(1)} ms</div>
            </div>

            <div className="p-2.5 rounded-lg bg-slate-950 border border-slate-800/80">
              <div className="text-slate-500">Packet Loss:</div>
              <div className="text-sm font-bold text-rose-400">{(features.packet_loss_pct || 0).toFixed(2)}%</div>
            </div>
          </div>

          {/* 15-Minute XGBoost Congestion Forecast Card */}
          <div className="p-4 rounded-xl bg-purple-950/30 border border-purple-800/60 space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center space-x-1.5 text-purple-300 font-bold">
                <Cpu className="w-4 h-4 text-purple-400" />
                <span>15-MIN CONGESTION FORECAST</span>
              </div>
              <span className={`px-2 py-0.5 text-[10px] rounded-full font-bold uppercase ${
                prediction === 'HIGH' 
                  ? 'bg-rose-950 text-rose-300 border border-rose-700 animate-pulse' 
                  : prediction === 'MEDIUM' 
                  ? 'bg-amber-950 text-amber-300 border border-amber-700' 
                  : 'bg-emerald-950 text-emerald-300 border border-emerald-700'
              }`}>
                {prediction}
              </span>
            </div>

            {/* Class Probabilities */}
            <div className="grid grid-cols-3 gap-2 text-center text-[10px]">
              <div className="p-2 rounded bg-slate-950 border border-slate-800">
                <div className="text-slate-500">LOW</div>
                <div className="font-bold text-emerald-400">{((probabilities?.LOW || 0) * 100).toFixed(1)}%</div>
              </div>
              <div className="p-2 rounded bg-slate-950 border border-slate-800">
                <div className="text-slate-500">MEDIUM</div>
                <div className="font-bold text-amber-400">{((probabilities?.MEDIUM || 0) * 100).toFixed(1)}%</div>
              </div>
              <div className="p-2 rounded bg-slate-950 border border-slate-800">
                <div className="text-slate-500">HIGH</div>
                <div className="font-bold text-rose-400">{((probabilities?.HIGH || 0) * 100).toFixed(1)}%</div>
              </div>
            </div>
          </div>

        </div>
      )}

    </div>
  );
}
