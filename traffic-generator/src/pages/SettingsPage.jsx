import React from 'react';
import { Sliders, Server, CheckCircle2, ShieldCheck } from 'lucide-react';

export default function SettingsPage() {
  return (
    <div className="space-y-6 font-mono text-xs text-slate-100">
      
      {/* Header */}
      <div className="glass-panel p-5 rounded-2xl border border-slate-800 flex items-center justify-between shadow-xl">
        <div className="flex items-center space-x-3">
          <div className="p-2.5 rounded-xl bg-purple-950/80 border border-purple-800/50 text-purple-400">
            <Sliders className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-sm font-bold text-slate-100 uppercase tracking-wider">
              Traffic Controller System Configuration
            </h2>
            <div className="text-[10px] text-slate-400">
              API Controller Endpoints & Containerlab Runtime Parameters
            </div>
          </div>
        </div>
      </div>

      {/* Settings Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        
        {/* Backend Endpoints */}
        <div className="glass-panel p-5 rounded-2xl border border-slate-800 space-y-4 shadow-xl">
          <h3 className="text-xs font-bold text-cyan-400 uppercase border-b border-slate-800 pb-2.5">
            Backend API Parameters
          </h3>

          <div className="space-y-3">
            <div>
              <label className="block text-slate-400 font-bold mb-1">FastAPI Controller Host</label>
              <input
                type="text"
                readOnly
                value="http://localhost:8000"
                className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-cyan-300 font-bold outline-none"
              />
            </div>

            <div>
              <label className="block text-slate-400 font-bold mb-1">Telemetry Poll Interval (ms)</label>
              <input
                type="text"
                readOnly
                value="1500 ms"
                className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-slate-200 font-bold outline-none"
              />
            </div>

            <div>
              <label className="block text-slate-400 font-bold mb-1">Maximum Throughput Ceiling</label>
              <input
                type="text"
                readOnly
                value="950 Mbps"
                className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-slate-200 font-bold outline-none"
              />
            </div>
          </div>
        </div>

        {/* Containerlab Runtime Status */}
        <div className="glass-panel p-5 rounded-2xl border border-slate-800 space-y-4 shadow-xl">
          <h3 className="text-xs font-bold text-amber-400 uppercase border-b border-slate-800 pb-2.5 flex items-center justify-between">
            <span>Containerlab Docker Topology</span>
            <span className="text-emerald-400 text-[10px] flex items-center space-x-1">
              <CheckCircle2 className="w-3.5 h-3.5" />
              <span>ACTIVE</span>
            </span>
          </h3>

          <div className="space-y-2 text-[11px]">
            <div className="flex justify-between p-2 rounded-lg bg-slate-950 border border-slate-900">
              <span className="text-slate-400">Total Nodes:</span>
              <span className="font-bold text-slate-100">10 Routers (R1 – R10)</span>
            </div>

            <div className="flex justify-between p-2 rounded-lg bg-slate-950 border border-slate-900">
              <span className="text-slate-400">Total Physical Trunks:</span>
              <span className="font-bold text-slate-100">15 Links (1000 Mbps each)</span>
            </div>

            <div className="flex justify-between p-2 rounded-lg bg-slate-950 border border-slate-900">
              <span className="text-slate-400">Traffic Generator Engine:</span>
              <span className="font-bold text-cyan-300">iPerf3 (Containerlab Exec)</span>
            </div>

            <div className="flex justify-between p-2 rounded-lg bg-slate-950 border border-slate-900">
              <span className="text-slate-400">Model Inference:</span>
              <span className="font-bold text-purple-300">XGBoost 20-Feature Classifier</span>
            </div>
          </div>
        </div>

      </div>

    </div>
  );
}
