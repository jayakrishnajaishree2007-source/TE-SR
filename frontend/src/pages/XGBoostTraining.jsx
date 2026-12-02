import React, { useState } from 'react';
import { 
  TrendingUp, 
  Sliders,
  BarChart2
} from 'lucide-react';
import { PageHeader, Badge, HeaderStat, HeaderStats, Tabs } from '../components/ui';

export default function XGBoostTraining() {
  const [activeTab, setActiveTab] = useState('metrics');

  const hyperparams = [
    { label: "n_estimators", value: "300" },
    { label: "max_depth", value: "8" },
    { label: "learning_rate (eta)", value: "0.05" },
    { label: "subsample", value: "0.85" },
    { label: "colsample_bytree", value: "0.85" },
    { label: "objective", value: "multi:softprob" },
    { label: "num_class", value: "3 (Low, Med, High)" },
    { label: "tree_method", value: "hist" }
  ];

  const features = [
    { name: "traffic_demand_mbps", score: 44.52, type: "Volume" },
    { name: "throughput_mbps", score: 40.78, type: "Interface" },
    { name: "packet_rate_pps", score: 4.30, type: "Rate" },
    { name: "growth_rate_pct", score: 2.83, type: "Trend" },
    { name: "packet_loss_pct", score: 0.54, type: "QoS" },
    { name: "queue_size_bytes", score: 0.53, type: "Buffer" },
    { name: "rtt_ms", score: 0.51, type: "Latency" },
    { name: "jitter_ms", score: 0.50, type: "Stability" }
  ];

  return (
    <div className="space-y-6 pb-12">
      <PageHeader
        eyebrow="Production model"
        badges={<Badge tone="success" dot>Ready & serving</Badge>}
        title="XGBoost gradient-boosted classifier"
        description="Production model for sub-millisecond multi-class congestion classification and proactive SR steering."
        actions={
          <HeaderStats>
            <HeaderStat label="Test accuracy" value="96.69%" tone="brand" />
            <HeaderStat label="Dataset" value="1.0M rows" />
          </HeaderStats>
        }
      />

      {/* KPI METRICS */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="p-4 card">
          <span className="text-xs text-slate-400">Accuracy</span>
          <div className="mt-1 text-2xl font-bold text-slate-100 font-mono">96.69%</div>
          <span className="text-2xs text-emerald-400 font-medium">+1.81% vs Random Forest</span>
        </div>

        <div className="p-4 card">
          <span className="text-xs text-slate-400">Macro F1-Score</span>
          <div className="mt-1 text-2xl font-bold text-indigo-300 font-mono">90.87%</div>
          <span className="text-2xs text-emerald-400 font-medium">+5.42% vs Baseline</span>
        </div>

        <div className="p-4 card">
          <span className="text-xs text-slate-400">High-Congestion Recall</span>
          <div className="mt-1 text-2xl font-bold text-cyan-300 font-mono">78.58%</div>
          <span className="text-2xs text-emerald-400 font-medium">+8.32% Critical Catch Rate</span>
        </div>

        <div className="p-4 card">
          <span className="text-xs text-slate-400">Inference Latency</span>
          <div className="mt-1 text-2xl font-bold text-emerald-400 font-mono">0.12 ms</div>
          <span className="text-2xs text-slate-400 font-medium">8,300 predictions/sec</span>
        </div>
      </div>

      {/* TABS */}
      <Tabs
        tabs={[{ id: 'metrics', label: 'Hyperparameters & Architecture', icon: Sliders }, { id: 'features', label: 'Feature Importance (Gain)', icon: TrendingUp }, { id: 'matrix', label: 'Confusion Matrix Heatmap', icon: BarChart2 }]}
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
                  <span className="font-bold text-indigo-300 font-mono text-xs">{h.value}</span>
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
                { cls: "LOW Congestion", prec: "98.11%", rec: "98.79%", f1: "98.45%", color: "text-emerald-400" },
                { cls: "MEDIUM Congestion", prec: "95.53%", rec: "96.00%", f1: "95.76%", color: "text-amber-400" },
                { cls: "HIGH Congestion", prec: "78.24%", rec: "78.58%", f1: "78.41%", color: "text-rose-400" }
              ].map((row, i) => (
                <div key={i} className="p-3 rounded-lg bg-surface-2 border border-line text-xs flex items-center justify-between">
                  <span className={`font-semibold font-mono ${row.color}`}>{row.cls}</span>
                  <div className="flex gap-4 font-mono text-xs">
                    <span className="text-slate-400">P: <strong className="text-slate-200">{row.prec}</strong></span>
                    <span className="text-slate-400">R: <strong className="text-slate-200">{row.rec}</strong></span>
                    <span className="text-slate-400">F1: <strong className="text-indigo-300">{row.f1}</strong></span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {activeTab === 'features' && (
        <div className="card p-5 space-y-4">
          <h3 className="text-sm font-bold text-slate-200">
            Feature Importance (Gain Metric)
          </h3>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {features.map((f, i) => (
              <div key={i} className="p-3 rounded-lg bg-surface-2 border border-line space-y-1.5">
                <div className="flex justify-between text-xs font-mono">
                  <span className="text-slate-300 font-medium">#{i+1} {f.name}</span>
                  <span className="text-cyan-400 font-bold">{f.score.toFixed(2)}%</span>
                </div>
                <div className="w-full h-1.5 rounded-full bg-slate-800 overflow-hidden">
                  <div 
                    className="h-full bg-gradient-to-r from-indigo-500 to-cyan-400"
                    style={{ width: `${Math.max(f.score * 2, 4)}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {activeTab === 'matrix' && (
        <div className="card p-5 space-y-4">
          <div className="flex justify-between items-center">
            <h3 className="text-sm font-bold text-slate-200">
              Holdout Confusion Matrix (N = 199,997)
            </h3>
            <span className="text-xs text-emerald-400 font-mono font-bold">193,369 Total Hits (96.69%)</span>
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
                  <td className="p-3 bg-emerald-500/10 text-emerald-300 font-bold">96,258 (98.8%)</td>
                  <td className="p-3 text-slate-400">1,132</td>
                  <td className="p-3 text-slate-400">50</td>
                </tr>
                <tr>
                  <td className="p-3 text-left font-semibold text-amber-400">Actual: MED (91,260)</td>
                  <td className="p-3 text-slate-400">1,787</td>
                  <td className="p-3 bg-amber-500/10 text-amber-300 font-bold">87,609 (96.0%)</td>
                  <td className="p-3 text-slate-400">1,864</td>
                </tr>
                <tr>
                  <td className="p-3 text-left font-semibold text-rose-400">Actual: HIGH (11,297)</td>
                  <td className="p-3 text-slate-400">65</td>
                  <td className="p-3 text-slate-400">2,355</td>
                  <td className="p-3 bg-rose-500/10 text-rose-300 font-bold">8,877 (78.6%)</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
