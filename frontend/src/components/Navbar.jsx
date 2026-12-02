import React, { useEffect, useState } from 'react';
import { Menu, ChevronRight } from 'lucide-react';
import { useLiveTelemetry } from '../context/LiveTelemetryContext';
import { findNavItem } from '../config/navigation';

const FORECAST_STYLE = {
  HIGH: 'badge-danger',
  MEDIUM: 'badge-warning',
  LOW: 'badge-success',
};

export default function Navbar({ activeTab, onOpenMenu }) {
  const [now, setNow] = useState(() => new Date());
  const telemetry = useLiveTelemetry();
  const isLive = telemetry?.isLive;
  const prediction = telemetry?.prediction || 'LOW';
  const nav = findNavItem(activeTab);
  const online = telemetry?.backendOnline;

  useEffect(() => {
    const t = setInterval(() => setNow(new Date()), 1000);
    return () => clearInterval(t);
  }, []);

  return (
    <header className="h-14 shrink-0 flex items-center gap-3 px-4 lg:px-6 border-b border-line bg-[#0c111a]/90 backdrop-blur supports-[backdrop-filter]:bg-[#0c111a]/75 z-30">
      <button className="btn-ghost w-8 px-0 lg:hidden" onClick={onOpenMenu} aria-label="Open menu">
        <Menu className="w-5 h-5" />
      </button>

      {/* Breadcrumb */}
      <nav aria-label="Breadcrumb" className="flex items-center gap-1.5 min-w-0 text-sm">
        {nav && (
          <>
            <span className="text-slate-500 hidden sm:inline">{nav.group.label}</span>
            <ChevronRight className="w-3.5 h-3.5 text-slate-600 hidden sm:inline shrink-0" />
            <span className="text-slate-100 font-medium truncate">{nav.item.label}</span>
          </>
        )}
      </nav>

      <div className="ml-auto flex items-center gap-2">
        <span
          className={`hidden md:inline-flex ${online ? 'badge-success' : online === false ? 'badge-danger' : 'badge-neutral'}`}
          title="Connection to the lab backend (FastAPI on port 8000)"
        >
          <span className="dot bg-current" />
          {online ? 'Lab connected' : online === false ? 'Lab offline' : 'Connecting…'}
        </span>
        <span
          className={`hidden md:inline-flex ${isLive ? FORECAST_STYLE[prediction] || 'badge-neutral' : 'badge-neutral'}`}
          title="Congestion forecast from the live model"
        >
          <span className={`dot ${isLive ? 'bg-current animate-pulse' : 'bg-slate-500'}`} />
          {isLive ? `Forecast: ${prediction.toLowerCase()} congestion` : 'Forecast: no live traffic'}
        </span>
        <div className="hidden sm:block pl-3 ml-1 border-l border-line font-mono text-xs text-slate-400 tabular-nums">
          {now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })}
        </div>
      </div>
    </header>
  );
}
