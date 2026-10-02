import React from 'react';
import { Route, Layers, ArrowRight, CheckCircle2, ShieldAlert } from 'lucide-react';

export default function SegmentRoutingPanel({ srPolicy, isRerouted, onToggleReroute }) {
  return (
    <div className="glass-panel rounded-2xl p-5 flex flex-col justify-between h-full">
      
      <div>
        {/* Header */}
        <div className="flex items-center justify-between mb-3">
          <div className="flex items-center space-x-2">
            <Route className="w-5 h-5 text-emerald-400" />
            <h3 className="text-sm font-bold text-slate-100 tracking-wide">
              Segment Routing Controller (SRv6)
            </h3>
          </div>
          <span className="px-2.5 py-0.5 text-[11px] font-mono rounded-full bg-emerald-950/80 text-emerald-300 border border-emerald-800/60">
            Binding SID: {srPolicy.activeBsid}
          </span>
        </div>

        {/* Current vs Candidate Path Box */}
        <div className="space-y-3 font-mono text-xs mb-4">
          
          {/* Active Path Box */}
          <div className={`p-3 rounded-xl border ${
            isRerouted ? 'bg-emerald-950/30 border-emerald-800/60' : 'bg-rose-950/30 border-rose-800/60'
          }`}>
            <div className="flex justify-between text-slate-400 mb-1">
              <span>Active Forwarding Path:</span>
              <span className={isRerouted ? 'text-emerald-400 font-bold' : 'text-rose-400 font-bold'}>
                {isRerouted ? 'OPTIMAL REROUTE' : 'CONGESTION WARNING'}
              </span>
            </div>

            <div className="flex items-center space-x-1 font-bold text-slate-200 text-sm py-1">
              {(isRerouted ? srPolicy.candidatePath : srPolicy.currentPath).map((router, i, arr) => (
                <React.Fragment key={i}>
                  <span className="px-2 py-0.5 rounded bg-slate-900 border border-slate-700 text-cyan-300">
                    {router}
                  </span>
                  {i < arr.length - 1 && <ArrowRight className="w-3.5 h-3.5 text-slate-500" />}
                </React.Fragment>
              ))}
            </div>
          </div>

          {/* Segment List SID Stack */}
          <div className="bg-slate-950 p-3 rounded-xl border border-slate-800">
            <div className="text-[11px] text-slate-500 mb-1.5 flex justify-between">
              <span>Active SRv6 Segment List (H.Encaps):</span>
              <span className="text-slate-400">{isRerouted ? '4 Hops' : '4 Hops'}</span>
            </div>
            
            <div className="flex flex-wrap gap-1.5 text-[10px]">
              {(isRerouted ? srPolicy.candidatePathSids : srPolicy.currentPathSids).map((sid, idx) => (
                <span key={idx} className="px-2 py-1 rounded bg-slate-900 text-purple-300 border border-purple-800/50">
                  [{idx}] {sid}
                </span>
              ))}
            </div>
          </div>

        </div>
      </div>

      {/* SR Action Toggle */}
      <button
        onClick={onToggleReroute}
        className={`w-full py-2.5 rounded-xl font-bold font-mono text-xs flex items-center justify-center space-x-2 transition-all shadow-lg ${
          isRerouted
            ? 'bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700'
            : 'bg-gradient-to-r from-emerald-500 to-cyan-500 hover:brightness-110 text-slate-950 shadow-emerald-500/20'
        }`}
      >
        <Layers className="w-4 h-4" />
        <span>{isRerouted ? 'Revert to Primary SR Policy' : 'Apply Recommended SR Reroute'}</span>
      </button>

    </div>
  );
}
