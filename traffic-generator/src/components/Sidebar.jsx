import React from 'react';
import { Zap, Radio, Activity, ExternalLink } from 'lucide-react';

const NAV = [
  { id: 'generator', label: 'Traffic generator', icon: Zap, desc: 'Ramp controls' },
  { id: 'live', label: 'Live flow runner', icon: Radio, desc: 'Stages and live chart' },
  { id: 'telemetry', label: 'Network telemetry', icon: Activity, desc: 'Interface counters' },
];

const CONSOLE_URL = import.meta.env.VITE_CONSOLE_URL || 'http://localhost:3000';

export default function Sidebar({ activeTab, setActiveTab }) {
  return (
    <aside className="w-[248px] shrink-0 h-screen flex flex-col border-r border-line bg-[#0c111a] select-none z-40">
      <div className="h-14 px-4 flex items-center gap-3 border-b border-line">
        <div className="w-8 h-8 rounded-lg bg-amber-500 flex items-center justify-center">
          <Zap className="w-[18px] h-[18px] text-slate-950" strokeWidth={2.25} />
        </div>
        <div className="min-w-0">
          <div className="text-sm font-semibold text-slate-100 leading-tight">Traffic Engine</div>
          <div className="text-2xs text-slate-500 leading-tight">TE-SR predictive generator</div>
        </div>
      </div>

      <nav className="flex-1 px-3 py-4">
        <div className="px-3 mb-1.5 eyebrow text-slate-500">Control</div>
        <div className="space-y-0.5">
          {NAV.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setActiveTab(item.id)}
                aria-current={active ? 'page' : undefined}
                className={`group relative w-full flex items-center gap-3 h-11 px-3 rounded-lg text-left transition-colors ${
                  active ? 'bg-[rgba(79,118,240,0.14)] text-white' : 'text-slate-400 hover:text-slate-100 hover:bg-white/[0.04]'
                }`}
              >
                {active && <span className="absolute left-0 top-2 bottom-2 w-[3px] rounded-r bg-brand-400" />}
                <Icon className={`w-[18px] h-[18px] shrink-0 ${active ? 'text-brand-300' : 'text-slate-500 group-hover:text-slate-300'}`} strokeWidth={1.75} />
                <div className="min-w-0">
                  <div className={`text-[13px] leading-tight truncate ${active ? 'font-medium' : ''}`}>{item.label}</div>
                  <div className="text-2xs text-slate-500 leading-tight truncate">{item.desc}</div>
                </div>
              </button>
            );
          })}
        </div>
      </nav>

      <div className="px-3 py-3 border-t border-line space-y-2">
        <a
          href={CONSOLE_URL}
          target="_blank"
          rel="noreferrer"
          className="group flex items-center gap-3 h-9 px-3 rounded-lg text-[13px] text-slate-400 hover:text-slate-100 hover:bg-white/[0.04]"
        >
          <svg viewBox="0 0 24 24" className="w-[18px] h-[18px] text-slate-500" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" aria-hidden="true">
            <circle cx="5" cy="6" r="2" /><circle cx="19" cy="6" r="2" /><circle cx="12" cy="18" r="2" />
            <path d="M7 6h10M6 8l5 8.5M18 8l-5 8.5" />
          </svg>
          <span className="flex-1">TE-SR Console</span>
          <ExternalLink className="w-3.5 h-3.5 text-slate-600" />
        </a>
        <div className="mx-1 px-3 py-2.5 rounded-lg bg-surface-2 border border-line text-2xs text-slate-400 space-y-1">
          <div className="flex justify-between"><span>Containerlab</span><span className="text-slate-200">10 routers</span></div>
          <div className="flex justify-between"><span>Controller</span><span className="font-mono text-slate-300">localhost:8000</span></div>
        </div>
      </div>
    </aside>
  );
}
