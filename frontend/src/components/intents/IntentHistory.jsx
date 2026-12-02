import React, { useCallback, useEffect, useState } from 'react';
import { History, Search, Eye, Pencil, Trash2, RefreshCw, ChevronLeft, ChevronRight, ArrowRight, Inbox, X } from 'lucide-react';
import { intentApi } from '../../services/intentApi';
import {
  Panel, Spinner, ErrorNote, EmptyState, StatusBadge, ValidationBadge, PriorityBadge, FeasibilityBadge,
  STATUS_META, VALIDATION_META, FEASIBILITY_META, btn, inputCls, formatTime, cx,
} from './ui';

const PAGE = 15;

function Select({ value, onChange, options, label }) {
  return (
    <select value={value} onChange={(e) => onChange(e.target.value)} aria-label={label}
            className="bg-slate-950/70 border border-slate-700/80 rounded-xl px-2.5 py-2 text-xs text-slate-200 focus:outline-none focus:border-indigo-500">
      <option value="">{label}: all</option>
      {options.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
    </select>
  );
}

export default function IntentHistory({ catalog, refreshKey, selectedId, onSelect, statusFilter, onStatusFilter, onChanged }) {
  const [search, setSearch] = useState('');
  const [debounced, setDebounced] = useState('');
  const [filters, setFilters] = useState({ validation_status: '', priority: '', category: '', feasibility: '' });
  const [sort, setSort] = useState('created_at');
  const [page, setPage] = useState(0);
  const [data, setData] = useState({ total: 0, items: [] });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [confirmId, setConfirmId] = useState(null);
  const [deleting, setDeleting] = useState(null);

  useEffect(() => {
    const t = setTimeout(() => setDebounced(search.trim()), 300);
    return () => clearTimeout(t);
  }, [search]);
  useEffect(() => setPage(0), [debounced, filters, statusFilter, sort]);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await intentApi.list({ search: debounced, status: statusFilter, ...filters, sort,
                                         order: sort === 'name' ? 'asc' : 'desc', limit: PAGE, offset: page * PAGE });
      setData(res);
      setError(null);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [debounced, filters, statusFilter, sort, page]);

  useEffect(() => { load(); }, [load, refreshKey]);

  const remove = async (id) => {
    setDeleting(id);
    try {
      await intentApi.remove(id);
      setConfirmId(null);
      onChanged?.({ deleted: id });
      load();
    } catch (err) {
      setError(err.message);
    } finally {
      setDeleting(null);
    }
  };

  const activeFilters = Object.values(filters).some(Boolean) || statusFilter || debounced;
  const pages = Math.max(1, Math.ceil(data.total / PAGE));
  const setF = (k) => (v) => setFilters(f => ({ ...f, [k]: v }));

  return (
    <Panel title="Intent history" icon={History}
           actions={<button onClick={load} className={btn.ghost} title="Refresh"><RefreshCw className={cx('w-3.5 h-3.5', loading && 'animate-spin')} />Refresh</button>}>
      <div className="flex flex-wrap gap-2 mb-3">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="w-3.5 h-3.5 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2" />
          <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search text, routers, IDs, policy…"
                 className={`${inputCls} pl-8`} />
        </div>
        <Select label="Status" value={statusFilter} onChange={onStatusFilter}
                options={Object.entries(STATUS_META).map(([k, m]) => ({ value: k, label: m.label }))} />
        <Select label="Validation" value={filters.validation_status} onChange={setF('validation_status')}
                options={Object.entries(VALIDATION_META).map(([k, m]) => ({ value: k, label: m.label }))} />
        <Select label="Feasibility" value={filters.feasibility} onChange={setF('feasibility')}
                options={Object.entries(FEASIBILITY_META).map(([k, m]) => ({ value: k, label: m.label }))} />
        <Select label="Priority" value={filters.priority} onChange={setF('priority')}
                options={['CRITICAL', 'HIGH', 'MEDIUM', 'LOW'].map(p => ({ value: p, label: p }))} />
        <Select label="Category" value={filters.category} onChange={setF('category')}
                options={(catalog?.categories || []).map(c => ({ value: c.intent_id, label: c.intent_id }))} />
        <select value={sort} onChange={(e) => setSort(e.target.value)} aria-label="Sort"
                className="bg-slate-950/70 border border-slate-700/80 rounded-xl px-2.5 py-2 text-xs text-slate-200">
          <option value="created_at">Newest first</option>
          <option value="updated_at">Recently updated</option>
          <option value="priority">Priority</option>
          <option value="name">Name</option>
        </select>
        {activeFilters && (
          <button className={btn.ghost} onClick={() => { setSearch(''); setFilters({ validation_status: '', priority: '', category: '', feasibility: '' }); onStatusFilter(''); }}>
            <X className="w-3.5 h-3.5" />Clear
          </button>
        )}
      </div>

      <ErrorNote error={error} onRetry={load} />

      {!error && data.items.length === 0 && !loading && (
        <EmptyState icon={Inbox} title={activeFilters ? 'No intents match these filters' : 'No intents yet'}>
          {activeFilters ? 'Clear the filters or search to see everything.' : 'Submit a natural-language request above to create the first one.'}
        </EmptyState>
      )}

      {data.items.length > 0 && (
        <div className="overflow-x-auto -mx-4">
          <table className="w-full text-[11px] min-w-[900px]">
            <thead>
              <tr className="text-left text-slate-500 border-b border-slate-800">
                <th className="py-2 px-4 font-semibold">Intent</th>
                <th className="py-2 pr-3 font-semibold">Route</th>
                <th className="py-2 pr-3 font-semibold">Category</th>
                <th className="py-2 pr-3 font-semibold">Priority</th>
                <th className="py-2 pr-3 font-semibold">Validation</th>
                <th className="py-2 pr-3 font-semibold">Status</th>
                <th className="py-2 pr-3 font-semibold">Policy</th>
                <th className="py-2 pr-3 font-semibold">Submitted</th>
                <th className="py-2 pr-4 font-semibold text-right">Actions</th>
              </tr>
            </thead>
            <tbody className={cx(loading && 'opacity-60')}>
              {data.items.map(it => (
                <tr key={it.id} onClick={() => onSelect(it.id, 'view')}
                    className={cx('border-b border-slate-800/60 cursor-pointer hover:bg-slate-800/30 align-top', selectedId === it.id && 'bg-indigo-950/30')}>
                  <td className="py-2.5 px-4 max-w-[280px]">
                    <div className="font-semibold text-slate-100 truncate">{it.name}</div>
                    <div className="text-slate-400 truncate" title={it.text}>{it.text}</div>
                    <div className="text-[10px] text-slate-600 font-mono">{it.id}{it.revision > 1 ? ` · rev ${it.revision}` : ''}{it.reviewed ? ' · reviewed' : ''}</div>
                  </td>
                  <td className="py-2.5 pr-3 font-mono whitespace-nowrap text-slate-200">
                    {it.source || <span className="text-rose-400">?</span>} <ArrowRight className="inline w-3 h-3 text-slate-500" /> {it.destination || <span className="text-rose-400">?</span>}
                  </td>
                  <td className="py-2.5 pr-3">
                    <div className="font-mono text-indigo-200">{it.category}</div>
                    {it.confidence != null && <div className="text-[10px] text-slate-500">{Math.round(it.confidence * 100)}% evidence</div>}
                  </td>
                  <td className="py-2.5 pr-3"><PriorityBadge level={it.priority} /></td>
                  <td className="py-2.5 pr-3 space-y-1">
                    <ValidationBadge status={it.validation_status} />
                    <div><FeasibilityBadge value={it.feasibility} /></div>
                  </td>
                  <td className="py-2.5 pr-3"><StatusBadge status={it.status} /></td>
                  <td className="py-2.5 pr-3 font-mono text-slate-400 whitespace-nowrap">{it.policy_id ? `v${it.policy_version}` : '—'}</td>
                  <td className="py-2.5 pr-3 text-slate-400 whitespace-nowrap">{formatTime(it.created_at)}</td>
                  <td className="py-2.5 pr-4 text-right whitespace-nowrap" onClick={(e) => e.stopPropagation()}>
                    {confirmId === it.id ? (
                      <span className="inline-flex items-center gap-1">
                        <span className="text-rose-300 mr-1">Delete?</span>
                        <button className={btn.danger} disabled={deleting === it.id} onClick={() => remove(it.id)}>
                          {deleting === it.id ? <Spinner label="" /> : 'Yes'}
                        </button>
                        <button className={btn.ghost} onClick={() => setConfirmId(null)}>No</button>
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-0.5">
                        <button className={btn.ghost} title="View" onClick={() => onSelect(it.id, 'view')}><Eye className="w-3.5 h-3.5" /></button>
                        <button className={btn.ghost} title="Edit" onClick={() => onSelect(it.id, 'edit')}><Pencil className="w-3.5 h-3.5" /></button>
                        <button className={btn.ghost} title="Delete" onClick={() => setConfirmId(it.id)}><Trash2 className="w-3.5 h-3.5 text-rose-400" /></button>
                      </span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <div className="flex items-center justify-between mt-3 text-[11px] text-slate-400">
        <span>{loading ? <Spinner label="Loading…" /> : `${data.total} intent(s)`}</span>
        {pages > 1 && (
          <span className="flex items-center gap-2">
            <button className={btn.ghost} disabled={page === 0} onClick={() => setPage(p => p - 1)}><ChevronLeft className="w-3.5 h-3.5" /></button>
            Page {page + 1} of {pages}
            <button className={btn.ghost} disabled={page + 1 >= pages} onClick={() => setPage(p => p + 1)}><ChevronRight className="w-3.5 h-3.5" /></button>
          </span>
        )}
      </div>
    </Panel>
  );
}
