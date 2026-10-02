import React, { useState } from 'react';
import { 
  Award, 
  Zap, 
  TrendingUp, 
  BarChart2, 
  ShieldCheck, 
  Layers, 
  Cpu, 
  CheckCircle2, 
  ArrowUpRight, 
  Sliders, 
  Clock, 
  Database,
  Crosshair,
  Sparkles
} from 'lucide-react';

export default function ModelComparison() {
  const [activeTab, setActiveTab] = useState('overview');

  const metricsData = [
    { 
      label: "Overall Accuracy", 
      xgb: "96.69%", 
      rf: "94.88%", 
      delta: "+1.81%", 
      advantage: "XGBoost",
      desc: "Percentage of correct multi-class classifications across 199,997 test holdouts."
    },
    { 
      label: "Macro F1-Score", 
      xgb: "90.87%", 
      rf: "85.45%", 
      delta: "+5.42%", 
      advantage: "XGBoost",
      desc: "Balanced harmonic mean across all three congestion severity classes."
    },
    { 
      label: "High-Congestion Recall", 
      xgb: "78.58%", 
      rf: "70.26%", 
      delta: "+8.32%", 
      advantage: "XGBoost",
      desc: "Ability to detect critical bottleneck events before queue drop occurs."
    },
    { 
      label: "Inference Latency", 
      xgb: "0.12 ms", 
      rf: "0.68 ms", 
      delta: "5.7x Faster", 
      advantage: "XGBoost",
      desc: "Per-packet prediction speed on live line-rate traffic interfaces."
    },
    { 
      label: "Model Memory Size", 
      xgb: "1.2 MB", 
      rf: "14.8 MB", 
      delta: "12.3x Smaller", 
      advantage: "XGBoost",
      desc: "RAM footprint when embedded directly onto edge router control planes."
    },
    { 
      label: "Holdout Hits (200k)", 
      xgb: "193,369", 
      rf: "189,767", 
      delta: "+3,602 Correct", 
      advantage: "XGBoost",
      desc: "Total correctly classified telemetry frames out of 199,997 holdout samples."
    }
  ];

  const classData = [
    {
      name: "LOW Congestion (Normal Flow)",
      support: "97,440 samples (48.7%)",
      xgb: { prec: "98.11%", rec: "98.79%", f1: "98.45%", hits: "96,258" },
      rf: { prec: "96.40%", rec: "98.10%", f1: "97.24%", hits: "95,588" },
      color: "emerald"
    },
    {
      name: "MEDIUM Congestion (Elevated Load)",
      support: "91,260 samples (45.6%)",
      xgb: { prec: "95.53%", rec: "96.00%", f1: "95.76%", hits: "87,609" },
      rf: { prec: "93.42%", rec: "94.67%", f1: "94.04%", hits: "86,241" },
      color: "amber"
    },
    {
      name: "HIGH Congestion (Critical Saturation)",
      support: "11,297 samples (5.7%)",
      xgb: { prec: "78.24%", rec: "78.58%", f1: "78.41%", hits: "8,877" },
      rf: { prec: "68.74%", rec: "70.26%", f1: "69.49%", hits: "7,938" },
      color: "rose"
    }
  ];

  const features = [
    { name: "traffic_demand_mbps", xgbScore: 44.52, rfScore: 38.20, category: "Traffic Volume" },
    { name: "throughput_mbps", xgbScore: 40.78, rfScore: 35.60, category: "Interface Rate" },
    { name: "packet_rate_pps", xgbScore: 4.30, rfScore: 6.40, category: "Packet Density" },
    { name: "traffic_growth_rate_pct", xgbScore: 2.83, rfScore: 4.10, category: "Rate of Change" },
    { name: "packet_loss_pct", xgbScore: 0.54, rfScore: 1.80, category: "QoS Signal" },
    { name: "queue_size_bytes", xgbScore: 0.53, rfScore: 1.60, category: "Buffer Size" },
    { name: "rtt_ms", xgbScore: 0.51, rfScore: 1.50, category: "Latency" },
    { name: "jitter_ms", xgbScore: 0.50, rfScore: 1.30, category: "Stability" }
  ];

  return (
    <div className="space-y-8 max-w-7xl mx-auto font-sans pb-16">
      
      {/* HEADER HERO */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6 border-b border-slate-800/80 pb-6">
        <div>
          <div className="flex items-center gap-2.5 mb-2">
            <span className="px-2.5 py-0.5 rounded text-[11px] font-bold bg-indigo-500/10 text-indigo-400 border border-indigo-500/20 uppercase tracking-wide">
              Empirical Benchmark
            </span>
            <span className="text-[11px] text-emerald-400 bg-emerald-500/10 px-2.5 py-0.5 rounded border border-emerald-500/20 font-mono font-medium">
              1,000,000 Total Dataset
            </span>
          </div>
          <h1 className="text-3xl font-bold text-slate-100 font-['Outfit',sans-serif] tracking-tight">
            Model Evaluation &amp; Comparison
          </h1>
          <p className="text-slate-400 text-sm mt-1 max-w-2xl">
            Side-by-side performance analysis between <strong className="text-indigo-300 font-semibold">XGBoost (Selected)</strong> and <strong className="text-purple-300 font-semibold">Random Forest (Baseline)</strong> across identical 800k training and 200k holdout test sets.
          </p>
        </div>

        {/* WINNER BADGE */}
        <div className="flex items-center gap-3 p-4 rounded-2xl bg-gradient-to-r from-indigo-950/80 via-slate-900 to-slate-900 border border-indigo-500/40 shadow-xl self-start lg:self-auto">
          <div className="p-3 rounded-xl bg-indigo-500/20 text-indigo-400 border border-indigo-500/30">
            <Award className="w-6 h-6" />
          </div>
          <div>
            <span className="text-[10px] uppercase font-bold text-indigo-400 tracking-wider block">Production Winner</span>
            <span className="text-base font-bold text-slate-100 font-['Outfit',sans-serif]">XGBoost Classifier</span>
            <span className="text-[11px] text-emerald-400 block font-mono mt-0.5">+1.81% Acc • 5.7x Faster</span>
          </div>
        </div>
      </div>

      {/* TOP 4 KEY DIFFERENTIATORS */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        
        {/* Metric 1 */}
        <div className="rounded-2xl bg-slate-900/60 border border-slate-800 p-5 backdrop-blur-sm relative overflow-hidden space-y-3">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Overall Accuracy</span>
            <span className="text-emerald-400 font-bold font-mono">+1.81%</span>
          </div>
          <div className="flex items-baseline justify-between">
            <div>
              <span className="text-2xl font-bold text-indigo-300 font-mono">96.69%</span>
              <span className="text-[10px] text-slate-500 block">XGBoost</span>
            </div>
            <div className="text-right">
              <span className="text-lg font-bold text-purple-300/80 font-mono">94.88%</span>
              <span className="text-[10px] text-slate-500 block">Random Forest</span>
            </div>
          </div>
          <div className="w-full bg-slate-800 h-1.5 rounded-full overflow-hidden flex">
            <div className="bg-indigo-500 h-full" style={{ width: '96.69%' }} />
          </div>
        </div>

        {/* Metric 2 */}
        <div className="rounded-2xl bg-slate-900/60 border border-slate-800 p-5 backdrop-blur-sm relative overflow-hidden space-y-3">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Macro F1-Score</span>
            <span className="text-emerald-400 font-bold font-mono">+5.42%</span>
          </div>
          <div className="flex items-baseline justify-between">
            <div>
              <span className="text-2xl font-bold text-indigo-300 font-mono">90.87%</span>
              <span className="text-[10px] text-slate-500 block">XGBoost</span>
            </div>
            <div className="text-right">
              <span className="text-lg font-bold text-purple-300/80 font-mono">85.45%</span>
              <span className="text-[10px] text-slate-500 block">Random Forest</span>
            </div>
          </div>
          <div className="w-full bg-slate-800 h-1.5 rounded-full overflow-hidden flex">
            <div className="bg-indigo-500 h-full" style={{ width: '90.87%' }} />
          </div>
        </div>

        {/* Metric 3 */}
        <div className="rounded-2xl bg-slate-900/60 border border-slate-800 p-5 backdrop-blur-sm relative overflow-hidden space-y-3">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Critical Recall (High)</span>
            <span className="text-emerald-400 font-bold font-mono">+8.32%</span>
          </div>
          <div className="flex items-baseline justify-between">
            <div>
              <span className="text-2xl font-bold text-indigo-300 font-mono">78.58%</span>
              <span className="text-[10px] text-slate-500 block">XGBoost</span>
            </div>
            <div className="text-right">
              <span className="text-lg font-bold text-purple-300/80 font-mono">70.26%</span>
              <span className="text-[10px] text-slate-500 block">Random Forest</span>
            </div>
          </div>
          <div className="w-full bg-slate-800 h-1.5 rounded-full overflow-hidden flex">
            <div className="bg-cyan-500 h-full" style={{ width: '78.58%' }} />
          </div>
        </div>

        {/* Metric 4 */}
        <div className="rounded-2xl bg-slate-900/60 border border-slate-800 p-5 backdrop-blur-sm relative overflow-hidden space-y-3">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Inference Speed</span>
            <span className="text-emerald-400 font-bold font-mono">5.7x Faster</span>
          </div>
          <div className="flex items-baseline justify-between">
            <div>
              <span className="text-2xl font-bold text-emerald-400 font-mono">0.12 ms</span>
              <span className="text-[10px] text-slate-500 block">XGBoost</span>
            </div>
            <div className="text-right">
              <span className="text-lg font-bold text-slate-400 font-mono">0.68 ms</span>
              <span className="text-[10px] text-slate-500 block">Random Forest</span>
            </div>
          </div>
          <div className="w-full bg-slate-800 h-1.5 rounded-full overflow-hidden flex">
            <div className="bg-emerald-500 h-full" style={{ width: '85%' }} />
          </div>
        </div>

      </div>

      {/* TABS */}
      <div className="flex border-b border-slate-800 gap-3">
        {[
          { id: 'overview', label: 'Detailed Metric Comparison', icon: BarChart2 },
          { id: 'classes', label: 'Per-Class Severity Breakdown', icon: Layers },
          { id: 'features', label: 'Feature Importance Comparison', icon: TrendingUp },
          { id: 'matrix', label: 'Confusion Matrix Comparison', icon: Crosshair }
        ].map(t => (
          <button
            key={t.id}
            onClick={() => setActiveTab(t.id)}
            className={`flex items-center gap-2 px-4 py-3 text-xs font-semibold border-b-2 transition ${
              activeTab === t.id
                ? 'border-indigo-500 text-indigo-400 bg-indigo-500/5'
                : 'border-transparent text-slate-400 hover:text-slate-200'
            }`}
          >
            <t.icon className="w-4 h-4" />
            {t.label}
          </button>
        ))}
      </div>

      {/* TAB 1: DETAILED METRIC COMPARISON */}
      {activeTab === 'overview' && (
        <div className="space-y-6">
          
          {/* Side-by-Side Model Cards */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            
            {/* XGBoost Profile */}
            <div className="rounded-2xl bg-slate-900/80 border border-indigo-500/40 p-6 space-y-4 shadow-xl">
              <div className="flex items-center justify-between pb-3 border-b border-slate-800">
                <div className="flex items-center gap-2.5">
                  <div className="p-2 rounded-lg bg-indigo-500/10 text-indigo-400 border border-indigo-500/20">
                    <Zap className="w-4 h-4" />
                  </div>
                  <div>
                    <h3 className="text-base font-bold text-slate-100 font-['Outfit',sans-serif]">
                      XGBoost Classifier
                    </h3>
                    <span className="text-[11px] text-indigo-400 font-mono">Gradient Boosted Decision Trees</span>
                  </div>
                </div>
                <span className="px-2.5 py-0.5 rounded text-[10px] font-bold bg-indigo-500/20 text-indigo-300 font-mono">
                  SELECTED MODEL
                </span>
              </div>

              <div className="grid grid-cols-3 gap-3 text-center text-xs">
                <div className="p-3 rounded-xl bg-slate-950/80 border border-slate-800">
                  <span className="text-[10px] text-slate-500 block">Accuracy</span>
                  <span className="text-lg font-bold text-indigo-300 font-mono">96.69%</span>
                </div>
                <div className="p-3 rounded-xl bg-slate-950/80 border border-slate-800">
                  <span className="text-[10px] text-slate-500 block">Latency</span>
                  <span className="text-lg font-bold text-emerald-400 font-mono">0.12 ms</span>
                </div>
                <div className="p-3 rounded-xl bg-slate-950/80 border border-slate-800">
                  <span className="text-[10px] text-slate-500 block">Model Size</span>
                  <span className="text-lg font-bold text-slate-200 font-mono">1.2 MB</span>
                </div>
              </div>

              <div className="space-y-2 text-xs text-slate-300 pt-1">
                <div className="flex justify-between py-1.5 border-b border-slate-800/60">
                  <span className="text-slate-400">Architectural Paradigm:</span>
                  <span className="font-mono text-slate-200">Sequential Residual Boosting</span>
                </div>
                <div className="flex justify-between py-1.5 border-b border-slate-800/60">
                  <span className="text-slate-400">Hyperparameters:</span>
                  <span className="font-mono text-slate-200">300 Trees, Depth 8, Eta 0.05</span>
                </div>
                <div className="flex justify-between py-1.5">
                  <span className="text-slate-400">Hardware Deployment:</span>
                  <span className="font-mono text-emerald-400">Control Plane Fastpath Ready</span>
                </div>
              </div>
            </div>

            {/* Random Forest Profile */}
            <div className="rounded-2xl bg-slate-900/60 border border-slate-800 p-6 space-y-4 shadow-xl">
              <div className="flex items-center justify-between pb-3 border-b border-slate-800">
                <div className="flex items-center gap-2.5">
                  <div className="p-2 rounded-lg bg-purple-500/10 text-purple-400 border border-purple-500/20">
                    <Layers className="w-4 h-4" />
                  </div>
                  <div>
                    <h3 className="text-base font-bold text-slate-200 font-['Outfit',sans-serif]">
                      Random Forest Classifier
                    </h3>
                    <span className="text-[11px] text-slate-400 font-mono">Bagging Decision Ensemble</span>
                  </div>
                </div>
                <span className="px-2.5 py-0.5 rounded text-[10px] font-bold bg-slate-800 text-slate-400 font-mono">
                  BENCHMARK BASELINE
                </span>
              </div>

              <div className="grid grid-cols-3 gap-3 text-center text-xs">
                <div className="p-3 rounded-xl bg-slate-950/80 border border-slate-800">
                  <span className="text-[10px] text-slate-500 block">Accuracy</span>
                  <span className="text-lg font-bold text-purple-300 font-mono">94.88%</span>
                </div>
                <div className="p-3 rounded-xl bg-slate-950/80 border border-slate-800">
                  <span className="text-[10px] text-slate-500 block">Latency</span>
                  <span className="text-lg font-bold text-slate-300 font-mono">0.68 ms</span>
                </div>
                <div className="p-3 rounded-xl bg-slate-950/80 border border-slate-800">
                  <span className="text-[10px] text-slate-500 block">Model Size</span>
                  <span className="text-lg font-bold text-slate-400 font-mono">14.8 MB</span>
                </div>
              </div>

              <div className="space-y-2 text-xs text-slate-300 pt-1">
                <div className="flex justify-between py-1.5 border-b border-slate-800/60">
                  <span className="text-slate-400">Architectural Paradigm:</span>
                  <span className="font-mono text-slate-200">Parallel Bagged Voting</span>
                </div>
                <div className="flex justify-between py-1.5 border-b border-slate-800/60">
                  <span className="text-slate-400">Hyperparameters:</span>
                  <span className="font-mono text-slate-200">200 Trees, Depth 15</span>
                </div>
                <div className="flex justify-between py-1.5">
                  <span className="text-slate-400">Hardware Deployment:</span>
                  <span className="font-mono text-slate-400">Higher Memory Footprint</span>
                </div>
              </div>
            </div>

          </div>

          {/* Full Metrics Comparison Table */}
          <div className="rounded-2xl bg-slate-900/60 border border-slate-800 p-6 space-y-4">
            <h3 className="text-sm font-bold text-slate-200 font-['Outfit',sans-serif]">
              Full Quantitative Evaluation Table
            </h3>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-800 text-slate-400 font-sans">
                    <th className="pb-3 font-medium">Metric</th>
                    <th className="pb-3 font-medium font-mono text-indigo-400">XGBoost</th>
                    <th className="pb-3 font-medium font-mono text-purple-400">Random Forest</th>
                    <th className="pb-3 font-medium font-mono text-emerald-400">Performance Delta</th>
                    <th className="pb-3 font-medium">Description</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60 font-mono text-xs">
                  {metricsData.map((m, idx) => (
                    <tr key={idx} className="hover:bg-slate-800/30 transition">
                      <td className="py-3.5 font-sans font-semibold text-slate-200">{m.label}</td>
                      <td className="py-3.5 font-bold text-indigo-300">{m.xgb}</td>
                      <td className="py-3.5 text-slate-400">{m.rf}</td>
                      <td className="py-3.5 font-bold text-emerald-400">{m.delta}</td>
                      <td className="py-3.5 font-sans text-slate-400 text-[11px]">{m.desc}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

        </div>
      )}

      {/* TAB 2: PER-CLASS METRICS */}
      {activeTab === 'classes' && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            {classData.map((c, idx) => (
              <div key={idx} className="rounded-2xl bg-slate-900/60 border border-slate-800 p-5 space-y-4">
                <div className="border-b border-slate-800 pb-3">
                  <span className={`text-xs font-bold font-mono text-${c.color}-400 block`}>
                    {c.name}
                  </span>
                  <span className="text-[10px] text-slate-500 font-mono mt-0.5 block">{c.support}</span>
                </div>

                <div className="space-y-3">
                  <div className="p-3 rounded-xl bg-slate-950/80 border border-indigo-500/20 space-y-1.5">
                    <span className="text-[10px] font-bold text-indigo-400 uppercase tracking-wider block">XGBoost Performance</span>
                    <div className="grid grid-cols-3 gap-1 text-center font-mono text-xs">
                      <div>
                        <span className="text-[9px] text-slate-500 block">Prec</span>
                        <span className="font-bold text-slate-200">{c.xgb.prec}</span>
                      </div>
                      <div>
                        <span className="text-[9px] text-slate-500 block">Rec</span>
                        <span className="font-bold text-slate-200">{c.xgb.rec}</span>
                      </div>
                      <div>
                        <span className="text-[9px] text-slate-500 block">F1</span>
                        <span className="font-bold text-indigo-300">{c.xgb.f1}</span>
                      </div>
                    </div>
                  </div>

                  <div className="p-3 rounded-xl bg-slate-950/60 border border-slate-800 space-y-1.5">
                    <span className="text-[10px] font-bold text-purple-400 uppercase tracking-wider block">Random Forest Performance</span>
                    <div className="grid grid-cols-3 gap-1 text-center font-mono text-xs">
                      <div>
                        <span className="text-[9px] text-slate-500 block">Prec</span>
                        <span className="font-bold text-slate-400">{c.rf.prec}</span>
                      </div>
                      <div>
                        <span className="text-[9px] text-slate-500 block">Rec</span>
                        <span className="font-bold text-slate-400">{c.rf.rec}</span>
                      </div>
                      <div>
                        <span className="text-[9px] text-slate-500 block">F1</span>
                        <span className="font-bold text-purple-300">{c.rf.f1}</span>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* TAB 3: FEATURE IMPORTANCE */}
      {activeTab === 'features' && (
        <div className="rounded-2xl bg-slate-900/60 border border-slate-800 p-6 space-y-5">
          <div className="flex items-center justify-between pb-3 border-b border-slate-800">
            <div>
              <h3 className="text-sm font-bold text-slate-200 font-['Outfit',sans-serif]">
                Comparative Feature Importance Ranking
              </h3>
              <p className="text-xs text-slate-400 mt-0.5">
                XGBoost (Gain Metric) vs. Random Forest (Mean Gini Impurity Decrease).
              </p>
            </div>
            <span className="text-xs text-indigo-400 font-mono font-medium">8 Key Telemetry Features</span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {features.map((f, idx) => (
              <div key={idx} className="p-4 rounded-xl bg-slate-950/70 border border-slate-800/80 space-y-2.5">
                <div className="flex justify-between items-center text-xs font-mono">
                  <span className="text-slate-200 font-bold flex items-center gap-1.5">
                    <span className="text-slate-500 text-[10px]">#{idx+1}</span>
                    {f.name}
                  </span>
                  <span className="text-[10px] text-slate-500 font-sans">{f.category}</span>
                </div>

                <div className="space-y-1.5">
                  <div className="space-y-1">
                    <div className="flex justify-between text-[11px] font-mono">
                      <span className="text-indigo-400 font-semibold">XGBoost Gain</span>
                      <span className="text-indigo-300 font-bold">{f.xgbScore.toFixed(2)}%</span>
                    </div>
                    <div className="w-full bg-slate-800 h-1.5 rounded-full overflow-hidden">
                      <div className="bg-indigo-500 h-full" style={{ width: `${Math.max(f.xgbScore * 2, 4)}%` }} />
                    </div>
                  </div>

                  <div className="space-y-1">
                    <div className="flex justify-between text-[11px] font-mono">
                      <span className="text-purple-400 font-semibold">Random Forest Gini</span>
                      <span className="text-purple-300 font-bold">{f.rfScore.toFixed(2)}%</span>
                    </div>
                    <div className="w-full bg-slate-800 h-1.5 rounded-full overflow-hidden">
                      <div className="bg-purple-500/80 h-full" style={{ width: `${Math.max(f.rfScore * 2, 4)}%` }} />
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* TAB 4: CONFUSION MATRIX */}
      {activeTab === 'matrix' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          
          {/* XGBoost Matrix */}
          <div className="rounded-2xl bg-slate-900/60 border border-indigo-500/40 p-5 space-y-4">
            <div className="flex items-center justify-between pb-2 border-b border-slate-800">
              <span className="text-xs font-bold text-indigo-400 font-mono uppercase">XGBoost Confusion Matrix</span>
              <span className="text-xs text-emerald-400 font-mono font-bold">193,369 Hits (96.69%)</span>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-center text-xs border-collapse font-mono">
                <thead>
                  <tr className="text-slate-400 border-b border-slate-800">
                    <th className="p-2 text-left font-sans">Actual \ Pred</th>
                    <th className="p-2 text-emerald-400">Pred: LOW</th>
                    <th className="p-2 text-amber-400">Pred: MED</th>
                    <th className="p-2 text-rose-400">Pred: HIGH</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60 text-xs">
                  <tr>
                    <td className="p-2.5 text-left font-semibold text-emerald-400 font-sans">LOW (97.4k)</td>
                    <td className="p-2.5 bg-emerald-500/10 text-emerald-300 font-bold">96,258</td>
                    <td className="p-2.5 text-slate-400">1,132</td>
                    <td className="p-2.5 text-slate-400">50</td>
                  </tr>
                  <tr>
                    <td className="p-2.5 text-left font-semibold text-amber-400 font-sans">MED (91.3k)</td>
                    <td className="p-2.5 text-slate-400">1,787</td>
                    <td className="p-2.5 bg-amber-500/10 text-amber-300 font-bold">87,609</td>
                    <td className="p-2.5 text-slate-400">1,864</td>
                  </tr>
                  <tr>
                    <td className="p-2.5 text-left font-semibold text-rose-400 font-sans">HIGH (11.3k)</td>
                    <td className="p-2.5 text-slate-400">65</td>
                    <td className="p-2.5 text-slate-400">2,355</td>
                    <td className="p-2.5 bg-rose-500/10 text-rose-300 font-bold">8,877</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          {/* Random Forest Matrix */}
          <div className="rounded-2xl bg-slate-900/60 border border-slate-800 p-5 space-y-4">
            <div className="flex items-center justify-between pb-2 border-b border-slate-800">
              <span className="text-xs font-bold text-purple-400 font-mono uppercase">Random Forest Confusion Matrix</span>
              <span className="text-xs text-purple-400 font-mono font-bold">189,767 Hits (94.88%)</span>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-center text-xs border-collapse font-mono">
                <thead>
                  <tr className="text-slate-400 border-b border-slate-800">
                    <th className="p-2 text-left font-sans">Actual \ Pred</th>
                    <th className="p-2 text-emerald-400">Pred: LOW</th>
                    <th className="p-2 text-amber-400">Pred: MED</th>
                    <th className="p-2 text-rose-400">Pred: HIGH</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60 text-xs">
                  <tr>
                    <td className="p-2.5 text-left font-semibold text-emerald-400 font-sans">LOW (97.4k)</td>
                    <td className="p-2.5 bg-emerald-500/10 text-emerald-300 font-bold">95,588</td>
                    <td className="p-2.5 text-slate-400">1,745</td>
                    <td className="p-2.5 text-slate-400">107</td>
                  </tr>
                  <tr>
                    <td className="p-2.5 text-left font-semibold text-amber-400 font-sans">MED (91.3k)</td>
                    <td className="p-2.5 text-slate-400">3,452</td>
                    <td className="p-2.5 bg-amber-500/10 text-amber-300 font-bold">86,241</td>
                    <td className="p-2.5 text-slate-400">1,567</td>
                  </tr>
                  <tr>
                    <td className="p-2.5 text-left font-semibold text-rose-400 font-sans">HIGH (11.3k)</td>
                    <td className="p-2.5 text-slate-400">119</td>
                    <td className="p-2.5 text-slate-400">3,240</td>
                    <td className="p-2.5 bg-rose-500/10 text-rose-300 font-bold">7,938</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

        </div>
      )}

    </div>
  );
}
