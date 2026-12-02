import React from 'react';
import { Sliders, Server, Cpu, Activity, Route, Code } from 'lucide-react';

export default function System() {
  const components = [
    { name: 'Containerlab Topology', status: 'CONFIGURED', detail: '10 FRR Router Mesh (R1-R10, 15 Links)', icon: Server, color: 'text-emerald-400' },
    { name: 'FRR Router Runtimes', status: 'CONFIGURED', detail: 'frrouting/frr:latest containers', icon: Server, color: 'text-emerald-400' },
    { name: 'IS-IS Dynamic Routing', status: 'CONVERGED', detail: 'Area 49.0001 (IPv4 / IPv6 reachable)', icon: Activity, color: 'text-emerald-400' },
    { name: 'XGBoost ML Artifact', status: 'MODEL LOADED', detail: 'xgboost_imminent_congestion.json (20 features)', icon: Cpu, color: 'text-purple-400' },
    { name: 'Backend API Service', status: 'DEVELOPMENT', detail: 'Telemetry collector & IBN endpoint skeleton', icon: Code, color: 'text-amber-400' },
    { name: 'Segment Routing Deployment', status: 'SIMULATION ONLY', detail: 'UI simulation active (no live FRR SR config)', icon: Route, color: 'text-purple-400' },
  ];

  return (
    <div className="space-y-5 font-mono">
      
      {/* Header */}
      <div className="glass-panel p-5 rounded-2xl border border-slate-800">
        <div className="flex items-center space-x-2">
          <Sliders className="w-5 h-5 text-purple-400" />
          <h2 className="text-base font-bold text-slate-100">System Technical Operational Status</h2>
        </div>
        <p className="text-xs text-slate-400 font-sans mt-0.5">
          Infrastructure component readiness & runtime state
        </p>
      </div>

      {/* Status Table Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {components.map((c, idx) => {
          const Icon = c.icon;
          return (
            <div key={idx} className="glass-card p-5 rounded-2xl border border-slate-800 flex items-start justify-between">
              <div className="space-y-1">
                <div className="flex items-center space-x-2">
                  <Icon className={`w-4 h-4 ${c.color}`} />
                  <span className="text-xs font-bold text-slate-200">{c.name}</span>
                </div>
                <div className="text-[11px] text-slate-400 font-sans">{c.detail}</div>
              </div>

              <span className={`px-2.5 py-1 text-[10px] font-bold rounded-full border bg-slate-950 ${c.color} border-slate-800`}>
                {c.status}
              </span>
            </div>
          );
        })}
      </div>

    </div>
  );
}
