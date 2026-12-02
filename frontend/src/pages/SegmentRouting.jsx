import React from 'react';
import { Route, Layers, ArrowRight } from 'lucide-react';

export default function SegmentRouting({ srPolicy, isRerouted, onToggleReroute }) {
  return (
    <div className="space-y-5 font-mono">
      
      {/* Header */}
      <div className="glass-panel p-5 rounded-2xl border border-slate-800 flex items-center justify-between">
        <div>
          <div className="flex items-center space-x-2">
            <Route className="w-5 h-5 text-emerald-400" />
            <h2 className="text-base font-bold text-slate-100">Segment Routing Policy Controller</h2>
          </div>
          <p className="text-xs text-slate-400 font-sans mt-0.5">
            SRv6 / SR-MPLS Segment List Formulation & Binding SID Instantiation
          </p>
        </div>

        <span className="px-3 py-1 text-xs font-bold rounded-full bg-purple-950 text-purple-300 border border-purple-800">
          SIMULATION MODE ONLY
        </span>
      </div>

      {/* Policy Card */}
      <div className="glass-panel p-5 rounded-2xl border border-slate-800 space-y-4">
        
        <div className="flex justify-between items-center border-b border-slate-800 pb-3">
          <div>
            <div className="text-xs text-slate-500">Policy Name:</div>
            <div className="text-sm font-bold text-cyan-300">{srPolicy.policyName}</div>
          </div>
          <div>
            <div className="text-xs text-slate-500">Binding SID (BSID):</div>
            <div className="text-sm font-bold text-purple-300">{srPolicy.activeBsid}</div>
          </div>
          <div>
            <div className="text-xs text-slate-500">Target Endpoint:</div>
            <div className="text-sm font-bold text-slate-200">{srPolicy.endpoint}</div>
          </div>
        </div>

        {/* Active Segment List Stack */}
        <div className="space-y-2">
          <div className="text-xs font-bold text-slate-400">Explicit SR Segment List (H.Encaps):</div>
          
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            {(isRerouted ? srPolicy.candidatePathSids : srPolicy.currentPathSids).map((sid, idx) => (
              <div key={idx} className="bg-slate-950 p-3 rounded-xl border border-purple-900/50 text-center">
                <div className="text-[10px] text-slate-500 font-bold">SEGMENT [{idx}]</div>
                <div className="text-xs font-bold text-purple-300 mt-1">{sid}</div>
              </div>
            ))}
          </div>
        </div>

        {/* Action Controls */}
        <div className="pt-3 border-t border-slate-800 flex justify-end space-x-3">
          <button
            onClick={onToggleReroute}
            className={`px-5 py-2.5 rounded-xl font-bold text-xs flex items-center space-x-2 transition ${
              isRerouted 
                ? 'bg-slate-800 text-slate-300 hover:bg-slate-700' 
                : 'bg-emerald-500 text-slate-950 hover:bg-emerald-400 shadow-lg shadow-emerald-500/20'
            }`}
          >
            <Layers className="w-4 h-4" />
            <span>{isRerouted ? 'Simulate Policy Revert' : 'Simulate Policy Apply'}</span>
          </button>
        </div>

      </div>

    </div>
  );
}
