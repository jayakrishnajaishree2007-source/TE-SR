import React, { useState } from 'react';
import { 
  Sliders, 
  BarChart2 
} from 'lucide-react';

export default function RandomForestTraining() {
  const [activeTab, setActiveTab] = useState('metrics');

  const hyperparams = [
    { label: "n_estimators", value: "200" },
    { label: "max_depth", value: "15" },
    { label: "min_samples_split", value: "10" },
    { label: "min_samples_leaf", value: "4" },
    { label: "criterion", value: "gini" },
    { label: "bootstrap", value: "True" },
    { label: "n_jobs", value: "-1 (Parallel)" },
    { label: "random_state", value: "42" }
  ];

  return (
    <div className="space-y-6 max-w-7xl mx-auto font-sans pb-12">
      {/* HEADER */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-800/80 pb-5">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="px-2 py-0.5 rounded text-[11px] font-bold bg-purple-500/10 text-purple-400 border border-purple-500/20">
              BENCHMARK MODEL
            </span>
            <span className="text-[11px] text-slate-400 bg-slate-800 px-2 py-0.5 rounded border border-slate-700 font-medium">
              Baseline Evaluator
            </span>
          </div>
          <h1 className="text-2xl font-bold text-slate-100 font-['Outfit',sans-serif] tracking-tight">
            Random Forest Classifier
          </h1>
          <p className="text-slate-400 text-xs mt-0.5">
            Ensemble bagging baseline used to evaluate and benchmark XGBoost performance.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <div className="text-right">
            <span className="text-[10px] text-slate-400 block font-mono">Accuracy</span>
            <span className="text-lg font-black text-purple-400 font-mono">94.88%</span>
          </div>
          <div className="h-8 w-px bg-slate-800" />
          <div className="text-right">
            <span className="text-[10px] text-slate-400 block font-mono">Trees</span>
            <span className="text-lg font-black text-slate-200 font-mono">200 Estimators</span>
          </div>
        </div>
      </div>

      {/* KPI METRIC CARDS */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="p-4 rounded-xl bg-slate-900/60 border border-slate-800 backdrop-blur-sm">
          <span className="text-xs text-slate-400">Accuracy</span>
          <div className="mt-1 text-2xl font-bold text-slate-100 font-mono">94.88%</div>
          <span className="text-[10px] text-slate-400 font-medium">189,767 / 199,997 Hits</span>
        </div>

        <div className="p-4 rounded-xl bg-slate-900/60 border border-slate-800 backdrop-blur-sm">
          <span className="text-xs text-slate-400">Macro F1-Score</span>
          <div className="mt-1 text-2xl font-bold text-purple-300 font-mono">85.45%</div>
          <span className="text-[10px] text-slate-400 font-medium">-5.42% vs XGBoost</span>
        </div>

        <div className="p-4 rounded-xl bg-slate-900/60 border border-slate-800 backdrop-blur-sm">
          <span className="text-xs text-slate-400">High-Congestion Recall</span>
          <div className="mt-1 text-2xl font-bold text-slate-300 font-mono">70.26%</div>
          <span className="text-[10px] text-rose-400 font-medium">3,359 Missed Events</span>
        </div>

        <div className="p-4 rounded-xl bg-slate-900/60 border border-slate-800 backdrop-blur-sm">
          <span className="text-xs text-slate-400">Inference Latency</span>
          <div className="mt-1 text-2xl font-bold text-slate-200 font-mono">0.68 ms</div>
          <span className="text-[10px] text-slate-400 font-medium">1,470 predictions/sec</span>
        </div>
      </div>

      {/* TABS */}
      <div className="flex border-b border-slate-800 gap-2">
        {[
          { id: 'metrics', label: 'Hyperparameters & Metrics', icon: Sliders },
          { id: 'matrix', label: 'Confusion Matrix Heatmap', icon: BarChart2 }
        ].map(t => (
          <button
            key={t.id}
            onClick={() => setActiveTab(t.id)}
            className={`flex items-center gap-2 px-4 py-2.5 text-xs font-semibold border-b-2 transition ${
              activeTab === t.id
                ? 'border-purple-500 text-purple-400 bg-purple-500/5'
                : 'border-transparent text-slate-400 hover:text-slate-200'
            }`}
          >
            <t.icon className="w-3.5 h-3.5" />
            {t.label}
          </button>
        ))}
      </div>

      {activeTab === 'metrics' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="rounded-xl bg-slate-900/60 border border-slate-800 p-5 space-y-4">
            <h3 className="text-sm font-bold text-slate-200 font-['Outfit',sans-serif]">
              Trained Hyperparameters
            </h3>
            
            <div className="grid grid-cols-2 gap-2.5">
              {hyperparams.map((h, i) => (
                <div key={i} className="p-2.5 rounded-lg bg-slate-950/60 border border-slate-800 text-xs flex justify-between items-center">
                  <span className="text-slate-400 font-mono text-[11px]">{h.label}</span>
                  <span className="font-bold text-purple-300 font-mono text-[11px]">{h.value}</span>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-xl bg-slate-900/60 border border-slate-800 p-5 space-y-4">
            <h3 className="text-sm font-bold text-slate-200 font-['Outfit',sans-serif]">
              Per-Class Classification Summary
            </h3>

            <div className="space-y-2.5">
              {[
                { cls: "LOW Congestion", prec: "96.40%", rec: "98.10%", f1: "97.24%", color: "text-emerald-400" },
                { cls: "MEDIUM Congestion", prec: "93.42%", rec: "94.67%", f1: "94.04%", color: "text-amber-400" },
                { cls: "HIGH Congestion", prec: "68.74%", rec: "70.26%", f1: "69.49%", color: "text-rose-400" }
              ].map((row, i) => (
                <div key={i} className="p-3 rounded-lg bg-slate-950/60 border border-slate-800 text-xs flex items-center justify-between">
                  <span className={`font-semibold font-mono ${row.color}`}>{row.cls}</span>
                  <div className="flex gap-4 font-mono text-[11px]">
                    <span className="text-slate-400">P: <strong className="text-slate-200">{row.prec}</strong></span>
                    <span className="text-slate-400">R: <strong className="text-slate-200">{row.rec}</strong></span>
                    <span className="text-slate-400">F1: <strong className="text-purple-300">{row.f1}</strong></span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {activeTab === 'matrix' && (
        <div className="rounded-xl bg-slate-900/60 border border-slate-800 p-5 space-y-4">
          <div className="flex justify-between items-center">
            <h3 className="text-sm font-bold text-slate-200 font-['Outfit',sans-serif]">
              Holdout Confusion Matrix (N = 199,997)
            </h3>
            <span className="text-xs text-purple-400 font-mono font-bold">189,767 Total Hits (94.88%)</span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-center text-xs border-collapse">
              <thead>
                <tr className="text-slate-400 border-b border-slate-800">
                  <th className="p-3 text-left">Actual \ Predicted</th>
                  <th className="p-3 font-mono text-emerald-400">Pred: LOW</th>
                  <th className="p-3 font-mono text-amber-400">Pred: MED</th>
                  <th className="p-3 font-mono text-rose-400">Pred: HIGH</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60 font-mono text-xs">
                <tr>
                  <td className="p-3 text-left font-semibold text-emerald-400">Actual: LOW (97,440)</td>
                  <td className="p-3 bg-emerald-500/10 text-emerald-300 font-bold">95,588 (98.1%)</td>
                  <td className="p-3 text-slate-400">1,745</td>
                  <td className="p-3 text-slate-400">107</td>
                </tr>
                <tr>
                  <td className="p-3 text-left font-semibold text-amber-400">Actual: MED (91,260)</td>
                  <td className="p-3 text-slate-400">3,452</td>
                  <td className="p-3 bg-amber-500/10 text-amber-300 font-bold">86,241 (94.5%)</td>
                  <td className="p-3 text-slate-400">1,567</td>
                </tr>
                <tr>
                  <td className="p-3 text-left font-semibold text-rose-400">Actual: HIGH (11,297)</td>
                  <td className="p-3 text-slate-400">119</td>
                  <td className="p-3 text-slate-400">3,240</td>
                  <td className="p-3 bg-rose-500/10 text-rose-300 font-bold">7,938 (70.3%)</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
