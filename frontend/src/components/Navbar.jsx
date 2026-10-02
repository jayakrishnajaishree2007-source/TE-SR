import React, { useState, useEffect } from 'react';
import { Activity, Radio, Network, Compass, ShieldCheck } from 'lucide-react';
import { useLiveTelemetry } from '../context/LiveTelemetryContext';

export default function Navbar() {
  const [time, setTime] = useState(new Date().toLocaleTimeString());
  const telemetry = useLiveTelemetry();
  const isLive = telemetry?.isLive;
  const prediction = telemetry?.prediction || 'LOW';

  useEffect(() => {
    const timer = setInterval(() => setTime(new Date().toLocaleTimeString()), 1000);
    return () => clearInterval(timer);
  }, []);

  return (
    <header className="sticky top-0 z-50 glass-panel border-b border-slate-800/80 px-6 py-3.5 bg-[#090e1a]/85 backdrop-blur-xl">
      <div className="max-w-7xl mx-auto flex flex-wrap items-center justify-between gap-4">
        
        {/* Left Branding */}
        <div className="flex items-center space-x-3.5">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-cyan-500 via-blue-600 to-indigo-600 flex items-center justify-center shadow-lg shadow-cyan-500/25">
            <Network className="w-5 h-5 text-slate-950 stroke-[2.5]" />
          </div>
          <div>
            <div className="flex items-center space-x-2">
              <h1 className="text-base font-black tracking-wider text-slate-100 uppercase">
                Predictive Traffic Engineering NOC
              </h1>
              <span className="px-2 py-0.5 text-[9.5px] font-mono font-extrabold rounded-full bg-cyan-950 text-cyan-300 border border-cyan-800 shadow-sm">
                XGBoost ML Core
              </span>
            </div>
            <p className="text-[11px] text-slate-400 font-sans">
              Proactive Congestion Early Warning & FRRouting IS-IS Link-State Mesh
            </p>
          </div>
        </div>

        {/* Center Live Badges */}
        <div className="hidden lg:flex items-center space-x-3 font-mono text-xs">
          <div className="flex items-center space-x-2 px-3 py-1.5 rounded-xl bg-slate-900/90 border border-slate-800 shadow-sm">
            <Activity className="w-4 h-4 text-emerald-400 animate-pulse" />
            <span className="text-slate-400 text-[11px]">IS-IS Mesh:</span>
            <span className="text-emerald-400 font-bold text-[11px]">CONVERGED (L2)</span>
          </div>

          <div className={`flex items-center space-x-2 px-3 py-1.5 rounded-xl border transition-all shadow-sm ${
            isLive 
              ? (prediction === 'HIGH' 
                  ? 'bg-rose-950/80 border-rose-800 text-rose-300 animate-pulse'
                  : (prediction === 'MEDIUM'
                      ? 'bg-amber-950/80 border-amber-800 text-amber-300 animate-pulse'
                      : 'bg-emerald-950/80 border-emerald-800 text-emerald-300'))
              : 'bg-slate-900/80 border-slate-800 text-slate-400'
          }`}>
            <Radio className="w-3.5 h-3.5 text-cyan-400" />
            <span className="text-slate-400 text-[11px]">AI Forecast:</span>
            <span className="font-extrabold text-[11px]">{isLive ? `PREDICTED ${prediction}` : 'STANDBY (NO FLOW)'}</span>
          </div>
        </div>

        {/* Right System Info */}
        <div className="flex items-center space-x-3.5">
          <div className="text-right font-mono text-xs hidden sm:block">
            <div className="text-slate-200 font-bold text-xs">{time}</div>
            <div className="text-emerald-400 text-[10px] flex items-center justify-end gap-1 font-bold">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
              <span>Containerlab Live</span>
            </div>
          </div>
        </div>

      </div>
    </header>
  );
}
