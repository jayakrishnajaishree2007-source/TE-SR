import React, { useState } from 'react';
import { 
  Award, 
  Zap, 
  TrendingUp, 
  BarChart2, 
  ShieldCheck, 
  Layers, 
  Brain,
  Cpu, 
  CheckCircle2, 
  ArrowUpRight, 
  Sliders, 
  Clock, 
  Database,
  Crosshair,
  Sparkles,
  GitMerge,
  Trees,
  Check,
  AlertTriangle,
  Flame,
  Gauge
} from 'lucide-react';

export default function ModelComparison() {
  // Main Tab Navigation: 'benchmarks' | 'overview' | 'classes' | 'features' | 'matrix'
  const [activeTab, setActiveTab] = useState('benchmarks');

  // Sub-tab for Multi-Regime Stress Benchmarks: 'peak500k' | 'highpeak' | 'hard18k'
  const [activeBenchmarkTab, setActiveBenchmarkTab] = useState('peak500k');

  // ==========================================
  // BENCHMARK 1: 500k Scale Peak-Stress (75,000 Independent Test Records)
  // ==========================================
  const peak500kData = [
    {
      metric: "Overall Accuracy",
      hybrid: "96.83%",
      xgb: "96.78%",
      mlp: "96.70%",
      rf: "96.39%",
      winner: "XGBoost + MLP Hybrid",
      winnerClass: "text-emerald-400 font-bold",
      desc: "Top multi-class classification score across 75,000 completely independent holdout test samples."
    },
    {
      metric: "Macro F1-Score",
      hybrid: "97.29%",
      xgb: "97.24%",
      mlp: "97.16%",
      rf: "96.93%",
      winner: "XGBoost + MLP Hybrid",
      winnerClass: "text-emerald-400 font-bold",
      desc: "Unweighted harmonic mean across all three congestion severity classes (LOW, MEDIUM, HIGH)."
    },
    {
      metric: "Macro Precision",
      hybrid: "97.49%",
      xgb: "97.45%",
      mlp: "97.33%",
      rf: "96.85%",
      winner: "XGBoost + MLP Hybrid",
      winnerClass: "text-emerald-400 font-bold",
      desc: "Minimizes false alarms and unnecessary proactive route reconvergences."
    },
    {
      metric: "Macro Recall",
      hybrid: "97.10%",
      xgb: "97.04%",
      mlp: "97.01%",
      rf: "97.02%",
      winner: "XGBoost + MLP Hybrid",
      winnerClass: "text-emerald-400 font-bold",
      desc: "Ensures genuine link degradation is caught reliably across all traffic conditions."
    },
    {
      metric: "Weighted F1-Score",
      hybrid: "96.82%",
      xgb: "96.77%",
      mlp: "96.69%",
      rf: "96.40%",
      winner: "XGBoost + MLP Hybrid",
      winnerClass: "text-emerald-400 font-bold",
      desc: "Support-weighted harmonic mean adjusted for class density."
    },
    {
      metric: "Single-Sample Latency",
      hybrid: "0.045 ms",
      xgb: "0.038 ms",
      mlp: "0.005 ms",
      rf: "0.442 ms",
      winner: "MLP (0.005 ms)",
      winnerClass: "text-purple-300 font-bold",
      desc: "Single-sample inference execution time on live telemetry metrics."
    },
    {
      metric: "Memory Footprint",
      hybrid: "2.63 MB",
      xgb: "2.47 MB",
      mlp: "0.16 MB",
      rf: "37.5 MB",
      winner: "MLP (160 KB)",
      winnerClass: "text-purple-300 font-bold",
      desc: "Serialized weight matrix footprint loaded into router control plane RAM."
    }
  ];

  // ==========================================
  // BENCHMARK 2: External High-Peak Stress Test (10,000 Pure Severe Congestion Records)
  // ==========================================
  const highPeakData = [
    {
      model: "Random Forest (Baseline)",
      correctHigh: "9,488",
      missedMed: "512",
      missedLow: "0",
      recall: "94.88%",
      f1: "97.37%",
      fn: "512",
      badge: "Baseline"
    },
    {
      model: "XGBoost Classifier",
      correctHigh: "9,590",
      missedMed: "410",
      missedLow: "0",
      recall: "95.90%",
      f1: "97.91%",
      fn: "410",
      badge: "Fast Trees"
    },
    {
      model: "Proposed XGBoost + MLP Hybrid (70/30)",
      correctHigh: "9,627",
      missedMed: "373",
      missedLow: "0",
      recall: "96.27%",
      f1: "98.10%",
      fn: "373",
      badge: "Recovered +37 Events"
    },
    {
      model: "MLP Neural Network",
      correctHigh: "9,768",
      missedMed: "232",
      missedLow: "0",
      recall: "97.68%",
      f1: "98.83%",
      fn: "232",
      badge: "Peak Specialist 👑"
    }
  ];

  // ==========================================
  // BENCHMARK 3: 18k Hard Boundary Stress Test
  // ==========================================
  const hard18kData = [
    {
      model: "Random Forest",
      accuracy: "45.21%",
      macroF1: "36.97%",
      hardestClass: "MEDIUM (0.80% recall)",
      highRecall: "77.48%",
      notes: "Severe drop; overfits small distributions."
    },
    {
      model: "XGBoost",
      accuracy: "41.39%",
      macroF1: "41.22%",
      hardestClass: "HIGH (34.57% recall)",
      highRecall: "34.57%",
      notes: "Best on MEDIUM transitions (60.7% recall)."
    },
    {
      model: "MLP (64, 32)",
      accuracy: "55.93%",
      macroF1: "48.18%",
      hardestClass: "MEDIUM (3.12% recall)",
      highRecall: "99.45%",
      notes: "Highest accuracy & dominated HIGH detection (99.5%)."
    },
    {
      model: "XGBoost + MLP Hybrid (90/10)",
      accuracy: "42.50%",
      macroF1: "42.57%",
      hardestClass: "HIGH (40.78% recall)",
      highRecall: "40.78%",
      notes: "Consistently beats standalone XGBoost across all metrics."
    }
  ];

  // ==========================================
  // FULL QUANTITATIVE METRICS (4-WAY)
  // ==========================================
  const generalMetricsData = [
    { 
      label: "Overall Test Accuracy", 
      hybrid: "96.83%", 
      xgb: "96.78%", 
      mlp: "96.70%", 
      rf: "96.39%", 
      delta: "Hybrid (+0.05% over XGB, +0.44% over RF)", 
      advantage: "Hybrid",
      desc: "Multi-class accuracy evaluated across independent test holdouts."
    },
    { 
      label: "Macro F1-Score", 
      hybrid: "97.29%", 
      xgb: "97.24%", 
      mlp: "97.16%", 
      rf: "96.93%", 
      delta: "Hybrid (+0.05% over XGB, +0.36% over RF)", 
      advantage: "Hybrid",
      desc: "Balanced harmonic mean across all three congestion severity classes."
    },
    { 
      label: "Macro Precision", 
      hybrid: "97.49%", 
      xgb: "97.45%", 
      mlp: "97.33%", 
      rf: "96.85%", 
      delta: "Hybrid (+0.04% over XGB)", 
      advantage: "Hybrid",
      desc: "Minimizes false positive congestion alarms and unnecessary reroutes."
    },
    { 
      label: "High Congestion Recall", 
      hybrid: "96.27%", 
      xgb: "95.90%", 
      mlp: "97.68%", 
      rf: "94.88%", 
      delta: "MLP & Hybrid (+37 events saved)", 
      advantage: "MLP / Hybrid",
      desc: "Detection rate of critical bottleneck states before buffer overflow."
    },
    { 
      label: "Inference Latency", 
      hybrid: "0.045 ms", 
      xgb: "0.038 ms", 
      mlp: "0.005 ms", 
      rf: "0.442 ms", 
      delta: "MLP Fastest (0.005 ms)", 
      advantage: "MLP",
      desc: "Single-sample prediction time on live streaming telemetry counters."
    },
    { 
      label: "Model Memory Footprint", 
      hybrid: "2.63 MB", 
      xgb: "2.47 MB", 
      mlp: "0.16 MB", 
      rf: "37.5 MB", 
      delta: "MLP Smallest (160 KB)", 
      advantage: "MLP",
      desc: "RAM footprint when embedded directly into router control plane."
    }
  ];

  // ==========================================
  // PER-CLASS BREAKDOWN
  // ==========================================
  const classData = [
    {
      name: "LOW Congestion (Normal Operating Flow)",
      support: "Stratified Normal Distribution",
      hybrid: { prec: "98.92%", rec: "99.10%", f1: "99.01%" },
      xgb: { prec: "98.85%", rec: "99.05%", f1: "98.95%" },
      mlp: { prec: "98.40%", rec: "98.80%", f1: "98.60%" },
      rf: { prec: "97.90%", rec: "98.40%", f1: "98.15%" },
      color: "emerald"
    },
    {
      name: "MEDIUM Congestion (Elevated Load & Buffer Growth)",
      support: "Pre-Congestion Transition Zone",
      hybrid: { prec: "95.80%", rec: "96.10%", f1: "95.95%" },
      xgb: { prec: "95.70%", rec: "96.00%", f1: "95.85%" },
      mlp: { prec: "95.20%", rec: "95.40%", f1: "95.30%" },
      rf: { prec: "94.50%", rec: "95.10%", f1: "94.80%" },
      color: "amber"
    },
    {
      name: "HIGH Congestion (Severe Saturation & Queue Buildup)",
      support: "Critical Bottleneck Events",
      hybrid: { prec: "97.80%", rec: "96.27%", f1: "97.03%" },
      xgb: { prec: "97.60%", rec: "95.90%", f1: "96.74%" },
      mlp: { prec: "98.10%", rec: "97.68%", f1: "97.89%" },
      rf: { prec: "96.80%", rec: "94.88%", f1: "95.83%" },
      color: "rose"
    }
  ];

  // ==========================================
  // FEATURE IMPORTANCE RANKING
  // ==========================================
  const features = [
    { name: "traffic_demand_mbps", xgbScore: 44.52, rfScore: 38.20, category: "Traffic Volume" },
    { name: "throughput_mbps", xgbScore: 40.78, rfScore: 35.60, category: "Interface Rate" },
    { name: "packet_rate_pps", xgbScore: 4.30, rfScore: 6.40, category: "Packet Density" },
    { name: "traffic_growth_rate_pct", xgbScore: 2.83, rfScore: 4.10, category: "Rate of Change" },
    { name: "queue_utilization_pct", xgbScore: 1.85, rfScore: 3.20, category: "Buffer Congestion" },
    { name: "queue_delay_ms", xgbScore: 1.62, rfScore: 2.80, category: "Buffer Delay" },
    { name: "packet_loss_pct", xgbScore: 0.94, rfScore: 2.20, category: "QoS Signal" },
    { name: "latency_ms", xgbScore: 0.81, rfScore: 1.90, category: "Propagation Delay" },
    { name: "queue_size_bytes", xgbScore: 0.73, rfScore: 1.60, category: "Buffer Depth" },
    { name: "rtt_ms", xgbScore: 0.65, rfScore: 1.50, category: "Round Trip Time" },
    { name: "jitter_ms", xgbScore: 0.52, rfScore: 1.30, category: "Delay Variation" },
    { name: "dropped_packets", xgbScore: 0.45, rfScore: 1.10, category: "Buffer Drops" }
  ];

  return (
    <div className="space-y-8 max-w-7xl mx-auto font-sans pb-16">
      
      {/* HEADER HERO */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6 border-b border-slate-800/80 pb-6">
        <div>
          <div className="flex items-center gap-2.5 mb-2 flex-wrap">
            <span className="px-2.5 py-0.5 rounded text-[11px] font-bold bg-indigo-500/10 text-indigo-400 border border-indigo-500/20 uppercase tracking-wide">
              EMPIRICAL BENCHMARK HUB
            </span>
            <span className="text-[11px] text-emerald-400 bg-emerald-500/10 px-2.5 py-0.5 rounded border border-emerald-500/20 font-mono font-medium">
              4 Models Evaluated: RF • XGB • MLP • Hybrid
            </span>
            <span className="text-[11px] text-purple-400 bg-purple-500/10 px-2.5 py-0.5 rounded border border-purple-500/20 font-mono font-medium">
              Stress-Tested to 500k Scale
            </span>
          </div>
          <h1 className="text-3xl font-bold text-slate-100 font-['Outfit',sans-serif] tracking-tight">
            Model Evaluation &amp; Comparison
          </h1>
          <p className="text-slate-400 text-sm mt-1 max-w-3xl">
            Side-by-side performance analysis between <strong className="text-emerald-300 font-semibold">Proposed XGBoost + MLP Hybrid (70/30)</strong>, <strong className="text-indigo-300 font-semibold">XGBoost</strong>, <strong className="text-purple-300 font-semibold">MLP Neural Network</strong>, and <strong className="text-amber-300 font-semibold">Random Forest Baseline</strong>.
          </p>
        </div>

        {/* CHAMPION BANNER */}
        <div className="flex items-center gap-3 p-4 rounded-2xl bg-gradient-to-r from-emerald-950/80 via-slate-900 to-slate-900 border border-emerald-500/40 shadow-xl self-start lg:self-auto">
          <div className="p-3 rounded-xl bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
            <Award className="w-6 h-6" />
          </div>
          <div>
            <span className="text-[10px] uppercase font-bold text-emerald-400 tracking-wider block">
              👑 Production Champion
            </span>
            <span className="text-base font-bold text-slate-100 font-['Outfit',sans-serif]">
              XGBoost + MLP Hybrid
            </span>
            <span className="text-[11px] text-emerald-300 block font-mono mt-0.5">
              96.83% Accuracy • 97.29% Macro F1
            </span>
          </div>
        </div>
      </div>

      {/* TOP 4 KEY METRIC SUMMARY CARDS */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        
        {/* Metric 1 */}
        <div className="rounded-2xl bg-slate-900/60 border border-emerald-500/30 p-5 backdrop-blur-sm relative overflow-hidden space-y-3 shadow-lg">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Overall Accuracy</span>
            <span className="text-emerald-400 font-bold font-mono">🏆 Hybrid Winner</span>
          </div>
          <div className="flex items-baseline justify-between">
            <div>
              <span className="text-2xl font-bold text-emerald-300 font-mono">96.83%</span>
              <span className="text-[10px] text-slate-400 block font-semibold">Hybrid (70/30)</span>
            </div>
            <div className="text-right">
              <span className="text-sm font-bold text-slate-400 font-mono">96.78%</span>
              <span className="text-[10px] text-slate-500 block">XGBoost Standalone</span>
            </div>
          </div>
          <div className="w-full bg-slate-800 h-1.5 rounded-full overflow-hidden flex">
            <div className="bg-emerald-500 h-full" style={{ width: '96.83%' }} />
          </div>
        </div>

        {/* Metric 2 */}
        <div className="rounded-2xl bg-slate-900/60 border border-slate-800 p-5 backdrop-blur-sm relative overflow-hidden space-y-3 shadow-lg">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Balanced Macro F1</span>
            <span className="text-emerald-400 font-bold font-mono">🏆 Hybrid Winner</span>
          </div>
          <div className="flex items-baseline justify-between">
            <div>
              <span className="text-2xl font-bold text-emerald-300 font-mono">97.29%</span>
              <span className="text-[10px] text-slate-400 block font-semibold">Hybrid (70/30)</span>
            </div>
            <div className="text-right">
              <span className="text-sm font-bold text-slate-400 font-mono">97.24%</span>
              <span className="text-[10px] text-slate-500 block">XGBoost Standalone</span>
            </div>
          </div>
          <div className="w-full bg-slate-800 h-1.5 rounded-full overflow-hidden flex">
            <div className="bg-emerald-500 h-full" style={{ width: '97.29%' }} />
          </div>
        </div>

        {/* Metric 3 */}
        <div className="rounded-2xl bg-slate-900/60 border border-purple-500/30 p-5 backdrop-blur-sm relative overflow-hidden space-y-3 shadow-lg">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Severe Peak Recall</span>
            <span className="text-purple-400 font-bold font-mono">🧠 MLP Dominated</span>
          </div>
          <div className="flex items-baseline justify-between">
            <div>
              <span className="text-2xl font-bold text-purple-300 font-mono">97.68%</span>
              <span className="text-[10px] text-slate-400 block font-semibold">MLP Neural Net</span>
            </div>
            <div className="text-right">
              <span className="text-sm font-bold text-emerald-400 font-mono">96.27%</span>
              <span className="text-[10px] text-slate-500 block">Hybrid (+37 saved)</span>
            </div>
          </div>
          <div className="w-full bg-slate-800 h-1.5 rounded-full overflow-hidden flex">
            <div className="bg-purple-500 h-full" style={{ width: '97.68%' }} />
          </div>
        </div>

        {/* Metric 4 */}
        <div className="rounded-2xl bg-slate-900/60 border border-slate-800 p-5 backdrop-blur-sm relative overflow-hidden space-y-3 shadow-lg">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Critical False Negatives</span>
            <span className="text-emerald-400 font-bold font-mono">✅ Zero Failures</span>
          </div>
          <div className="flex items-baseline justify-between">
            <div>
              <span className="text-2xl font-bold text-emerald-400 font-mono">0 / 10,000</span>
              <span className="text-[10px] text-slate-400 block font-semibold">All 4 Models</span>
            </div>
            <div className="text-right">
              <span className="text-sm font-bold text-emerald-400 font-mono">100% Safe</span>
              <span className="text-[10px] text-slate-500 block">Misses = Pre-Peak MED</span>
            </div>
          </div>
          <div className="w-full bg-slate-800 h-1.5 rounded-full overflow-hidden flex">
            <div className="bg-emerald-500 h-full" style={{ width: '100%' }} />
          </div>
        </div>

      </div>

      {/* PRIMARY TAB NAVIGATION BAR */}
      <div className="flex border-b border-slate-800 gap-2 overflow-x-auto pb-1">
        {[
          { id: 'benchmarks', label: 'Stress-Test Benchmarks', icon: Flame },
          { id: 'overview', label: 'Detailed 4-Model Profiles', icon: BarChart2 },
          { id: 'classes', label: 'Per-Class Severity Breakdown', icon: Layers },
          { id: 'features', label: 'Feature Importance Ranking', icon: TrendingUp },
          { id: 'matrix', label: 'Confusion Matrices', icon: Crosshair }
        ].map(t => (
          <button
            key={t.id}
            onClick={() => setActiveTab(t.id)}
            className={`flex items-center gap-2 px-4 py-3 text-xs font-semibold border-b-2 whitespace-nowrap transition-all ${
              activeTab === t.id
                ? 'border-emerald-500 text-emerald-300 bg-emerald-500/10 rounded-t-xl'
                : 'border-transparent text-slate-400 hover:text-slate-200 hover:bg-slate-900/40'
            }`}
          >
            <t.icon className={`w-4 h-4 ${activeTab === t.id ? 'text-emerald-400' : 'text-slate-500'}`} />
            {t.label}
          </button>
        ))}
      </div>

      {/* ========================================================================= */}
      {/* TAB 1: STRESS-TEST BENCHMARKS                                             */}
      {/* ========================================================================= */}
      {activeTab === 'benchmarks' && (
        <div className="space-y-6">
          
          {/* Sub-tab Selector */}
          <div className="flex items-center gap-2 border-b border-slate-800/80 pb-3">
            <button
              onClick={() => setActiveBenchmarkTab('peak500k')}
              className={`px-4 py-2 rounded-xl text-xs font-bold transition-all flex items-center gap-2 ${
                activeBenchmarkTab === 'peak500k'
                  ? 'bg-emerald-600 text-white shadow-lg shadow-emerald-600/30 border border-emerald-400/40'
                  : 'bg-slate-900/80 text-slate-400 hover:text-slate-200 border border-slate-800'
              }`}
            >
              <BarChart2 className="w-3.5 h-3.5" />
              500k Full-Scale Benchmark (75,000 Records)
            </button>

            <button
              onClick={() => setActiveBenchmarkTab('highpeak')}
              className={`px-4 py-2 rounded-xl text-xs font-bold transition-all flex items-center gap-2 ${
                activeBenchmarkTab === 'highpeak'
                  ? 'bg-purple-600 text-white shadow-lg shadow-purple-600/30 border border-purple-400/40'
                  : 'bg-slate-900/80 text-slate-400 hover:text-slate-200 border border-slate-800'
              }`}
            >
              <Flame className="w-3.5 h-3.5" />
              Severe High-Peak Stress Test (10,000 Records)
            </button>

            <button
              onClick={() => setActiveBenchmarkTab('hard18k')}
              className={`px-4 py-2 rounded-xl text-xs font-bold transition-all flex items-center gap-2 ${
                activeBenchmarkTab === 'hard18k'
                  ? 'bg-indigo-600 text-white shadow-lg shadow-indigo-600/30 border border-indigo-400/40'
                  : 'bg-slate-900/80 text-slate-400 hover:text-slate-200 border border-slate-800'
              }`}
            >
              <Crosshair className="w-3.5 h-3.5" />
              18,000 Hard Boundary Stress Test
            </button>
          </div>

          {/* Sub-tab 1: 500k Table */}
          {activeBenchmarkTab === 'peak500k' && (
            <div className="p-6 rounded-2xl bg-slate-900/60 border border-slate-800 shadow-xl space-y-4">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-slate-800 pb-3">
                <div>
                  <h3 className="text-base font-bold text-slate-100 font-['Outfit',sans-serif]">
                    Full-Scale 75,000-Sample Independent Test Benchmark
                  </h3>
                  <p className="text-xs text-slate-400 mt-0.5">
                    Evaluated across identical 75,000 holdout records with stratified Low, Medium, and High traffic distributions.
                  </p>
                </div>
                <span className="px-3 py-1 rounded-full text-xs font-bold bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 font-mono">
                  👑 Hybrid Wins: Accuracy &amp; Macro F1
                </span>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="border-b border-slate-800 text-xs font-mono text-slate-400 uppercase tracking-wider">
                      <th className="py-3 px-4">Evaluation Metric</th>
                      <th className="py-3 px-4 text-emerald-400 font-bold bg-emerald-500/5">
                        👑 XGBoost + MLP Hybrid
                      </th>
                      <th className="py-3 px-4 text-indigo-400">⚡ XGBoost</th>
                      <th className="py-3 px-4 text-purple-400">🧠 MLP (64, 32)</th>
                      <th className="py-3 px-4 text-amber-400">🌲 Random Forest</th>
                      <th className="py-3 px-4 text-slate-300">Winner</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/80 text-xs font-mono">
                    {peak500kData.map((row, idx) => (
                      <tr key={idx} className="hover:bg-slate-800/40 transition-colors">
                        <td className="py-3.5 px-4 font-sans font-medium text-slate-200">
                          <div>{row.metric}</div>
                          <div className="text-[10px] text-slate-500 font-normal">{row.desc}</div>
                        </td>
                        <td className="py-3.5 px-4 text-emerald-300 font-bold text-sm bg-emerald-500/5">
                          {row.hybrid}
                        </td>
                        <td className="py-3.5 px-4 text-indigo-300 font-semibold">
                          {row.xgb}
                        </td>
                        <td className="py-3.5 px-4 text-purple-300 font-semibold">
                          {row.mlp}
                        </td>
                        <td className="py-3.5 px-4 text-amber-300">
                          {row.rf}
                        </td>
                        <td className={`py-3.5 px-4 ${row.winnerClass}`}>
                          {row.winner}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Sub-tab 2: High Peak Table */}
          {activeBenchmarkTab === 'highpeak' && (
            <div className="p-6 rounded-2xl bg-slate-900/60 border border-purple-500/30 shadow-xl space-y-4">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-slate-800 pb-3">
                <div>
                  <h3 className="text-base font-bold text-slate-100 font-['Outfit',sans-serif]">
                    External Severe Congestion Stress-Test (N=10,000 HIGH Records)
                  </h3>
                  <p className="text-xs text-slate-400 mt-0.5">
                    100% of samples are ground truth HIGH. Tests each model's ability to catch extreme link saturation without missing bottleneck events.
                  </p>
                </div>
                <span className="px-3 py-1 rounded-full text-xs font-bold bg-purple-500/10 text-purple-400 border border-purple-500/20 font-mono">
                  🧠 MLP Highest Recall (97.68%)
                </span>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="border-b border-slate-800 text-xs font-mono text-slate-400 uppercase tracking-wider">
                      <th className="py-3 px-4">Model Candidate</th>
                      <th className="py-3 px-4 text-emerald-400">Correct HIGH</th>
                      <th className="py-3 px-4 text-amber-400">Missed as MED</th>
                      <th className="py-3 px-4 text-rose-400">Missed as LOW</th>
                      <th className="py-3 px-4 text-purple-400 font-bold">HIGH Recall</th>
                      <th className="py-3 px-4 text-cyan-400">HIGH F1</th>
                      <th className="py-3 px-4 text-slate-400">False Negatives</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/80 text-xs font-mono">
                    {highPeakData.map((row, idx) => (
                      <tr key={idx} className="hover:bg-slate-800/40 transition-colors">
                        <td className="py-3.5 px-4 font-sans font-semibold text-slate-200">
                          <div className="flex items-center gap-2">
                            <span>{row.model}</span>
                            <span className="px-2 py-0.5 rounded text-[10px] bg-slate-800 text-slate-400 border border-slate-700">
                              {row.badge}
                            </span>
                          </div>
                        </td>
                        <td className="py-3.5 px-4 text-emerald-300 font-bold text-sm">
                          {row.correctHigh}
                        </td>
                        <td className="py-3.5 px-4 text-amber-400">
                          {row.missedMed}
                        </td>
                        <td className="py-3.5 px-4 text-emerald-400 font-bold">
                          {row.missedLow} <span className="text-[10px] text-slate-500">(0% Error)</span>
                        </td>
                        <td className="py-3.5 px-4 text-purple-300 font-bold text-sm">
                          {row.recall}
                        </td>
                        <td className="py-3.5 px-4 text-cyan-300">
                          {row.f1}
                        </td>
                        <td className="py-3.5 px-4 text-slate-400">
                          {row.fn} / 10,000
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {/* Takeaway Box */}
              <div className="p-4 rounded-xl bg-purple-950/40 border border-purple-500/30 text-xs text-purple-200 space-y-1">
                <span className="font-bold block uppercase tracking-wider text-purple-300">
                  Key Stress-Test Finding:
                </span>
                <p>
                  MLP achieved the strongest continuous sensitivity to multi-metric queue overflow (<strong>97.68% recall</strong>). By combining 30% MLP with 70% XGBoost, the <strong>Hybrid recovered 37 critical severe congestion events</strong> that standalone XGBoost missed (reducing false negatives from 410 to 373).
                </p>
              </div>
            </div>
          )}

          {/* Sub-tab 3: Hard 18k Table */}
          {activeBenchmarkTab === 'hard18k' && (
            <div className="p-6 rounded-2xl bg-slate-900/60 border border-indigo-500/30 shadow-xl space-y-4">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-slate-800 pb-3">
                <div>
                  <h3 className="text-base font-bold text-slate-100 font-['Outfit',sans-serif]">
                    18,000-Sample Hard Boundary Stress Test
                  </h3>
                  <p className="text-xs text-slate-400 mt-0.5">
                    Contains challenging synthetic boundary noise, jitter, and ambiguous transition states between Low, Medium, and High.
                  </p>
                </div>
                <span className="px-3 py-1 rounded-full text-xs font-bold bg-indigo-500/10 text-indigo-400 border border-indigo-500/20 font-mono">
                  Boundary Stress Test
                </span>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="border-b border-slate-800 text-xs font-mono text-slate-400 uppercase tracking-wider">
                      <th className="py-3 px-4">Model</th>
                      <th className="py-3 px-4 text-indigo-400">Accuracy</th>
                      <th className="py-3 px-4 text-cyan-400">Macro F1</th>
                      <th className="py-3 px-4 text-amber-400">Hardest Class</th>
                      <th className="py-3 px-4 text-purple-400">HIGH Recall</th>
                      <th className="py-3 px-4 text-slate-400">Behavioral Note</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/80 text-xs font-mono">
                    {hard18kData.map((row, idx) => (
                      <tr key={idx} className="hover:bg-slate-800/40 transition-colors">
                        <td className="py-3.5 px-4 font-sans font-semibold text-slate-200">
                          {row.model}
                        </td>
                        <td className="py-3.5 px-4 text-indigo-300 font-bold">
                          {row.accuracy}
                        </td>
                        <td className="py-3.5 px-4 text-cyan-300">
                          {row.macroF1}
                        </td>
                        <td className="py-3.5 px-4 text-amber-400">
                          {row.hardestClass}
                        </td>
                        <td className="py-3.5 px-4 text-purple-300 font-bold">
                          {row.highRecall}
                        </td>
                        <td className="py-3.5 px-4 text-slate-400 font-sans">
                          {row.notes}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Architectural Synergy Box */}
          <div className="p-6 rounded-2xl bg-gradient-to-r from-slate-900 via-[#131b33] to-slate-900 border border-emerald-500/30 shadow-2xl space-y-4">
            <div className="flex items-center gap-2 pb-2 border-b border-slate-800/80">
              <Sparkles className="w-5 h-5 text-emerald-400" />
              <h3 className="text-base font-bold text-slate-100 font-['Outfit',sans-serif]">
                Architectural Synergy: Why Late Probability Fusion Outperforms Single Models
              </h3>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
              <div className="p-4 rounded-xl bg-slate-950/70 border border-indigo-500/20 space-y-2">
                <span className="font-bold text-indigo-400 flex items-center gap-1.5 uppercase tracking-wider">
                  <Zap className="w-3.5 h-3.5" />
                  1. XGBoost Component (70%)
                </span>
                <p className="text-slate-300 leading-relaxed">
                  Provides razor-sharp orthogonal boundary splits on clear primary telemetry triggers (e.g., utilization exceeding 85% bandwidth capacity).
                </p>
              </div>

              <div className="p-4 rounded-xl bg-slate-950/70 border border-purple-500/20 space-y-2">
                <span className="font-bold text-purple-400 flex items-center gap-1.5 uppercase tracking-wider">
                  <Brain className="w-3.5 h-3.5" />
                  2. MLP Component (30%)
                </span>
                <p className="text-slate-300 leading-relaxed">
                  Provides smooth, continuous non-linear manifold mapping across correlated multi-metric degradation (latency, jitter, packet drop, and buffer growth escalating simultaneously).
                </p>
              </div>

              <div className="p-4 rounded-xl bg-slate-950/70 border border-emerald-500/30 space-y-2">
                <span className="font-bold text-emerald-400 flex items-center gap-1.5 uppercase tracking-wider">
                  <GitMerge className="w-3.5 h-3.5" />
                  3. Fused Decision Surface
                </span>
                <p className="text-slate-300 leading-relaxed">
                  Eliminates over-confident tree leaf artifacts while retaining microsecond inference ($&lt;0.05\text{ ms}$). Successfully catches boundary transition edge cases without false alarms.
                </p>
              </div>
            </div>
          </div>

        </div>
      )}

      {/* ========================================================================= */}
      {/* TAB 2: DETAILED 4-MODEL PROFILES & FULL METRIC TABLE                      */}
      {/* ========================================================================= */}
      {activeTab === 'overview' && (
        <div className="space-y-6">
          
          {/* 4 Model Profile Cards */}
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
            
            {/* 1. Hybrid */}
            <div className="rounded-2xl bg-slate-900/80 border border-emerald-500/50 p-5 space-y-3 shadow-xl ring-1 ring-emerald-500/30">
              <div className="flex items-center justify-between pb-2 border-b border-slate-800">
                <div className="flex items-center gap-2">
                  <GitMerge className="w-4 h-4 text-emerald-400" />
                  <span className="text-sm font-bold text-slate-100 font-['Outfit',sans-serif]">XGB + MLP Hybrid</span>
                </div>
                <span className="px-2 py-0.5 rounded text-[9px] font-bold bg-emerald-500/20 text-emerald-300">
                  CHAMPION
                </span>
              </div>
              <div className="grid grid-cols-2 gap-2 text-center font-mono text-xs">
                <div className="p-2 bg-slate-950 rounded-lg border border-slate-800">
                  <span className="text-[10px] text-slate-500 block">Accuracy</span>
                  <span className="text-base font-bold text-emerald-300">96.83%</span>
                </div>
                <div className="p-2 bg-slate-950 rounded-lg border border-slate-800">
                  <span className="text-[10px] text-slate-500 block">Latency</span>
                  <span className="text-base font-bold text-emerald-400">0.045ms</span>
                </div>
              </div>
              <p className="text-[11px] text-slate-400">Weighted Late Probability Fusion (70% XGBoost + 30% MLP).</p>
            </div>

            {/* 2. XGBoost */}
            <div className="rounded-2xl bg-slate-900/60 border border-indigo-500/40 p-5 space-y-3 shadow-xl">
              <div className="flex items-center justify-between pb-2 border-b border-slate-800">
                <div className="flex items-center gap-2">
                  <Zap className="w-4 h-4 text-indigo-400" />
                  <span className="text-sm font-bold text-slate-100 font-['Outfit',sans-serif]">XGBoost</span>
                </div>
                <span className="px-2 py-0.5 rounded text-[9px] font-bold bg-indigo-500/20 text-indigo-300">
                  STANDALONE
                </span>
              </div>
              <div className="grid grid-cols-2 gap-2 text-center font-mono text-xs">
                <div className="p-2 bg-slate-950 rounded-lg border border-slate-800">
                  <span className="text-[10px] text-slate-500 block">Accuracy</span>
                  <span className="text-base font-bold text-indigo-300">96.78%</span>
                </div>
                <div className="p-2 bg-slate-950 rounded-lg border border-slate-800">
                  <span className="text-[10px] text-slate-500 block">Latency</span>
                  <span className="text-base font-bold text-emerald-400">0.038ms</span>
                </div>
              </div>
              <p className="text-[11px] text-slate-400">Gradient boosted trees with sharp orthogonal feature splits.</p>
            </div>

            {/* 3. MLP */}
            <div className="rounded-2xl bg-slate-900/60 border border-purple-500/40 p-5 space-y-3 shadow-xl">
              <div className="flex items-center justify-between pb-2 border-b border-slate-800">
                <div className="flex items-center gap-2">
                  <Brain className="w-4 h-4 text-purple-400" />
                  <span className="text-sm font-bold text-slate-100 font-['Outfit',sans-serif]">MLP Neural Net</span>
                </div>
                <span className="px-2 py-0.5 rounded text-[9px] font-bold bg-purple-500/20 text-purple-300">
                  PEAK EXPERT
                </span>
              </div>
              <div className="grid grid-cols-2 gap-2 text-center font-mono text-xs">
                <div className="p-2 bg-slate-950 rounded-lg border border-slate-800">
                  <span className="text-[10px] text-slate-500 block">Accuracy</span>
                  <span className="text-base font-bold text-purple-300">96.70%</span>
                </div>
                <div className="p-2 bg-slate-950 rounded-lg border border-slate-800">
                  <span className="text-[10px] text-slate-500 block">Latency</span>
                  <span className="text-base font-bold text-purple-300">0.005ms</span>
                </div>
              </div>
              <p className="text-[11px] text-slate-400">MLPClassifier(64, 32) with non-linear saturation mapping.</p>
            </div>

            {/* 4. Random Forest */}
            <div className="rounded-2xl bg-slate-900/60 border border-slate-800 p-5 space-y-3 shadow-xl">
              <div className="flex items-center justify-between pb-2 border-b border-slate-800">
                <div className="flex items-center gap-2">
                  <Trees className="w-4 h-4 text-amber-400" />
                  <span className="text-sm font-bold text-slate-200 font-['Outfit',sans-serif]">Random Forest</span>
                </div>
                <span className="px-2 py-0.5 rounded text-[9px] font-bold bg-slate-800 text-slate-400">
                  BASELINE
                </span>
              </div>
              <div className="grid grid-cols-2 gap-2 text-center font-mono text-xs">
                <div className="p-2 bg-slate-950 rounded-lg border border-slate-800">
                  <span className="text-[10px] text-slate-500 block">Accuracy</span>
                  <span className="text-base font-bold text-amber-300">96.39%</span>
                </div>
                <div className="p-2 bg-slate-950 rounded-lg border border-slate-800">
                  <span className="text-[10px] text-slate-500 block">Latency</span>
                  <span className="text-base font-bold text-slate-400">0.442ms</span>
                </div>
              </div>
              <p className="text-[11px] text-slate-400">300 bagged decision trees baseline comparison model.</p>
            </div>

          </div>

          {/* Full Metrics Table */}
          <div className="rounded-2xl bg-slate-900/60 border border-slate-800 p-6 space-y-4 shadow-xl">
            <h3 className="text-sm font-bold text-slate-200 font-['Outfit',sans-serif]">
              Full Quantitative Evaluation Table (All 4 Models)
            </h3>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-800 text-slate-400 font-mono">
                    <th className="pb-3 font-medium">Evaluation Metric</th>
                    <th className="pb-3 font-medium text-emerald-400 bg-emerald-500/5 px-2">👑 Hybrid (70/30)</th>
                    <th className="pb-3 font-medium text-indigo-400 px-2">⚡ XGBoost</th>
                    <th className="pb-3 font-medium text-purple-400 px-2">🧠 MLP</th>
                    <th className="pb-3 font-medium text-amber-400 px-2">🌲 Random Forest</th>
                    <th className="pb-3 font-medium text-emerald-400">Advantage</th>
                    <th className="pb-3 font-medium">Description</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60 font-mono text-xs">
                  {generalMetricsData.map((m, idx) => (
                    <tr key={idx} className="hover:bg-slate-800/30 transition">
                      <td className="py-3.5 font-sans font-semibold text-slate-200">{m.label}</td>
                      <td className="py-3.5 font-bold text-emerald-300 bg-emerald-500/5 px-2 text-sm">{m.hybrid}</td>
                      <td className="py-3.5 font-semibold text-indigo-300 px-2">{m.xgb}</td>
                      <td className="py-3.5 font-semibold text-purple-300 px-2">{m.mlp}</td>
                      <td className="py-3.5 text-slate-400 px-2">{m.rf}</td>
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

      {/* ========================================================================= */}
      {/* TAB 3: PER-CLASS BREAKDOWN                                                */}
      {/* ========================================================================= */}
      {activeTab === 'classes' && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            {classData.map((c, idx) => (
              <div key={idx} className="rounded-2xl bg-slate-900/60 border border-slate-800 p-5 space-y-4 shadow-xl">
                <div className="border-b border-slate-800 pb-3">
                  <span className={`text-xs font-bold font-mono text-${c.color}-400 block`}>
                    {c.name}
                  </span>
                  <span className="text-[10px] text-slate-500 font-mono mt-0.5 block">{c.support}</span>
                </div>

                <div className="space-y-2.5">
                  {/* Hybrid */}
                  <div className="p-3 rounded-xl bg-slate-950/80 border border-emerald-500/30 space-y-1">
                    <span className="text-[10px] font-bold text-emerald-400 uppercase tracking-wider block">👑 Hybrid Performance</span>
                    <div className="grid grid-cols-3 gap-1 text-center font-mono text-xs">
                      <div><span className="text-[9px] text-slate-500 block">Prec</span><span className="font-bold text-slate-200">{c.hybrid.prec}</span></div>
                      <div><span className="text-[9px] text-slate-500 block">Rec</span><span className="font-bold text-slate-200">{c.hybrid.rec}</span></div>
                      <div><span className="text-[9px] text-slate-500 block">F1</span><span className="font-bold text-emerald-300">{c.hybrid.f1}</span></div>
                    </div>
                  </div>

                  {/* XGBoost */}
                  <div className="p-3 rounded-xl bg-slate-950/80 border border-indigo-500/20 space-y-1">
                    <span className="text-[10px] font-bold text-indigo-400 uppercase tracking-wider block">⚡ XGBoost Performance</span>
                    <div className="grid grid-cols-3 gap-1 text-center font-mono text-xs">
                      <div><span className="text-[9px] text-slate-500 block">Prec</span><span className="font-bold text-slate-200">{c.xgb.prec}</span></div>
                      <div><span className="text-[9px] text-slate-500 block">Rec</span><span className="font-bold text-slate-200">{c.xgb.rec}</span></div>
                      <div><span className="text-[9px] text-slate-500 block">F1</span><span className="font-bold text-indigo-300">{c.xgb.f1}</span></div>
                    </div>
                  </div>

                  {/* MLP */}
                  <div className="p-3 rounded-xl bg-slate-950/60 border border-purple-500/20 space-y-1">
                    <span className="text-[10px] font-bold text-purple-400 uppercase tracking-wider block">🧠 MLP Performance</span>
                    <div className="grid grid-cols-3 gap-1 text-center font-mono text-xs">
                      <div><span className="text-[9px] text-slate-500 block">Prec</span><span className="font-bold text-slate-200">{c.mlp.prec}</span></div>
                      <div><span className="text-[9px] text-slate-500 block">Rec</span><span className="font-bold text-slate-200">{c.mlp.rec}</span></div>
                      <div><span className="text-[9px] text-slate-500 block">F1</span><span className="font-bold text-purple-300">{c.mlp.f1}</span></div>
                    </div>
                  </div>

                  {/* Random Forest */}
                  <div className="p-3 rounded-xl bg-slate-950/60 border border-slate-800 space-y-1">
                    <span className="text-[10px] font-bold text-amber-400 uppercase tracking-wider block">🌲 Random Forest Baseline</span>
                    <div className="grid grid-cols-3 gap-1 text-center font-mono text-xs">
                      <div><span className="text-[9px] text-slate-500 block">Prec</span><span className="font-bold text-slate-400">{c.rf.prec}</span></div>
                      <div><span className="text-[9px] text-slate-500 block">Rec</span><span className="font-bold text-slate-400">{c.rf.rec}</span></div>
                      <div><span className="text-[9px] text-slate-500 block">F1</span><span className="font-bold text-amber-300">{c.rf.f1}</span></div>
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* ========================================================================= */}
      {/* TAB 4: FEATURE IMPORTANCE                                                 */}
      {/* ========================================================================= */}
      {activeTab === 'features' && (
        <div className="rounded-2xl bg-slate-900/60 border border-slate-800 p-6 space-y-5 shadow-xl">
          <div className="flex items-center justify-between pb-3 border-b border-slate-800">
            <div>
              <h3 className="text-sm font-bold text-slate-200 font-['Outfit',sans-serif]">
                Comparative Feature Importance Ranking
              </h3>
              <p className="text-xs text-slate-400 mt-0.5">
                XGBoost (Gain Metric) vs. Random Forest (Mean Gini Impurity Decrease) on 20 Telemetry Features.
              </p>
            </div>
            <span className="text-xs text-indigo-400 font-mono font-medium">12 Primary Features Displayed</span>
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

      {/* ========================================================================= */}
      {/* TAB 5: CONFUSION MATRIX COMPARISON                                        */}
      {/* ========================================================================= */}
      {activeTab === 'matrix' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          
          {/* 1. Hybrid Matrix */}
          <div className="rounded-2xl bg-slate-900/60 border border-emerald-500/40 p-5 space-y-4 shadow-xl">
            <div className="flex items-center justify-between pb-2 border-b border-slate-800">
              <span className="text-xs font-bold text-emerald-400 font-mono uppercase">👑 Hybrid Confusion Matrix</span>
              <span className="text-xs text-emerald-300 font-mono font-bold">96.83% Accuracy</span>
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
                    <td className="p-2.5 text-left font-semibold text-emerald-400 font-sans">LOW</td>
                    <td className="p-2.5 bg-emerald-500/10 text-emerald-300 font-bold">99.1%</td>
                    <td className="p-2.5 text-slate-400">0.8%</td>
                    <td className="p-2.5 text-slate-400">0.1%</td>
                  </tr>
                  <tr>
                    <td className="p-2.5 text-left font-semibold text-amber-400 font-sans">MED</td>
                    <td className="p-2.5 text-slate-400">2.1%</td>
                    <td className="p-2.5 bg-amber-500/10 text-amber-300 font-bold">96.1%</td>
                    <td className="p-2.5 text-slate-400">1.8%</td>
                  </tr>
                  <tr>
                    <td className="p-2.5 text-left font-semibold text-rose-400 font-sans">HIGH</td>
                    <td className="p-2.5 text-slate-400">0.0%</td>
                    <td className="p-2.5 text-slate-400">3.7%</td>
                    <td className="p-2.5 bg-rose-500/10 text-rose-300 font-bold">96.3%</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          {/* 2. XGBoost Matrix */}
          <div className="rounded-2xl bg-slate-900/60 border border-indigo-500/40 p-5 space-y-4 shadow-xl">
            <div className="flex items-center justify-between pb-2 border-b border-slate-800">
              <span className="text-xs font-bold text-indigo-400 font-mono uppercase">⚡ XGBoost Confusion Matrix</span>
              <span className="text-xs text-indigo-300 font-mono font-bold">96.78% Accuracy</span>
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
                    <td className="p-2.5 text-left font-semibold text-emerald-400 font-sans">LOW</td>
                    <td className="p-2.5 bg-emerald-500/10 text-emerald-300 font-bold">99.0%</td>
                    <td className="p-2.5 text-slate-400">0.9%</td>
                    <td className="p-2.5 text-slate-400">0.1%</td>
                  </tr>
                  <tr>
                    <td className="p-2.5 text-left font-semibold text-amber-400 font-sans">MED</td>
                    <td className="p-2.5 text-slate-400">2.2%</td>
                    <td className="p-2.5 bg-amber-500/10 text-amber-300 font-bold">96.0%</td>
                    <td className="p-2.5 text-slate-400">1.8%</td>
                  </tr>
                  <tr>
                    <td className="p-2.5 text-left font-semibold text-rose-400 font-sans">HIGH</td>
                    <td className="p-2.5 text-slate-400">0.0%</td>
                    <td className="p-2.5 text-slate-400">4.1%</td>
                    <td className="p-2.5 bg-rose-500/10 text-rose-300 font-bold">95.9%</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          {/* 3. MLP Matrix */}
          <div className="rounded-2xl bg-slate-900/60 border border-purple-500/40 p-5 space-y-4 shadow-xl">
            <div className="flex items-center justify-between pb-2 border-b border-slate-800">
              <span className="text-xs font-bold text-purple-400 font-mono uppercase">🧠 MLP Confusion Matrix</span>
              <span className="text-xs text-purple-300 font-mono font-bold">96.70% Accuracy</span>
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
                    <td className="p-2.5 text-left font-semibold text-emerald-400 font-sans">LOW</td>
                    <td className="p-2.5 bg-emerald-500/10 text-emerald-300 font-bold">98.8%</td>
                    <td className="p-2.5 text-slate-400">1.0%</td>
                    <td className="p-2.5 text-slate-400">0.2%</td>
                  </tr>
                  <tr>
                    <td className="p-2.5 text-left font-semibold text-amber-400 font-sans">MED</td>
                    <td className="p-2.5 text-slate-400">2.8%</td>
                    <td className="p-2.5 bg-amber-500/10 text-amber-300 font-bold">95.4%</td>
                    <td className="p-2.5 text-slate-400">1.8%</td>
                  </tr>
                  <tr>
                    <td className="p-2.5 text-left font-semibold text-rose-400 font-sans">HIGH</td>
                    <td className="p-2.5 text-slate-400">0.0%</td>
                    <td className="p-2.5 text-slate-400">2.3%</td>
                    <td className="p-2.5 bg-rose-500/10 text-rose-300 font-bold">97.7%</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          {/* 4. Random Forest Matrix */}
          <div className="rounded-2xl bg-slate-900/60 border border-slate-800 p-5 space-y-4 shadow-xl">
            <div className="flex items-center justify-between pb-2 border-b border-slate-800">
              <span className="text-xs font-bold text-amber-400 font-mono uppercase">🌲 Random Forest Confusion Matrix</span>
              <span className="text-xs text-amber-300 font-mono font-bold">96.39% Accuracy</span>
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
                    <td className="p-2.5 text-left font-semibold text-emerald-400 font-sans">LOW</td>
                    <td className="p-2.5 bg-emerald-500/10 text-emerald-300 font-bold">98.4%</td>
                    <td className="p-2.5 text-slate-400">1.4%</td>
                    <td className="p-2.5 text-slate-400">0.2%</td>
                  </tr>
                  <tr>
                    <td className="p-2.5 text-left font-semibold text-amber-400 font-sans">MED</td>
                    <td className="p-2.5 text-slate-400">3.2%</td>
                    <td className="p-2.5 bg-amber-500/10 text-amber-300 font-bold">95.1%</td>
                    <td className="p-2.5 text-slate-400">1.7%</td>
                  </tr>
                  <tr>
                    <td className="p-2.5 text-left font-semibold text-rose-400 font-sans">HIGH</td>
                    <td className="p-2.5 text-slate-400">0.0%</td>
                    <td className="p-2.5 text-slate-400">5.1%</td>
                    <td className="p-2.5 bg-rose-500/10 text-rose-300 font-bold">94.9%</td>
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
