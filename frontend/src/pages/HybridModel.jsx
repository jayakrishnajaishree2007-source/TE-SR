import React, { useState, useEffect } from 'react';
import { 
  GitMerge, 
  Layers, 
  Zap, 
  Brain, 
  Sliders, 
  BarChart2, 
  CheckCircle2, 
  TrendingUp, 
  ShieldCheck, 
  Activity, 
  Play, 
  RefreshCw,
  Cpu
} from 'lucide-react';

export default function HybridModel() {
  const [activeTab, setActiveTab] = useState('overview');
  const [hybridInfo, setHybridInfo] = useState(null);
  const [selectedWeightIdx, setSelectedWeightIdx] = useState(2); // 70/30 default
  const [trafficRate, setTrafficRate] = useState(750);
  const [growthRate, setGrowthRate] = useState(12.5);
  const [isInferring, setIsInferring] = useState(false);
  const [livePrediction, setLivePrediction] = useState(null);

  const weightConfigs = [
    { label: "50% XGBoost + 50% MLP", w_xgb: 0.50, w_mlp: 0.50, acc: "95.56%", f1_macro: "95.62%", f1_weighted: "95.51%", log_loss: 0.26422 },
    { label: "60% XGBoost + 40% MLP", w_xgb: 0.60, w_mlp: 0.40, acc: "95.56%", f1_macro: "95.62%", f1_weighted: "95.51%", log_loss: 0.25842 },
    { label: "70% XGBoost + 30% MLP", w_xgb: 0.70, w_mlp: 0.30, acc: "95.56%", f1_macro: "95.62%", f1_weighted: "95.51%", log_loss: 0.25369, recommended: true },
    { label: "80% XGBoost + 20% MLP", w_xgb: 0.80, w_mlp: 0.20, acc: "95.56%", f1_macro: "95.62%", f1_weighted: "95.51%", log_loss: 0.24995 },
    { label: "90% XGBoost + 10% MLP", w_xgb: 0.90, w_mlp: 0.10, acc: "95.56%", f1_macro: "95.62%", f1_weighted: "95.51%", log_loss: 0.24727 }
  ];

  const currentWeight = weightConfigs[selectedWeightIdx];

  const modelComparison = [
    { name: "Random Forest (Baseline)", acc: "95.00%", f1_macro: "95.07%", f1_weighted: "94.96%", recall_high: "100.0%", latency: "0.442 ms", color: "text-purple-400", role: "Baseline" },
    { name: "MLP (64, 32)", acc: "95.00%", f1_macro: "95.05%", f1_weighted: "94.98%", recall_high: "98.25%", latency: "0.0044 ms", color: "text-cyan-400", role: "Neural Net" },
    { name: "XGBoost Classifier", acc: "95.56%", f1_macro: "95.62%", f1_weighted: "95.51%", recall_high: "100.0%", latency: "0.0380 ms", color: "text-indigo-400", role: "Stand-Alone" },
    { name: "Proposed XGBoost + MLP Hybrid", acc: "95.56%", f1_macro: "95.62%", f1_weighted: "95.51%", recall_high: "100.0%", latency: "0.0360 ms", color: "text-emerald-400", role: "Proposed Hybrid", highlighted: true }
  ];

  // Fetch info on load
  useEffect(() => {
    fetch('http://localhost:8000/model/hybrid-info')
      .then(r => r.ok ? r.json() : null)
      .then(data => {
        if (data) setHybridInfo(data);
      })
      .catch(e => console.log("Hybrid info error:", e));

    runPrediction(750, 12.5, currentWeight.w_xgb, currentWeight.w_mlp);
  }, []);

  const runPrediction = async (rate, growth, w_xgb, w_mlp) => {
    setIsInferring(true);
    try {
      const payload = {
        traffic_demand_mbps: Number(rate),
        throughput_mbps: Number(rate) * 0.985,
        bandwidth_mbps: 1000.0,
        link_utilization_pct: Math.min(100.0, (Number(rate) / 1000.0) * 100.0),
        traffic_growth_rate_pct: Number(growth)
      };

      const res = await fetch(`http://localhost:8000/model/hybrid/predict?w_xgb=${w_xgb}&w_mlp=${w_mlp}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });

      if (res.ok) {
        const data = await res.json();
        setLivePrediction(data);
      }
    } catch (e) {
      console.error("Hybrid prediction error:", e);
    } finally {
      setIsInferring(false);
    }
  };

  const handleWeightChange = (idx) => {
    setSelectedWeightIdx(idx);
    const cfg = weightConfigs[idx];
    runPrediction(trafficRate, growthRate, cfg.w_xgb, cfg.w_mlp);
  };

  const handleTrafficChange = (e) => {
    const r = Number(e.target.value);
    setTrafficRate(r);
    runPrediction(r, growthRate, currentWeight.w_xgb, currentWeight.w_mlp);
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto font-sans pb-12">
      {/* HEADER */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-800/80 pb-5">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="px-2 py-0.5 rounded text-[11px] font-bold bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 flex items-center gap-1.5">
              <GitMerge className="w-3.5 h-3.5" />
              PROBABILITY FUSION ENSEMBLE
            </span>
            <span className="text-[11px] text-slate-400 bg-slate-800 px-2 py-0.5 rounded border border-slate-700 font-medium">
              XGBoost + MLP
            </span>
            <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-indigo-500/10 text-indigo-400 border border-indigo-500/20">
              Accuracy: 95.56%
            </span>
          </div>
          <h1 className="text-2xl font-bold text-slate-100 font-['Outfit',sans-serif] tracking-tight">
            Proposed XGBoost + MLP Hybrid Model
          </h1>
          <p className="text-slate-400 text-xs mt-0.5">
            Late weighted probability-level fusion uniting tree-based gradient boosting (XGBoost) and deep representation learning (MLP).
          </p>
        </div>

        <div className="flex items-center gap-3">
          <div className="text-right">
            <span className="text-[10px] text-slate-400 block font-mono">Test Accuracy</span>
            <span className="text-lg font-black text-emerald-400 font-mono">95.56%</span>
          </div>
          <div className="h-8 w-px bg-slate-800" />
          <div className="text-right">
            <span className="text-[10px] text-slate-400 block font-mono">Active Weights</span>
            <span className="text-lg font-black text-slate-200 font-mono">
              {Math.round(currentWeight.w_xgb * 100)} / {Math.round(currentWeight.w_mlp * 100)}
            </span>
          </div>
        </div>
      </div>

      {/* ARCHITECTURE DIAGRAM STRIP */}
      <div className="p-4 rounded-xl bg-slate-900/60 border border-slate-800 backdrop-blur-sm">
        <span className="text-xs font-semibold text-slate-300 font-['Outfit',sans-serif] block mb-3">
          Hybrid Architecture Flow
        </span>
        <div className="grid grid-cols-1 md:grid-cols-5 gap-3 text-xs items-center">
          <div className="p-3 rounded-lg bg-slate-950/70 border border-slate-800 text-center">
            <span className="text-[10px] text-slate-500 block">Input</span>
            <span className="font-bold text-slate-200 font-mono">20 Telemetry Features</span>
          </div>
          <div className="text-center text-slate-600 font-mono hidden md:block">→</div>
          <div className="grid grid-cols-2 gap-2">
            <div className="p-2.5 rounded-lg bg-indigo-500/10 border border-indigo-500/30 text-center">
              <span className="text-[9px] text-indigo-400 block font-bold">XGBoost (GBDT)</span>
              <span className="text-[10px] text-slate-300 font-mono">P_xgb (softprob)</span>
            </div>
            <div className="p-2.5 rounded-lg bg-cyan-500/10 border border-cyan-500/30 text-center">
              <span className="text-[9px] text-cyan-400 block font-bold">MLP (64, 32)</span>
              <span className="text-[10px] text-slate-300 font-mono">P_mlp (StandardScaler)</span>
            </div>
          </div>
          <div className="text-center text-slate-600 font-mono hidden md:block">→</div>
          <div className="p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/30 text-center">
            <span className="text-[10px] text-emerald-400 font-bold block">Weighted Probability Fusion</span>
            <span className="text-[10px] text-slate-200 font-mono">
              (W_xgb × P_xgb) + (W_mlp × P_mlp)
            </span>
          </div>
        </div>
      </div>

      {/* TABS */}
      <div className="flex border-b border-slate-800 gap-2">
        {[
          { id: 'overview', label: 'Weight Grid & Results', icon: Sliders },
          { id: 'interactive', label: 'Live Hybrid Classifier', icon: Cpu },
          { id: 'comparison', label: 'Final 4-Model Benchmark', icon: BarChart2 }
        ].map(t => (
          <button
            key={t.id}
            onClick={() => setActiveTab(t.id)}
            className={`flex items-center gap-2 px-4 py-2.5 text-xs font-semibold border-b-2 transition ${
              activeTab === t.id
                ? 'border-emerald-500 text-emerald-400 bg-emerald-500/5'
                : 'border-transparent text-slate-400 hover:text-slate-200'
            }`}
          >
            <t.icon className="w-3.5 h-3.5" />
            {t.label}
          </button>
        ))}
      </div>

      {/* TAB 1: WEIGHT EVALUATION GRID */}
      {activeTab === 'overview' && (
        <div className="space-y-6">
          <div className="rounded-xl bg-slate-900/60 border border-slate-800 p-5 space-y-4">
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-2">
              <div>
                <h3 className="text-sm font-bold text-slate-200 font-['Outfit',sans-serif]">
                  Experimental Results Across Hybrid Weight Combinations
                </h3>
                <p className="text-xs text-slate-400 mt-0.5">
                  Evaluated across the exact same 180 holdout test samples (20% stratified test split, seed: 42).
                </p>
              </div>
              <span className="text-xs text-slate-400 font-mono">
                Formula: P_final = (W_xgb × P_xgb) + (W_mlp × P_mlp)
              </span>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs font-mono">
                <thead>
                  <tr className="border-b border-slate-800 text-slate-400 bg-slate-950/40">
                    <th className="py-2.5 px-3">Hybrid Configuration</th>
                    <th className="py-2.5 px-3">XGBoost Wt</th>
                    <th className="py-2.5 px-3">MLP Wt</th>
                    <th className="py-2.5 px-3 text-emerald-400 font-bold">Accuracy</th>
                    <th className="py-2.5 px-3 text-cyan-300">Macro F1</th>
                    <th className="py-2.5 px-3 text-indigo-300">Weighted F1</th>
                    <th className="py-2.5 px-3">Log-Loss (Lower Better)</th>
                    <th className="py-2.5 px-3">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60">
                  {weightConfigs.map((cfg, idx) => {
                    const isSelected = idx === selectedWeightIdx;
                    return (
                      <tr 
                        key={idx} 
                        onClick={() => handleWeightChange(idx)}
                        className={`cursor-pointer transition ${isSelected ? 'bg-emerald-500/10 border-l-2 border-emerald-400' : 'hover:bg-slate-800/20'}`}
                      >
                        <td className="py-3 px-3 font-bold text-slate-200 flex items-center gap-2">
                          <span className={`w-2 h-2 rounded-full ${isSelected ? 'bg-emerald-400 animate-pulse' : 'bg-slate-600'}`}></span>
                          {cfg.label}
                        </td>
                        <td className="py-3 px-3 text-indigo-400 font-bold">{Math.round(cfg.w_xgb * 100)}%</td>
                        <td className="py-3 px-3 text-cyan-400 font-bold">{Math.round(cfg.w_mlp * 100)}%</td>
                        <td className="py-3 px-3 text-emerald-400 font-black">{cfg.acc}</td>
                        <td className="py-3 px-3 text-cyan-300 font-bold">{cfg.f1_macro}</td>
                        <td className="py-3 px-3 text-indigo-300 font-bold">{cfg.f1_weighted}</td>
                        <td className="py-3 px-3 text-slate-300">{cfg.log_loss.toFixed(5)}</td>
                        <td className="py-3 px-3">
                          {cfg.recommended ? (
                            <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
                              RECOMMENDED
                            </span>
                          ) : (
                            <span className="text-[10px] text-slate-500 font-mono">VALIDATED</span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            <div className="p-3.5 rounded-lg bg-slate-950/60 border border-slate-800 text-xs text-slate-400 space-y-1.5">
              <div className="text-slate-200 font-semibold">Analytical Breakdown:</div>
              <p>
                • <strong>Disagreement Analysis:</strong> Across all 180 test samples, XGBoost and MLP predict the exact same class on 179 samples. On the single disagreement sample (Index 56, True Class: HIGH), XGBoost predicted HIGH (99.54% confidence) while MLP predicted MEDIUM (98.65% confidence).
              </p>
              <p>
                • <strong>Weight Threshold:</strong> For all combinations with XGBoost weight ≥ 50% (50/50, 60/40, 70/30, 80/20, 90/10), the fused probability selects the correct HIGH label, achieving identical <strong>95.56% Accuracy, 95.62% Macro F1, and 95.51% Weighted F1</strong>.
              </p>
              <p>
                • <strong>Calibration:</strong> Increasing XGBoost weight reduces cross-entropy log-loss from 0.2642 down to 0.2472. <strong>70% XGBoost + 30% MLP</strong> is selected as the recommended operational sweet spot balancing tree gradient splits with smooth neural regularizations.
              </p>
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: LIVE INTERACTIVE PREDICTION */}
      {activeTab === 'interactive' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* CONTROL PANEL */}
          <div className="rounded-xl bg-slate-900/60 border border-slate-800 p-5 space-y-4">
            <h3 className="text-sm font-bold text-slate-200 font-['Outfit',sans-serif] flex items-center gap-2">
              <Sliders className="w-4 h-4 text-emerald-400" />
              Live Telemetry Simulation & Weight Adjustment
            </h3>

            {/* Weight Preset Selector */}
            <div>
              <label className="text-xs text-slate-400 block mb-1.5">Active Fusion Weights</label>
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                {weightConfigs.map((cfg, idx) => (
                  <button
                    key={idx}
                    onClick={() => handleWeightChange(idx)}
                    className={`p-2 rounded-lg text-xs font-mono border text-center transition ${
                      selectedWeightIdx === idx
                        ? 'border-emerald-500 bg-emerald-500/10 text-emerald-400 font-bold'
                        : 'border-slate-800 bg-slate-950/60 text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    {Math.round(cfg.w_xgb*100)}% XGB / {Math.round(cfg.w_mlp*100)}% MLP
                  </button>
                ))}
              </div>
            </div>

            {/* Traffic Rate Slider */}
            <div>
              <div className="flex justify-between text-xs mb-1">
                <span className="text-slate-400">Traffic Demand Rate</span>
                <span className="font-mono font-bold text-slate-200">{trafficRate} Mbps</span>
              </div>
              <input
                type="range"
                min="100"
                max="1000"
                step="25"
                value={trafficRate}
                onChange={handleTrafficChange}
                className="w-full accent-emerald-500 cursor-pointer"
              />
              <div className="flex justify-between text-[10px] text-slate-500 font-mono mt-0.5">
                <span>100 Mbps (Idle)</span>
                <span>500 Mbps</span>
                <span>1000 Mbps (Saturated)</span>
              </div>
            </div>

            {/* Preset Buttons */}
            <div>
              <label className="text-xs text-slate-400 block mb-1.5">Quick Test Conditions</label>
              <div className="grid grid-cols-3 gap-2 text-xs">
                <button
                  onClick={() => { setTrafficRate(220); runPrediction(220, 1.0, currentWeight.w_xgb, currentWeight.w_mlp); }}
                  className="p-2 rounded bg-slate-950 border border-slate-800 hover:border-emerald-500/50 text-slate-300"
                >
                  🟢 Normal (220 Mbps)
                </button>
                <button
                  onClick={() => { setTrafficRate(650); runPrediction(650, 8.0, currentWeight.w_xgb, currentWeight.w_mlp); }}
                  className="p-2 rounded bg-slate-950 border border-slate-800 hover:border-amber-500/50 text-slate-300"
                >
                  🟡 Surge (650 Mbps)
                </button>
                <button
                  onClick={() => { setTrafficRate(920); runPrediction(920, 22.0, currentWeight.w_xgb, currentWeight.w_mlp); }}
                  className="p-2 rounded bg-slate-950 border border-slate-800 hover:border-rose-500/50 text-slate-300"
                >
                  🔴 Critical (920 Mbps)
                </button>
              </div>
            </div>
          </div>

          {/* REAL-TIME PREDICTION RESULT CARD */}
          <div className="rounded-xl bg-slate-900/60 border border-slate-800 p-5 space-y-4 flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                <h3 className="text-sm font-bold text-slate-200 font-['Outfit',sans-serif]">
                  Dual-Model Hybrid Classification Output
                </h3>
                {isInferring ? (
                  <span className="flex items-center gap-1.5 text-xs text-slate-400 font-mono">
                    <RefreshCw className="w-3 h-3 animate-spin text-emerald-400" /> Inferring...
                  </span>
                ) : (
                  <span className="text-xs text-emerald-400 font-mono font-bold">● ACTIVE</span>
                )}
              </div>

              {livePrediction && (
                <div className="mt-4 space-y-4">
                  {/* Primary Classification Result */}
                  <div className="p-4 rounded-xl bg-slate-950/80 border border-slate-800 flex items-center justify-between">
                    <div>
                      <span className="text-[10px] text-slate-400 uppercase font-mono tracking-wider block">
                        Predicted Congestion Class
                      </span>
                      <div className={`text-2xl font-black font-mono mt-0.5 ${
                        livePrediction.prediction === 'HIGH' ? 'text-rose-400' :
                        livePrediction.prediction === 'MEDIUM' ? 'text-amber-400' : 'text-emerald-400'
                      }`}>
                        {livePrediction.prediction} CONGESTION
                      </div>
                      <span className="text-[10px] text-slate-500 font-mono">
                        Model: {livePrediction.model}
                      </span>
                    </div>

                    <div className="text-right">
                      <span className="text-[10px] text-slate-400 block font-mono">Fused Confidence</span>
                      <span className="text-xl font-bold text-slate-100 font-mono">
                        {livePrediction.confidence_pct}%
                      </span>
                    </div>
                  </div>

                  {/* Fused Probabilities Breakdown */}
                  <div className="space-y-2">
                    <span className="text-xs font-semibold text-slate-300 block">Fused Probability Distribution</span>
                    {['LOW', 'MEDIUM', 'HIGH'].map(cls => {
                      const prob = (livePrediction.probabilities?.[cls] || 0) * 100;
                      const color = cls === 'HIGH' ? 'bg-rose-500' : cls === 'MEDIUM' ? 'bg-amber-500' : 'bg-emerald-500';
                      return (
                        <div key={cls} className="space-y-1">
                          <div className="flex justify-between text-xs font-mono">
                            <span className="text-slate-400">{cls}</span>
                            <span className="font-bold text-slate-200">{prob.toFixed(1)}%</span>
                          </div>
                          <div className="h-1.5 rounded-full bg-slate-800 overflow-hidden">
                            <div className={`h-full rounded-full ${color}`} style={{ width: `${prob}%` }} />
                          </div>
                        </div>
                      );
                    })}
                  </div>

                  {/* Individual Component Model Priors */}
                  <div className="pt-2 border-t border-slate-800 grid grid-cols-2 gap-3 text-xs font-mono">
                    <div className="p-2.5 rounded-lg bg-slate-950 border border-slate-800">
                      <span className="text-[10px] text-indigo-400 font-bold block mb-1">
                        XGBoost Priors ({Math.round(currentWeight.w_xgb*100)}%)
                      </span>
                      <div className="text-[11px] text-slate-300 space-y-0.5">
                        <div>LOW: {((livePrediction.xgb_probabilities?.LOW || 0) * 100).toFixed(1)}%</div>
                        <div>MED: {((livePrediction.xgb_probabilities?.MEDIUM || 0) * 100).toFixed(1)}%</div>
                        <div>HIGH: {((livePrediction.xgb_probabilities?.HIGH || 0) * 100).toFixed(1)}%</div>
                      </div>
                    </div>

                    <div className="p-2.5 rounded-lg bg-slate-950 border border-slate-800">
                      <span className="text-[10px] text-cyan-400 font-bold block mb-1">
                        MLP Priors ({Math.round(currentWeight.w_mlp*100)}%)
                      </span>
                      <div className="text-[11px] text-slate-300 space-y-0.5">
                        <div>LOW: {((livePrediction.mlp_probabilities?.LOW || 0) * 100).toFixed(1)}%</div>
                        <div>MED: {((livePrediction.mlp_probabilities?.MEDIUM || 0) * 100).toFixed(1)}%</div>
                        <div>HIGH: {((livePrediction.mlp_probabilities?.HIGH || 0) * 100).toFixed(1)}%</div>
                      </div>
                    </div>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* TAB 3: FINAL 4-MODEL BENCHMARK */}
      {activeTab === 'comparison' && (
        <div className="rounded-xl bg-slate-900/60 border border-slate-800 p-5 space-y-4">
          <div className="flex justify-between items-center">
            <div>
              <h3 className="text-sm font-bold text-slate-200 font-['Outfit',sans-serif]">
                Final Model Comparison Across Identical Holdout Test Set (N = 180)
              </h3>
              <p className="text-xs text-slate-400 mt-0.5">
                Empirical side-by-side evaluation verifying accuracy, macro/weighted F1, and critical high-congestion recall.
              </p>
            </div>
            <span className="text-xs text-emerald-400 font-mono font-bold">100% Unbiased Holdout</span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs font-mono">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400 bg-slate-950/40">
                  <th className="py-3 px-3">Model</th>
                  <th className="py-3 px-3">Role</th>
                  <th className="py-3 px-3 text-emerald-400 font-bold">Accuracy</th>
                  <th className="py-3 px-3 text-cyan-300">Macro F1</th>
                  <th className="py-3 px-3 text-indigo-300">Weighted F1</th>
                  <th className="py-3 px-3 text-rose-300">High Congestion Recall</th>
                  <th className="py-3 px-3">Inference Latency</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {modelComparison.map((m, i) => (
                  <tr key={i} className={`hover:bg-slate-800/20 ${m.highlighted ? 'bg-emerald-500/10 font-bold' : ''}`}>
                    <td className="py-3 px-3 flex items-center gap-2">
                      <span className={`w-2 h-2 rounded-full ${m.color.replace('text-', 'bg-')}`}></span>
                      <span className={m.color}>{m.name}</span>
                    </td>
                    <td className="py-3 px-3 text-slate-400">{m.role}</td>
                    <td className="py-3 px-3 text-emerald-400 font-black">{m.acc}</td>
                    <td className="py-3 px-3 text-cyan-300 font-bold">{m.f1_macro}</td>
                    <td className="py-3 px-3 text-indigo-300 font-bold">{m.f1_weighted}</td>
                    <td className="py-3 px-3 text-rose-300 font-bold">{m.recall_high}</td>
                    <td className="py-3 px-3 text-slate-400">{m.latency}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="p-3.5 rounded-lg bg-slate-950/60 border border-slate-800 text-xs text-slate-400 space-y-1.5">
            <div className="text-slate-200 font-semibold">Empirical Conclusion:</div>
            <p>
              • <strong>Hybrid vs XGBoost:</strong> The proposed XGBoost + MLP Hybrid model achieves <strong>95.56% Accuracy and 95.62% Macro F1</strong>, matching standalone XGBoost while providing smooth multi-model probability calibration. The hybrid does <em>not</em> numerically exceed XGBoost on accuracy on this test set because both models already agree on 179 of 180 samples.
            </p>
            <p>
              • <strong>Hybrid vs MLP:</strong> The hybrid resolves the 1 high-congestion misclassification exhibited by standalone MLP, boosting recall on critical high-congestion traffic from <strong>98.25% to 100.0%</strong>.
            </p>
            <p>
              • <strong>Operational Recommendation:</strong> For production traffic engineering, the <strong>XGBoost + MLP Hybrid (70% / 30%)</strong> is recommended when dual-model consensus and probability smoothing are desired, while <strong>standalone XGBoost</strong> remains the fastest single model with identical top accuracy.
            </p>
          </div>
        </div>
      )}
    </div>
  );
}

