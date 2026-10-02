import React from 'react';
import { 
  Zap, 
  Radio, 
  Activity,
  Cpu,
  Layers,
  Sliders,
  Server,
  Sparkles
} from 'lucide-react';

export default function Sidebar({ activeTab, setActiveTab }) {
  const mainNavItems = [
    { 
      id: 'generator', 
      label: 'TRAFFIC GENERATOR', 
      icon: Zap, 
      desc: 'Progressive Ramp Controls',
      badge: 'STAGES 1-8'
    },
    { 
      id: 'live', 
      label: 'LIVE FLOW RUNNER', 
      icon: Radio, 
      desc: 'Real-time Chart & Stages',
      badge: 'LIVE IPERF3'
    },
    { 
      id: 'telemetry', 
      label: 'REAL TELEMETRY', 
      icon: Activity, 
      desc: '20 Interface Metrics',
      badge: 'SAMPLER'
    },
  ];

  return (
    <aside className="w-64 bg-[#070b14] border-r border-slate-800/80 flex flex-col justify-between flex-shrink-0 h-screen sticky top-0 font-mono select-none z-40">
      
      <div>
        {/* Top Logo / Brand Header */}
        <div className="p-4 border-b border-slate-800/80 flex items-center space-x-3 bg-gradient-to-r from-amber-950/30 via-slate-900/40 to-transparent">
          <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-amber-500 via-orange-500 to-amber-600 flex items-center justify-center shadow-lg shadow-amber-500/25 flex-shrink-0">
            <Zap className="w-5 h-5 text-slate-950 stroke-[2.5]" />
          </div>
          <div className="min-w-0">
            <div className="text-sm font-bold text-slate-100 tracking-wider flex items-center gap-1.5">
              <span>TRAFFIC ENGINE</span>
            </div>
            <div className="text-[10px] text-amber-400 font-sans font-medium flex items-center gap-1">
              <Sparkles className="w-2.5 h-2.5 text-amber-400" />
              <span>Predictive Generator</span>
            </div>
          </div>
        </div>

        {/* Navigation Links */}
        <nav className="p-3 space-y-2">
          <div className="text-[9.5px] font-bold text-slate-500 px-3 py-1 uppercase tracking-widest flex items-center justify-between">
            <span>Control Modules</span>
            <span className="text-[8px] bg-slate-900 text-slate-400 px-1.5 py-0.5 rounded border border-slate-800">W2-NOC</span>
          </div>
          
          {mainNavItems.map((item) => {
            const Icon = item.icon;
            const isActive = activeTab === item.id;

            return (
              <button
                key={item.id}
                onClick={() => setActiveTab(item.id)}
                className={`w-full flex items-center space-x-3 px-3.5 py-3 rounded-2xl text-xs font-semibold transition-all group ${
                  isActive
                    ? 'bg-gradient-to-r from-amber-950/90 via-slate-900 to-slate-950 text-amber-300 border border-amber-500/50 shadow-xl shadow-amber-950/40'
                    : 'text-slate-400 hover:text-slate-200 hover:bg-slate-900/60 border border-transparent'
                }`}
              >
                <div className={`p-2 rounded-xl transition-all ${
                  isActive 
                    ? 'bg-amber-500/20 text-amber-400 border border-amber-500/40 shadow-sm' 
                    : 'bg-slate-900/80 text-slate-500 group-hover:text-slate-300 border border-slate-800/80'
                }`}>
                  <Icon className="w-4 h-4" />
                </div>
                
                <div className="text-left min-w-0 flex-1">
                  <div className="flex items-center justify-between">
                    <div className="font-bold text-[11.5px] truncate">{item.label}</div>
                  </div>
                  <div className="text-[9.5px] text-slate-500 font-sans truncate">{item.desc}</div>
                </div>

                {isActive && (
                  <span className="w-2 h-2 rounded-full bg-amber-400 shadow-[0_0_10px_#f59e0b] flex-shrink-0" />
                )}
              </button>
            );
          })}
        </nav>
      </div>

      {/* Footer / Environment Status Capsule */}
      <div className="p-4 border-t border-slate-800/80 space-y-2 bg-[#050811]/90">
        <div className="bg-slate-950/80 rounded-xl p-2.5 border border-slate-800/80 space-y-1.5">
          <div className="flex items-center justify-between text-[10px] text-slate-400">
            <span className="flex items-center gap-1">
              <Server className="w-3 h-3 text-cyan-400" />
              <span>CONTAINERLAB</span>
            </span>
            <span className="text-emerald-400 font-bold flex items-center space-x-1">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>
              <span>10 ROUTERS</span>
            </span>
          </div>

          <div className="flex items-center justify-between text-[9px] text-slate-500 font-sans border-t border-slate-900 pt-1">
            <span>FastAPI Controller:</span>
            <span className="font-mono text-cyan-400">localhost:8000</span>
          </div>
        </div>
      </div>

    </aside>
  );
}
