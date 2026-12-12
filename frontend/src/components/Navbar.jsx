import React, { useState, useEffect } from 'react';
import { Activity, Radio, Network } from 'lucide-react';
import { useLiveTelemetry } from '../context/LiveTelemetryContext';
import { CongestionBadge } from './ui/NocUI';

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
    <header className="sticky top-0 z-40 border-b border-slate-800 px-6 py-3 bg-[#090e1a]/95 backdrop-blur-md">
      <div className="max-w-7xl mx-auto flex flex-wrap items-center justify-between gap-4">
        {/* Left Branding */}
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-lg bg-slate-800 border border-slate-700 flex items-center justify-center text-sky-400">
            <Network className="w-5 h-5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-sm font-semibold tracking-wide text-slate-100 uppercase">
                SR-TE Network Operations Center
              </h1>
              <span className="px-2 py-0.5 text-[10px] font-mono font-medium rounded bg-slate-800 text-sky-400 border border-slate-700">
                ML Traffic Engineering
              </span>
            </div>
            <p className="text-[11px] text-slate-400">
              Congestion Classification &amp; FRRouting IS-IS Segment Routing
            </p>
          </div>
        </div>

        {/* Center Operational Status */}
        <div className="hidden lg:flex items-center gap-3 font-mono text-xs">
          <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-800">
            <Activity className="w-3.5 h-3.5 text-emerald-400" />
            <span className="text-slate-400 text-[11px]">IS-IS Mesh:</span>
            <span className="text-emerald-400 font-semibold text-[11px]">L2 CONVERGED</span>
          </div>

          <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-800">
            <Radio className="w-3.5 h-3.5 text-sky-400" />
            <span className="text-slate-400 text-[11px]">Congestion Classification:</span>
            {isLive ? (
              <CongestionBadge level={prediction} />
            ) : (
              <span className="text-slate-400 font-semibold text-[11px]">STANDBY</span>
            )}
          </div>
        </div>

        {/* Right System Clock & Environment */}
        <div className="flex items-center gap-3">
          <div className="text-right font-mono text-xs hidden sm:block">
            <div className="text-slate-200 font-semibold text-xs tabular-nums">{time}</div>
            <div className="text-slate-400 text-[10px] flex items-center justify-end gap-1.5">
              <span className={`w-1.5 h-1.5 rounded-full ${isLive ? 'bg-emerald-400' : 'bg-slate-500'}`} />
              <span>{isLive ? 'Telemetry Active' : 'Containerlab Ready'}</span>
            </div>
          </div>
        </div>
      </div>
    </header>
  );
}
