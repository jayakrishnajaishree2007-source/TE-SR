import React from 'react';
import { Compass } from 'lucide-react';
import { useLiveTelemetry } from '../context/LiveTelemetryContext';

export default function PathDecisionEngine({ isRerouted }) {
  const telemetry = useLiveTelemetry();
  const isLive = telemetry.isLive && !!telemetry.features;
  const utilText = isLive 
    ? `Util: ${(telemetry.features.link_utilization_pct || 0).toFixed(1)}% (${telemetry.prediction || 'LOW'})`
    : 'Util: 0.0% (IDLE)';

  return (
    <div className="glass-panel rounded-2xl p-5 flex flex-col justify-between h-full">
      <div>
        <div className="flex items-center justify-between mb-3">
          <div className="flex items-center space-x-2">
            <Compass className="w-5 h-5 text-amber-400" />
            <h3 className="text-sm font-bold text-slate-100 tracking-wide">
              Path Decision Engine (CSPF + IBN)
            </h3>
          </div>
          <span className="px-2.5 py-0.5 text-[11px] font-mono rounded-full bg-slate-800 text-slate-300">
            Sub-second Decision
          </span>
        </div>

        <div className="space-y-3 font-mono text-xs">
          <div className="p-3 rounded-xl bg-slate-950 border border-slate-800">
            <div className="text-[11px] text-slate-400 mb-1">Primary Baseline Path (R1 → R7)</div>
            <div className="flex items-center justify-between">
              <span className="text-slate-200 font-bold">R1 → R2 → R3 → R6 → R7</span>
              <span className={`font-bold ${isLive && telemetry.prediction === 'HIGH' ? 'text-rose-400' : 'text-cyan-300'}`}>{utilText}</span>
            </div>
          </div>

          <div className="p-3 rounded-xl bg-slate-950 border border-slate-800">
            <div className="text-[11px] text-slate-400 mb-1">CSPF Evaluated Candidate Path A</div>
            <div className="flex items-center justify-between">
              <span className="text-emerald-400 font-bold">R1 → R2 → R4 → R5 → R7</span>
              <span className="text-emerald-400 font-bold">Util: 24.6% (RECOMMENDED)</span>
            </div>
          </div>

          <div className="p-3 rounded-xl bg-slate-950 border border-slate-800">
            <div className="text-[11px] text-slate-400 mb-1">CSPF Evaluated Candidate Path B</div>
            <div className="flex items-center justify-between">
              <span className="text-slate-400">R1 → R2 → R8 → R9 → R7</span>
              <span className="text-slate-400">Util: 35.1%</span>
            </div>
          </div>
        </div>
      </div>

      <div className={`mt-3 p-3 rounded-xl border text-xs font-mono flex items-center justify-between ${
        isRerouted ? 'bg-emerald-950/60 border-emerald-800 text-emerald-300' : 'bg-amber-950/60 border-amber-800 text-amber-300'
      }`}>
        <span className="font-bold">
          {isRerouted ? '✓ SR Policy Injected to FRR R1' : '⚠ Proactive Reroute Available'}
        </span>
        <span className="underline">
          {isRerouted ? 'SLA Compliant' : 'Click "Execute AI SRv6 Reroute"'}
        </span>
      </div>
    </div>
  );
}
