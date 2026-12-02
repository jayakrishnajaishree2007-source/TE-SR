import React from 'react';
import { Network, X } from 'lucide-react';
import { useLiveTelemetry } from '../context/LiveTelemetryContext';

export default function LinkDetailDrawer({ link, onClose }) {
  const telemetry = useLiveTelemetry();

  if (!link) return null;

  const isLive = telemetry.isLive && telemetry.features;
  const activePath = ['L1', 'L2', 'L3', 'L4'];
  const isActiveLink = activePath.includes(link.id);

  const displayUtil = isLive && isActiveLink 
    ? (telemetry.features.link_utilization_pct || 0).toFixed(1) + '%' 
    : '0.0%';

  const displayLatency = isLive && isActiveLink
    ? (telemetry.features.latency_ms || 0).toFixed(1) + ' ms'
    : '2.0 ms';

  const displayLoss = isLive && isActiveLink
    ? (telemetry.features.packet_loss_pct || 0).toFixed(2) + '%'
    : '0.00%';

  const forecastText = isLive
    ? (telemetry.prediction || 'LOW') + ' CONGESTION'
    : 'NORMAL (< 30%)';

  const forecastStyle = isLive && telemetry.prediction === 'HIGH'
    ? 'bg-rose-950 text-rose-300 border border-rose-800'
    : (isLive && telemetry.prediction === 'MEDIUM'
      ? 'bg-amber-950 text-amber-300 border border-amber-800'
      : 'bg-emerald-950 text-emerald-300');

  return (
    <div className="absolute bottom-4 left-4 w-80 glass-panel p-4 rounded-xl border border-cyan-500/50 text-xs font-mono z-20 shadow-2xl animate-fade-in">
      <div className="flex items-center justify-between border-b border-slate-800 pb-2.5 mb-2.5">
        <div>
          <span className="font-bold text-cyan-300 text-sm flex items-center space-x-1.5">
            <Network className="w-4 h-4 text-cyan-400" />
            <span>Link: {link.id} ({link.source} → {link.target})</span>
          </span>
          <div className="text-[10px] text-slate-400">Interface Pair: {link.sPort} / {link.tPort}</div>
        </div>
        <button 
          onClick={onClose} 
          className="p-1 rounded hover:bg-slate-800 text-slate-400 hover:text-slate-200 transition"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      <div className="space-y-2 text-slate-300">
        <div className="flex justify-between border-b border-slate-900 pb-1">
          <span className="text-slate-500">Source Router:</span> <span className="text-cyan-400 font-bold">{link.source} ({link.sPort})</span>
        </div>
        <div className="flex justify-between border-b border-slate-900 pb-1">
          <span className="text-slate-500">Target Router:</span> <span className="text-cyan-400 font-bold">{link.target} ({link.tPort})</span>
        </div>
        <div className="flex justify-between border-b border-slate-900 pb-1">
          <span className="text-slate-500">Link Capacity:</span> <span>{link.capacity} Mbps</span>
        </div>
        <div className="flex justify-between border-b border-slate-900 pb-1">
          <span className="text-slate-500">Current Utilization:</span> <span className="font-bold text-amber-400">{displayUtil}</span>
        </div>
        <div className="flex justify-between border-b border-slate-900 pb-1">
          <span className="text-slate-500">Link Latency:</span> <span>{displayLatency}</span>
        </div>
        <div className="flex justify-between border-b border-slate-900 pb-1">
          <span className="text-slate-500">Packet Loss Rate:</span> <span>{displayLoss}</span>
        </div>
        <div className="flex justify-between border-b border-slate-900 pb-1">
          <span className="text-slate-500">Early Warning Forecast:</span> 
          <span className={`font-bold px-1.5 py-0.5 rounded text-[10px] ${forecastStyle}`}>
            {forecastText}
          </span>
        </div>
      </div>
    </div>
  );
}
