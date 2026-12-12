import React, { useCallback, useEffect, useState } from 'react';
import { X, Pencil, UserCheck, Save, Clock, Trash2 } from 'lucide-react';
import { intentApi } from '../../services/intentApi';
import { StatusBadge, ValidationBadge, FeasibilityBadge, PriorityBadge, Spinner, ErrorNote, btn, inputCls, formatTime, cx, humanize } from './ui';
import { EntitiesView, ConstraintsView, ClassificationView, ValidationReportView } from './AnalysisViews';
import PolicyViewer from './PolicyViewer';
import PathComputationView from './PathComputationView';
import ReviewForm from './ReviewForm';
import WorkflowView from './WorkflowView';
import FallbackView from './FallbackView';

const TABS = [
  ['workflow', 'Workflow'],
  ['overview', 'Entities'],
  ['constraints', 'Constraints'],
  ['classification', 'Classification'],
  ['validation', 'Validation'],
  ['policy', 'Policy JSON'],
  ['path', 'SR path'],
  ['fallback', 'Fallbacks'],
  ['history', 'History'],
];

function EventList({ intentId, version }) {
  const [events, setEvents] = useState(null);
  const [error, setError] = useState(null);
  useEffect(() => {
    intentApi.events(intentId).then(r => setEvents(r.events)).catch(e => setError(e.message));
  }, [intentId, version]);
  if (error) return <ErrorNote error={error} />;
  if (!events) return <Spinner label="Loading history…" />;
  return (
    <ol className="relative border-l border-slate-800 ml-2 space-y-3">
      {events.map(ev => (
        <li key={ev.id} className="ml-4">
          <span className="absolute -left-1.5 w-3 h-3 rounded-full bg-slate-800 border border-slate-600" />
          <div className="text-[11px] text-slate-200 font-semibold">{humanize(ev.event)}</div>
          <div className="text-[11px] text-slate-400">{ev.detail}</div>
          <div className="text-[10px] text-slate-600 font-mono flex items-center gap-1"><Clock className="w-3 h-3" />{formatTime(ev.ts)}</div>
        </li>
      ))}
    </ol>
  );
}

export default function IntentDetail({ intentId, initialMode = 'view', catalog, onClose, onChanged, onDeleted }) {
  const [intent, setIntent] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [tab, setTab] = useState('workflow');
  const [mode, setMode] = useState(initialMode);
  const [editText, setEditText] = useState('');
  const [editName, setEditName] = useState('');
  const [saving, setSaving] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [deleting, setDeleting] = useState(false);

  const remove = async () => {
    setDeleting(true);
    try {
      await intentApi.remove(intentId);
      onDeleted?.(intentId);
    } catch (err) {
      setError(err.message);
      setDeleting(false);
    }
  };

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const rec = await intentApi.get(intentId);
      setIntent(rec);
      setEditText(rec.text);
      setEditName(rec.name);
      setError(null);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [intentId]);

  useEffect(() => { load(); }, [load]);
  useEffect(() => { setMode(initialMode); }, [intentId, initialMode]);
  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);

  const applyUpdate = (rec) => {
    setIntent(rec);
    setEditText(rec.text);
    setEditName(rec.name);
    onChanged?.(rec);
  };

  const saveEdit = async () => {
    setSaving(true);
    setError(null);
    try {
      const body = {};
      if (editText.trim() !== intent.text) body.text = editText.trim();
      if (editName.trim() && editName.trim() !== intent.name) body.name = editName.trim();
      if (Object.keys(body).length) applyUpdate(await intentApi.update(intent.id, body));
      setMode('view');
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const a = intent?.analysis;
  return (
    <div className="fixed inset-0 z-[100] flex justify-end">
      <div className="absolute inset-0 bg-slate-950/60 backdrop-blur-sm" onClick={onClose} />
      <aside className={cx("relative w-full h-full bg-[#0b111e] border-l border-slate-800 shadow-2xl flex flex-col", tab === "workflow" ? "max-w-6xl" : "max-w-3xl")} role="dialog" aria-label="Intent details">
        <header className="p-4 border-b border-slate-800 space-y-2">
          <div className="flex items-start justify-between gap-3">
            <div className="min-w-0">
              <div className="text-[10px] font-mono text-slate-500">{intentId}{intent ? ` · revision ${intent.revision} · batch ${intent.batch_id}` : ''}</div>
              <h2 className="text-base font-bold text-slate-100 font-['Outfit',sans-serif] truncate">{intent?.name || 'Loading…'}</h2>
            </div>
            <button onClick={onClose} className={btn.ghost} aria-label="Close"><X className="w-4 h-4" /></button>
          </div>
          {intent && (
            <div className="flex flex-wrap items-center gap-1.5">
              <StatusBadge status={intent.status} />
              <ValidationBadge status={a.validation.status} />
              <FeasibilityBadge value={a.validation.feasibility} />
              <PriorityBadge level={a.classification.priority.level} />
              <span className="text-[10px] text-slate-500 ml-1">Created {formatTime(intent.created_at)} · updated {formatTime(intent.updated_at)}</span>
              <span className="flex-1" />
              <button className={btn.ghost} onClick={() => setMode(mode === 'edit' ? 'view' : 'edit')}><Pencil className="w-3.5 h-3.5" />Edit</button>
              <button className={btn.ghost} onClick={() => setMode(mode === 'review' ? 'view' : 'review')}><UserCheck className="w-3.5 h-3.5" />Review</button>
              {confirmDelete ? (
                <span className="inline-flex items-center gap-1 text-[11px] text-rose-300">
                  Delete intent and all policy versions?
                  <button className={btn.danger} onClick={remove} disabled={deleting}>{deleting ? <Spinner label="" /> : 'Delete'}</button>
                  <button className={btn.ghost} onClick={() => setConfirmDelete(false)}>Cancel</button>
                </span>
              ) : (
                <button className={btn.ghost} onClick={() => setConfirmDelete(true)}><Trash2 className="w-3.5 h-3.5 text-rose-400" />Delete</button>
              )}
            </div>
          )}
        </header>

        <div className="flex-1 overflow-y-auto p-4 space-y-4">
          <ErrorNote error={error} onRetry={!intent ? load : undefined} />
          {loading && !intent && <Spinner label="Loading intent…" />}

          {intent && mode === 'edit' && (
            <div className="rounded-xl border border-indigo-500/30 bg-indigo-950/20 p-3 space-y-2">
              <p className="text-[11px] text-slate-300">Editing the text re-parses the intent, creates a new revision and a new policy version. Earlier review corrections and path results are cleared.</p>
              <input value={editName} onChange={(e) => setEditName(e.target.value)} className={inputCls} maxLength={120} />
              <textarea value={editText} onChange={(e) => setEditText(e.target.value)} rows={4} className={inputCls} maxLength={4000} />
              <div className="flex gap-2">
                <button className={btn.primary} onClick={saveEdit} disabled={saving || !editText.trim()}>{saving ? <Spinner label="" /> : <Save className="w-3.5 h-3.5" />}Save</button>
                <button className={btn.secondary} onClick={() => { setMode('view'); setEditText(intent.text); setEditName(intent.name); }}>Cancel</button>
              </div>
            </div>
          )}

          {intent && mode === 'review' && (
            <div className="rounded-xl border border-amber-500/30 bg-amber-950/10 p-3">
              <ReviewForm intent={intent} catalog={catalog} onCancel={() => setMode('view')}
                          onSaved={(rec) => { applyUpdate(rec); setMode('view'); setTab('classification'); }} />
            </div>
          )}

          {intent && (
            <>
              <div className="rounded-xl border border-slate-800 bg-slate-950/40 p-3">
                <p className="text-xs text-slate-200 leading-relaxed">{a.summary}</p>
                {intent.review && (
                  <p className="text-[11px] text-amber-300 mt-1.5">Reviewed by {intent.review.reviewer} on {formatTime(intent.review.reviewed_at)}{intent.review.approved ? ', approved' : ''}{intent.review.notes ? `: “${intent.review.notes}”` : ''}</p>
                )}
              </div>
              <nav className="flex gap-1 border-b border-slate-800 overflow-x-auto">
                {TABS.map(([id, labelText]) => (
                  <button key={id} onClick={() => setTab(id)}
                          className={cx('px-3 py-2 text-[11px] font-semibold whitespace-nowrap border-b-2 -mb-px transition',
                            tab === id ? 'border-indigo-400 text-indigo-200' : 'border-transparent text-slate-400 hover:text-slate-200')}>
                    {labelText}
                    {id === 'fallback' && intent.fallback?.pending?.status === 'OPEN' && <span className="ml-1 text-amber-400">needs decision</span>}
                    {id === 'fallback' && intent.status === 'DEGRADED' && intent.fallback?.pending?.status !== 'OPEN' && <span className="ml-1 text-amber-400">step {(intent.fallback?.state?.active_step ?? 1) + 1}</span>}
                    {id === 'validation' && a.validation.error_count > 0 && <span className="ml-1 text-rose-400">{a.validation.error_count}</span>}
                    {id === 'validation' && !a.validation.error_count && a.validation.warning_count > 0 && <span className="ml-1 text-amber-400">{a.validation.warning_count}</span>}
                  </button>
                ))}
              </nav>
              {tab === 'workflow' && <WorkflowView intent={intent} onUpdated={applyUpdate} />}
              {tab === 'overview' && <EntitiesView analysis={a} />}
              {tab === 'constraints' && <ConstraintsView analysis={a} />}
              {tab === 'classification' && <ClassificationView analysis={a} />}
              {tab === 'validation' && <ValidationReportView validation={a.validation} />}
              {tab === 'policy' && <PolicyViewer intent={intent} onChanged={async () => { await load(); onChanged?.(); }} />}
              {tab === 'path' && <PathComputationView intent={intent} catalog={catalog} onUpdated={applyUpdate} />}
              {tab === 'fallback' && <FallbackView intent={intent} onUpdated={applyUpdate} />}
              {tab === 'history' && <EventList intentId={intent.id} version={`${intent.policy_version}-${intent.updated_at}`} />}
            </>
          )}
        </div>
      </aside>
    </div>
  );
}
