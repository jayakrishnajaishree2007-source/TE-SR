import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Workflow, RefreshCw, Sparkles, ArrowRight, Server } from 'lucide-react';
import { intentApi, API_BASE } from '../services/intentApi';
import WorkflowView from '../components/intents/WorkflowView';
import { ErrorNote, Spinner, btn, cx } from '../components/intents/ui';
import { useLabTopology } from '../data/labTopology';

// The pipeline every intent goes through, in the order the backend runs it.
const PIPELINE = [
  'User Input', 'Intent Translation', 'Telemetry', 'Dataset Preparation', 'ML Prediction',
  'SR Path Computation', 'Policy Validation', 'Route Deployment', 'Assurance', 'Policy satisfied?', 'Re-evaluation',
];

export const DEMO_INTENT = {
  name: 'Demo: branch-A → DC pod A avoiding R8',
  text: 'Route traffic from branch-A users to DC servers pod A avoiding R8',
};

// Live statuses first, then the most recent of everything else.
const RANK = { DEPLOYED: 0, DEGRADED: 1, PATH_COMPUTED: 2, DEPLOY_FAILED: 3 };
const rank = (i) => RANK[i.status] ?? (i.status === 'INVALID' ? 9 : 5);

/**
 * Top-level "Intent Workflow" view: shows the full intent pipeline
 * (input → translation → telemetry → dataset → ML → SR path → validation →
 * deployment → assurance → decision → re-evaluation) with live backend data
 * for the selected intent, defaulting to the most recent deployed one.
 */
export default function IntentWorkflow({ onOpenIntents }) {
  const topo = useLabTopology();
  const demoIntent = topo.demo_intent || DEMO_INTENT;
  const [intents, setIntents] = useState(null);
  const [error, setError] = useState(null);
  const [selectedId, setSelectedId] = useState(() => localStorage.getItem('sr_workflow_intent') || '');
  const [demo, setDemo] = useState(null); // progress label while the demo runs

  const load = useCallback(async () => {
    try {
      const res = await intentApi.list({ limit: 100 });
      setIntents(res.items || []);
      setError(null);
    } catch (e) { setError(e.message); }
  }, []);

  useEffect(() => { load(); }, [load]);

  const sorted = useMemo(() => [...(intents || [])].sort((a, b) =>
    rank(a) - rank(b) || (b.updated_at || '').localeCompare(a.updated_at || '')), [intents]);

  const current = sorted.find(i => i.id === selectedId) || sorted[0] || null;

  const select = (id) => {
    setSelectedId(id);
    localStorage.setItem('sr_workflow_intent', id);
  };

  const runDemo = async () => {
    setError(null);
    try {
      setDemo('Translating intent…');
      const sub = await intentApi.submit(demoIntent.text, demoIntent.name);
      const id = sub?.intents?.[0]?.id;
      if (!id) throw new Error('The backend did not create an intent.');
      setDemo('Computing SR path with live ML…');
      await intentApi.computePath(id);
      setDemo('Deploying route…');
      await intentApi.deploy(id);
      select(id);
      await load();
    } catch (e) {
      setError(`Demo intent: ${e.message}`);
      await load();
    } finally { setDemo(null); }
  };

  return (
    <div className="space-y-5 max-w-7xl mx-auto font-sans pb-12">
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 border-b border-slate-800/80 pb-5">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="px-2 py-0.5 rounded text-[11px] font-bold bg-cyan-500/10 text-cyan-300 border border-cyan-500/20">
              CLOSED-LOOP INTENT PIPELINE
            </span>
            <span className="text-[10px] text-slate-500 font-mono flex items-center gap-1"><Server className="w-3 h-3" />{API_BASE}</span>
          </div>
          <h1 className="text-2xl font-bold text-slate-100 font-['Outfit',sans-serif] tracking-tight flex items-center gap-2">
            <Workflow className="w-6 h-6 text-cyan-400" />
            Intent Workflow
          </h1>
          <p className="text-slate-400 text-xs mt-0.5 max-w-3xl">
            Follow one intent through every stage, with live data from the backend. Click a stage to see its details.
          </p>
        </div>
        <div className="flex items-center gap-2 flex-wrap">
          {sorted.length > 0 && (
            <select value={current?.id || ''} onChange={(e) => select(e.target.value)}
              className="bg-slate-950 border border-slate-700 rounded-lg text-xs text-slate-200 px-2 py-1.5 max-w-[340px]"
              aria-label="Intent to show">
              {sorted.map(i => (
                <option key={i.id} value={i.id}>[{i.status}] {i.name || i.text}</option>
              ))}
            </select>
          )}
          <button className={btn.secondary} disabled={!!demo} onClick={runDemo}>
            <Sparkles className="w-3.5 h-3.5" />{demo || 'Run demo intent'}
          </button>
          <button className={btn.secondary} onClick={load}><RefreshCw className="w-3.5 h-3.5" />Refresh</button>
        </div>
      </div>

      {/* The pipeline at a glance */}
      <div className="flex flex-wrap items-center gap-1.5 text-[10.5px] font-mono">
        {PIPELINE.map((s, i) => (
          <React.Fragment key={s}>
            {i > 0 && <ArrowRight className="w-3 h-3 text-slate-600" />}
            <span className={cx('px-2 py-0.5 rounded border',
              s === 'Policy satisfied?' ? 'border-amber-500/40 text-amber-200 bg-amber-500/5' : 'border-slate-700 text-slate-300 bg-slate-900/60')}>{s}</span>
          </React.Fragment>
        ))}
      </div>

      <ErrorNote error={error} onRetry={load} />

      {intents === null && !error && <Spinner label="Loading intents…" />}

      {intents !== null && !current && (
        <div className="rounded-2xl border border-dashed border-slate-700 bg-slate-950/60 p-10 text-center space-y-3">
          <Workflow className="w-8 h-8 text-slate-500 mx-auto" />
          <div className="text-slate-200 font-semibold">No intents yet</div>
          <p className="text-xs text-slate-400 max-w-md mx-auto">
            Run the demo to send “{demoIntent.text}” through the whole pipeline and deploy it on the lab network,
            or write your own on the Intent Translation page.
          </p>
          <div className="flex justify-center gap-2">
            <button className={btn.primary} disabled={!!demo} onClick={runDemo}>
              <Sparkles className="w-3.5 h-3.5" />{demo || 'Run demo intent'}
            </button>
            {onOpenIntents && <button className={btn.secondary} onClick={onOpenIntents}>Open Intent Translation</button>}
          </div>
        </div>
      )}

      {current && (
        <div className="space-y-2">
          <div className="text-xs text-slate-400">
            <span className="text-slate-200 font-semibold">{current.name || current.id}</span>
            <span className="font-mono"> · {current.id} · {current.status}</span>
            <span className="block text-slate-500">“{current.text}”</span>
          </div>
          <WorkflowView key={current.id} intent={current} onUpdated={() => load()} />
        </div>
      )}
    </div>
  );
}
