import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Copy, Download, RefreshCw, Check, FileJson } from 'lucide-react';
import { intentApi } from '../../services/intentApi';
import { Spinner, ErrorNote, btn, formatTime, Pill } from './ui';

const escapeHtml = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

function highlight(json) {
  return escapeHtml(json).replace(
    /("(?:\\u[a-fA-F0-9]{4}|\\[^u]|[^\\"])*"(\s*:)?|\b(?:true|false|null)\b|-?\d+(?:\.\d*)?(?:[eE][+-]?\d+)?)/g,
    (m) => {
      let cls = 'text-amber-200';
      if (m.startsWith('"')) cls = m.trimEnd().endsWith(':') ? 'text-sky-300' : 'text-emerald-300';
      else if (m === 'true' || m === 'false') cls = 'text-fuchsia-300';
      else if (m === 'null') cls = 'text-slate-500';
      return `<span class="${cls}">${m}</span>`;
    }
  );
}

export default function PolicyViewer({ intent, onChanged }) {
  const [versions, setVersions] = useState([]);
  const [version, setVersion] = useState(null);
  const [doc, setDoc] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [copied, setCopied] = useState(false);
  const [regenerating, setRegenerating] = useState(false);

  const loadVersions = useCallback(async () => {
    try {
      const v = await intentApi.policyVersions(intent.id);
      setVersions(v.versions);
    } catch (err) {
      setError(err.message);
    }
  }, [intent.id]);

  useEffect(() => {
    setVersion(null);
    loadVersions();
  }, [intent.id, intent.policy_version, loadVersions]);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      setLoading(true);
      try {
        const d = await intentApi.policy(intent.id, version || undefined);
        if (!cancelled) { setDoc(d); setError(null); }
      } catch (err) {
        if (!cancelled) setError(err.message);
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => { cancelled = true; };
  }, [intent.id, intent.policy_version, version]);

  const json = useMemo(() => (doc ? JSON.stringify(doc, null, 2) : ''), [doc]);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(json);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      setError('Copy to clipboard is not available in this browser.');
    }
  };

  const regenerate = async () => {
    setRegenerating(true);
    try {
      await intentApi.regeneratePolicy(intent.id);
      onChanged?.();
    } catch (err) {
      setError(err.message);
    } finally {
      setRegenerating(false);
    }
  };

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2 justify-between">
        <div className="flex items-center gap-2 flex-wrap">
          <FileJson className="w-4 h-4 text-cyan-400" />
          <span className="font-mono text-xs text-slate-200">{intent.policy_id}</span>
          {doc && <Pill className={doc.enforceable ? 'text-emerald-300 border-emerald-500/30 bg-emerald-500/10' : 'text-rose-300 border-rose-500/30 bg-rose-500/10'}>{doc.state}</Pill>}
          <select value={version || ''} onChange={(e) => setVersion(e.target.value ? Number(e.target.value) : null)}
                  className="bg-slate-950/70 border border-slate-700/80 rounded-lg px-2 py-1 text-[11px] text-slate-200">
            <option value="">Latest (v{intent.policy_version})</option>
            {versions.map(v => (
              <option key={v.version} value={v.version}>v{v.version} · {formatTime(v.created_at)} · {v.deployment_status !== 'NOT_DEPLOYED' ? v.deployment_status : v.path_computation_status}</option>
            ))}
          </select>
        </div>
        <div className="flex items-center gap-1.5">
          <button className={btn.secondary} onClick={copy} disabled={!doc}>{copied ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}{copied ? 'Copied' : 'Copy'}</button>
          <a className={btn.secondary} href={doc ? intentApi.exportUrl(doc.policy_id, doc.version) : undefined} download><Download className="w-3.5 h-3.5" />Export</a>
          <button className={btn.secondary} onClick={regenerate} disabled={regenerating} title="Re-run parsing and validation and create a new version if anything changed">
            {regenerating ? <Spinner label="" /> : <RefreshCw className="w-3.5 h-3.5" />}Regenerate
          </button>
        </div>
      </div>
      <ErrorNote error={error} />
      {loading && !doc ? <Spinner label="Loading policy…" /> : doc && (
        <pre className="text-[11px] leading-relaxed font-mono bg-slate-950/80 border border-slate-800 rounded-xl p-3 overflow-auto max-h-[28rem]"
             dangerouslySetInnerHTML={{ __html: highlight(json) }} />
      )}
      {versions.length > 1 && (
        <div className="text-[10px] text-slate-500">
          {versions.length} versions. A new version is created whenever the policy content changes (edit, review, path computation or deployment attempt).
        </div>
      )}
    </div>
  );
}
