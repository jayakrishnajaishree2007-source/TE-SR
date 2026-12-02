import React from 'react';
import { Activity, Server, Network, ShieldCheck, Zap, Gauge } from 'lucide-react';

export default function NetworkHealth({ isRerouted }) {
  const metrics = [
    { label: 'Active Routers', value: '10 / 10', sub: 'FRR IS-IS Mesh', color: 'text-cyan-400', icon: Server },
    { label: 'Active Links', value: '15 / 15', sub: '100% Up', color: 'text-blue-400', icon: Network },
    { label: 'Avg Network Latency', value: isRerouted ? '7.9 ms' : '14.8 ms', sub: isRerouted ? 'Improved -46%' : 'Degraded', color: isRerouted ? 'text-emerald-400' : 'text-amber-400', icon: Activity },
    { label: 'Network Packet Loss', value: isRerouted ? '0.00%' : '0.04%', sub: 'Target < 0.05%', color: 'text-emerald-400', icon: ShieldCheck },
    { label: 'Avg Mesh Util', value: isRerouted ? '26.4%' : '48.2%', sub: 'Balanced Flow', color: 'text-purple-400', icon: Gauge },
  ];

  return (
    <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
      {metrics.map((m, idx) => {
        const Icon = m.icon;
        return (
          <div key={idx} className="glass-card p-3.5 rounded-xl border border-slate-800 flex flex-col justify-between">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-mono text-slate-400">{m.label}</span>
              <Icon className={`w-4 h-4 ${m.color}`} />
            </div>

            <div>
              <div className={`text-lg font-bold font-mono tracking-tight ${m.color}`}>
                {m.value}
              </div>
              <div className="text-[10px] font-mono text-slate-500 mt-0.5">
                {m.sub}
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
}
