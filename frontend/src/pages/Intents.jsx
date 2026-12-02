import React, { useCallback, useEffect, useState } from 'react';
import { Languages, RefreshCw, Server } from 'lucide-react';
import { intentApi, API_BASE } from '../services/intentApi';
import IntentStats from '../components/intents/IntentStats';
import IntentComposer from '../components/intents/IntentComposer';
import IntentHistory from '../components/intents/IntentHistory';
import IntentDetail from '../components/intents/IntentDetail';
import { ErrorNote, btn, cx } from '../components/intents/ui';

/**
 * Intent Translation dashboard: natural-language requests in, validated and
 * versioned Segment Routing policies out. All data comes from the backend
 * (backend/intent_engine); nothing on this page is simulated.
 */
export default function Intents() {
  const [catalog, setCatalog] = useState(null);
  const [catalogError, setCatalogError] = useState(null);
  const [stats, setStats] = useState(null);
  const [statsLoading, setStatsLoading] = useState(true);
  const [refreshKey, setRefreshKey] = useState(0);
  const [statusFilter, setStatusFilter] = useState('');
  const [selected, setSelected] = useState(null); // { id, mode }

  const loadCatalog = useCallback(async () => {
    try {
      setCatalog(await intentApi.catalog());
      setCatalogError(null);
    } catch (err) {
      setCatalogError(err.message);
    }
  }, []);

  const loadStats = useCallback(async () => {
    setStatsLoading(true);
    try {
      setStats(await intentApi.stats());
    } catch {
      // the catalog error banner already explains a backend outage
    } finally {
      setStatsLoading(false);
    }
  }, []);

  useEffect(() => { loadCatalog(); }, [loadCatalog]);
  useEffect(() => { loadStats(); }, [loadStats, refreshKey]);

  const refresh = () => setRefreshKey(k => k + 1);

  const handleSubmitted = (res) => {
    refresh();
    if (res?.intents?.length) setSelected({ id: res.intents[0].id, mode: 'view' });
  };

  const handleChanged = (evt) => {
    if (evt?.deleted && selected?.id === evt.deleted) setSelected(null);
    refresh();
  };

  return (
    <div className="space-y-5 max-w-7xl mx-auto font-sans pb-12">
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 border-b border-slate-800/80 pb-5">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="px-2 py-0.5 rounded text-[11px] font-bold bg-indigo-500/10 text-indigo-300 border border-indigo-500/20">
              INTENT-BASED NETWORKING
            </span>
            <span className={cx('text-[11px] px-2 py-0.5 rounded border font-medium',
              catalog ? 'text-emerald-400 bg-emerald-500/10 border-emerald-500/20' : 'text-slate-400 bg-slate-800/50 border-slate-700')}>
              {catalog ? `Topology: ${catalog.topology.routers.length} routers · ${catalog.topology.links.length} links` : 'Connecting to backend…'}
            </span>
          </div>
          <h1 className="text-2xl font-bold text-slate-100 font-['Outfit',sans-serif] tracking-tight flex items-center gap-2">
            <Languages className="w-6 h-6 text-indigo-400" />
            Intent Translation
          </h1>
          <p className="text-slate-400 text-xs mt-0.5 max-w-2xl">
            Write network requests in plain language. Each one is parsed into routers, objectives and constraints,
            validated against the Containerlab topology, and turned into a versioned SR policy for the path engine.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {catalog && (
            <span className="text-[10px] text-slate-500 font-mono flex items-center gap-1">
              <Server className="w-3 h-3" />{API_BASE}
            </span>
          )}
          <button className={btn.secondary} onClick={() => { loadCatalog(); refresh(); }}>
            <RefreshCw className="w-3.5 h-3.5" />Refresh
          </button>
        </div>
      </div>

      <ErrorNote error={catalogError && `${catalogError} The intent dashboard needs the FastAPI backend (uvicorn backend.main:app --port 8000).`}
                 onRetry={() => { loadCatalog(); refresh(); }} />

      <IntentStats stats={stats} loading={statsLoading} statusFilter={statusFilter} onFilterStatus={setStatusFilter} />

      <IntentComposer onSubmitted={handleSubmitted} />

      <IntentHistory
        catalog={catalog}
        refreshKey={refreshKey}
        selectedId={selected?.id}
        onSelect={(id, mode) => setSelected({ id, mode })}
        statusFilter={statusFilter}
        onStatusFilter={setStatusFilter}
        onChanged={handleChanged}
      />

      {selected && (
        <IntentDetail
          key={selected.id}
          intentId={selected.id}
          initialMode={selected.mode}
          catalog={catalog}
          onClose={() => setSelected(null)}
          onChanged={() => refresh()}
          onDeleted={(id) => handleChanged({ deleted: id })}
        />
      )}
    </div>
  );
}
