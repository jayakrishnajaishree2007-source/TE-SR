import React from 'react';
import { Radio, Activity, Play } from 'lucide-react';
import LiveExecutionDashboard from '../components/LiveExecutionDashboard';

export default function LiveTrafficPage({
  telemetryState,
  isRunning,
  jobStatus,
  trafficTrendHistory,
  predictionTimeline,
  onPauseTraffic,
  onResumeTraffic,
  onStopTraffic,
  onNavigateToGenerator
}) {
  const isPaused = jobStatus?.status === 'PAUSED';

  return (
    <div className="space-y-6 font-mono text-xs text-slate-100">
      
      {/* Header */}
      <div className="glass-panel p-5 rounded-2xl border border-slate-800 flex items-center justify-between shadow-xl">
        <div className="flex items-center space-x-3">
          <div className={`p-2.5 rounded-xl border ${
            isRunning ? 'bg-emerald-950/80 border-emerald-800/50 text-emerald-400' : 'bg-slate-900 border-slate-800 text-slate-400'
          }`}>
            <Radio className={`w-5 h-5 ${isRunning ? 'animate-pulse' : ''}`} />
          </div>
          <div>
            <h2 className="text-sm font-bold text-slate-100 uppercase tracking-wider">
              Live Network Traffic Execution Runner
            </h2>
            <div className="text-[10px] text-slate-400">
              Active Progressive iPerf3 Containerlab Flow & Real-Time AI Predictions
            </div>
          </div>
        </div>

        <span className={`px-3 py-1 text-xs font-bold rounded-full border flex items-center space-x-1.5 ${
          isRunning 
            ? isPaused
              ? 'bg-amber-950 text-amber-300 border-amber-800'
              : 'bg-emerald-950 text-emerald-300 border-emerald-800 animate-pulse' 
            : 'bg-slate-900 text-slate-400 border-slate-800'
        }`}>
          <span className={`w-2 h-2 rounded-full ${
            isRunning 
              ? isPaused ? 'bg-amber-400' : 'bg-emerald-400 animate-pulse' 
              : 'bg-slate-500'
          }`}></span>
          <span>{isRunning ? (isPaused ? 'RAMP PAUSED' : 'FLOW ACTIVE') : 'STANDBY (NO ACTIVE FLOW)'}</span>
        </span>
      </div>

      {!isRunning && !isPaused ? (
        <div className="glass-panel p-12 rounded-2xl border border-slate-800 text-center space-y-4 shadow-xl">
          <Activity className="w-10 h-10 text-slate-600 animate-pulse mx-auto" />
          <div className="space-y-1">
            <h3 className="text-base font-bold text-slate-300">No iPerf3 Traffic Running Currently</h3>
            <p className="text-xs text-slate-500 font-sans max-w-md mx-auto">
              Launch a progressive traffic ramp from the Traffic Generator control panel to initiate controlled stage growth and live XGBoost early predictions.
            </p>
          </div>
          <button
            onClick={onNavigateToGenerator}
            className="px-5 py-2.5 bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold rounded-xl shadow-lg shadow-amber-500/20 transition inline-flex items-center space-x-2"
          >
            <Play className="w-4 h-4 fill-current" />
            <span>Go to Traffic Generator</span>
          </button>
        </div>
      ) : (
        <LiveExecutionDashboard
          jobStatus={jobStatus}
          telemetryState={telemetryState}
          trafficTrendHistory={trafficTrendHistory}
          predictionTimeline={predictionTimeline}
          onPauseTraffic={onPauseTraffic}
          onResumeTraffic={onResumeTraffic}
          onStopTraffic={onStopTraffic}
        />
      )}

    </div>
  );
}
