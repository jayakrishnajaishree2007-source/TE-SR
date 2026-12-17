import React, { useState, useEffect, useCallback } from 'react';
import { FileCheck2, RefreshCw, ShieldCheck, AlertTriangle, Route } from 'lucide-react';
import { intentApi } from '../services/intentApi';
import PolicyViewer from '../components/intents/PolicyViewer';
import { RouteValidationPanel, NetworkPoliciesPanel } from '../components/intents/RouteValidation';
import { StatusBadge, ValidationBadge, FeasibilityBadge, formatTime } from '../components/intents/ui';
import { PageHeader, Panel, MetricCard, ErrorBanner, EmptyState, LoadingState } from '../components/ui/NocUI';

export default function PolicyManagement() {
  const [intents, setIntents] = useState([]);
  const [selectedId, setSelectedId] = useState('');
  const [selectedIntent, setSelectedIntent] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadPolicies = useCallback(async () => {
    setLoading(true);
    try {
      const res = await intentApi.list({ limit: 100 });
      const items = res.items || [];
      setIntents(items);
      setError(null);
      if (items.length > 0 && !items.some(i => i.id === selectedId)) {
        setSelectedId(items[0].id);
      }
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }, [selectedId]);

  useEffect(() => {
    loadPolicies();
  }, [loadPolicies]);

  useEffect(() => {
    if (!selectedId) {
      setSelectedIntent(null);
      return;
    }
    let alive = true;
    intentApi.get(selectedId)
      .then(data => {
        if (!alive) return;
        // The full record keeps these under `analysis`; flatten them for the panels below.
        const a = data?.analysis || {};
        setSelectedIntent({
          ...data,
          source: a.entities?.source,
          destination: a.entities?.destination,
          category: a.classification?.category,
          priority: a.classification?.priority?.level,
          validation: a.validation,
        });
      })
      .catch(() => {});
    return () => { alive = false; };
  }, [selectedId]);

  const deployedCount = intents.filter(i => i.status === 'DEPLOYED').length;
  const validCount = intents.filter(i => ['VALID', 'VALID_WITH_WARNINGS'].includes(i.validation_status || i.validation?.status)).length;
  const invalidCount = intents.filter(i => (i.validation_status || i.validation?.status) === 'INVALID').length;

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-12">
      <PageHeader
        category="POLICY MANAGEMENT"
        title="Network Policies & Validation"
        subtitle="Inspect structured network requirements, routing constraints, topology validation results, and active policy status."
        actions={
          <button
            onClick={loadPolicies}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-md bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-medium border border-slate-700 transition"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        }
      />

      <ErrorBanner message={error} onRetry={loadPolicies} />

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard label="Total Policies" value={intents.length} icon={FileCheck2} status="info" />
        <MetricCard label="Deployed" value={deployedCount} icon={Route} status="success" />
        <MetricCard label="Validated" value={validCount} icon={ShieldCheck} status="success" />
        <MetricCard label="Invalid" value={invalidCount} icon={AlertTriangle} status={invalidCount > 0 ? 'danger' : 'neutral'} />
      </div>

      {loading && intents.length === 0 ? (
        <LoadingState label="Loading policies from backend..." />
      ) : intents.length === 0 ? (
        <Panel>
          <EmptyState
            icon={FileCheck2}
            title="No network policies configured"
            description="Submit an intent in Intent Management to generate and validate a Segment Routing policy."
          />
        </Panel>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Policy List */}
          <Panel title="Configured Policies" icon={FileCheck2} noPadding>
            <div className="divide-y divide-slate-800 max-h-[600px] overflow-y-auto">
              {intents.map((item) => {
                const isSelected = item.id === selectedId;
                return (
                  <button
                    key={item.id}
                    onClick={() => setSelectedId(item.id)}
                    className={`w-full text-left p-3.5 transition ${
                      isSelected ? 'bg-sky-500/10 border-l-2 border-l-sky-400' : 'hover:bg-slate-800/40'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2 mb-1">
                      <span className="text-xs font-medium text-slate-100 truncate">
                        {item.name || item.text}
                      </span>
                      <StatusBadge status={item.status} />
                    </div>
                    <div className="flex items-center justify-between text-[11px] text-slate-400 font-mono">
                      <span>{item.source || '—'} → {item.destination || '—'}</span>
                      <span>{formatTime(item.updated_at)}</span>
                    </div>
                  </button>
                );
              })}
            </div>
          </Panel>

          {/* Policy Detail & Validation */}
          <div className="lg:col-span-2 space-y-4">
            {selectedIntent && (
              <>
                <Panel title="Requirements & Validation" icon={ShieldCheck}>
                  <div className="space-y-3 text-xs">
                    <div className="flex flex-wrap items-center gap-2">
                      <StatusBadge status={selectedIntent.status} />
                      {selectedIntent.validation?.status && (
                        <ValidationBadge status={selectedIntent.validation.status} />
                      )}
                      {selectedIntent.validation?.feasibility && (
                        <FeasibilityBadge value={selectedIntent.validation.feasibility} />
                      )}
                    </div>

                    <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-2">
                      <div className="p-2.5 rounded-md bg-slate-950 border border-slate-800">
                        <span className="text-[10px] text-slate-500 block">Source</span>
                        <span className="font-mono font-semibold text-slate-200">{selectedIntent.source || '—'}</span>
                      </div>
                      <div className="p-2.5 rounded-md bg-slate-950 border border-slate-800">
                        <span className="text-[10px] text-slate-500 block">Destination</span>
                        <span className="font-mono font-semibold text-slate-200">{selectedIntent.destination || '—'}</span>
                      </div>
                      <div className="p-2.5 rounded-md bg-slate-950 border border-slate-800">
                        <span className="text-[10px] text-slate-500 block">Objective</span>
                        <span className="font-mono text-sky-300">{selectedIntent.category || '—'}</span>
                      </div>
                      <div className="p-2.5 rounded-md bg-slate-950 border border-slate-800">
                        <span className="text-[10px] text-slate-500 block">Priority</span>
                        <span className="font-mono text-slate-200">{selectedIntent.priority || 'MEDIUM'}</span>
                      </div>
                    </div>

                    {selectedIntent.validation?.issues?.length > 0 && (
                      <div className="space-y-1.5 pt-2">
                        <div className="text-[11px] font-medium text-slate-400">Validation Findings</div>
                        {selectedIntent.validation.issues.map((issue, idx) => (
                          <div key={idx} className="p-2 rounded bg-slate-950 border border-slate-800 text-[11px] text-slate-300">
                            <span className="font-mono text-amber-400 mr-2">[{issue.severity || 'INFO'}]</span>
                            {issue.message}
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </Panel>

                <RouteValidationPanel intent={selectedIntent} />

                <PolicyViewer intent={selectedIntent} onChanged={loadPolicies} />
              </>
            )}
          </div>
        </div>
      )}

      <NetworkPoliciesPanel />
    </div>
  );
}
