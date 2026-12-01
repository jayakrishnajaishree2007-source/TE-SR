import React, { useEffect, useState } from 'react';
import { useLabTopology } from '../data/labTopology';
import NetworkTopology from '../components/NetworkTopology';
import LinkDetailDrawer from '../components/LinkDetailDrawer';
import { 
  Server, 
  Layers, 
  Activity, 
  Compass, 
  ShieldCheck, 
  RefreshCw, 
  Zap,
  Info
} from 'lucide-react';

export default function Topology({ nodes = [], links = [], isRerouted = false, onToggleReroute }) {
  const [selectedNode, setSelectedNode] = useState(null);
  const [selectedLink, setSelectedLink] = useState(null);

  const topo = useLabTopology();
  const [dataplane, setDataplane] = useState(null);
  const [nDeployed, setNDeployed] = useState(0);
  useEffect(() => {
    let alive = true;
    const load = async () => {
      try {
        const r = await fetch('/api/workflow/deployments');
        if (!r.ok || !alive) return;
        const d = await r.json();
        setDataplane(d.dataplane || null);
        setNDeployed((d.deployments || []).length);
      } catch (e) { /* backend unreachable */ }
    };
    load();
    const id = setInterval(load, 10000);
    return () => { alive = false; clearInterval(id); };
  }, []);
  const isisRouters = topo.nodes.filter(n => !['external', 'ixp'].includes(n.group));
  const isisLinks = topo.links.filter(l => l.isis !== false);
  const sids = isisRouters.map(n => n.sid).filter(Boolean).sort((a, b) => a - b);
  const caps = [...new Set(isisLinks.map(l => l.capacity || `${l.capacity_mbps}M`))];
  const congestedLinks = links.filter(l => (l.predicted_congestion_level || l.congestion_level) === 'HIGH').length;
  const srMode = dataplane?.mode === 'sr-mpls' ? 'SR-MPLS' : 'POLICY ROUTING';

  return (
    <div className="space-y-6 max-w-7xl mx-auto font-sans pb-12">
      
      {/* HEADER */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-800/80 pb-5">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="px-2 py-0.5 rounded text-[11px] font-bold bg-cyan-500/10 text-cyan-400 border border-cyan-500/20">
              TOPOLOGY CONSOLE
            </span>
            <span className="flex items-center gap-1.5 text-[11px] text-emerald-400 bg-emerald-500/10 px-2 py-0.5 rounded border border-emerald-500/20 font-medium">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-ping"></span>
              IS-IS Mesh Active
            </span>
          </div>
          <h1 className="text-2xl font-bold text-slate-100 font-['Outfit',sans-serif] tracking-tight">
            Network Topology &amp; Segment Routing Overlay
          </h1>
          <p className="text-slate-400 text-xs mt-0.5">
            Interactive link-state visualization, telemetry status, and autonomous SR-TE path enforcement.
          </p>
        </div>

        {/* CONTROLS */}
        <div className="flex items-center gap-3">
          {onToggleReroute && (
            <button
              onClick={onToggleReroute}
              className={`px-3.5 py-1.5 rounded-xl text-xs font-semibold flex items-center gap-1.5 transition border ${
                isRerouted 
                  ? 'bg-emerald-600/20 text-emerald-300 border-emerald-500/40 hover:bg-emerald-600/30' 
                  : 'bg-indigo-600 hover:bg-indigo-500 text-white border-transparent'
              }`}
            >
              <Zap className="w-3.5 h-3.5" />
              {isRerouted ? 'SR Policy Active (Rerouted)' : 'Trigger SR Policy'}
            </button>
          )}
        </div>
      </div>

      {/* TOPOLOGY METRIC RIBBON */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        <div className="p-4 rounded-xl bg-slate-900/60 border border-slate-800 backdrop-blur-sm">
          <span className="text-xs text-slate-400">{topo.isIsp ? 'ISP routers (IS-IS L2)' : 'Backbone Routers'}</span>
          <div className="mt-1 text-2xl font-bold text-slate-100 font-mono">{isisRouters.length} Nodes</div>
          <span className="text-[10px] text-emerald-400 font-medium">
            Area 49.0001 (Level-2){topo.isIsp ? ` · +${topo.nodes.length - isisRouters.length - 1} external AS · IXP` : ''}
          </span>
        </div>

        <div className="p-4 rounded-xl bg-slate-900/60 border border-slate-800 backdrop-blur-sm">
          <span className="text-xs text-slate-400">IS-IS Links</span>
          <div className="mt-1 text-2xl font-bold text-slate-100 font-mono">{isisLinks.length} Links</div>
          <span className="text-[10px] text-slate-400 font-medium">
            {topo.isIsp ? `${caps.join(' / ')} · ${topo.links.length - isisLinks.length} eBGP/IXP · shaped 1/100` : 'Enterprise links (1G / 100M / 50M)'}
          </span>
        </div>

        <div className="p-4 rounded-xl bg-slate-900/60 border border-slate-800 backdrop-blur-sm">
          <span className="text-xs text-slate-400">Congestion Status</span>
          <div className={`mt-1 text-2xl font-bold font-mono ${congestedLinks > 0 ? 'text-rose-400' : 'text-emerald-400'}`}>
            {congestedLinks > 0 ? `${congestedLinks} Hotspots` : 'Optimal (0 High)'}
          </div>
          <span className="text-[10px] text-slate-400 font-medium">Auto-protection enabled</span>
        </div>

        <div className="p-4 rounded-xl bg-slate-900/60 border border-slate-800 backdrop-blur-sm">
          <span className="text-xs text-slate-400">Intent Dataplane</span>
          <div className="mt-1 text-2xl font-bold text-indigo-300 font-mono">{srMode}</div>
          <span className="text-[10px] text-indigo-400 font-medium">
            {sids.length ? `Node SIDs ${sids[0]}–${sids[sids.length - 1]}` : 'no SIDs'} · {nDeployed} intent polic{nDeployed === 1 ? 'y' : 'ies'} live
          </span>
        </div>
      </div>

      {/* TOPOLOGY CANVAS CONTAINER */}
      <div className="rounded-2xl bg-slate-900/60 border border-slate-800 p-4 relative overflow-hidden backdrop-blur-sm shadow-xl">
        <div className="flex items-center justify-between pb-3 border-b border-slate-800/80 mb-2">
          <div className="flex items-center gap-2 text-xs text-slate-300 font-medium">
            <Server className="w-4 h-4 text-cyan-400" />
            <span>Interactive Node &amp; Link Canvas</span>
          </div>
          <span className="text-[11px] text-slate-500 font-sans flex items-center gap-1">
            <Info className="w-3.5 h-3.5" />
            Click any router or link to inspect live telemetry
          </span>
        </div>

        <div className="relative min-h-[480px]">
          <NetworkTopology
            nodes={nodes}
            links={links}
            isRerouted={isRerouted}
            onToggleReroute={onToggleReroute}
            selectedNode={selectedNode}
            setSelectedNode={setSelectedNode}
            selectedLink={selectedLink}
            setSelectedLink={setSelectedLink}
          />
        </div>
      </div>

      {/* LINK DETAIL DRAWER */}
      {selectedLink && (
        <LinkDetailDrawer
          link={selectedLink}
          onClose={() => setSelectedLink(null)}
        />
      )}

    </div>
  );
}
