import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { ShieldCheck, AlertTriangle, Zap, Activity, RefreshCw, XCircle, FlaskConical } from 'lucide-react';
import { intentApi } from '../services/intentApi';
import ForecastModelCompare from '../components/ForecastModelCompare';

// Live view of the link health forecaster (backend/intent_engine/forecast.py): for every lab link, the
// probability that it fails or degrades in the next 30 s, the deployed intents it puts at risk, and a
// what-if panel that injects real faults (loss, link down, TCP load past the shaped capacity) in the lab.

const OUTLOOK = {
  DOWN: { label: 'Down', cls: 'bg-rose-600/20 text-rose-200 border-rose-500/50' },
  FAIL_PREDICTED: { label: 'Failure predicted', cls: 'bg-rose-500/15 text-rose-300 border-rose-500/40' },
  DEGRADE_PREDICTED: { label: 'Degradation predicted', cls: 'bg-amber-500/15 text-amber-300 border-amber-500/40' },
  WATCH: { label: 'Watch', cls: 'bg-sky-500/10 text-sky-300 border-sky-500/30' },
  HEALTHY: { label: 'Healthy', cls: 'bg-emerald-500/10 text-emerald-300 border-emerald-500/30' },
};

const pct = (x) => (x === null || x === undefined ? '-' : `${Math.round(x * 100)}%`);

function Bar({ value, tone }) {
  const w = Math.max(0, Math.min(100, Math.round((value || 0) * 100)));
  return (
    <div className="h-1.5 w-24 rounded bg-slate-800 overflow-hidden" title={pct(value)}>
      <div className={`h-full ${tone}`} style={{ width: `${w}%` }} />
    </div>
  );
}

function ModelCard({ model }) {
  const m = model?.metrics;
  const ev = m?.model?.events;
  const evb = m?.rules_before?.events;
  if (!model) return null;
  if (!model.available) {
    return (
      <div className="glass-panel p-5 rounded-2xl border border-amber-500/40 text-amber-200 text-xs">
        Forecaster not available: {model.error || 'no trained model'}. Train one with
        <code className="mx-1">python3 -m backend.intent_engine.forecast_train &lt;run dir&gt;</code>.
      </div>
    );
  }
  const row = (name, d, e) => d && (
    <tr className="border-t border-slate-800">
      <td className="py-1.5 pr-3 text-slate-300">{name}</td>
      <td className="pr-3">{d.FAIL?.precision?.toFixed(2)} / {d.FAIL?.recall?.toFixed(2)}</td>
      <td className="pr-3">{d.DEGRADE?.precision?.toFixed(2)} / {d.DEGRADE?.recall?.toFixed(2)}</td>
      <td className="pr-3">{e?.FAIL?.flagged_before ?? '-'}/{e?.FAIL?.incidents ?? '-'}
        {e?.FAIL?.median_lead_s != null && <span className="text-slate-500"> ({e.FAIL.median_lead_s} s)</span>}</td>
      <td className="pr-3">{e?.DEGRADE?.flagged_before ?? '-'}/{e?.DEGRADE?.incidents ?? '-'}
        {e?.DEGRADE?.median_lead_s != null && <span className="text-slate-500"> ({e.DEGRADE.median_lead_s} s)</span>}</td>
      <td>{e?.false_alarms_per_link_hour ?? '-'}</td>
    </tr>
  );
  return (
    <div className="glass-panel p-5 rounded-2xl border border-slate-800 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="text-slate-300 font-bold text-[11px] uppercase">Model</div>
        <div className="text-[11px] text-slate-500">
          {model.algorithm} · trained {model.trained_at} · horizon {model.horizon_s} s · window {model.window_s} s ·
          thresholds fail {model.thresholds?.FAIL} / degrade {model.thresholds?.DEGRADE}
        </div>
      </div>
      {m && (
        <div className="overflow-x-auto">
          <table className="w-full text-[11px] text-slate-400">
            <thead>
              <tr className="text-left text-slate-500">
                <th className="pb-1 pr-3 font-semibold">Held-out test</th><th className="pr-3 font-semibold">Fail P / R</th>
                <th className="pr-3 font-semibold">Degrade P / R</th><th className="pr-3 font-semibold">Failures flagged early</th>
                <th className="pr-3 font-semibold">Degradations flagged early</th><th className="font-semibold">False alarms / link-h</th>
              </tr>
            </thead>
            <tbody>
              {row('Trained forecaster', m.model, ev)}
              {row('Rules used before', m.rules_before, evb)}
            </tbody>
          </table>
          <div className="text-[10px] text-slate-500 mt-2">
            ROC-AUC {m.model?.trouble_roc_auc ?? '-'} · PR-AUC {m.model?.trouble_pr_auc ?? '-'} (base rate {m.model?.trouble_base_rate ?? '-'}).
            Scored only while the link still looked healthy; failures with no warning (cut fibre) are in the test set on purpose.
          </div>
        </div>
      )}
    </div>
  );
}

function WhatIf({ links, faults, onChange }) {
  const [link, setLink] = useState('');
  const [kind, setKind] = useState('congest');
  const [level, setLevel] = useState(110);
  const [seconds, setSeconds] = useState(90);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState(null);
  useEffect(() => { if (!link && links.length) setLink(links[0]); }, [links, link]);
  useEffect(() => { setLevel(kind === 'loss' ? 5 : 110); }, [kind]);
  const go = async (fn) => {
    setBusy(true); setErr(null);
    try { await fn(); onChange(); } catch (e) { setErr(e.message); } finally { setBusy(false); }
  };
  return (
    <div className="glass-panel p-5 rounded-2xl border border-slate-800 space-y-3">
      <div className="flex items-center gap-2 text-slate-300 font-bold text-[11px] uppercase">
        <FlaskConical className="w-4 h-4 text-fuchsia-400" /> What-if: break a lab link
      </div>
      <p className="text-[11px] text-slate-500 font-sans">
        Real faults in the running lab, undone automatically. Watch the forecast change, and an intent whose path uses the
        link move before its SLA breaks.
      </p>
      <div className="flex flex-wrap items-end gap-2 text-[11px]">
        <label className="flex flex-col gap-1">Link
          <select className="bg-slate-900 border border-slate-700 rounded px-2 py-1" value={link} onChange={e => setLink(e.target.value)}>
            {links.map(l => <option key={l} value={l}>{l}</option>)}
          </select>
        </label>
        <label className="flex flex-col gap-1">Fault
          <select className="bg-slate-900 border border-slate-700 rounded px-2 py-1" value={kind} onChange={e => setKind(e.target.value)}>
            <option value="congest">Congest (TCP load)</option>
            <option value="loss">Packet loss</option>
            <option value="down">Link down</option>
          </select>
        </label>
        {kind !== 'down' && (
          <label className="flex flex-col gap-1">{kind === 'loss' ? 'Loss %' : 'Load % of capacity'}
            <input type="number" className="w-24 bg-slate-900 border border-slate-700 rounded px-2 py-1" value={level}
                   onChange={e => setLevel(Number(e.target.value))} />
          </label>
        )}
        <label className="flex flex-col gap-1">Seconds
          <input type="number" className="w-20 bg-slate-900 border border-slate-700 rounded px-2 py-1" value={seconds}
                 onChange={e => setSeconds(Number(e.target.value))} />
        </label>
        <button disabled={busy || !link} onClick={() => go(() => intentApi.startFault({ link, kind, level, seconds }))}
                className="px-3 py-1.5 rounded bg-fuchsia-600/80 hover:bg-fuchsia-500 text-white font-bold disabled:opacity-50">
          Inject
        </button>
        <button disabled={busy || !faults.length} onClick={() => go(() => intentApi.clearFault())}
                className="px-3 py-1.5 rounded border border-slate-600 text-slate-300 hover:bg-slate-800 disabled:opacity-50">
          Clear all
        </button>
      </div>
      {err && <div className="text-rose-300 text-[11px]">{err}</div>}
      {faults.length > 0 && (
        <div className="space-y-1">
          {faults.map(f => (
            <div key={f.link} className="flex items-center justify-between text-[11px] bg-slate-900/60 border border-slate-800 rounded px-2 py-1">
              <span><b className="text-fuchsia-300">{f.link}</b> ({f.a}↔{f.b}) {f.kind}
                {f.kind !== 'down' && ` ${f.level}${f.kind === 'loss' ? '%' : '% of ' + f.capacity_mbps + ' Mbps'}`}</span>
              <span className="flex items-center gap-2 text-slate-500">{Math.round(f.remaining_s)} s left
                <button onClick={() => go(() => intentApi.clearFault(f.link))} title="Undo"><XCircle className="w-3.5 h-3.5 text-slate-400" /></button>
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export default function LinkForecast() {
  const [data, setData] = useState(null);
  const [faults, setFaults] = useState({ active: [], links: [] });
  const [deps, setDeps] = useState([]);
  const [err, setErr] = useState(null);
  const [model, setModel] = useState(null);

  const load = useCallback(async () => {
    try {
      const [fc, fl, dp] = await Promise.all([
        intentApi.forecastLinks(),
        intentApi.faults().catch(() => ({ active: [], links: [] })),
        intentApi.deployments().catch(() => ({ deployments: [] })),
      ]);
      setData(fc); setFaults(fl); setDeps(dp.deployments || []); setErr(null);
    } catch (e) { setErr(e.message); }
  }, []);

  useEffect(() => {
    intentApi.forecastModel().then(setModel).catch(() => {});
    load();
    const t = setInterval(load, 5000);
    return () => clearInterval(t);
  }, [load]);

  const rows = useMemo(() => Object.values(data?.links || {}).sort((a, b) => b.p_trouble - a.p_trouble), [data]);
  const flagged = rows.filter(r => r.outlook === 'FAIL_PREDICTED' || r.outlook === 'DEGRADE_PREDICTED' || r.outlook === 'DOWN');
  const faultBy = Object.fromEntries((faults.active || []).map(f => [f.link, f]));

  return (
    <div className="space-y-6 font-mono text-xs text-slate-100">
      <div className="glass-panel p-6 rounded-2xl border border-slate-800 flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center space-x-2 text-cyan-400 font-bold uppercase text-[11px] mb-1">
            <ShieldCheck className="w-4 h-4" /><span>Predictive assurance</span>
          </div>
          <h1 className="text-xl font-bold text-slate-100">Link failure and degradation forecast</h1>
          <p className="text-slate-400 text-xs mt-1 font-sans max-w-2xl">
            A model trained on this lab's own telemetry predicts, for every link, whether it will fail or degrade in the
            next {data?.model?.horizon_s || 30} s. The assurance loop moves an intent off a link as soon as trouble is
            predicted twice in a row, before the SLA breaks.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <span className={`px-3 py-1 rounded-full font-bold border ${flagged.length ? 'bg-amber-950 text-amber-300 border-amber-700' : 'bg-emerald-950 text-emerald-300 border-emerald-800'}`}>
            {flagged.length ? `${flagged.length} link${flagged.length > 1 ? 's' : ''} at risk` : 'No trouble predicted'}
          </span>
          <button onClick={load} className="p-2 rounded border border-slate-700 hover:bg-slate-800" title="Refresh"><RefreshCw className="w-4 h-4" /></button>
        </div>
      </div>

      {err && <div className="glass-panel p-4 rounded-xl border border-rose-500/40 text-rose-300">{err}</div>}

      <ModelCard model={model} />
      <ForecastModelCompare model={model} />

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        <div className="xl:col-span-2 glass-panel p-5 rounded-2xl border border-slate-800">
          <div className="flex items-center gap-2 text-slate-300 font-bold text-[11px] uppercase mb-3">
            <Activity className="w-4 h-4 text-cyan-400" /> Links, most at risk first {data?.ts && <span className="text-slate-500 normal-case font-normal">· telemetry {data.ts}</span>}
          </div>
          {!rows.length && <div className="text-slate-500 font-sans">Waiting for telemetry (the assurance loop samples every 10 s).</div>}
          <div className="overflow-x-auto max-h-[560px]">
            <table className="w-full text-[11px]">
              <thead className="text-slate-500 text-left sticky top-0 bg-slate-950">
                <tr><th className="py-1 pr-3">Link</th><th className="pr-3">Outlook</th><th className="pr-3">P(fail)</th>
                  <th className="pr-3">P(degrade)</th><th className="pr-3">Now</th></tr>
              </thead>
              <tbody>
                {rows.map(r => {
                  const o = OUTLOOK[r.outlook] || OUTLOOK.HEALTHY;
                  const f = faultBy[r.link];
                  return (
                    <tr key={r.link} className="border-t border-slate-800/70">
                      <td className="py-1.5 pr-3 font-bold text-slate-200">{r.link}
                        {f && <span className="ml-2 text-fuchsia-300" title="what-if fault active"><Zap className="inline w-3 h-3" /> {f.kind}</span>}</td>
                      <td className="pr-3"><span className={`px-2 py-0.5 rounded border text-[10px] font-semibold ${o.cls}`}>{o.label}</span></td>
                      <td className="pr-3"><div className="flex items-center gap-2"><Bar value={r.p_fail} tone="bg-rose-500" />{pct(r.p_fail)}</div></td>
                      <td className="pr-3"><div className="flex items-center gap-2"><Bar value={r.p_degrade} tone="bg-amber-400" />{pct(r.p_degrade)}</div></td>
                      <td className="pr-3 text-slate-500 whitespace-nowrap">
                        {r.now ? `util ${r.now.utilization_pct}% · loss ${r.now.loss_pct}% · RTT ×${r.now.rtt_x_baseline}` : '-'}
                        {r.now?.queue_kb > 0 && ` · queue ${r.now.queue_kb} KB`}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>

        <div className="space-y-6">
          <WhatIf links={faults.links || []} faults={faults.active || []} onChange={load} />
          <div className="glass-panel p-5 rounded-2xl border border-slate-800 space-y-2">
            <div className="flex items-center gap-2 text-slate-300 font-bold text-[11px] uppercase">
              <AlertTriangle className="w-4 h-4 text-amber-400" /> Deployed intents
            </div>
            {!deps.length && <div className="text-slate-500 font-sans text-[11px]">No intent is deployed.</div>}
            {deps.map(d => {
              const risky = flagged.filter(r => (d.links || []).includes(r.link));
              return (
                <div key={d.intent_id} className="border border-slate-800 rounded px-2 py-1.5 text-[11px]">
                  <div className="flex justify-between"><span className="text-slate-300">{d.intent_id}</span>
                    <span className={d.status === 'SATISFIED' ? 'text-emerald-300' : 'text-amber-300'}>{d.status || '-'}</span></div>
                  <div className="text-slate-500">{(d.path || []).join(' → ')}</div>
                  {risky.length > 0 && <div className="text-amber-300">at risk on {risky.map(r => r.link).join(', ')}</div>}
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
}
