import React, { useCallback, useEffect, useState } from 'react';
import { Languages, RefreshCw, Server } from 'lucide-react';
import { intentApi, API_BASE } from '../services/intentApi';
import IntentStats from '../components/intents/IntentStats';
import IntentComposer from '../components/intents/IntentComposer';
import IntentHistory from '../components/intents/IntentHistory';
import IntentDetail from '../components/intents/IntentDetail';
import { ErrorNote, btn, cx } from '../components/intents/ui';
import { PageHeader, Badge } from '../components/ui';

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
    <div className="space-y-5 pb-12">
      <PageHeader
        eyebrow="Intent-based networking"
        badges={<Badge tone={catalog ? 'success' : 'neutral'} dot>{catalog ? `${catalog.topology.routers.length} routers · ${catalog.topology.links.length} links` : 'Connecting to backend…'}</Badge>}
        title="Intent translation"
        description="Write network requests in plain language. Each is parsed into routers, objectives and constraints, validated against the lab topology and compiled into a versioned SR policy."
        actions={
          <>
            {catalog && (
              <span className="text-xs text-slate-500 font-mono flex items-center gap-1.5">
                <Server className="w-3.5 h-3.5" />{API_BASE}
              </span>
            )}
            <button className="btn-secondary" onClick={() => { loadCatalog(); refresh(); }}>
              <RefreshCw className="w-3.5 h-3.5" />Refresh
            </button>
          </>
        }
      />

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
