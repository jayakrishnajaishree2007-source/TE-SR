import React, { useEffect, useRef, useState } from 'react';
import gsap from 'gsap';
import { useLabTopology } from '../data/labTopology';
import NetworkTopology from '../components/NetworkTopology';
import {
  Server,
  Layers,
  Activity,
  ShieldCheck,
  Zap,
  Network,
} from 'lucide-react';

export default function Topology({ nodes = [], links = [], isRerouted = false, onToggleReroute }) {
  const topo = useLabTopology();
  const [dataplane, setDataplane] = useState(null);
  const [nDeployed, setNDeployed] = useState(0);
  const [isisHealth, setIsisHealth] = useState({ up: null, down: 0 });
  const containerRef = useRef(null);

  useEffect(() => {
    let alive = true;
    const load = async () => {
      try {
        const [depRes, isisRes] = await Promise.all([
          fetch('/api/workflow/deployments').then(r => (r.ok ? r.json() : null)).catch(() => null),
          fetch('/api/isis/topology').then(r => (r.ok ? r.json() : null)).catch(() => null),
        ]);
        if (!alive) return;
        if (depRes) {
          setDataplane(depRes.dataplane || null);
          setNDeployed((depRes.deployments || []).length);
        }
        if (isisRes?.links) {
          const up = isisRes.links.filter(l => l.state === 'UP').length;
          const down = isisRes.links.filter(l => l.state === 'DOWN').length;
          setIsisHealth({ up, down });
        }
      } catch (e) { /* backend unreachable */ }
    };
    load();
    const id = setInterval(load, 10000);
    return () => { alive = false; clearInterval(id); };
  }, []);

  useEffect(() => {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const ctx = gsap.context(() => {
      gsap.from('.topo-stagger', {
        y: 14,
        opacity: 0,
        duration: 0.45,
        stagger: 0.08,
        ease: 'power3.out',
        clearProps: 'transform,opacity',
      });
    }, containerRef);
    return () => ctx.revert();
  }, []);

  const isisRouters = topo.nodes.filter(n => !['external', 'ixp'].includes(n.group));
  const isisLinks = topo.links.filter(l => l.isis !== false);
  const sids = isisRouters.map(n => n.sid).filter(Boolean).sort((a, b) => a - b);
  const caps = [...new Set(isisLinks.map(l => l.capacity || `${l.capacity_mbps}M`))];
  const congestedLinks = links.filter(l => (l.predicted_congestion_level || l.congestion_level) === 'HIGH').length;
  const srMode = dataplane?.mode === 'sr-mpls' ? 'SR-MPLS' : 'POLICY ROUTING';

  return (
    <div ref={containerRef} className="space-y-6 max-w-7xl mx-auto font-sans pb-12">

      {/* HEADER */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-800/80 pb-5">
        <div>
          <div className="flex items-center gap-2 mb-1.5">
            <span className="px-2.5 py-0.5 rounded-md text-[10.5px] font-bold tracking-wider bg-cyan-500/10 text-cyan-300 border border-cyan-500/25">
              TOPOLOGY CONSOLE
            </span>
            <span className="flex items-center gap-1.5 text-[11px] text-emerald-300 bg-emerald-500/10 px-2.5 py-0.5 rounded-md border border-emerald-500/25 font-medium">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-ping" />
              IS-IS Mesh Active
            </span>
            {isisHealth.down > 0 && (
              <span className="flex items-center gap-1 text-[11px] text-rose-300 bg-rose-500/10 px-2.5 py-0.5 rounded-md border border-rose-500/30 font-medium">
                {isisHealth.down} Link{isisHealth.down > 1 ? 's' : ''} Down
              </span>
            )}
          </div>
          <h1 className="text-2xl font-bold text-slate-100 font-['Outfit',sans-serif] tracking-tight">
            Network Topology &amp; Segment Routing Overlay
          </h1>
          <p className="text-slate-400 text-xs mt-0.5">
            Interactive link-state visualization, live telemetry status, and autonomous SR-TE path enforcement.
          </p>
        </div>

        <div className="flex items-center gap-3">
          {onToggleReroute && (
            <button
              onClick={onToggleReroute}
              className={`px-4 py-2 rounded-xl text-xs font-semibold flex items-center gap-1.5 transition-all duration-300 border shadow-lg ${
                isRerouted
                  ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40 hover:bg-emerald-500/25 glow-emerald'
                  : 'bg-indigo-600 hover:bg-indigo-500 text-white border-indigo-400/30 hover:-translate-y-0.5'
              }`}
            >
              <Zap className="w-3.5 h-3.5" />
              {isRerouted ? 'SR Policy Active (Rerouted)' : 'Trigger SR Policy'}
            </button>
          )}
        </div>
      </div>

      {/* TOPOLOGY METRIC RIBBON */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="topo-stagger glass-card p-4 rounded-2xl relative overflow-hidden">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-medium text-slate-400">
              {topo.isIsp ? 'ISP Routers (IS-IS L2)' : 'Backbone Routers'}
            </span>
            <div className="p-1.5 rounded-lg bg-cyan-500/10 border border-cyan-500/20 text-cyan-400">
              <Server className="w-3.5 h-3.5" />
            </div>
          </div>
          <div className="mt-2 text-2xl font-bold text-slate-100 font-mono">{isisRouters.length} Nodes</div>
          <span className="text-[10.5px] text-emerald-400 font-medium block mt-1">
            Area 49.0001 (Level-2){topo.isIsp ? ` · +${topo.nodes.length - isisRouters.length - 1} ext AS · IXP` : ''}
          </span>
        </div>

        <div className="topo-stagger glass-card p-4 rounded-2xl relative overflow-hidden">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-medium text-slate-400">IS-IS Links</span>
            <div className="p-1.5 rounded-lg bg-indigo-500/10 border border-indigo-500/20 text-indigo-400">
              <Network className="w-3.5 h-3.5" />
            </div>
          </div>
          <div className="mt-2 text-2xl font-bold text-slate-100 font-mono">
            {isisHealth.up !== null ? `${isisHealth.up}/${isisLinks.length}` : `${isisLinks.length} Links`}
          </div>
          <span className="text-[10.5px] text-slate-400 font-medium block mt-1 truncate">
            {topo.isIsp ? `${caps.join(' / ')} · ${topo.links.length - isisLinks.length} eBGP/IXP` : 'Enterprise links (1G / 100M / 50M)'}
          </span>
        </div>

        <div className="topo-stagger glass-card p-4 rounded-2xl relative overflow-hidden">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-medium text-slate-400">Congestion Status</span>
            <div className={`p-1.5 rounded-lg border ${
              congestedLinks > 0
                ? 'bg-rose-500/10 border-rose-500/25 text-rose-400'
                : 'bg-emerald-500/10 border-emerald-500/20 text-emerald-400'
            }`}>
              <Activity className="w-3.5 h-3.5" />
            </div>
          </div>
          <div className={`mt-2 text-2xl font-bold font-mono ${congestedLinks > 0 ? 'text-rose-400' : 'text-emerald-400'}`}>
            {congestedLinks > 0 ? `${congestedLinks} Hotspots` : 'Optimal (0 High)'}
          </div>
          <span className="text-[10.5px] text-slate-400 font-medium block mt-1">ML auto-protection enabled</span>
        </div>

        <div className="topo-stagger glass-card p-4 rounded-2xl relative overflow-hidden">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-medium text-slate-400">Intent Dataplane</span>
            <div className="p-1.5 rounded-lg bg-purple-500/10 border border-purple-500/20 text-purple-400">
              <Layers className="w-3.5 h-3.5" />
            </div>
          </div>
          <div className="mt-2 text-2xl font-bold text-indigo-300 font-mono">{srMode}</div>
          <span className="text-[10.5px] text-indigo-400 font-medium block mt-1">
            {sids.length ? `Node SIDs ${sids[0]}–${sids[sids.length - 1]}` : 'No SIDs'} · {nDeployed} polic{nDeployed === 1 ? 'y' : 'ies'} live
          </span>
        </div>
      </div>

      {/* UNIFIED TOPOLOGY CANVAS */}
      <div className="topo-stagger">
        <NetworkTopology
          nodes={nodes}
          links={links}
          isRerouted={isRerouted}
          onToggleReroute={onToggleReroute}
        />
      </div>

    </div>
  );
}
