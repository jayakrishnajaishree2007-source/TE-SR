import React, { useEffect, useState } from 'react';
import { GitCompare, CheckCircle2 } from 'lucide-react';
import { intentApi } from '../services/intentApi';

/**
 * Failure forecaster: the two gradient-boosted tree models trained on the same lab data and time split
 * (HistGradientBoosting and XGBoost), scored on the held-out test period. The one with the higher PR-AUC is live.
 * Pass `model` (from /api/forecast/model) or let the card fetch it.
 */
export default function ForecastModelCompare({ model: given = null, className = '' }) {
  const [fetched, setFetched] = useState(null);
  useEffect(() => {
    if (given) return;
    intentApi.forecastModel().then(setFetched).catch(() => {});
  }, [given]);
  const model = given || fetched;
  const c = model?.comparison;
  if (!c?.models) return null;

  const ev = (e) => (e?.incidents ? `${e.flagged_before}/${e.incidents}` : '-');
  const pr = (d) => (d ? `${d.precision?.toFixed(2)} / ${d.recall?.toFixed(2)}` : '-');
  const order = Object.keys(c.models).sort((a, b) => (a === c.selected ? -1 : b === c.selected ? 1 : 0));

  return (
    <div className={`glass-panel p-5 rounded-2xl border border-slate-800 space-y-3 ${className}`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-slate-300 font-bold text-[11px] uppercase">
          <GitCompare className="w-4 h-4 text-indigo-400" /> Failure forecaster: XGBoost vs HistGradientBoosting
        </div>
        <div className="text-[11px] text-slate-500">same lab data · same time split · held-out test period</div>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-[11px] text-slate-400">
          <thead>
            <tr className="text-left text-slate-500">
              <th className="pb-1 pr-3 font-semibold">Model</th>
              <th className="pr-3 font-semibold">PR-AUC</th>
              <th className="pr-3 font-semibold">ROC-AUC</th>
              <th className="pr-3 font-semibold">Fail P / R</th>
              <th className="pr-3 font-semibold">Degrade P / R</th>
              <th className="pr-3 font-semibold">Failures flagged early</th>
              <th className="pr-3 font-semibold">Degradations flagged early</th>
              <th className="pr-3 font-semibold">False alarms / link-h</th>
              <th className="font-semibold">Predict 1000 rows</th>
            </tr>
          </thead>
          <tbody>
            {order.map(k => {
              const v = c.models[k];
              const mm = v.metrics?.model || {};
              const live = k === c.selected;
              return (
                <tr key={k} className={`border-t border-slate-800 ${live ? 'text-slate-200' : ''}`}>
                  <td className="py-1.5 pr-3">
                    <span className="inline-flex items-center gap-1.5">
                      {v.algorithm}
                      {live && <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-emerald-500/10 text-emerald-300 border border-emerald-500/30 text-[10px]">
                        <CheckCircle2 className="w-3 h-3" />live</span>}
                    </span>
                  </td>
                  <td className="pr-3 tabular-nums">{mm.trouble_pr_auc ?? '-'}</td>
                  <td className="pr-3 tabular-nums">{mm.trouble_roc_auc ?? '-'}</td>
                  <td className="pr-3 tabular-nums">{pr(mm.FAIL)}</td>
                  <td className="pr-3 tabular-nums">{pr(mm.DEGRADE)}</td>
                  <td className="pr-3 tabular-nums">{ev(mm.events?.FAIL)}
                    {mm.events?.FAIL?.median_lead_s != null && <span className="text-slate-500"> ({mm.events.FAIL.median_lead_s} s)</span>}</td>
                  <td className="pr-3 tabular-nums">{ev(mm.events?.DEGRADE)}</td>
                  <td className="pr-3 tabular-nums">{mm.events?.false_alarms_per_link_hour ?? '-'}</td>
                  <td className="tabular-nums">{v.metrics?.predict_ms_per_1000_rows != null ? `${v.metrics.predict_ms_per_1000_rows} ms` : '-'}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <div className="text-[10px] text-slate-500">
        The live model is picked by {c.selection_rule}. Both predict only links that already show warning signs;
        a sudden cut has no warning and is handled by TI-LFA.
      </div>
    </div>
  );
}
