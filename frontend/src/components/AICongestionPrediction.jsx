import React from 'react';
import { Cpu, AlertTriangle, TrendingUp, ShieldCheck, CheckCircle2, Clock } from 'lucide-react';

export default function AICongestionPrediction({ aiMetrics, isRerouted }) {
  return (
    <div className="glass-panel rounded-2xl p-5 flex flex-col justify-between h-full">
      
      {/* Header */}
      <div>
        <div className="flex items-center justify-between mb-3">
          <div className="flex items-center space-x-2">
            <Cpu className="w-5 h-5 text-purple-400" />
            <h3 className="text-sm font-bold text-slate-100 tracking-wide">
              XGBoost ML Congestion Engine
            </h3>
          </div>
          <span className="px-2.5 py-0.5 text-[11px] font-mono rounded-full bg-purple-950/80 text-purple-300 border border-purple-800/60">
            Proactive Early Warning Horizon
          </span>
        </div>

        {/* Prediction Status Box */}
        <div className={`p-4 rounded-xl border mb-4 transition-all ${
          isRerouted 
            ? 'bg-emerald-950/40 border-emerald-800/80 text-emerald-300' 
            : 'bg-rose-950/40 border-rose-800/80 text-rose-300'
        }`}>
          <div className="flex items-start justify-between">
            <div className="flex items-center space-x-3">
              {isRerouted ? (
                <CheckCircle2 className="w-7 h-7 text-emerald-400 flex-shrink-0" />
              ) : (
                <AlertTriangle className="w-7 h-7 text-rose-400 animate-pulse flex-shrink-0" />
              )}
              <div>
                <div className="text-xs font-mono uppercase tracking-wider text-slate-400">
                  {isRerouted ? 'Congestion Mitigated' : 'Predicted Link Bottleneck'}
                </div>
                <div className="text-base font-bold tracking-tight">
                  {isRerouted ? 'Optimal Traffic Flow Restored' : 'Target: Link R3 → R6'}
                </div>
              </div>
            </div>

            <div className="text-right font-mono">
              <div className="text-xs text-slate-400">Confidence</div>
              <div className="text-base font-bold text-purple-300">{aiMetrics.confidenceScore}%</div>
            </div>
          </div>

          <div className="mt-3 grid grid-cols-2 gap-2 text-xs font-mono border-t border-slate-800/80 pt-2">
            <div>
              <span className="text-slate-400">Current Link Util:</span>
              <span className="ml-2 font-bold">{isRerouted ? '24.6%' : `${aiMetrics.currentUtil}%`}</span>
            </div>
            <div>
              <span className="text-slate-400">Forecast ((Early Warning)):</span>
              <span className={`ml-2 font-bold ${isRerouted ? 'text-emerald-400' : 'text-rose-400'}`}>
                {isRerouted ? '28.2%' : `${aiMetrics.predictedUtil15m}%`}
              </span>
            </div>
          </div>
        </div>

        {/* Feature Importance Breakdown */}
        <div className="space-y-2 mb-4">
          <div className="text-xs font-mono text-slate-400 flex justify-between">
            <span>XGBoost Feature Importance</span>
            <span>Weight Score</span>
          </div>

          {aiMetrics.featureImportances.map((item, i) => (
            <div key={i} className="space-y-1">
              <div className="flex justify-between text-[11px] font-mono text-slate-300">
                <span>{item.name}</span>
                <span className="text-purple-400 font-semibold">{(item.importance * 100).toFixed(1)}%</span>
              </div>
              <div className="w-full bg-slate-950 h-1.5 rounded-full overflow-hidden border border-slate-800">
                <div 
                  className="bg-gradient-to-r from-purple-500 to-cyan-400 h-full rounded-full transition-all duration-500"
                  style={{ width: `${item.importance * 100}%` }}
                />
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Footer Info */}
      <div className="text-[11px] font-mono text-slate-400 bg-slate-950/60 p-2.5 rounded-xl border border-slate-800 flex items-center justify-between">
        <span className="flex items-center space-x-1.5">
          <Clock className="w-3.5 h-3.5 text-cyan-400" />
          <span>Model Artifact: xgboost_imminent_congestion.json</span>
        </span>
        <span className="text-emerald-400">LOADED</span>
      </div>

    </div>
  );
}
