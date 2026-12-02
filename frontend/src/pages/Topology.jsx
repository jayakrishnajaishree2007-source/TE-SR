import React, { useState } from 'react';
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
import { PageHeader, Badge } from '../components/ui';

export default function Topology({ nodes = [], links = [], isRerouted = false, onToggleReroute }) {
  const [selectedNode, setSelectedNode] = useState(null);
  const [selectedLink, setSelectedLink] = useState(null);

  const totalNodes = nodes.length || 6;
  const totalLinks = links.length || 10;
  const congestedLinks = links.filter(l => (l.predicted_congestion_level || l.congestion_level) === 'HIGH').length;

  return (
    <div className="space-y-6 pb-12">
      
      <PageHeader
        eyebrow="Topology console"
        badges={<Badge tone="success" dot pulse>IS-IS mesh active</Badge>}
        title="Network topology & SR overlay"
        description="Interactive link-state map with live link status and the SR-TE path currently enforced."
        actions={onToggleReroute && (
          <button onClick={onToggleReroute} className={isRerouted ? 'btn-secondary text-emerald-300' : 'btn-primary'}>
            <Zap className="w-3.5 h-3.5" />
            {isRerouted ? 'SR policy active (rerouted)' : 'Trigger SR policy'}
          </button>
        )}
      />

      {/* TOPOLOGY METRIC RIBBON */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        <div className="p-4 card">
          <span className="text-xs text-slate-400">Backbone Routers</span>
          <div className="mt-1 text-2xl font-bold text-slate-100 font-mono">{totalNodes} Nodes</div>
          <span className="text-2xs text-emerald-400 font-medium">Area 49.0001 (Level-2)</span>
        </div>

        <div className="p-4 card">
          <span className="text-xs text-slate-400">Core Links</span>
          <div className="mt-1 text-2xl font-bold text-slate-100 font-mono">{totalLinks} Interfaces</div>
          <span className="text-2xs text-slate-400 font-medium">10 Gbps Backbone Capacity</span>
        </div>

        <div className="p-4 card">
          <span className="text-xs text-slate-400">Congestion Status</span>
          <div className={`mt-1 text-2xl font-bold font-mono ${congestedLinks > 0 ? 'text-rose-400' : 'text-emerald-400'}`}>
            {congestedLinks > 0 ? `${congestedLinks} Hotspots` : 'Optimal (0 High)'}
          </div>
          <span className="text-2xs text-slate-400 font-medium">Auto-protection enabled</span>
        </div>

        <div className="p-4 card">
          <span className="text-xs text-slate-400">SR Steering Mode</span>
          <div className="mt-1 text-2xl font-bold text-indigo-300 font-mono">
            {isRerouted ? 'EXPLICIT SR' : 'SHORTEST SPF'}
          </div>
          <span className="text-2xs text-indigo-400 font-medium">Prefix SIDs 16001–16006</span>
        </div>
      </div>

      {/* TOPOLOGY CANVAS CONTAINER */}
      <div className="card p-4 relative overflow-hidden shadow-xl">
        <div className="flex items-center justify-between pb-3 border-b border-slate-800/80 mb-2">
          <div className="flex items-center gap-2 text-xs text-slate-300 font-medium">
            <Server className="w-4 h-4 text-cyan-400" />
            <span>Interactive Node &amp; Link Canvas</span>
          </div>
          <span className="text-xs text-slate-500 font-sans flex items-center gap-1">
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
