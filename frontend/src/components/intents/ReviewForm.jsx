import React, { useMemo, useState } from 'react';
import { UserCheck, Save } from 'lucide-react';
import { intentApi } from '../../services/intentApi';
import { Spinner, ErrorNote, btn, inputCls, CONSTRAINT_LABELS } from './ui';

const listToStr = (l) => (l || []).join(', ');
const strToList = (s) => s.split(/[\s,]+/).map(x => x.trim()).filter(Boolean);

export default function ReviewForm({ intent, catalog, onSaved, onCancel }) {
  const a = intent.analysis;
  const routers = catalog?.topology?.routers || [];
  const initial = useMemo(() => ({
    source: a.entities.source || '',
    destination: a.entities.destination || '',
    waypoints: listToStr(a.entities.waypoints),
    excluded: listToStr(a.entities.excluded),
    application: a.entities.application?.key || '',
    objectives: a.classification.objectives.map(o => o.objective),
    category: a.classification.category,
    priority: a.classification.priority.level,
    constraints: Object.fromEntries(Object.keys(CONSTRAINT_LABELS).map(k => [k, a.normalized_constraints[k] ?? ''])),
  }), [a]);
  const [form, setForm] = useState(initial);
  const [reviewer, setReviewer] = useState(intent.review?.reviewer || '');
  const [notes, setNotes] = useState(intent.review?.notes || '');
  const [approve, setApprove] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);

  const set = (k) => (e) => setForm(f => ({ ...f, [k]: e.target.value }));
  const toggleObjective = (id) => setForm(f => ({
    ...f, objectives: f.objectives.includes(id) ? f.objectives.filter(o => o !== id) : [...f.objectives, id],
  }));

  const save = async (e) => {
    e.preventDefault();
    const body = { reviewer: reviewer || undefined, notes: notes || undefined, approve };
    if (form.source !== initial.source && form.source) body.source = form.source;
    if (form.destination !== initial.destination && form.destination) body.destination = form.destination;
    if (form.waypoints !== initial.waypoints) body.waypoints = strToList(form.waypoints);
    if (form.excluded !== initial.excluded) body.excluded = strToList(form.excluded);
    if (form.application !== initial.application) body.application = form.application;
    if (form.objectives.join() !== initial.objectives.join()) body.objectives = form.objectives;
    if (form.category !== initial.category) body.category = form.category;
    if (form.priority !== initial.priority) body.priority = form.priority;
    const changed = {};
    const cleared = [];
    Object.keys(CONSTRAINT_LABELS).forEach(k => {
      const now = form.constraints[k];
      const was = initial.constraints[k];
      if (String(now) === String(was)) return;
      if (now === '' || now === null) cleared.push(k);
      else changed[k] = Number(now);
    });
    if (Object.keys(changed).length) body.constraints = changed;
    if (cleared.length) body.clear_constraints = cleared;
    setSaving(true);
    setError(null);
    try {
      const rec = await intentApi.review(intent.id, body);
      onSaved?.(rec);
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const label = 'text-[10px] uppercase tracking-wider text-slate-400 font-semibold block mb-1';
  return (
    <form onSubmit={save} className="space-y-4">
      <p className="text-[11px] text-slate-400 flex items-center gap-1.5"><UserCheck className="w-3.5 h-3.5 text-amber-400" />
        Corrections are layered on the parsed result and re-validated. The original text is kept.</p>
      <div className="grid grid-cols-2 gap-3">
        <div>
          <span className={label}>Source</span>
          <select value={form.source} onChange={set('source')} className={inputCls}>
            <option value="">{initial.source ? initial.source : '— select —'}</option>
            {routers.map(r => <option key={r} value={r}>{r}</option>)}
          </select>
        </div>
        <div>
          <span className={label}>Destination</span>
          <select value={form.destination} onChange={set('destination')} className={inputCls}>
            <option value="">{initial.destination ? initial.destination : '— select —'}</option>
            {routers.map(r => <option key={r} value={r}>{r}</option>)}
          </select>
        </div>
        <div>
          <span className={label}>Waypoints (via)</span>
          <input value={form.waypoints} onChange={set('waypoints')} placeholder="e.g. R8" className={inputCls} />
        </div>
        <div>
          <span className={label}>Avoid routers</span>
          <input value={form.excluded} onChange={set('excluded')} placeholder="e.g. R4, R5" className={inputCls} />
        </div>
        <div>
          <span className={label}>Application</span>
          <select value={form.application} onChange={set('application')} className={inputCls}>
            <option value="">None</option>
            {(catalog?.applications || []).map(ap => <option key={ap.id} value={ap.id}>{ap.label}</option>)}
          </select>
        </div>
        <div>
          <span className={label}>Priority</span>
          <select value={form.priority} onChange={set('priority')} className={inputCls}>
            {(catalog?.priorities || ['CRITICAL', 'HIGH', 'MEDIUM', 'LOW']).map(p => <option key={p} value={p}>{p}</option>)}
          </select>
        </div>
        <div className="col-span-2">
          <span className={label}>Intent category</span>
          <select value={form.category} onChange={set('category')} className={inputCls}>
            {(catalog?.categories || []).map(c => <option key={c.intent_id} value={c.intent_id}>{c.intent_id} · {c.name}</option>)}
          </select>
        </div>
      </div>

      <div>
        <span className={label}>Objectives (first selected is primary)</span>
        <div className="flex flex-wrap gap-1.5">
          {(catalog?.objectives || []).map(o => (
            <label key={o.id} className={`text-[11px] px-2 py-1 rounded-lg border cursor-pointer ${form.objectives.includes(o.id) ? 'border-indigo-500/60 bg-indigo-500/15 text-indigo-100' : 'border-slate-700 text-slate-400'}`}>
              <input type="checkbox" className="hidden" checked={form.objectives.includes(o.id)} onChange={() => toggleObjective(o.id)} />
              {o.label}
            </label>
          ))}
        </div>
      </div>

      <div>
        <span className={label}>Constraints (leave blank to remove)</span>
        <div className="grid grid-cols-2 md:grid-cols-3 gap-2">
          {Object.entries(CONSTRAINT_LABELS).map(([k, m]) => (
            <label key={k} className="text-[11px] text-slate-400">
              {m.label} ({m.op} {m.unit})
              <input type="number" step="any" min="0" value={form.constraints[k]}
                     onChange={(e) => setForm(f => ({ ...f, constraints: { ...f.constraints, [k]: e.target.value } }))}
                     className={`${inputCls} mt-1 font-mono`} />
            </label>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3">
        <div><span className={label}>Reviewer</span><input value={reviewer} onChange={(e) => setReviewer(e.target.value)} maxLength={80} className={inputCls} /></div>
        <div><span className={label}>Notes</span><input value={notes} onChange={(e) => setNotes(e.target.value)} maxLength={1000} className={inputCls} /></div>
      </div>
      <label className="flex items-center gap-2 text-[11px] text-slate-300">
        <input type="checkbox" checked={approve} onChange={(e) => setApprove(e.target.checked)} />
        Approve: I have checked the remaining warnings (only applies if the intent is valid after corrections)
      </label>
      <ErrorNote error={error} />
      <div className="flex gap-2">
        <button type="submit" className={btn.primary} disabled={saving}>{saving ? <Spinner label="" /> : <Save className="w-3.5 h-3.5" />}Save review</button>
        <button type="button" className={btn.secondary} onClick={onCancel}>Cancel</button>
      </div>
    </form>
  );
}
