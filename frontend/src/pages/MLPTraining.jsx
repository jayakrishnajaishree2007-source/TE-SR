import React, { useState, useEffect } from 'react';
import { 
  Sliders, 
  BarChart2, 
  Brain, 
  Layers, 
  Activity, 
  ShieldCheck, 
  Zap, 
  CheckCircle2,
  RefreshCw,
  Cpu
} from 'lucide-react';

export default function MLPTraining() {
  const [activeTab, setActiveTab] = useState('metrics');
  const [liveInfo, setLiveInfo] = useState(null);
  const [loading, setLoading] = useState(true);

  // Hyperparameters
  const hyperparams = [
    { label: "hidden_layer_sizes", value: "(64, 32)", desc: "2 hidden dense layers" },
    { label: "activation", value: "'relu'", desc: "Rectified Linear Unit" },
    { label: "solver", value: "'adam'", desc: "Adaptive Moment Estimation" },
    { label: "max_iter", value: "500", desc: "Maximum training epochs" },
    { label: "random_state", value: "42", desc: "Deterministic seed" },
    { label: "features_scaler", value: "StandardScaler", desc: "Zero-mean, unit-variance" },
    { label: "features_count", value: "20 features", desc: "Exact telemetry feature order" },
    { label: "target_classes", value: "3 classes", desc: "LOW, MEDIUM, HIGH" }
  ];

  // Actual evaluation metrics on holdout test set
  const metrics = {
    accuracy: "95.00%",
    macroPrecision: "95.09%",
    weightedPrecision: "95.46%",
    macroRecall: "95.49%",
    weightedRecall: "95.00%",
    macroF1: "95.05%",
    weightedF1: "94.98%",
    latency: "0.0044 ms",
    trainSamples: 720,
    testSamples: 180,
    totalSamples: 900
  };

  const classMetrics = [
    { 
      name: "LOW Congestion", 
      precision: "100.00%", 
      recall: "88.24%", 
      f1: "93.75%", 
      support: 68,
      hits: "60 / 68",
      color: "text-emerald-400",
      bg: "bg-emerald-500/10",
      border: "border-emerald-500/20"
    },
    { 
      name: "MEDIUM Congestion", 
      precision: "88.71%", 
      recall: "100.00%", 
      f1: "94.02%", 
      support: 55,
      hits: "55 / 55",
      color: "text-amber-400",
      bg: "bg-amber-500/10",
      border: "border-amber-500/20"
    },
    { 
      name: "HIGH Congestion", 
      precision: "96.55%", 
      recall: "98.25%", 
      f1: "97.39%", 
      support: 57,
      hits: "56 / 57",
      color: "text-rose-400",
      bg: "bg-rose-500/10",
      border: "border-rose-500/20"
    }
  ];

  const confusionMatrix = [
    { actual: "LOW (Normal)", predLow: 60, predMed: 6, predHigh: 2, total: 68 },
    { actual: "MEDIUM (Elevated)", predLow: 0, predMed: 55, predHigh: 0, total: 55 },
    { actual: "HIGH (Critical)", predLow: 0, predMed: 1, predHigh: 56, total: 57 }
  ];

  useEffect(() => {
    fetch('http://localhost:8000/model/mlp-training-info')
      .then(r => r.ok ? r.json() : null)
      .then(data => {
        if (data) setLiveInfo(data);
      })
      .catch(e => console.log("MLP live info check:", e))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-6 max-w-7xl mx-auto font-sans pb-12">
      {/* HEADER */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-800/80 pb-5">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="px-2 py-0.5 rounded text-[11px] font-bold bg-cyan-500/10 text-cyan-400 border border-cyan-500/20 flex items-center gap-1.5">
              <Brain className="w-3 h-3" />
              NEURAL NETWORK
            </span>
            <span className="text-[11px] text-slate-400 bg-slate-800 px-2 py-0.5 rounded border border-slate-700 font-medium">
              Multi-Layer Perceptron (MLP)
            </span>
            {liveInfo?.model_loaded && (
              <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 flex items-center gap-1">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>
                API ACTIVE
              </span>
            )}
          </div>
          <h1 className="text-2xl font-bold text-slate-100 font-['Outfit',sans-serif] tracking-tight">
            Multi-Layer Perceptron (MLP) Classifier
          </h1>
          <p className="text-slate-400 text-xs mt-0.5">
            Feed-forward artificial neural network trained on 20 standardized network telemetry features for 15-minute congestion forecasting.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <div className="text-right">
            <span className="text-[10px] text-slate-400 block font-mono">Test Accuracy</span>
            <span className="text-lg font-black text-cyan-400 font-mono">{metrics.accuracy}</span>
          </div>
          <div className="h-8 w-px bg-slate-800" />
          <div className="text-right">
            <span className="text-[10px] text-slate-400 block font-mono">Architecture</span>
            <span className="text-lg font-black text-slate-200 font-mono">64 x 32 Dense</span>
          </div>
        </div>
      </div>

      {/* KPI METRIC CARDS */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="p-4 rounded-xl bg-slate-900/60 border border-slate-800 backdrop-blur-sm">
          <span className="text-xs text-slate-400">Test Accuracy</span>
          <div className="mt-1 text-2xl font-bold text-slate-100 font-mono">{metrics.accuracy}</div>
          <span className="text-[10px] text-slate-400 font-medium">171 / 180 Holdout Hits</span>
        </div>

        <div className="p-4 rounded-xl bg-slate-900/60 border border-slate-800 backdrop-blur-sm">
          <span className="text-xs text-slate-400">Macro F1-Score</span>
          <div className="mt-1 text-2xl font-bold text-cyan-400 font-mono">{metrics.macroF1}</div>
          <span className="text-[10px] text-slate-400 font-medium">Weighted F1: {metrics.weightedF1}</span>
        </div>

        <div className="p-4 rounded-xl bg-slate-900/60 border border-slate-800 backdrop-blur-sm">
          <span className="text-xs text-slate-400">High-Congestion Recall</span>
          <div className="mt-1 text-2xl font-bold text-rose-400 font-mono">98.25%</div>
          <span className="text-[10px] text-emerald-400 font-medium">56 / 57 High Events Caught</span>
        </div>

        <div className="p-4 rounded-xl bg-slate-900/60 border border-slate-800 backdrop-blur-sm">
          <span className="text-xs text-slate-400">Inference Latency</span>
          <div className="mt-1 text-2xl font-bold text-slate-200 font-mono">{metrics.latency}</div>
          <span className="text-[10px] text-slate-400 font-medium">~227,000 predictions/sec</span>
        </div>
      </div>

      {/* TABS */}
      <div className="flex border-b border-slate-800 gap-2">
        {[
          { id: 'metrics', label: 'Architecture & Hyperparameters', icon: Sliders },
          { id: 'report', label: 'Classification Report', icon: ShieldCheck },
          { id: 'matrix', label: 'Confusion Matrix Heatmap', icon: BarChart2 }
        ].map(t => (
          <button
            key={t.id}
            onClick={() => setActiveTab(t.id)}
            className={`flex items-center gap-2 px-4 py-2.5 text-xs font-semibold border-b-2 transition ${
              activeTab === t.id
                ? 'border-cyan-500 text-cyan-400 bg-cyan-500/5'
                : 'border-transparent text-slate-400 hover:text-slate-200'
            }`}
          >
            <t.icon className="w-3.5 h-3.5" />
            {t.label}
          </button>
        ))}
      </div>

      {/* TAB 1: ARCHITECTURE & HYPERPARAMETERS */}
      {activeTab === 'metrics' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="rounded-xl bg-slate-900/60 border border-slate-800 p-5 space-y-4">
            <h3 className="text-sm font-bold text-slate-200 font-['Outfit',sans-serif] flex items-center gap-2">
              <Layers className="w-4 h-4 text-cyan-400" />
              Neural Network Topology
            </h3>
            
            <div className="p-4 rounded-lg bg-slate-950/70 border border-slate-800 text-xs space-y-3">
              <div className="flex items-center justify-between border-b border-slate-800/80 pb-2">
                <span className="text-slate-400">Input Layer:</span>
                <span className="font-mono font-bold text-slate-200">20 Input Features (StandardScaler normalized)</span>
              </div>
              <div className="flex items-center justify-between border-b border-slate-800/80 pb-2">
                <span className="text-slate-400">Hidden Layer 1:</span>
                <span className="font-mono font-bold text-cyan-400">64 Neurons (ReLU activation)</span>
              </div>
              <div className="flex items-center justify-between border-b border-slate-800/80 pb-2">
                <span className="text-slate-400">Hidden Layer 2:</span>
                <span className="font-mono font-bold text-cyan-400">32 Neurons (ReLU activation)</span>
              </div>
              <div className="flex items-center justify-between pb-1">
                <span className="text-slate-400">Output Layer:</span>
                <span className="font-mono font-bold text-emerald-400">3 Softmax Probabilities (LOW, MEDIUM, HIGH)</span>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-2.5">
              {hyperparams.map((h, i) => (
                <div key={i} className="p-2.5 rounded-lg bg-slate-950/60 border border-slate-800 text-xs flex flex-col justify-between">
                  <div className="flex justify-between items-center mb-1">
                    <span className="text-slate-400 font-mono text-[11px]">{h.label}</span>
                    <span className="font-bold text-cyan-300 font-mono text-[11px]">{h.value}</span>
                  </div>
                  <span className="text-[10px] text-slate-500">{h.desc}</span>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-xl bg-slate-900/60 border border-slate-800 p-5 space-y-4">
            <h3 className="text-sm font-bold text-slate-200 font-['Outfit',sans-serif] flex items-center gap-2">
              <Activity className="w-4 h-4 text-cyan-400" />
              Pipeline Overview
            </h3>

            <div className="p-4 rounded-lg bg-slate-950/70 border border-slate-800 text-xs space-y-3">
              <div className="flex items-center gap-2 text-cyan-400 font-mono font-semibold">
                <span>1. Telemetry Ingestion</span>
                <span className="text-slate-600">→</span>
                <span>2. StandardScaler</span>
                <span className="text-slate-600">→</span>
                <span>3. MLP (64, 32)</span>
                <span className="text-slate-600">→</span>
                <span>4. Tri-State Classification</span>
              </div>
              <p className="text-slate-400 text-xs leading-relaxed">
                The MLP model maps the 20 real-time interface metrics through two non-linear hidden representations. Standard scaling is applied to eliminate unit bias across microsecond latencies, gigabit rates, and packet queue byte counters.
              </p>
            </div>

            <div className="space-y-2.5">
              {classMetrics.map((row, i) => (
                <div key={i} className="p-3 rounded-lg bg-slate-950/60 border border-slate-800 text-xs flex items-center justify-between">
                  <div>
                    <span className={`font-semibold font-mono ${row.color}`}>{row.name}</span>
                    <span className="text-[10px] text-slate-500 block">Hits: {row.hits} ({row.support} samples)</span>
                  </div>
                  <div className="flex gap-3 font-mono text-[11px]">
                    <span className="text-slate-400">P: <strong className="text-slate-200">{row.precision}</strong></span>
                    <span className="text-slate-400">R: <strong className="text-slate-200">{row.recall}</strong></span>
                    <span className="text-slate-400">F1: <strong className="text-cyan-300">{row.f1}</strong></span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: CLASSIFICATION REPORT */}
      {activeTab === 'report' && (
        <div className="rounded-xl bg-slate-900/60 border border-slate-800 p-5 space-y-4">
          <div className="flex justify-between items-center">
            <h3 className="text-sm font-bold text-slate-200 font-['Outfit',sans-serif]">
              Detailed Classification Report (Holdout Test Set N = 180)
            </h3>
            <span className="text-xs text-slate-400 font-mono">Stratified 80/20 Split (Seed: 42)</span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs font-mono">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400 bg-slate-950/40">
                  <th className="py-2.5 px-3">Class Label</th>
                  <th className="py-2.5 px-3">Precision</th>
                  <th className="py-2.5 px-3">Recall</th>
                  <th className="py-2.5 px-3">F1-Score</th>
                  <th className="py-2.5 px-3">Support</th>
                  <th className="py-2.5 px-3">Evaluation Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {classMetrics.map((c, i) => (
                  <tr key={i} className="hover:bg-slate-800/20">
                    <td className="py-3 px-3 font-bold flex items-center gap-2">
                      <span className={`w-2 h-2 rounded-full ${c.color.replace('text-', 'bg-')}`}></span>
                      <span className={c.color}>{c.name}</span>
                    </td>
                    <td className="py-3 px-3 text-slate-200">{c.precision}</td>
                    <td className="py-3 px-3 text-slate-200">{c.recall}</td>
                    <td className="py-3 px-3 font-bold text-cyan-300">{c.f1}</td>
                    <td className="py-3 px-3 text-slate-400">{c.support}</td>
                    <td className="py-3 px-3 text-slate-400 text-[11px]">Correct: {c.hits}</td>
                  </tr>
                ))}
                <tr className="bg-slate-950/60 font-bold border-t-2 border-slate-700">
                  <td className="py-3 px-3 text-slate-300">Accuracy</td>
                  <td className="py-3 px-3 text-slate-400">-</td>
                  <td className="py-3 px-3 text-slate-400">-</td>
                  <td className="py-3 px-3 text-cyan-400">{metrics.accuracy}</td>
                  <td className="py-3 px-3 text-slate-300">{metrics.testSamples}</td>
                  <td className="py-3 px-3 text-slate-400 text-[11px]">171 / 180 total hits</td>
                </tr>
                <tr className="bg-slate-950/40">
                  <td className="py-2.5 px-3 text-slate-400">Macro Average</td>
                  <td className="py-2.5 px-3 text-slate-300">{metrics.macroPrecision}</td>
                  <td className="py-2.5 px-3 text-slate-300">{metrics.macroRecall}</td>
                  <td className="py-2.5 px-3 text-cyan-300">{metrics.macroF1}</td>
                  <td className="py-2.5 px-3 text-slate-400">{metrics.testSamples}</td>
                  <td className="py-2.5 px-3 text-slate-500 text-[11px]">Unweighted class mean</td>
                </tr>
                <tr className="bg-slate-950/40">
                  <td className="py-2.5 px-3 text-slate-400">Weighted Average</td>
                  <td className="py-2.5 px-3 text-slate-300">{metrics.weightedPrecision}</td>
                  <td className="py-2.5 px-3 text-slate-300">{metrics.weightedRecall}</td>
                  <td className="py-2.5 px-3 text-cyan-300">{metrics.weightedF1}</td>
                  <td className="py-2.5 px-3 text-slate-400">{metrics.testSamples}</td>
                  <td className="py-2.5 px-3 text-slate-500 text-[11px]">Support-weighted average</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* TAB 3: CONFUSION MATRIX */}
      {activeTab === 'matrix' && (
        <div className="rounded-xl bg-slate-900/60 border border-slate-800 p-5 space-y-4">
          <div className="flex justify-between items-center">
            <h3 className="text-sm font-bold text-slate-200 font-['Outfit',sans-serif]">
              Holdout Confusion Matrix (N = 180)
            </h3>
            <span className="text-xs text-slate-400 font-mono">Row: Actual Class | Column: Predicted Class</span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-center text-xs font-mono">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400 bg-slate-950/50">
                  <th className="py-3 px-4 text-left">Actual Class</th>
                  <th className="py-3 px-4 bg-emerald-500/10 text-emerald-400 border-x border-slate-800">
                    Predicted LOW
                  </th>
                  <th className="py-3 px-4 bg-amber-500/10 text-amber-400 border-r border-slate-800">
                    Predicted MEDIUM
                  </th>
                  <th className="py-3 px-4 bg-rose-500/10 text-rose-400">
                    Predicted HIGH
                  </th>
                  <th className="py-3 px-4 border-l border-slate-800 text-slate-400">Total Support</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {confusionMatrix.map((row, i) => (
                  <tr key={i} className="hover:bg-slate-800/20">
                    <td className="py-3 px-4 text-left font-bold text-slate-200">
                      {row.actual}
                    </td>
                    <td className={`py-3 px-4 border-x border-slate-800 ${row.actual.includes('LOW') ? 'bg-emerald-500/20 text-emerald-300 font-bold text-sm' : 'text-slate-400'}`}>
                      {row.predLow}
                    </td>
                    <td className={`py-3 px-4 border-r border-slate-800 ${row.actual.includes('MEDIUM') ? 'bg-amber-500/20 text-amber-300 font-bold text-sm' : 'text-slate-400'}`}>
                      {row.predMed}
                    </td>
                    <td className={`py-3 px-4 ${row.actual.includes('HIGH') ? 'bg-rose-500/20 text-rose-300 font-bold text-sm' : 'text-slate-400'}`}>
                      {row.predHigh}
                    </td>
                    <td className="py-3 px-4 border-l border-slate-800 text-slate-300 font-bold">
                      {row.total}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="p-3 rounded-lg bg-slate-950/60 border border-slate-800 text-xs text-slate-400 leading-relaxed">
            <strong className="text-slate-200">Matrix Breakdown:</strong> The MLP model correctly identified <strong>60 of 68 LOW</strong> samples (with 6 predicted as MEDIUM and 2 as HIGH), <strong>55 of 55 MEDIUM</strong> samples (100% recall), and <strong>56 of 57 HIGH</strong> samples (98.25% recall, only 1 predicted as MEDIUM). Zero critical HIGH congestion events were misclassified as LOW.
          </div>
        </div>
      )}
    </div>
  );
}

