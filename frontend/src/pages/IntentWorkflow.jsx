import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import gsap from 'gsap';
import { Workflow, RefreshCw, Sparkles, Server, ArrowUpRight, Quote, Clock } from 'lucide-react';
import { intentApi, API_BASE } from '../services/intentApi';
import WorkflowView from '../components/intents/WorkflowView';
import { ErrorNote, Spinner, StatusBadge, PriorityBadge, btn, formatTime } from '../components/intents/ui';
import { useLabTopology } from '../data/labTopology';

export const DEMO_INTENT = {
  name: 'Demo: branch-A → DC pod A avoiding R8',
  text: 'Route traffic from branch-A users to DC servers pod A avoiding R8',
};

// Live statuses first, then the most recent of everything else.
const RANK = { DEPLOYED: 0, DEGRADED: 1, PATH_COMPUTED: 2, DEPLOY_FAILED: 3 };
const rank = (i) => RANK[i.status] ?? (i.status === 'INVALID' ? 9 : 5);

/**
 * Top-level "Intent Workflow" view: shows the full closed-loop intent pipeline
 * (input → translation → telemetry → dataset → ML → SR path → validation →
 * deployment → assurance → decision → re-evaluation) with live backend data.
 */
export default function IntentWorkflow({ onOpenIntents }) {
  const topo = useLabTopology();
  const demoIntent = topo.demo_intent || DEMO_INTENT;
  const [intents, setIntents] = useState(null);
  const [error, setError] = useState(null);
  const [selectedId, setSelectedId] = useState(() => localStorage.getItem('sr_workflow_intent') || '');
  const [demo, setDemo] = useState(null);
  const pageRef = useRef(null);

  const load = useCallback(async () => {
    try {
      const res = await intentApi.list({ limit: 100 });
      setIntents(res.items || []);
      setError(null);
    } catch (e) { setError(e.message); }
  }, []);

  useEffect(() => { load(); }, [load]);

  useEffect(() => {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const ctx = gsap.context(() => {
      gsap.from('.wf-entrance', {
        y: 12,
        opacity: 0,
        duration: 0.4,
        stagger: 0.07,
        ease: 'power3.out',
        clearProps: 'transform,opacity',
      });
    }, pageRef);
    return () => ctx.revert();
  }, []);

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
    <div ref={pageRef} className="space-y-5 max-w-7xl mx-auto font-sans pb-12">
      {/* HEADER */}
      <div className="wf-entrance flex flex-col lg:flex-row lg:items-end justify-between gap-4 border-b border-slate-800/80 pb-5">
        <div>
          <div className="flex items-center gap-2 mb-1.5">
            <span className="px-2.5 py-0.5 rounded-md text-[10.5px] font-bold tracking-wider bg-cyan-500/10 text-cyan-300 border border-cyan-500/25">
              CLOSED-LOOP INTENT PIPELINE
            </span>
            <span className="text-[10.5px] text-slate-400 font-mono flex items-center gap-1.5 bg-slate-900/80 px-2 py-0.5 rounded-md border border-slate-800">
              <Server className="w-3 h-3 text-cyan-400" />
              {API_BASE}
            </span>
          </div>
          <h1 className="text-2xl font-bold text-slate-100 font-['Outfit',sans-serif] tracking-tight flex items-center gap-2.5">
            <Workflow className="w-6 h-6 text-cyan-400" />
            Intent Workflow
          </h1>
          <p className="text-slate-400 text-xs mt-0.5 max-w-2xl">
            Trace an intent end-to-end from natural-language translation through live ML path scoring, SR-TE enforcement, and continuous closed-loop assurance.
          </p>
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          {sorted.length > 0 && (
            <select
              value={current?.id || ''}
              onChange={(e) => select(e.target.value)}
              className="bg-slate-950/90 border border-slate-700/80 hover:border-cyan-500/40 rounded-xl text-xs text-slate-200 px-3 py-2 max-w-[340px] focus:outline-none focus:border-cyan-500 transition"
              aria-label="Intent to show"
            >
              {sorted.map(i => (
                <option key={i.id} value={i.id}>[{i.status}] {i.name || i.text}</option>
              ))}
            </select>
          )}
          <button
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:bg-slate-800 disabled:text-slate-500 text-white text-xs font-semibold transition shadow-lg border border-indigo-400/30"
            disabled={!!demo}
            onClick={runDemo}
          >
            <Sparkles className="w-3.5 h-3.5" />
            {demo || 'Run demo intent'}
          </button>
          {onOpenIntents && (
            <button className={btn.secondary} onClick={onOpenIntents}>
              Composer <ArrowUpRight className="w-3.5 h-3.5" />
            </button>
          )}
          <button className={btn.secondary} onClick={load} title="Refresh intents">
            <RefreshCw className="w-3.5 h-3.5" />
            Refresh
          </button>
        </div>
      </div>

      <ErrorNote error={error} onRetry={load} />

      {intents === null && !error && (
        <div className="glass-panel rounded-2xl p-8 flex justify-center">
          <Spinner label="Loading intent pipeline…" />
        </div>
      )}

      {intents !== null && !current && (
        <div className="wf-entrance glass-panel rounded-2xl border border-dashed border-slate-700 p-10 text-center space-y-4">
          <div className="w-12 h-12 rounded-2xl bg-cyan-500/10 border border-cyan-500/25 flex items-center justify-center mx-auto">
            <Workflow className="w-6 h-6 text-cyan-400" />
          </div>
          <div>
            <div className="text-base text-slate-100 font-semibold font-['Outfit',sans-serif]">No intents in pipeline yet</div>
            <p className="text-xs text-slate-400 max-w-md mx-auto mt-1">
              Run the demo to send “{demoIntent.text}” through translation, ML path computation, and live lab deployment,
              or author a custom intent in the Composer.
            </p>
          </div>
          <div className="flex justify-center gap-2.5">
            <button className={btn.primary} disabled={!!demo} onClick={runDemo}>
              <Sparkles className="w-3.5 h-3.5" />{demo || 'Run demo intent'}
            </button>
            {onOpenIntents && <button className={btn.secondary} onClick={onOpenIntents}>Open Intent Translation</button>}
          </div>
        </div>
      )}

      {current && (
        <div className="space-y-5">
          {/* Active Intent Hero Summary */}
          <div className="wf-entrance glass-card rounded-2xl p-4 flex flex-col md:flex-row md:items-center justify-between gap-4">
            <div className="space-y-1.5 min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-sm font-bold text-slate-100 font-['Outfit',sans-serif] truncate">
                  {current.name || current.id}
                </span>
                <StatusBadge status={current.status} />
                {current.priority && <PriorityBadge level={current.priority} />}
                <span className="text-[10.5px] font-mono text-slate-500 bg-slate-950/70 px-2 py-0.5 rounded border border-slate-800">
                  {current.id}
                </span>
              </div>
              <div className="flex items-start gap-2 text-xs text-slate-300">
                <Quote className="w-3.5 h-3.5 text-cyan-400 shrink-0 mt-0.5" />
                <span className="italic text-slate-300">{current.text}</span>
              </div>
            </div>
            <div className="flex items-center gap-3 shrink-0 text-[11px] font-mono text-slate-400">
              <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-slate-950/70 border border-slate-800">
                <Clock className="w-3 h-3 text-slate-500" />
                Updated {formatTime(current.updated_at)}
              </span>
            </div>
          </div>

          <WorkflowView key={current.id} intent={current} onUpdated={() => load()} />
        </div>
      )}
    </div>
  );
}
