import React, { useEffect, useRef, useState } from 'react';
import { Send, Wand2, MessageSquareText, Eye } from 'lucide-react';
import { intentApi } from '../../services/intentApi';
import { Panel, Spinner, ErrorNote, EmptyState, btn, inputCls } from './ui';
import { AnalysisCard } from './AnalysisViews';
import { useLabTopology } from '../../data/labTopology';

const ENTERPRISE_EXAMPLES = [
  'Route voice traffic from R1 to R7 with latency under 20 ms and jitter below 5 ms.',
  'Send nightly backups from R2 to R10 with at least 500 Mbps, avoiding R4. Also stream video from R1 to R9 with low jitter.',
  'Critical financial transactions R1 -> R7: packet loss no more than 0.1% and keep link utilization below 70%.',
  'Video conferencing between R3 and R10 via R8, latency within 30ms, minimise latency but load balance.',
  'Move 2 Gbps of replication traffic from R1 to R7.',
  'Low latency from R1 to R15 with latency above 50 ms and below 10 ms.',
];

const ISP_EXAMPLES = [
  'Route traffic from North subscribers to the CDN avoiding long-haul links.',
  'Send south subscribers 2 to transit-a with low latency avoiding P5.',
  'Video from central subscribers to the CDN via BR2 with latency under 20 ms.',
  'Backups from north subscribers 2 to south subscribers 2 with at least 50 Mbps, avoiding P3.',
  'Route central subscribers to CUST-A with packet loss no more than 0.1%.',
];

export default function IntentComposer({ onSubmitted }) {
  const topo = useLabTopology();
  const EXAMPLES = topo.isIsp ? ISP_EXAMPLES : ENTERPRISE_EXAMPLES;
  const [text, setText] = useState('');
  const [name, setName] = useState('');
  const [preview, setPreview] = useState(null);
  const [previewing, setPreviewing] = useState(false);
  const [previewError, setPreviewError] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState(null);
  const [lastResult, setLastResult] = useState(null);
  const abortRef = useRef(null);

  // Live preview: parse (without saving) shortly after the operator stops typing.
  useEffect(() => {
    const trimmed = text.trim();
    if (trimmed.length < 4) {
      setPreview(null);
      setPreviewError(null);
      return undefined;
    }
    const timer = setTimeout(async () => {
      abortRef.current?.abort();
      const ctrl = new AbortController();
      abortRef.current = ctrl;
      setPreviewing(true);
      try {
        const res = await intentApi.parse(trimmed, ctrl.signal);
        setPreview(res);
        setPreviewError(null);
      } catch (err) {
        if (err.name !== 'AbortError') setPreviewError(err.message);
      } finally {
        if (abortRef.current === ctrl) setPreviewing(false);
      }
    }, 600);
    return () => clearTimeout(timer);
  }, [text]);

  const submit = async (e) => {
    e?.preventDefault();
    if (!text.trim() || submitting) return;
    setSubmitting(true);
    setSubmitError(null);
    try {
      const res = await intentApi.submit(text.trim(), name.trim());
      setLastResult(res);
      setText('');
      setName('');
      setPreview(null);
      onSubmitted?.(res);
    } catch (err) {
      setSubmitError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  const onKeyDown = (e) => {
    if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) submit(e);
  };

  return (
    <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
      <Panel title="Natural-language intent" icon={MessageSquareText} className="xl:col-span-5">
        <form onSubmit={submit} className="space-y-3">
          <textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={onKeyDown}
            rows={6}
            maxLength={4000}
            placeholder={'Describe one or more flows, e.g.\n"Route voice from R1 to R7 with latency under 20 ms."\nPut separate requests on new lines or sentences.'}
            className={`${inputCls} resize-y leading-relaxed`}
          />
          <div className="flex gap-2">
            <input value={name} onChange={(e) => setName(e.target.value)} maxLength={120}
                   placeholder="Optional name" className={inputCls} />
            <button type="submit" disabled={!text.trim() || submitting} className={btn.primary}>
              {submitting ? <Spinner label="" /> : <Send className="w-3.5 h-3.5" />}
              Submit
            </button>
          </div>
          <div className="flex items-center justify-between text-[10px] text-slate-500">
            <span>Ctrl/⌘ + Enter to submit · {text.length}/4000</span>
            {preview && <span>{preview.request_count} request(s) detected</span>}
          </div>
          <ErrorNote error={submitError} />
          {lastResult && !submitError && (
            <div className="text-[11px] p-2.5 rounded-xl bg-emerald-950/30 border border-emerald-800/50 text-emerald-200">
              Saved {lastResult.request_count} intent(s) with a policy each:{' '}
              {lastResult.intents.map(i => `${i.name} (${i.status.replace('_', ' ').toLowerCase()})`).join('; ')}.
            </div>
          )}
        </form>
        <div className="mt-4">
          <p className="text-[10px] uppercase tracking-wider text-slate-500 font-semibold mb-1.5 flex items-center gap-1"><Wand2 className="w-3 h-3" />Examples</p>
          <div className="flex flex-col gap-1.5">
            {EXAMPLES.map((ex) => (
              <button key={ex} type="button" onClick={() => setText(ex)}
                      className="text-left text-[11px] text-slate-300 p-2 rounded-lg bg-slate-950/50 border border-slate-800 hover:border-indigo-500/40 hover:bg-indigo-950/20 transition line-clamp-2">
                {ex}
              </button>
            ))}
          </div>
        </div>
      </Panel>

      <Panel title="Parsing preview" icon={Eye} className="xl:col-span-7"
             actions={previewing ? <Spinner label="Parsing…" /> : <span className="text-[10px] text-slate-500">not saved until you submit</span>}>
        <ErrorNote error={previewError} />
        {!preview && !previewError && (
          <EmptyState icon={Eye} title="Start typing an intent">
            The parser extracts routers, application, objectives and constraints, then validates them against the topology.
          </EmptyState>
        )}
        {preview && (
          <div className={`space-y-3 max-h-[30rem] overflow-y-auto pr-1 transition-opacity ${previewing ? 'opacity-60' : ''}`}>
            {preview.requests.map((a, i) => <AnalysisCard key={i} analysis={a} index={i} total={preview.request_count} />)}
          </div>
        )}
      </Panel>
    </div>
  );
}
