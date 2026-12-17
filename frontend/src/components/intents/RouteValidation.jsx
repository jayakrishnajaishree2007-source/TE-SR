import React, { useCallback, useEffect, useState } from 'react';
import { ShieldCheck, ShieldAlert, CheckCircle2, AlertTriangle, XCircle, MinusCircle, Play, Save, SlidersHorizontal } from 'lucide-react';
import { intentApi } from '../../services/intentApi';
import { Panel } from '../ui/NocUI';
import { btn, cx, formatTime, inputCls } from './ui';

// Policy Validation: the stage between SR path computation and route deployment
// (backend/intent_engine/policy_validation.py).

const STATE = {
  PASS: { icon: CheckCircle2, cls: 'text-emerald-400', label: 'Pass' },
  WARN: { icon: AlertTriangle, cls: 'text-amber-400', label: 'Warning' },
  FAIL: { icon: XCircle, cls: 'text-rose-400', label: 'Fail' },
  SKIP: { icon: MinusCircle, cls: 'text-slate-500', label: 'Not applicable' },
};

const VERDICT = {
  APPROVED: { cls: 'border-emerald-500/40 bg-emerald-500/10 text-emerald-200', text: 'Approved' },
  APPROVED_WITH_WARNINGS: { cls: 'border-amber-500/40 bg-amber-500/10 text-amber-200', text: 'Approved with warnings' },
  REJECTED: { cls: 'border-rose-500/40 bg-rose-500/10 text-rose-200', text: 'Rejected' },
};

const arrow = (p) => (p || []).join(' → ');

export function VerdictBanner({ report }) {
  if (!report) return null;
  const v = VERDICT[report.verdict] || VERDICT.APPROVED;
  const Icon = report.verdict === 'REJECTED' ? ShieldAlert : ShieldCheck;
  return (
    <div className={cx('flex items-start gap-2.5 p-3 rounded-lg border text-xs', v.cls)}>
      <Icon className="w-4 h-4 mt-0.5 flex-shrink-0" />
      <div className="min-w-0">
        <div className="font-semibold">{v.text}: {arrow(report.path)}</div>
        <div className="text-[11px] opacity-80 mt-0.5">
          {report.summary}
          {report.policy_set_version != null && ` Policy set v${report.policy_set_version}.`}
          {report.validated_at && ` ${formatTime(report.validated_at)}.`}
          {report.context?.mode === 'dry_run' && ' Dry run (nothing deployed).'}
        </div>
      </div>
    </div>
  );
}

export function PolicyCheckList({ checks }) {
  if (!checks?.length) return null;
  return (
    <div className="divide-y divide-slate-800/70 rounded-lg border border-slate-800 bg-slate-950/50">
      {checks.map((c) => {
        const s = STATE[c.state] || STATE.SKIP;
        const Icon = s.icon;
        return (
          <div key={c.id} className="flex items-start gap-2.5 px-3 py-2">
            <Icon className={cx('w-3.5 h-3.5 mt-0.5 flex-shrink-0', s.cls)} aria-label={s.label} />
            <div className="min-w-0 flex-1">
              <div className="flex items-center gap-2 flex-wrap">
                <span className="text-[11.5px] font-medium text-slate-200">{c.label}</span>
                <span className="text-[9.5px] uppercase tracking-wider text-slate-500">{c.group}</span>
                {c.enforcement === 'warn' && <span className="text-[9.5px] text-amber-400/80">warn only</span>}
              </div>
              <div className="text-[11px] text-slate-400 break-words">{c.detail}</div>
            </div>
          </div>
        );
      })}
    </div>
  );
}

/** Last gate result for one intent, plus a "Validate now" dry run. */
export function RouteValidationPanel({ intent }) {
  const [dry, setDry] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  useEffect(() => { setDry(null); setError(null); }, [intent?.id]);

  const run = async () => {
    setBusy(true);
    setError(null);
    try { setDry(await intentApi.validateRoute(intent.id)); } catch (e) { setError(e.message); } finally { setBusy(false); }
  };
  const report = dry || intent?.policy_validation;
  return (
    <Panel
      title="Route Policy Validation"
      subtitle="The computed route is checked against predefined policies and the intent's constraints before deployment"
      icon={ShieldCheck}
      actions={
        <button className={btn.secondary} onClick={run} disabled={busy || !intent}>
          <Play className="w-3.5 h-3.5" /> {busy ? 'Checking…' : 'Validate now'}
        </button>
      }
    >
      <div className="space-y-3">
        {error && <div className="text-[11px] text-rose-300">{error}</div>}
        {report ? (
          <>
            <VerdictBanner report={report} />
            <PolicyCheckList checks={report.checks} />
          </>
        ) : (
          <div className="text-[11px] text-slate-500 py-3">
            Not validated yet. Compute the SR path, then validate it here or deploy (deployment always runs this check first).
          </div>
        )}
      </div>
    </Panel>
  );
}

const PARAM_LABEL = {
  msd: 'MSD (labels)', max_hops: 'Max hops', reservable_pct: 'Reservable %', max_stretch: 'Max stretch ×',
  max_failure_probability: 'Max failure probability', routers: 'Routers (comma separated)', links: 'Links (L7 or R2-R3)',
};

/** The predefined network policies; operators can switch rules and edit their limits. */
export function NetworkPoliciesPanel({ onSaved }) {
  const [set, setSet] = useState(null);
  const [draft, setDraft] = useState({});
  const [error, setError] = useState(null);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    try { setSet(await intentApi.networkPolicies()); setDraft({}); setError(null); } catch (e) { setError(e.message); }
  }, []);
  useEffect(() => { load(); }, [load]);

  const edit = (id, patch) => setDraft(d => ({ ...d, [id]: { ...(d[id] || {}), ...patch } }));
  const editParam = (id, k, v) => setDraft(d => ({ ...d, [id]: { ...(d[id] || {}), params: { ...((d[id] || {}).params || {}), [k]: v } } }));

  const save = async () => {
    const changes = Object.entries(draft).map(([id, ch]) => {
      const params = ch.params ? Object.fromEntries(Object.entries(ch.params).map(([k, v]) =>
        [k, (k === 'routers' || k === 'links') ? String(v).split(',').map(x => x.trim()).filter(Boolean) : v])) : undefined;
      return { id, enforcement: ch.enforcement, params };
    });
    if (!changes.length) return;
    setSaving(true);
    try {
      setSet(await intentApi.updateNetworkPolicies(changes, 'dashboard'));
      setDraft({});
      setError(null);
      onSaved && onSaved();
    } catch (e) { setError(e.message); } finally { setSaving(false); }
  };

  const dirty = Object.keys(draft).length > 0;
  return (
    <Panel
      title="Predefined Network Policies"
      subtitle={set ? `Policy set v${set.version}${set.updated_at ? ` · edited ${formatTime(set.updated_at)}${set.updated_by ? ` by ${set.updated_by}` : ''}` : ' · defaults'}` : 'Loading…'}
      icon={SlidersHorizontal}
      actions={
        <button className={btn.primary} onClick={save} disabled={!dirty || saving}>
          <Save className="w-3.5 h-3.5" /> {saving ? 'Saving…' : 'Save'}
        </button>
      }
    >
      {error && <div className="text-[11px] text-rose-300 mb-2">{error}</div>}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        {(set?.rules || []).map((r) => {
          const d = draft[r.id] || {};
          const enf = d.enforcement || r.enforcement;
          return (
            <div key={r.id} className="p-3 rounded-lg border border-slate-800 bg-slate-950/50 space-y-2">
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <div className="text-[11.5px] font-medium text-slate-200">{r.label}</div>
                  <div className="text-[10.5px] text-slate-500 mt-0.5">{r.description}</div>
                </div>
                {r.fixed ? (
                  <span className="text-[9.5px] uppercase tracking-wider px-2 py-0.5 rounded bg-slate-800 text-slate-400 flex-shrink-0"
                    title="Safety rule: always blocks">always on</span>
                ) : (
                  <select
                    value={enf}
                    onChange={(e) => edit(r.id, { enforcement: e.target.value })}
                    className="bg-slate-950 border border-slate-700 rounded-md text-[11px] text-slate-200 px-2 py-1 flex-shrink-0"
                    aria-label={`${r.label} enforcement`}
                  >
                    <option value="block">Block</option>
                    <option value="warn">Warn</option>
                    <option value="off">Off</option>
                  </select>
                )}
              </div>
              {r.params && Object.keys(r.params).length > 0 && (
                <div className="grid grid-cols-2 gap-2">
                  {Object.entries(r.params).map(([k, v]) => {
                    const cur = d.params && k in d.params ? d.params[k] : (Array.isArray(v) ? v.join(', ') : v);
                    const list = k === 'routers' || k === 'links';
                    return (
                      <label key={k} className={cx('block', list && 'col-span-2')}>
                        <span className="text-[10px] text-slate-500">{PARAM_LABEL[k] || k}</span>
                        <input
                          className={cx(inputCls, 'py-1.5')}
                          type={list ? 'text' : 'number'}
                          step="any"
                          value={cur}
                          placeholder={list ? 'none' : ''}
                          onChange={(e) => editParam(r.id, k, list ? e.target.value : e.target.value === '' ? '' : Number(e.target.value))}
                        />
                      </label>
                    );
                  })}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </Panel>
  );
}
