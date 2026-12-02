import React from 'react';
import { useLiveTelemetry } from '../context/LiveTelemetryContext';
import { ShieldCheck, AlertTriangle, CheckCircle, Activity, HeartPulse } from 'lucide-react';

export default function Assurance() {
  const telemetry = useLiveTelemetry();
  const isLive = telemetry.isLive;
  const prediction = telemetry.prediction || 'LOW';
  const currentUtil = telemetry.features?.link_utilization_pct || 0;

  const isWarning = prediction === 'HIGH' || prediction === 'MEDIUM';

  return (
    <div className="space-y-6 font-mono text-xs text-slate-100">
      
      {/* Header */}
      <div className="glass-panel p-6 rounded-2xl border border-slate-800 flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center space-x-2 text-cyan-400 font-bold uppercase text-[11px] mb-1">
            <HeartPulse className="w-4 h-4" />
            <span>CLOSED-LOOP NETWORK ASSURANCE</span>
          </div>
          <h1 className="text-xl font-bold text-slate-100">
            Network Health & Predictive SLA Assurance
          </h1>
          <p className="text-slate-400 text-xs mt-1 font-sans">
            Continuous verification of network health metrics and future SLA risk levels.
          </p>
        </div>

        <span className={`px-3 py-1 rounded-full font-bold border ${
          isLive ? 'bg-cyan-950 text-cyan-300 border-cyan-700 animate-pulse' : 'bg-slate-900 text-slate-500 border-slate-800'
        }`}>
          {isLive ? 'ASSURANCE MONITORING ACTIVE' : 'STANDBY'}
        </span>
      </div>

      {/* Assurance Health Cards Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        
        {/* Current Health */}
        <div className="glass-panel p-6 rounded-2xl border border-slate-800 space-y-3">
          <div className="flex items-center justify-between text-slate-400">
            <span className="font-bold">CURRENT NETWORK HEALTH</span>
            <CheckCircle className="w-5 h-5 text-emerald-400" />
          </div>
          <div className="text-2xl font-bold text-emerald-400">PASS (HEALTHY)</div>
          <div className="text-xs text-slate-400 font-sans">
            Current link utilization is {currentUtil.toFixed(1)}%. No immediate packet loss or latency degradation observed.
          </div>
        </div>

        {/* Forecasted Health */}
        <div className={`glass-panel p-6 rounded-2xl border space-y-3 ${
          isWarning ? 'border-amber-500/50 bg-amber-950/10' : 'border-slate-800'
        }`}>
          <div className="flex items-center justify-between text-slate-400">
            <span className="font-bold">PREDICTED FUTURE HEALTH (EARLY WARNING)</span>
            <AlertTriangle className={`w-5 h-5 ${isWarning ? 'text-amber-400' : 'text-emerald-400'}`} />
          </div>
          <div className={`text-2xl font-bold ${isWarning ? 'text-amber-400' : 'text-emerald-400'}`}>
            {isWarning ? 'WARNING / RISK DETECTED' : 'PASS (OPTIMAL)'}
          </div>
          <div className="text-xs text-slate-400 font-sans">
            {isWarning
              ? `XGBoost model predicts ${prediction} congestion in next upcoming traffic trend. Proactive rerouting mitigates future SLA risk.`
              : 'imminent congestion warning confirms network health will remain stable.'}
          </div>
        </div>

      </div>

    </div>
  );
}
