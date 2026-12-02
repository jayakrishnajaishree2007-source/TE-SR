import React from 'react';
import { Activity, Cpu, AlertTriangle, Target, Compass, Route, RefreshCcw, ShieldCheck } from 'lucide-react';

export default function PipelineStepper({ isRerouted }) {
  const steps = [
    { id: 1, label: 'NETWORK STATE', detail: 'FRR IS-IS Telemetry', icon: Activity, active: true },
    { id: 2, label: 'TRAFFIC FORECAST', detail: 'Feature Extraction', icon: Cpu, active: true },
    { id: 3, label: 'CONGESTION PREDICTION', detail: 'XGBoost Imminent Warning', icon: AlertTriangle, active: true, warning: !isRerouted },
    { id: 4, label: 'IBN CONSTRAINT CHECK', detail: 'Latency & Util SLA', icon: Target, active: true },
    { id: 5, label: 'CSPF PATH EVALUATION', detail: 'Constrained Shortest Path', icon: Compass, active: true },
    { id: 6, label: 'SR POLICY', detail: 'Segment List Formulation', icon: Route, active: isRerouted, simulated: true },
    { id: 7, label: 'REROUTE', detail: 'Simulated SR Enforcement', icon: RefreshCcw, active: isRerouted, simulated: true },
    { id: 8, label: 'ASSURANCE', detail: 'Closed-Loop Verification', icon: ShieldCheck, active: isRerouted },
  ];

  return (
    <div className="glass-panel p-3.5 rounded-xl border border-slate-800/80 mb-5">
      <div className="text-[11px] font-mono text-slate-400 uppercase tracking-wider mb-2.5 flex items-center justify-between">
        <span className="font-bold text-cyan-400">End-to-End Predictive Traffic Engineering Pipeline</span>
        <span className="text-slate-500 font-normal">FRR Network → XGBoost ML → IBN → CSPF → Simulated SR Policy</span>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-8 gap-2">
        {steps.map((s) => {
          const Icon = s.icon;
          return (
            <div 
              key={s.id} 
              className={`p-2.5 rounded-lg border flex flex-col justify-between transition-all font-mono ${
                s.warning && !isRerouted
                  ? 'bg-rose-950/40 border-rose-800 text-rose-300 animate-pulse'
                  : (s.active 
                      ? 'bg-slate-900/80 border-cyan-800/60 text-slate-200 shadow-md' 
                      : 'bg-slate-950/40 border-slate-800/40 text-slate-600')
              }`}
            >
              <div className="flex items-center justify-between mb-1">
                <span className="text-[10px] text-slate-500 font-bold">0{s.id}</span>
                <Icon className={`w-3.5 h-3.5 ${s.warning && !isRerouted ? 'text-rose-400' : (s.active ? 'text-cyan-400' : 'text-slate-600')}`} />
              </div>

              <div>
                <div className="text-[11px] font-bold tracking-tight truncate">{s.label}</div>
                <div className="text-[9.5px] text-slate-400 truncate">{s.detail}</div>
              </div>

              {s.simulated && (
                <span className="mt-1 text-[9px] px-1 py-0.2 rounded bg-purple-950 text-purple-300 border border-purple-800/50 w-fit">
                  SIMULATED
                </span>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
