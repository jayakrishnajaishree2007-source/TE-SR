import React, { useEffect, useState } from 'react';
import { useLabTopology } from '../data/labTopology';
import NetworkTopology from '../components/NetworkTopology';
import { Server, Layers, Activity, Zap, Network } from 'lucide-react';
import { PageHeader, MetricCard, StatusPill } from '../components/ui/NocUI';

export default function Topology({ nodes = [], links = [], isRerouted = false, onToggleReroute }) {
  const topo = useLabTopology();
  const [dataplane, setDataplane] = useState(null);
  const [nDeployed, setNDeployed] = useState(0);
  const [isisHealth, setIsisHealth] = useState({ up: null, down: 0 });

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
      } catch (e) {
        // backend unreachable
      }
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
    <div className="space-y-6 max-w-7xl mx-auto pb-12">
      <PageHeader
        category="NETWORK TOPOLOGY"
        title="Network Topology & Segment Routing Overlay"
        subtitle="Configured router connections, live IS-IS link status, and selected traffic paths."
        status={
          <div className="flex items-center gap-2">
            <StatusPill status="IS-IS MESH ACTIVE" variant="success" />
            {isisHealth.down > 0 && (
              <StatusPill status={`${isisHealth.down} LINK${isisHealth.down > 1 ? 'S' : ''} DOWN`} variant="danger" />
            )}
          </div>
        }
        actions={
          onToggleReroute && (
            <button
              onClick={onToggleReroute}
              className={`px-3.5 py-1.5 rounded-md text-xs font-medium flex items-center gap-1.5 transition border ${
                isRerouted
                  ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40 hover:bg-emerald-500/25'
                  : 'bg-sky-600 hover:bg-sky-500 text-white border-sky-500'
              }`}
            >
              <Zap className="w-3.5 h-3.5" />
              {isRerouted ? 'SR Policy Active (Rerouted)' : 'Apply SR Policy'}
            </button>
          )
        }
      />

      {/* TOPOLOGY METRICS */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          label={topo.isIsp ? 'ISP Routers (IS-IS L2)' : 'Backbone Routers'}
          value={isisRouters.length}
          unit="Nodes"
          subtext={`Area 49.0001 (Level-2)${topo.isIsp ? ` · +${topo.nodes.length - isisRouters.length - 1} ext AS` : ''}`}
          icon={Server}
          status="info"
        />

        <MetricCard
          label="IS-IS Links"
          value={isisHealth.up !== null ? `${isisHealth.up}/${isisLinks.length}` : isisLinks.length}
          unit={isisHealth.up !== null ? 'UP' : 'Links'}
          subtext={topo.isIsp ? `${caps.join(' / ')}` : 'Enterprise links (1G / 100M / 50M)'}
          icon={Network}
          status={isisHealth.down > 0 ? 'warning' : 'success'}
        />

        <MetricCard
          label="Congestion Hotspots"
          value={congestedLinks}
          unit={congestedLinks === 1 ? 'Link' : 'Links'}
          subtext={congestedLinks > 0 ? 'High congestion detected' : 'Normal operating state'}
          icon={Activity}
          status={congestedLinks > 0 ? 'danger' : 'success'}
        />

        <MetricCard
          label="Dataplane Mode"
          value={srMode}
          subtext={`${sids.length ? `Node SIDs ${sids[0]}–${sids[sids.length - 1]}` : 'No SIDs'} · ${nDeployed} polic${nDeployed === 1 ? 'y' : 'ies'} active`}
          icon={Layers}
          status="info"
        />
      </div>

      {/* TOPOLOGY CANVAS */}
      <NetworkTopology
        nodes={nodes}
        links={links}
        isRerouted={isRerouted}
        onToggleReroute={onToggleReroute}
      />
    </div>
  );
}
