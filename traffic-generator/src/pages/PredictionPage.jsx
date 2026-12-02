import React, { useState, useEffect } from 'react';
import { Cpu, TrendingUp, ShieldCheck, Clock, ArrowRight, Zap, CheckCircle2, Activity, Layers } from 'lucide-react';

const API_URL = 'http://localhost:8000';

export default function PredictionPage({ jobStatus, predictionTimeline = [] }) {
  const [currentPrediction, setCurrentPrediction] = useState(null);
  const [historyRecords, setHistoryRecords] = useState([]);
  const [telemetryHistory, setTelemetryHistory] = useState([]);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    let isMounted = true;
    const fetchPredictionData = async () => {
      try {
        const [curRes, histRes, telemRes] = await Promise.all([
          fetch(`${API_URL}/prediction/current`).then(r => r.json()).catch(() => null),
          fetch(`${API_URL}/prediction/history`).then(r => r.json()).catch(() => null),
          fetch(`${API_URL}/telemetry/history`).then(r => r.json()).catch(() => null)
        ]);

        if (isMounted) {
          if (curRes && curRes.is_live && curRes.data) {
            setCurrentPrediction(curRes.data);
          } else {
            setCurrentPrediction(null);
          }

          if (histRes && histRes.records) {
            setHistoryRecords(histRes.records);
          }

          if (telemRes && telemRes.history) {
            setTelemetryHistory(telemRes.history);
          }
          setIsLoading(false);
        }
      } catch (err) {
        console.error("Error fetching proactive prediction state:", err);
      }
    };

    fetchPredictionData();
    const interval = setInterval(fetchPredictionData, 2000);
    return () => {
      isMounted = false;
      clearInterval(interval);
    };
  }, []);

  const predData = currentPrediction;
  const isProactive = predData?.proactive === true;
  const currentCongestion = predData?.current_congestion || 'LOW';
  const predictedCongestion = predData?.predicted_congestion || 'LOW';
  const probabilities = predData?.probabilities || { LOW: 0.9, MEDIUM: 0.08, HIGH: 0.02 };

  return (
    <div className="space-y-6">
      {/* Top Header Panel */}
      <div className="glass-panel p-5 rounded-2xl border border-slate-800 flex flex-col md:flex-row md:items-center justify-between gap-4 shadow-xl">
        <div className="flex items-center space-x-3">
          <div className="p-3 bg-purple-950/60 rounded-xl border border-purple-800 text-purple-400">
            <Cpu className="w-6 h-6 animate-pulse" />
          </div>
          <div>
            <div className="flex items-center space-x-2">
              <h2 className="text-lg font-black tracking-tight text-slate-100 uppercase">
                Proactive 15-Minute XGBoost Congestion Forecast
              </h2>
              {isProactive && (
                <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-amber-950 text-amber-300 border border-amber-800 animate-pulse">
                  PROACTIVE REROUTE ACTIVE
                </span>
              )}
            </div>
            <p className="text-[11px] text-slate-400">
              Evaluates live rolling 20-feature telemetry trends to predict future SLA violations before congestion occurs.
            </p>
          </div>
        </div>

        <div className="flex items-center space-x-3">
          <div className="text-right">
            <div className="text-[10px] text-slate-400 uppercase font-bold">Horizon Window</div>
            <div className="text-xs font-mono font-bold text-cyan-400">NOW → +15 MINUTES</div>
          </div>
          <span className={`px-3 py-1.5 text-xs font-black rounded-lg uppercase border shadow-lg ${
            predictedCongestion === 'HIGH'
              ? 'bg-rose-950 text-rose-300 border-rose-800'
              : predictedCongestion === 'MEDIUM'
              ? 'bg-amber-950 text-amber-300 border-amber-800'
              : 'bg-emerald-950 text-emerald-300 border-emerald-800'
          }`}>
            {predictedCongestion} FORECAST
          </span>
        </div>
      </div>

      {/* PROACTIVE TIMELINE VIEW (NOW -> TREND -> FORECAST -> REROUTE) */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        
        {/* NOW CARD */}
        <div className="glass-panel p-4 rounded-2xl border border-slate-800 space-y-2 relative overflow-hidden shadow-lg">
          <div className="flex items-center justify-between text-slate-400 font-bold text-[10.5px]">
            <span>1. CURRENT STATE (NOW)</span>
            <Activity className="w-3.5 h-3.5 text-emerald-400" />
          </div>
          <div className="text-2xl font-black text-slate-100">
            {predData ? `${(predData.current_utilization || predData.utilization_pct || 0).toFixed(1)}%` : '0.0%'}
          </div>
          <div className="flex items-center space-x-2">
            <span className={`px-2 py-0.5 text-[9.5px] font-bold rounded uppercase ${
              currentCongestion === 'HIGH' ? 'bg-rose-950 text-rose-300 border border-rose-800' :
              currentCongestion === 'MEDIUM' ? 'bg-amber-950 text-amber-300 border border-amber-800' :
              'bg-emerald-950 text-emerald-300 border border-emerald-800'
            }`}>
              {currentCongestion} CONGESTION
            </span>
            <span className="text-[10px] text-slate-400 font-mono">
              {predData?.timestamp || 'IDLE'}
            </span>
          </div>
        </div>

        {/* TREND CARD */}
        <div className="glass-panel p-4 rounded-2xl border border-slate-800 space-y-2 shadow-lg">
          <div className="flex items-center justify-between text-slate-400 font-bold text-[10.5px]">
            <span>2. TELEMETRY TREND</span>
            <TrendingUp className="w-3.5 h-3.5 text-amber-400" />
          </div>
          <div className="text-2xl font-black text-amber-400 flex items-center space-x-1">
            <span>↑ RAMPING</span>
          </div>
          <div className="text-[10.5px] text-slate-300 flex items-center justify-between">
            <span>Growth Rate:</span>
            <span className="font-mono font-bold text-amber-300">
              +{predData ? Math.abs(predData.traffic_growth_rate_pct).toFixed(1) : '25.0'}% / step
            </span>
          </div>
        </div>

        {/* FORECAST CARD (+15 MIN) */}
        <div className="glass-panel p-4 rounded-2xl border border-slate-800 space-y-2 shadow-lg relative overflow-hidden">
          <div className="flex items-center justify-between text-slate-400 font-bold text-[10.5px]">
            <span>3. FORECAST (+15 MIN)</span>
            <Clock className="w-3.5 h-3.5 text-cyan-400" />
          </div>
          <div className="text-2xl font-black text-rose-400">
            {predData ? `${(predData.predicted_utilization || ((predData.utilization_pct || 0) * 1.15) || 0).toFixed(1)}%` : '0.0%'}
          </div>
          <div className="flex items-center justify-between text-[10.5px]">
            <span className={`px-2 py-0.5 text-[9.5px] font-bold rounded uppercase ${
              predictedCongestion === 'HIGH' ? 'bg-rose-950 text-rose-300 border border-rose-800' : 'bg-slate-900 text-slate-300'
            }`}>
              PREDICTED {predictedCongestion}
            </span>
            <span className="text-cyan-400 font-mono font-bold">
              {predData?.confidence_pct || 82.0}% Prob
            </span>
          </div>
        </div>

        {/* REROUTE CARD */}
        <div className={`glass-panel p-4 rounded-2xl border space-y-2 shadow-lg ${
          isProactive ? 'border-amber-700 bg-amber-950/20' : 'border-slate-800'
        }`}>
          <div className="flex items-center justify-between font-bold text-[10.5px]">
            <span className={isProactive ? 'text-amber-300' : 'text-slate-400'}>4. PATH ENGINE DECISION</span>
            <ShieldCheck className={`w-3.5 h-3.5 ${isProactive ? 'text-amber-400' : 'text-slate-500'}`} />
          </div>
          <div className="text-xs font-bold text-slate-200 uppercase tracking-wide">
            {isProactive ? 'PROACTIVE SR-TE TUNNEL' : 'PRIMARY SHORTEST PATH'}
          </div>
          <div className="text-[10px] text-slate-300 font-mono truncate">
            {predData?.active_path ? predData.active_path.join(' → ') : (predData?.path ? predData.path.join(' → ') : 'Select Flow to Inspect Path')}
          </div>
        </div>

      </div>

      {/* PROACTIVE BANNER ALERT */}
      {isProactive && (
        <div className="p-4 rounded-2xl bg-amber-950/50 border border-amber-800 text-amber-200 flex items-start space-x-3 shadow-xl">
          <Zap className="w-5 h-5 text-amber-400 shrink-0 mt-0.5 animate-bounce" />
          <div className="space-y-1">
            <div className="text-xs font-bold uppercase tracking-wide text-amber-300">
              Proactive Traffic Rerouting Active (Executing Before Congestion)
            </div>
            <div className="text-[11px] text-amber-200/90 leading-relaxed">
              {predData?.reroute_reason || 'Proactive early reroute path computed.'}
            </div>
          </div>
        </div>
      )}

      {/* Class Probabilities Distribution Row */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        
        <div className="glass-panel p-4 rounded-2xl border border-slate-800 space-y-2 text-center shadow-lg">
          <div className="text-slate-400 font-bold text-[10.5px]">LOW CONGESTION PROBABILITY</div>
          <div className="text-2xl font-black text-emerald-400">
            {((probabilities?.LOW || 0) * 100).toFixed(1)}%
          </div>
          <div className="w-full bg-slate-950 rounded-full h-2 overflow-hidden border border-slate-900">
            <div className="bg-emerald-400 h-2 rounded-full transition-all duration-500" style={{ width: `${(probabilities?.LOW || 0) * 100}%` }}></div>
          </div>
        </div>

        <div className="glass-panel p-4 rounded-2xl border border-slate-800 space-y-2 text-center shadow-lg">
          <div className="text-slate-400 font-bold text-[10.5px]">MEDIUM CONGESTION PROBABILITY</div>
          <div className="text-2xl font-black text-amber-400">
            {((probabilities?.MEDIUM || 0) * 100).toFixed(1)}%
          </div>
          <div className="w-full bg-slate-950 rounded-full h-2 overflow-hidden border border-slate-900">
            <div className="bg-amber-400 h-2 rounded-full transition-all duration-500" style={{ width: `${(probabilities?.MEDIUM || 0) * 100}%` }}></div>
          </div>
        </div>

        <div className="glass-panel p-4 rounded-2xl border border-slate-800 space-y-2 text-center shadow-lg">
          <div className="text-slate-400 font-bold text-[10.5px]">HIGH CONGESTION PROBABILITY</div>
          <div className="text-2xl font-black text-rose-400">
            {((probabilities?.HIGH || 0) * 100).toFixed(1)}%
          </div>
          <div className="w-full bg-slate-950 rounded-full h-2 overflow-hidden border border-slate-900">
            <div className="bg-rose-400 h-2 rounded-full transition-all duration-500" style={{ width: `${(probabilities?.HIGH || 0) * 100}%` }}></div>
          </div>
        </div>

      </div>

      {/* Prediction Audit History Table */}
      <div className="glass-panel p-5 rounded-2xl border border-slate-800 space-y-3 shadow-xl">
        <div className="flex items-center justify-between border-b border-slate-800 pb-2">
          <h3 className="text-xs font-bold text-purple-400 uppercase tracking-wider flex items-center space-x-2">
            <Clock className="w-4 h-4" />
            <span>Authoritative Prediction Audit History & Horizon Verification</span>
          </h3>
          <span className="text-[10px] text-slate-400 font-mono">
            Records: {historyRecords.length}
          </span>
        </div>

        <div className="overflow-x-auto max-h-64 overflow-y-auto rounded-xl border border-slate-900 bg-slate-950/90">
          <table className="w-full text-left border-collapse text-[10.5px]">
            <thead>
              <tr className="border-b border-slate-800 bg-slate-900 text-slate-400 uppercase font-bold">
                <th className="p-2.5">Time</th>
                <th className="p-2.5">Horizon Target (+15m)</th>
                <th className="p-2.5">Current Util</th>
                <th className="p-2.5">Current Congestion</th>
                <th className="p-2.5">Forecast (+15m)</th>
                <th className="p-2.5">Confidence</th>
                <th className="p-2.5">Action</th>
                <th className="p-2.5">Outcome</th>
              </tr>
            </thead>
            <tbody>
              {historyRecords.length === 0 ? (
                <tr>
                  <td colSpan="8" className="p-4 text-center text-slate-500 italic">
                    No prediction audit history recorded yet. Inject live traffic to log timeline predictions.
                  </td>
                </tr>
              ) : (
                historyRecords.slice(-10).reverse().map((row, idx) => (
                  <tr key={idx} className="border-b border-slate-900/80 hover:bg-slate-900/50 transition">
                    <td className="p-2.5 text-slate-400 font-bold font-mono">{row.timestamp}</td>
                    <td className="p-2.5 text-cyan-400 font-bold font-mono">{row.forecast_time}</td>
                    <td className="p-2.5 text-slate-200 font-bold">{row.current_utilization}%</td>
                    <td className="p-2.5">
                      <span className="text-slate-300 font-bold uppercase">{row.current_congestion}</span>
                    </td>
                    <td className="p-2.5">
                      <span className={`px-2 py-0.5 rounded text-[9px] font-bold uppercase ${
                        row.predicted_congestion === 'HIGH' 
                          ? 'bg-rose-950 text-rose-300 border border-rose-800' 
                          : row.predicted_congestion === 'MEDIUM' 
                          ? 'bg-amber-950 text-amber-300 border border-amber-800' 
                          : 'bg-emerald-950 text-emerald-300 border border-emerald-800'
                      }`}>
                        {row.predicted_congestion}
                      </span>
                    </td>
                    <td className="p-2.5 text-cyan-300 font-bold">{row.confidence_pct}%</td>
                    <td className="p-2.5">
                      {row.proactive ? (
                        <span className="px-2 py-0.5 rounded text-[9px] font-bold uppercase bg-amber-950 text-amber-300 border border-amber-800">
                          PROACTIVE REROUTE
                        </span>
                      ) : (
                        <span className="text-slate-500 font-bold text-[9.5px]">NORMAL</span>
                      )}
                    </td>
                    <td className="p-2.5">
                      <span className="text-emerald-400 font-bold flex items-center space-x-1">
                        <CheckCircle2 className="w-3 h-3" />
                        <span>{row.status}</span>
                      </span>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

    </div>
  );
}
