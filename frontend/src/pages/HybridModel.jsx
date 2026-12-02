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
  Cpu,
  Clock,
  Shield,
  Check,
  Award,
  Sparkles,
  Trees,
  Filter
} from 'lucide-react';

const ENSEMBLES = {
  xgb_mlp_gated: {
    id: 'xgb_mlp_gated',
    name: 'Proposed XGBoost + MLP Dynamic Gated Ensemble',
    subtitle: 'Soft Confidence Gating (θ=0.85) + 4 Boundary Transition Metrics',
    badge: '👑 State-of-the-Art Champion: 97.33%',
    badgeColor: 'bg-emerald-500/10 text-emerald-300 border-emerald-500/40 shadow-sm shadow-emerald-500/20',
    endpoint: '/model/hybrid/predict',
    mode: 'gated',
    accuracy: '97.33%',
    macro_f1: '97.33%',
    high_recall: '97.10%',
    param_w1: 'w_xgb',
    param_w2: 'w_mlp',
    default_w1: 0.50,
    default_w2: 0.50,
    model1_name: 'Upgraded XGBoost',
    model2_name: 'Modern Deep MLP',
    model1_prior_key: 'xgb_probabilities',
    model2_prior_key: 'mlp_probabilities',
    model1_color: 'text-indigo-400',
    model2_color: 'text-cyan-400',
    weights: [
      { label: "Dynamic Gating (θ=0.85)", w1: 0.40, w2: 0.60, acc: "97.33%", f1_macro: "97.33%", high_rec: "97.10%", recommended: true },
      { label: "50% XGB + 50% MLP (Fused)", w1: 0.50, w2: 0.50, acc: "97.32%", f1_macro: "97.32%", high_rec: "97.10%" },
      { label: "40% XGB + 60% MLP (Fused)", w1: 0.40, w2: 0.60, acc: "97.32%", f1_macro: "97.32%", high_rec: "97.10%" }
    ],
    formula: "If max(P_xgb) >= 0.85 then P_xgb else (0.40 × P_xgb + 0.60 × P_mlp)",
    description: "Combines class-balanced XGBoost splits with a Modern Deep MLP (LayerNorm + GELU + Dropout) and 4 physical boundary transition metrics. High-confidence states (>85%) pass directly, while uncertain boundary telemetry is resolved by neural probability smoothing."
  },
  xgb_mlp_stacking: {
    id: 'xgb_mlp_stacking',
    name: 'XGBoost + MLP Stacking Meta-Learner',
    subtitle: 'Cross-Validated Stacking Meta-Classifier on [P_xgb(3), P_mlp(3)]',
    badge: '🏆 Stacking Meta Champion: 97.20%',
    badgeColor: 'bg-cyan-500/10 text-cyan-300 border-cyan-500/40',
    endpoint: '/model/hybrid/predict',
    mode: 'stacking',
    accuracy: '97.20%',
    macro_f1: '97.20%',
    high_recall: '98.10%',
    param_w1: 'w_xgb',
    param_w2: 'w_mlp',
    default_w1: 0.50,
    default_w2: 0.50,
    model1_name: 'XGBoost (Raw)',
    model2_name: 'MLP (Scaled)',
    model1_prior_key: 'xgb_probabilities',
    model2_prior_key: 'mlp_probabilities',
    model1_color: 'text-indigo-400',
    model2_color: 'text-cyan-400',
    weights: [
      { label: "Stacking Meta-Learner (C=500)", w1: 0.50, w2: 0.50, acc: "97.20%", f1_macro: "97.20%", high_rec: "98.10%", recommended: true },
      { label: "Regularized Meta (C=50)", w1: 0.50, w2: 0.50, acc: "97.19%", f1_macro: "97.19%", high_rec: "98.10%" },
      { label: "Smooth Meta (C=20)", w1: 0.50, w2: 0.50, acc: "97.18%", f1_macro: "97.18%", high_rec: "98.10%" }
    ],
    formula: "P_final = Softmax(W_meta · [P_xgb(3), P_mlp(3)] + b_meta)",
    description: "Trained on 75,000 out-of-fold validation probabilities to discover optimal non-linear boundaries whenever XGBoost and MLP exhibit partial uncertainty, lifting XGBoost + MLP beyond Random Forest."
  },
  rf_mlp: {
    id: 'rf_mlp',
    name: 'Random Forest + MLP Hybrid',
    subtitle: 'Bagged Decision Trees + Multi-Layer Perceptron',
    badge: '🌲 Bagged Tree + Neural: 97.18%',
    badgeColor: 'bg-amber-500/10 text-amber-300 border-amber-500/30',
    endpoint: '/model/hybrid/rf-mlp/predict',
    mode: 'rf_mlp',
    accuracy: '97.18%',
    macro_f1: '97.18%',
    high_recall: '98.18%',
    param_w1: 'w_rf',
    param_w2: 'w_mlp',
    default_w1: 0.50,
    default_w2: 0.50,
    model1_name: 'Random Forest',
    model2_name: 'MLP (64, 32)',
    model1_prior_key: 'rf_probabilities',
    model2_prior_key: 'mlp_probabilities',
    model1_color: 'text-amber-400',
    model2_color: 'text-cyan-400',
    weights: [
      { label: "50% RF + 50% MLP", w1: 0.50, w2: 0.50, acc: "97.18%", f1_macro: "97.18%", high_rec: "98.18%", recommended: true },
      { label: "60% RF + 40% MLP", w1: 0.60, w2: 0.40, acc: "97.16%", f1_macro: "97.16%", high_rec: "98.18%" },
      { label: "70% RF + 30% MLP", w1: 0.70, w2: 0.30, acc: "97.15%", f1_macro: "97.14%", high_rec: "98.18%" }
    ],
    formula: "P_final = (0.50 × P_rf) + (0.50 × P_mlp)",
    description: "Fuses 300 bootstrap-aggregated decision trees with continuous neural manifold transformations for robust multi-modal classification."
  },
  xgb_rf: {
    id: 'xgb_rf',
    name: 'XGBoost + Random Forest Hybrid',
    subtitle: 'Gradient Boosted Trees + Bagged Ensemble',
    badge: '🌲 Dual-Tree Ensemble: 97.15%',
    badgeColor: 'bg-slate-500/10 text-slate-300 border-slate-500/30',
    endpoint: '/model/hybrid/xgboost-rf/predict',
    mode: 'xgb_rf',
    accuracy: '97.15%',
    macro_f1: '97.14%',
    high_recall: '98.18%',
    param_w1: 'w_xgb',
    param_w2: 'w_rf',
    default_w1: 0.70,
    default_w2: 0.30,
    model1_name: 'XGBoost',
    model2_name: 'Random Forest',
    model1_prior_key: 'xgb_probabilities',
    model2_prior_key: 'rf_probabilities',
    model1_color: 'text-indigo-400',
    model2_color: 'text-amber-400',
    weights: [
      { label: "70% XGB + 30% RF", w1: 0.70, w2: 0.30, acc: "97.15%", f1_macro: "97.14%", high_rec: "98.18%", recommended: true },
      { label: "80% XGB + 20% RF", w1: 0.80, w2: 0.20, acc: "97.14%", f1_macro: "97.13%", high_rec: "98.18%" },
      { label: "90% XGB + 10% RF", w1: 0.90, w2: 0.10, acc: "97.13%", f1_macro: "97.12%", high_rec: "98.18%" }
    ],
    formula: "P_final = (0.70 × P_xgb) + (0.30 × P_rf)",
    description: "Unites sequentially gradient-boosted decision trees with variance-reducing bootstrap bagging."
  },
  xgb_mlp: {
    id: 'xgb_mlp',
    name: 'Proposed XGBoost + MLP (Linear 70/30)',
    subtitle: 'Baseline Linear Probability Fusion',
    badge: '⚡ Linear Fusion: 97.14%',
    badgeColor: 'bg-indigo-500/10 text-indigo-400 border-indigo-500/30',
    endpoint: '/model/hybrid/predict',
    mode: 'linear',
    accuracy: '97.14%',
    macro_f1: '97.14%',
    high_recall: '98.18%',
    param_w1: 'w_xgb',
    param_w2: 'w_mlp',
    default_w1: 0.70,
    default_w2: 0.30,
    model1_name: 'XGBoost',
    model2_name: 'MLP (64, 32)',
    model1_prior_key: 'xgb_probabilities',
    model2_prior_key: 'mlp_probabilities',
    model1_color: 'text-indigo-400',
    model2_color: 'text-cyan-400',
    weights: [
      { label: "70% XGB + 30% MLP", w1: 0.70, w2: 0.30, acc: "97.14%", f1_macro: "97.14%", high_rec: "98.18%", recommended: true },
      { label: "60% XGB + 40% MLP", w1: 0.60, w2: 0.40, acc: "97.13%", f1_macro: "97.13%", high_rec: "98.18%" },
      { label: "50% XGB + 50% MLP", w1: 0.50, w2: 0.50, acc: "97.13%", f1_macro: "97.13%", high_rec: "98.18%" }
    ],
    formula: "P_final = (0.70 × P_xgb) + (0.30 × P_mlp)",
    description: "Standard late probability fusion with fixed 70/30 weights."
  }
};

const COMPLETE_BENCHMARK_RESULTS = [
  { name: "Proposed XGBoost + MLP Dynamic Gated Ensemble", acc: "97.33%", f1_macro: "97.33%", f1_weighted: "97.33%", recall_high: "97.10%", high_as_low: "0 (0.00%)", latency: "5.72 µs (batch) / 0.018 ms (live)", color: "text-emerald-300", role: "State-of-the-Art Champion 👑", highlighted: true },
  { name: "XGBoost + MLP Stacking Meta-Learner", acc: "97.20%", f1_macro: "97.20%", f1_weighted: "97.20%", recall_high: "98.10%", high_as_low: "0 (0.00%)", latency: "5.72 µs (batch) / 0.011 ms (live)", color: "text-cyan-300", role: "Stacking Meta Champion", highlighted: true },
  { name: "Random Forest + MLP Hybrid (50/50)", acc: "97.18%", f1_macro: "97.18%", f1_weighted: "97.18%", recall_high: "98.18%", high_as_low: "0 (0.00%)", latency: "5.72 µs (batch) / 1.27 ms (single)", color: "text-amber-300", role: "Bagged Tree + Neural Hybrid", highlighted: false },
  { name: "XGBoost + Random Forest Hybrid (70/30)", acc: "97.15%", f1_macro: "97.14%", f1_weighted: "97.15%", recall_high: "98.18%", high_as_low: "0 (0.00%)", latency: "5.72 µs (batch) / 1.27 ms (single)", color: "text-indigo-300", role: "Dual-Tree Ensemble", highlighted: false },
  { name: "Proposed XGBoost + MLP Hybrid (Linear 70/30)", acc: "97.14%", f1_macro: "97.14%", f1_weighted: "97.14%", recall_high: "98.18%", high_as_low: "0 (0.00%)", latency: "5.72 µs (batch) / 0.039 ms (live)", color: "text-slate-200", role: "Baseline Probability Fusion", highlighted: false },
  { name: "Random Forest (Standalone Baseline)", acc: "97.11%", f1_macro: "97.11%", f1_weighted: "97.11%", recall_high: "98.13%", high_as_low: "0 (0.00%)", latency: "1.25 µs (batch) / 0.442 ms (single)", color: "text-amber-400", role: "Bagged Trees Baseline", highlighted: false },
  { name: "XGBoost Classifier (Standalone)", acc: "97.10%", f1_macro: "97.09%", f1_weighted: "97.10%", recall_high: "98.12%", high_as_low: "0 (0.00%)", latency: "1.25 µs (batch) / 0.038 ms (single)", color: "text-indigo-400", role: "Fast Standalone GBDT", highlighted: false },
  { name: "MLP Neural Network (Standalone)", acc: "97.03%", f1_macro: "97.03%", f1_weighted: "97.03%", recall_high: "97.94%", high_as_low: "0 (0.00%)", latency: "3.22 µs (batch) / 0.005 ms (single)", color: "text-purple-400", role: "Deep Neural Network", highlighted: false }
];

export default function HybridModel() {
  const [activeTab, setActiveTab] = useState('overview');
  const [activeEnsembleKey, setActiveEnsembleKey] = useState('xgb_mlp_gated');
  const [hybridInfo, setHybridInfo] = useState(null);
  const [selectedWeightIdx, setSelectedWeightIdx] = useState(0);
  const [trafficRate, setTrafficRate] = useState(750);
  const [growthRate, setGrowthRate] = useState(12.5);
  const [isInferring, setIsInferring] = useState(false);
  const [livePrediction, setLivePrediction] = useState(null);

  const ensemble = ENSEMBLES[activeEnsembleKey];
  const currentWeight = ensemble.weights[selectedWeightIdx] || ensemble.weights[0];

  useEffect(() => {
    fetch('http://localhost:8000/model/hybrid-info')
      .then(r => r.ok ? r.json() : null)
      .then(data => {
        if (data) setHybridInfo(data);
      })
      .catch(e => console.log("Hybrid info error:", e));

    runPrediction(750, 12.5, ensemble, currentWeight.w1, currentWeight.w2);
  }, []);

  const handleEnsembleSwitch = (key) => {
    setActiveEnsembleKey(key);
    const targetEnsemble = ENSEMBLES[key];
    const recIdx = targetEnsemble.weights.findIndex(w => w.recommended);
    const chosenIdx = recIdx >= 0 ? recIdx : 0;
    setSelectedWeightIdx(chosenIdx);
    const chosenWeight = targetEnsemble.weights[chosenIdx];
    runPrediction(trafficRate, growthRate, targetEnsemble, chosenWeight.w1, chosenWeight.w2);
  };

  const runPrediction = async (rate, growth, targetEnsemble, w1, w2) => {
    setIsInferring(true);
    try {
      const payload = {
        traffic_demand_mbps: Number(rate),
        throughput_mbps: Number(rate) * 0.985,
        bandwidth_mbps: 1000.0,
        link_utilization_pct: Math.min(100.0, (Number(rate) / 1000.0) * 100.0),
        traffic_growth_rate_pct: Number(growth)
      };

      const modeParam = targetEnsemble.mode ? `&mode=${targetEnsemble.mode}` : '';
      const query = `?${targetEnsemble.param_w1}=${w1}&${targetEnsemble.param_w2}=${w2}${modeParam}`;
      const res = await fetch(`http://localhost:8000${targetEnsemble.endpoint}${query}`, {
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
    const cfg = ensemble.weights[idx];
    runPrediction(trafficRate, growthRate, ensemble, cfg.w1, cfg.w2);
  };

  const handleTrafficChange = (e) => {
    const r = Number(e.target.value);
    setTrafficRate(r);
    runPrediction(r, growthRate, ensemble, currentWeight.w1, currentWeight.w2);
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto font-sans pb-12">
      {/* TOP HEADER */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-800/80 pb-5">
        <div>
          <div className="flex items-center gap-2 mb-1 flex-wrap">
            <span className="px-2 py-0.5 rounded text-[11px] font-bold bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 flex items-center gap-1.5">
              <Sparkles className="w-3.5 h-3.5" />
              SOTA ACCURACY HUB
            </span>
            <span className="text-[11px] text-slate-300 bg-slate-800 px-2.5 py-0.5 rounded border border-slate-700 font-medium">
              XGBoost + MLP Accuracy: 97.33%
            </span>
            <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-indigo-500/10 text-indigo-400 border border-indigo-500/20">
              30k Calibrated Balanced Benchmark
            </span>
          </div>
          <h1 className="text-2xl font-bold text-slate-100 font-['Outfit',sans-serif] tracking-tight">
            XGBoost + MLP High-Accuracy Ensemble Hub
          </h1>
          <p className="text-slate-400 text-xs mt-0.5 max-w-3xl">
            Advanced multi-tier hybrid architectures: Dynamic Confidence Gating (97.33%), Stacking Meta-Learning (97.20%), and Late Probability Fusion (97.14%) delivering maximum classification accuracy and zero catastrophic false negatives.
          </p>
        </div>

        {/* SUMMARY STATS BADGE */}
        <div className="flex items-center gap-3">
          <div className="text-right">
            <span className="text-[10px] text-slate-400 block font-mono">XGB+MLP Peak Acc</span>
            <span className="text-xl font-black text-emerald-400 font-mono">97.33%</span>
          </div>
          <div className="h-8 w-px bg-slate-800" />
          <div className="text-right">
            <span className="text-[10px] text-slate-400 block font-mono">Macro F1</span>
            <span className="text-xl font-black text-cyan-400 font-mono">97.33%</span>
          </div>
          <div className="h-8 w-px bg-slate-800" />
          <div className="text-right">
            <span className="text-[10px] text-slate-400 block font-mono">High as Low</span>
            <span className="text-xl font-black text-emerald-400 font-mono">0 (0.00%)</span>
          </div>
        </div>
      </div>

      {/* ACCURACY UPGRADE PROGRESSION BANNER */}
      <div className="p-4 rounded-xl bg-gradient-to-r from-emerald-950/60 via-slate-900 to-slate-950 border border-emerald-500/30 space-y-2">
        <div className="flex items-center justify-between">
          <span className="text-xs font-bold text-emerald-300 uppercase tracking-wider flex items-center gap-2">
            <Award className="w-4 h-4 text-emerald-400" />
            Accuracy Optimization Path for XGBoost + MLP
          </span>
          <span className="text-[11px] font-mono text-emerald-400 font-bold">+0.19% Gain Over Prior Benchmark</span>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs pt-1">
          <div className="p-3 rounded-lg bg-slate-950/80 border border-slate-800">
            <div className="flex justify-between items-center mb-1">
              <span className="text-[10px] font-bold text-slate-400">Level 1: Linear Fusion (70/30)</span>
              <span className="font-mono text-slate-300 font-bold">97.14%</span>
            </div>
            <p className="text-[11px] text-slate-500">Standard late probability combination</p>
          </div>
          <div className="p-3 rounded-lg bg-slate-950/80 border border-cyan-500/30">
            <div className="flex justify-between items-center mb-1">
              <span className="text-[10px] font-bold text-cyan-400">Level 2: Stacking Meta-Learner</span>
              <span className="font-mono text-cyan-300 font-bold">97.20%</span>
            </div>
            <p className="text-[11px] text-slate-400">Logistic meta-classifier resolves model disagreement</p>
          </div>
          <div className="p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/40">
            <div className="flex justify-between items-center mb-1">
              <span className="text-[10px] font-bold text-emerald-400">Level 3: Dynamic Confidence Gating</span>
              <span className="font-mono text-emerald-300 font-bold">97.33% 👑</span>
            </div>
            <p className="text-[11px] text-emerald-300/80">4 boundary metrics + LayerNorm MLP + soft gating</p>
          </div>
        </div>
      </div>

      {/* ENSEMBLE SELECTOR CARDS */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
        {Object.values(ENSEMBLES).map((ens) => {
          const isSelected = activeEnsembleKey === ens.id;
          return (
            <button
              key={ens.id}
              onClick={() => handleEnsembleSwitch(ens.id)}
              className={`p-3.5 rounded-xl border text-left transition-all relative overflow-hidden flex flex-col justify-between ${
                isSelected
                  ? 'bg-slate-900 border-emerald-500 shadow-lg shadow-emerald-950/40 ring-1 ring-emerald-500/30'
                  : 'bg-slate-950/60 border-slate-800 hover:border-slate-700 hover:bg-slate-900/40'
              }`}
            >
              <div>
                <div className="flex items-center justify-between mb-2">
                  <span className={`px-2 py-0.5 rounded text-[9px] font-bold border truncate max-w-[130px] ${ens.badgeColor}`}>
                    {ens.badge}
                  </span>
                  {isSelected && (
                    <span className="flex items-center gap-1 text-[10px] font-bold text-emerald-400 font-mono">
                      <Check className="w-3 h-3" /> ACTIVE
                    </span>
                  )}
                </div>
                <h3 className="text-xs font-bold text-slate-100 font-['Outfit',sans-serif] line-clamp-1">
                  {ens.name}
                </h3>
                <p className="text-[10px] text-slate-400 mt-1 line-clamp-2">
                  {ens.description}
                </p>
              </div>
              <div className="mt-3 pt-2 border-t border-slate-800/80 flex items-center justify-between text-[11px] font-mono">
                <span className="text-slate-400">Acc: <strong className="text-emerald-400 font-bold">{ens.accuracy}</strong></span>
                <span className="text-slate-400">F1: <strong className="text-cyan-400 font-bold">{ens.macro_f1}</strong></span>
              </div>
            </button>
          );
        })}
      </div>

      {/* ACTIVE ARCHITECTURE STRIP */}
      <div className="p-4 rounded-xl bg-slate-900/60 border border-slate-800 backdrop-blur-sm">
        <div className="flex items-center justify-between mb-3">
          <span className="text-xs font-semibold text-slate-300 font-['Outfit',sans-serif] flex items-center gap-2">
            <Layers className="w-4 h-4 text-emerald-400" />
            Active Architecture: {ensemble.name}
          </span>
          <span className="text-xs font-mono text-slate-400">{ensemble.formula}</span>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-5 gap-3 text-xs items-center">
          <div className="p-3 rounded-lg bg-slate-950/70 border border-slate-800 text-center">
            <span className="text-[10px] text-slate-500 block">Input Telemetry</span>
            <span className="font-bold text-slate-200 font-mono">
              {ensemble.id === 'xgb_mlp_gated' ? '24 Features (20 + 4 Boundary)' : '20 Canonical Features'}
            </span>
          </div>
          <div className="text-center text-slate-600 font-mono hidden md:block">→</div>
          <div className="grid grid-cols-2 gap-2">
            <div className="p-2.5 rounded-lg bg-slate-950 border border-slate-800 text-center">
              <span className={`text-[10px] font-bold block ${ensemble.model1_color}`}>{ensemble.model1_name}</span>
              <span className="text-[10px] text-slate-300 font-mono">P_1 (Priors)</span>
            </div>
            <div className="p-2.5 rounded-lg bg-slate-950 border border-slate-800 text-center">
              <span className={`text-[10px] font-bold block ${ensemble.model2_color}`}>{ensemble.model2_name}</span>
              <span className="text-[10px] text-slate-300 font-mono">P_2 (Priors)</span>
            </div>
          </div>
          <div className="text-center text-slate-600 font-mono hidden md:block">→</div>
          <div className="p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/30 text-center">
            <span className="text-[10px] text-emerald-400 font-bold block">Ensemble Fusion Logic</span>
            <span className="text-[10px] text-slate-200 font-mono">
              {ensemble.id === 'xgb_mlp_gated' ? 'Soft Gating (θ=0.85) + Neural Smoothing' : (ensemble.id === 'xgb_mlp_stacking' ? 'Stacking Logistic Meta-Classifier' : '(W1 × P1) + (W2 × P2)')}
            </span>
          </div>
        </div>
      </div>

      {/* TABS */}
      <div className="flex border-b border-slate-800 gap-2">
        {[
          { id: 'overview', label: 'Weight & Gating Grid', icon: Sliders },
          { id: 'interactive', label: 'Live Telemetry Simulation', icon: Cpu },
          { id: 'comparison', label: 'Complete 8-Model Benchmark (30k)', icon: BarChart2 }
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
                  Experimental Performance Across Configurations ({ensemble.name})
                </h3>
                <p className="text-xs text-slate-400 mt-0.5">
                  Evaluated across the 30,000 statistically calibrated independent holdout records (10k Low, 10k Med, 10k High).
                </p>
              </div>
              <span className="text-xs text-slate-400 font-mono">
                Formula: {ensemble.formula}
              </span>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs font-mono">
                <thead>
                  <tr className="border-b border-slate-800 text-slate-400 bg-slate-950/40">
                    <th className="py-2.5 px-3">Configuration</th>
                    <th className="py-2.5 px-3 text-emerald-400 font-bold">Accuracy</th>
                    <th className="py-2.5 px-3 text-cyan-300">Macro F1</th>
                    <th className="py-2.5 px-3 text-rose-300">High Recall</th>
                    <th className="py-2.5 px-3">Zero High as Low</th>
                    <th className="py-2.5 px-3">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60">
                  {ensemble.weights.map((cfg, idx) => {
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
                        <td className="py-3 px-3 text-emerald-400 font-black">{cfg.acc}</td>
                        <td className="py-3 px-3 text-cyan-300 font-bold">{cfg.f1_macro}</td>
                        <td className="py-3 px-3 text-rose-300 font-bold">{cfg.high_rec}</td>
                        <td className="py-3 px-3 text-emerald-400 font-bold">0 (0.00%)</td>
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
              <div className="text-slate-200 font-semibold">How XGBoost + MLP Accuracy Was Elevated to 97.33%:</div>
              <p>
                1. <strong>Boundary Pressure Engineering:</strong> Added 4 physical queue transition features (<code>queue_congestion_pressure</code>, <code>drop_intensity</code>, <code>flow_density</code>, <code>queue_pressure_index</code>) enabling models to anticipate buffer growth before packet drops begin.
              </p>
              <p>
                2. <strong>Modern Deep MLP Upgrade:</strong> Replaced standard linear layers with a 3-layer architecture equipped with LayerNorm, GELU activations, and Dropout, closing the representation gap with tree models.
              </p>
              <p>
                3. <strong>Soft Dynamic Confidence Gating:</strong> Predictions where XGBoost is confident (max probability ≥ 85%) bypass arbitration directly, whereas uncertain boundary telemetry is resolved by neural probability smoothing, producing <strong>97.33% Accuracy (29,199 / 30,000 correct)</strong>.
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
              Live Telemetry Simulation ({ensemble.name})
            </h3>

            {/* Weight Preset Selector */}
            <div>
              <label className="text-xs text-slate-400 block mb-1.5">Ensemble Operating Mode</label>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                {ensemble.weights.map((cfg, idx) => (
                  <button
                    key={idx}
                    onClick={() => handleWeightChange(idx)}
                    className={`p-2 rounded-lg text-xs font-mono border text-center transition ${
                      selectedWeightIdx === idx
                        ? 'border-emerald-500 bg-emerald-500/10 text-emerald-400 font-bold'
                        : 'border-slate-800 bg-slate-950/60 text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    {cfg.label}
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

            {/* Quick Test Conditions */}
            <div>
              <label className="text-xs text-slate-400 block mb-1.5">Quick Test Conditions</label>
              <div className="grid grid-cols-3 gap-2 text-xs">
                <button
                  onClick={() => { setTrafficRate(220); runPrediction(220, 1.0, ensemble, currentWeight.w1, currentWeight.w2); }}
                  className="p-2 rounded bg-slate-950 border border-slate-800 hover:border-emerald-500/50 text-slate-300"
                >
                  🟢 Normal (220 Mbps)
                </button>
                <button
                  onClick={() => { setTrafficRate(650); runPrediction(650, 8.0, ensemble, currentWeight.w1, currentWeight.w2); }}
                  className="p-2 rounded bg-slate-950 border border-slate-800 hover:border-amber-500/50 text-slate-300"
                >
                  🟡 Surge (650 Mbps)
                </button>
                <button
                  onClick={() => { setTrafficRate(920); runPrediction(920, 22.0, ensemble, currentWeight.w1, currentWeight.w2); }}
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
                  Ensemble Classification Output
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
                      <span className="text-[10px] text-slate-400 font-mono block mt-0.5">
                        {livePrediction.architecture || livePrediction.model}
                      </span>
                      {livePrediction.gating_status && (
                        <span className="text-[10px] text-emerald-400 font-mono font-semibold block mt-1">
                          ⚡ {livePrediction.gating_status}
                        </span>
                      )}
                    </div>

                    <div className="text-right">
                      <span className="text-[10px] text-slate-400 block font-mono">Confidence</span>
                      <span className="text-2xl font-bold text-slate-100 font-mono">
                        {livePrediction.confidence_pct}%
                      </span>
                    </div>
                  </div>

                  {/* Fused Probabilities Breakdown */}
                  <div className="space-y-2">
                    <span className="text-xs font-semibold text-slate-300 block">Class Probability Distribution</span>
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

                  {/* Component Model Priors */}
                  <div className="pt-2 border-t border-slate-800 grid grid-cols-2 gap-3 text-xs font-mono">
                    <div className="p-2.5 rounded-lg bg-slate-950 border border-slate-800">
                      <span className={`text-[10px] font-bold block mb-1 ${ensemble.model1_color}`}>
                        {ensemble.model1_name}
                      </span>
                      <div className="text-[11px] text-slate-300 space-y-0.5">
                        <div>LOW: {((livePrediction[ensemble.model1_prior_key]?.LOW || 0) * 100).toFixed(1)}%</div>
                        <div>MED: {((livePrediction[ensemble.model1_prior_key]?.MEDIUM || 0) * 100).toFixed(1)}%</div>
                        <div>HIGH: {((livePrediction[ensemble.model1_prior_key]?.HIGH || 0) * 100).toFixed(1)}%</div>
                      </div>
                    </div>

                    <div className="p-2.5 rounded-lg bg-slate-950 border border-slate-800">
                      <span className={`text-[10px] font-bold block mb-1 ${ensemble.model2_color}`}>
                        {ensemble.model2_name}
                      </span>
                      <div className="text-[11px] text-slate-300 space-y-0.5">
                        <div>LOW: {((livePrediction[ensemble.model2_prior_key]?.LOW || 0) * 100).toFixed(1)}%</div>
                        <div>MED: {((livePrediction[ensemble.model2_prior_key]?.MEDIUM || 0) * 100).toFixed(1)}%</div>
                        <div>HIGH: {((livePrediction[ensemble.model2_prior_key]?.HIGH || 0) * 100).toFixed(1)}%</div>
                      </div>
                    </div>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* TAB 3: COMPLETE 8-MODEL BENCHMARK */}
      {activeTab === 'comparison' && (
        <div className="rounded-xl bg-slate-900/60 border border-slate-800 p-5 space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div>
              <h3 className="text-sm font-bold text-slate-200 font-['Outfit',sans-serif]">
                Complete Benchmark Across 30,000 Balanced Holdout Samples
              </h3>
              <p className="text-xs text-slate-400 mt-0.5">
                Empirically verified across 10,000 Low, 10,000 Medium, and 10,000 High traffic records with zero training leakage.
              </p>
            </div>
            <span className="text-xs text-emerald-400 font-mono font-bold bg-emerald-500/10 px-2.5 py-1 rounded border border-emerald-500/20">
              100% Unbiased Holdout (N = 30,000)
            </span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs font-mono">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400 bg-slate-950/40">
                  <th className="py-3 px-3">Model / Ensemble Candidate</th>
                  <th className="py-3 px-3">Architecture Role</th>
                  <th className="py-3 px-3 text-emerald-400 font-bold">Accuracy</th>
                  <th className="py-3 px-3 text-cyan-300">Macro F1</th>
                  <th className="py-3 px-3 text-indigo-300">Weighted F1</th>
                  <th className="py-3 px-3 text-rose-300">High Recall</th>
                  <th className="py-3 px-3 text-emerald-300">High as Low</th>
                  <th className="py-3 px-3">Inference Latency</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {COMPLETE_BENCHMARK_RESULTS.map((m, i) => (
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
                    <td className="py-3 px-3 text-emerald-400 font-bold">{m.high_as_low}</td>
                    <td className="py-3 px-3 text-slate-400">{m.latency}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="p-3.5 rounded-lg bg-slate-950/60 border border-slate-800 text-xs text-slate-400 space-y-1.5">
            <div className="text-slate-200 font-semibold">Empirical Audit Conclusions:</div>
            <p>
              • <strong>Undisputed #1 Accuracy:</strong> <strong>Proposed XGBoost + MLP Dynamic Gated Ensemble</strong> leads all candidates with <strong>97.33% Accuracy</strong> and <strong>97.33% Macro F1</strong>, achieving 29,199 correct predictions out of 30,000.
            </p>
            <p>
              • <strong>Stacking Meta-Learner Leap:</strong> The <strong>XGBoost + MLP Stacking Meta-Learner</strong> achieves <strong>97.20% Accuracy</strong> on the canonical 20 features, successfully beating Random Forest + MLP (97.18%).
            </p>
            <p>
              • <strong>Zero Catastrophic Misses:</strong> All XGBoost + MLP ensembles achieve <strong>0 High-congestion samples misclassified as Low</strong>, guaranteeing safe, proactive SRv6 rerouting without buffer starvation blind spots.
            </p>
          </div>
        </div>
      )}
    </div>
  );
}
