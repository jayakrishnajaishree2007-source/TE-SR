import React, { useState } from 'react';
import { 
  Sliders, 
  BarChart2 
} from 'lucide-react';
import { PageHeader, Badge, HeaderStat, HeaderStats, Tabs } from '../components/ui';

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
    <div className="space-y-6 pb-12">
      <PageHeader
        eyebrow="Benchmark model"
        badges={<Badge>Baseline evaluator</Badge>}
        title="Random Forest classifier"
        description="Bagging ensemble used as the baseline to benchmark XGBoost and the hybrid models."
        actions={
          <HeaderStats>
            <HeaderStat label="Accuracy" value="94.88%" tone="brand" />
            <HeaderStat label="Trees" value="200" />
          </HeaderStats>
        }
      />

      {/* KPI METRIC CARDS */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="p-4 card">
          <span className="text-xs text-slate-400">Accuracy</span>
          <div className="mt-1 text-2xl font-bold text-slate-100 font-mono">94.88%</div>
          <span className="text-2xs text-slate-400 font-medium">189,767 / 199,997 Hits</span>
        </div>

        <div className="p-4 card">
          <span className="text-xs text-slate-400">Macro F1-Score</span>
          <div className="mt-1 text-2xl font-bold text-purple-300 font-mono">85.45%</div>
          <span className="text-2xs text-slate-400 font-medium">-5.42% vs XGBoost</span>
        </div>

        <div className="p-4 card">
          <span className="text-xs text-slate-400">High-Congestion Recall</span>
          <div className="mt-1 text-2xl font-bold text-slate-300 font-mono">70.26%</div>
          <span className="text-2xs text-rose-400 font-medium">3,359 Missed Events</span>
        </div>

        <div className="p-4 card">
          <span className="text-xs text-slate-400">Inference Latency</span>
          <div className="mt-1 text-2xl font-bold text-slate-200 font-mono">0.68 ms</div>
          <span className="text-2xs text-slate-400 font-medium">1,470 predictions/sec</span>
        </div>
      </div>

      {/* TABS */}
      <Tabs
        tabs={[{ id: 'metrics', label: 'Hyperparameters & Metrics', icon: Sliders }, { id: 'matrix', label: 'Confusion Matrix Heatmap', icon: BarChart2 }]}
        active={activeTab}
        onChange={setActiveTab}
      />

      {activeTab === 'metrics' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="card p-5 space-y-4">
            <h3 className="text-sm font-bold text-slate-200">
              Trained Hyperparameters
            </h3>
            
            <div className="grid grid-cols-2 gap-2.5">
              {hyperparams.map((h, i) => (
                <div key={i} className="p-2.5 rounded-lg bg-surface-2 border border-line text-xs flex justify-between items-center">
                  <span className="text-slate-400 font-mono text-xs">{h.label}</span>
                  <span className="font-bold text-purple-300 font-mono text-xs">{h.value}</span>
                </div>
              ))}
            </div>
          </div>

          <div className="card p-5 space-y-4">
            <h3 className="text-sm font-bold text-slate-200">
              Per-Class Classification Summary
            </h3>

            <div className="space-y-2.5">
              {[
                { cls: "LOW Congestion", prec: "96.40%", rec: "98.10%", f1: "97.24%", color: "text-emerald-400" },
                { cls: "MEDIUM Congestion", prec: "93.42%", rec: "94.67%", f1: "94.04%", color: "text-amber-400" },
                { cls: "HIGH Congestion", prec: "68.74%", rec: "70.26%", f1: "69.49%", color: "text-rose-400" }
              ].map((row, i) => (
                <div key={i} className="p-3 rounded-lg bg-surface-2 border border-line text-xs flex items-center justify-between">
                  <span className={`font-semibold font-mono ${row.color}`}>{row.cls}</span>
                  <div className="flex gap-4 font-mono text-xs">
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
        <div className="card p-5 space-y-4">
          <div className="flex justify-between items-center">
            <h3 className="text-sm font-bold text-slate-200">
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
