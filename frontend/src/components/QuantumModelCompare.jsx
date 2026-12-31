import React, { useEffect, useState } from 'react';
import { Atom } from 'lucide-react';
import { intentApi } from '../services/intentApi';

const ROWS = [
  ['quantum_kernel_svm', 'Quantum kernel SVM', true],
  ['quantum_neural_network', 'Quantum neural network', true],
  ['quantum_kernel_svm_1000_shots', 'Quantum kernel SVM, 1,000 shots per circuit', true],
  ['classical_rbf_svm', 'Normal SVM (RBF)', false],
  ['classical_mlp', 'Normal MLP', false],
  ['classical_xgboost', 'XGBoost, same inputs', false],
  ['classical_xgboost_all', 'XGBoost, all inputs', false],
];
const LEVEL = { LOW: 'text-emerald-300', MEDIUM: 'text-amber-300', HIGH: 'text-rose-300' };
const pct = (v) => (v == null ? '-' : `${(v * 100).toFixed(1)}%`);

/** Congestion level: quantum models on a simulator next to classical ones given the same data. Research only. */
export default function QuantumModelCompare() {
  const [data, setData] = useState(null);
  useEffect(() => {
    let on = true;
    const load = () => intentApi.quantumCompare().then(d => on && setData(d)).catch(() => {});
    load();
    const t = setInterval(load, 5000);
    return () => { on = false; clearInterval(t); };
  }, []);
  if (!data?.results?.columns?.length) return null;

  const columns = data.results.columns;
  const last = columns[columns.length - 1];
  const live = data.live;
  const answers = live && [
    ['XGBoost + MLP (live)', live.live_model],
    ['Quantum kernel SVM', live.quantum_kernel_svm?.prediction],
    ['Quantum neural network', live.quantum_neural_network?.prediction],
  ];

  return (
    <div className="glass-panel p-5 rounded-2xl border border-slate-800 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2 text-slate-300 font-bold text-[11px] uppercase">
          <Atom className="w-4 h-4 text-sky-400" /> Congestion level: quantum vs classical
          <span className="px-1.5 py-0.5 rounded bg-sky-500/10 text-sky-300 border border-sky-500/30 text-[10px] normal-case">
            research, simulator
          </span>
        </div>
        <div className="text-[11px] text-slate-500">
          same training rows · {last.repeats} repeats · {data.results.test_rows_per_repeat.toLocaleString()} test rows each
        </div>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-[11px] text-slate-400">
          <thead>
            <tr className="text-left text-slate-500">
              <th className="pb-1 pr-3 font-semibold">Model</th>
              {columns.map(c => <th key={c.label} className="pr-3 font-semibold">{c.label}
                <span className="block font-normal">accuracy, {c.rows.toLocaleString()} rows</span></th>)}
              <th className="font-semibold">Macro F1<span className="block font-normal">{last.rows.toLocaleString()} rows</span></th>
            </tr>
          </thead>
          <tbody>
            {ROWS.map(([k, name, quantum]) => (
              <tr key={k} className={`border-t border-slate-800 ${quantum ? 'text-slate-200' : ''}`}>
                <td className="py-1.5 pr-3">{name}</td>
                {columns.map(c => {
                  const m = c.models[k];
                  return <td key={c.label} className="pr-3 tabular-nums">{pct(m?.accuracy)}
                    {m && <span className="text-slate-500"> ± {(m.accuracy_sd * 100).toFixed(1)}</span>}</td>;
                })}
                <td className="tabular-nums">{pct(last.models[k]?.macro_f1)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="flex flex-wrap items-center gap-x-5 gap-y-1 text-[11px] border-t border-slate-800 pt-3">
        <span className="text-slate-500 font-semibold">Traffic now</span>
        {answers ? answers.map(([name, level]) => (
          <span key={name} className="text-slate-400">{name}: <b className={LEVEL[level] || 'text-slate-500'}>{level || '-'}</b></span>
        )) : <span className="text-slate-500">Start a traffic flow to see each model's answer side by side.</span>}
      </div>
      <div className="text-[10px] text-slate-500">
        The quantum circuits use {data.qubits.quantum_kernel_svm} qubits (SVM) and {data.qubits.quantum_neural_network} qubits
        (neural network) on a simulator, not a quantum computer. The 1,000-shot row limits the
        measurements the way real hardware would. XGBoost + MLP stays the only congestion model used for steering; it
        reaches 96.8% with 350,000 training rows and all 20 features.
      </div>
    </div>
  );
}
