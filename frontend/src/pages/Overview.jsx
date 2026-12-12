import React, { useState, useEffect, useCallback } from 'react';
import {
  Activity,
  ShieldCheck,
  AlertTriangle,
  RefreshCw,
  Cpu,
  Layers,
  Network,
  Compass,
  Server,
} from 'lucide-react';
import { useLiveTelemetry } from '../context/LiveTelemetryContext';
import { useLabTopology } from '../data/labTopology';
import { PageHeader, Panel, MetricCard, CongestionBadge, StatusPill } from '../components/ui/NocUI';

export default function Overview() {
  const telemetry = useLiveTelemetry();
  const topo = useLabTopology();
  const [isisLinks, setIsisLinks] = useState([]);
  const [isisNodes, setIsisNodes] = useState([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState('links');

  const fetchData = useCallback(async () => {
    try {
      const isisRes = await fetch('/api/isis/topology')
        .then(r => (r.ok ? r.json() : null))
        .catch(() => null);
      if (isisRes) {
        setIsisLinks(Array.isArray(isisRes.links) ? isisRes.links : []);
        setIsisNodes(Array.isArray(isisRes.nodes) ? isisRes.nodes : []);
      }
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchData, 5000);
    return () => clearInterval(interval);
  }, [fetchData]);

  const configuredRouters = topo.nodes.filter(n => !['external', 'ixp'].includes(n.group));
  const totalRouters = isisNodes.length || configuredRouters.length;
  const upRouters = isisNodes.length
    ? isisNodes.filter(n => n.status !== 'DOWN').length
    : totalRouters;

  const totalLinks = isisLinks.length || topo.links.length;
  const upLinks = isisLinks.length
    ? isisLinks.filter(l => l.state === 'UP').length
    : totalLinks;
  const downLinks = isisLinks.filter(l => l.state === 'DOWN').length;

  const isLive = telemetry?.isLive;
  const prediction = telemetry?.prediction || 'LOW';
  const currentUtil = telemetry?.features?.link_utilization_pct ?? 0;
  const currentThroughput = telemetry?.features?.throughput_mbps ?? telemetry?.rateMbps ?? 0;
  const currentRtt = telemetry?.features?.rtt_ms ?? 0;
  const currentLoss = telemetry?.features?.packet_loss_pct ?? 0;

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-12">
      <PageHeader
        category="NETWORK OVERVIEW"
        title="Network Operations Overview"
        subtitle="Router availability, IS-IS link state, active traffic demand, and ML congestion classification."
        status={
          <StatusPill
            status={isLive ? 'LIVE TELEMETRY ACTIVE' : 'STANDBY'}
            variant={isLive ? 'success' : 'neutral'}
          />
        }
        actions={
          <button
            onClick={() => { setLoading(true); fetchData(); }}
            className="flex items-center gap-1.5 px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-medium rounded-md border border-slate-700 transition"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        }
      />

      {/* KPI METRICS */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          label="Router Availability"
          value={`${upRouters}/${totalRouters}`}
          unit="UP"
          subtext="IS-IS Area 49.0001 (Level-2)"
          icon={Server}
          status={upRouters === totalRouters ? 'success' : 'warning'}
        />

        <MetricCard
          label="Link Status"
          value={`${upLinks}/${totalLinks}`}
          unit="UP"
          subtext={downLinks > 0 ? `${downLinks} link(s) down` : 'All configured links operational'}
          icon={Network}
          status={downLinks > 0 ? 'danger' : 'success'}
        />

        <MetricCard
          label="Active Traffic"
          value={isLive ? Number(currentThroughput).toFixed(1) : '0.0'}
          unit="Mbps"
          subtext={isLive ? `${telemetry.source} → ${telemetry.destination} (${currentUtil.toFixed(1)}% util)` : 'No active iPerf3 flow'}
          icon={Activity}
          status={isLive ? 'info' : 'neutral'}
        />

        <div className="rounded-lg bg-slate-900/90 border border-slate-800 p-4 flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-medium text-slate-400 uppercase tracking-wider">
              Network Conditions
            </span>
            <div className="p-1.5 rounded border bg-slate-800 border-slate-700 text-slate-300">
              {prediction === 'HIGH' ? <AlertTriangle className="w-3.5 h-3.5 text-rose-400" /> : <ShieldCheck className="w-3.5 h-3.5 text-emerald-400" />}
            </div>
          </div>
          <div className="mt-2">
            {isLive ? (
              <CongestionBadge level={prediction} />
            ) : (
              <StatusPill status="NORMAL (STANDBY)" variant="neutral" />
            )}
          </div>
          <p className="text-[11px] text-slate-500 mt-1">
            {isLive ? `RTT: ${currentRtt.toFixed(2)} ms · Loss: ${currentLoss.toFixed(2)}%` : 'Awaiting active traffic telemetry'}
          </p>
        </div>
      </div>

      {/* SECTION TABS */}
      <div className="flex border-b border-slate-800 gap-2">
        {[
          { id: 'links', label: 'Link Status', icon: Network },
          { id: 'routing', label: 'Segment Routing & IS-IS', icon: Compass },
          { id: 'model', label: 'Active ML Model', icon: Cpu },
        ].map(tab => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={`flex items-center gap-2 px-4 py-2.5 text-xs font-medium border-b-2 transition ${
              activeTab === tab.id
                ? 'border-sky-500 text-sky-400 bg-sky-500/5'
                : 'border-transparent text-slate-400 hover:text-slate-200'
            }`}
          >
            <tab.icon className="w-3.5 h-3.5" />
            {tab.label}
          </button>
        ))}
      </div>

      {activeTab === 'links' && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <Panel
            title="Configured Link Status"
            subtitle={`${totalLinks} managed links`}
            icon={Network}
            className="lg:col-span-2"
            noPadding
          >
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-800 bg-slate-950/60 text-slate-400 font-mono text-[11px]">
                    <th className="py-2.5 px-4 font-medium">Link</th>
                    <th className="py-2.5 px-4 font-medium">Endpoints</th>
                    <th className="py-2.5 px-4 font-medium">Capacity</th>
                    <th className="py-2.5 px-4 font-medium">IS-IS Metric</th>
                    <th className="py-2.5 px-4 font-medium">State</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {(isisLinks.length > 0 ? isisLinks : topo.links).slice(0, 12).map((l, idx) => {
                    const state = l.state || 'UP';
                    return (
                      <tr key={l.id || idx} className="hover:bg-slate-800/30">
                        <td className="py-2.5 px-4 font-mono font-medium text-slate-200">{l.id || `L${idx + 1}`}</td>
                        <td className="py-2.5 px-4 font-mono text-slate-300">
                          {l.source} ↔ {l.target}
                        </td>
                        <td className="py-2.5 px-4 font-mono text-slate-300">
                          {l.capacity || (l.capacity_mbps ? `${l.capacity_mbps} Mbps` : '1000 Mbps')}
                        </td>
                        <td className="py-2.5 px-4 font-mono text-slate-400">
                          {l.metric ?? l.cost ?? 10}
                        </td>
                        <td className="py-2.5 px-4">
                          <StatusPill
                            status={state}
                            variant={state === 'UP' ? 'success' : state === 'DEGRADED' ? 'warning' : 'danger'}
                          />
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </Panel>

          <Panel title="Active Flow & Path Summary" icon={Layers}>
            <div className="space-y-3 text-xs">
              <div className="p-3 rounded-md bg-slate-950 border border-slate-800 space-y-1.5">
                <div className="flex items-center justify-between">
                  <span className="text-slate-400">Selected Path</span>
                  <span className="font-mono text-sky-400">{isLive ? 'ACTIVE' : 'DEFAULT'}</span>
                </div>
                <div className="font-mono text-slate-200">
                  {(telemetry?.path && telemetry.path.length > 0)
                    ? telemetry.path.join(' → ')
                    : 'No active flow selected'}
                </div>
              </div>

              <div className="p-3 rounded-md bg-slate-950 border border-slate-800 space-y-1.5">
                <div className="flex items-center justify-between">
                  <span className="text-slate-400">IS-IS Metric Weight</span>
                  <span className="font-mono text-slate-300">Level-2 SPF</span>
                </div>
                <p className="text-slate-400 text-[11px]">
                  Link costs and Segment Routing SIDs are synchronized with FRRouting IS-IS.
                </p>
              </div>
            </div>
          </Panel>
        </div>
      )}

      {activeTab === 'routing' && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <Panel title="IS-IS Topology & Adjacency" icon={Compass}>
            <p className="text-xs text-slate-400 mb-3">
              Level-2 IS-IS area 49.0001 across {totalRouters} configured routing nodes.
            </p>
            <div className="grid grid-cols-3 gap-2 text-center text-xs">
              <div className="p-2.5 rounded-md bg-slate-950 border border-slate-800">
                <span className="text-slate-500 block text-[10px]">Routers</span>
                <span className="font-semibold text-slate-200 font-mono text-base">{totalRouters}</span>
              </div>
              <div className="p-2.5 rounded-md bg-slate-950 border border-slate-800">
                <span className="text-slate-500 block text-[10px]">Links UP</span>
                <span className="font-semibold text-emerald-400 font-mono text-base">{upLinks}</span>
              </div>
              <div className="p-2.5 rounded-md bg-slate-950 border border-slate-800">
                <span className="text-slate-500 block text-[10px]">Links Down</span>
                <span className="font-semibold text-slate-300 font-mono text-base">{downLinks}</span>
              </div>
            </div>
          </Panel>

          <Panel title="Segment Routing (SR-MPLS)" icon={Layers}>
            <p className="text-xs text-slate-400 mb-3">
              Source-routed traffic engineering using Segment Identifiers (SIDs) without per-flow core state.
            </p>
            <div className="grid grid-cols-2 gap-2 text-center text-xs">
              <div className="p-2.5 rounded-md bg-slate-950 border border-slate-800">
                <span className="text-slate-500 block text-[10px]">Configured Node SIDs</span>
                <span className="font-semibold text-slate-200 font-mono text-base">
                  {configuredRouters.length}
                </span>
              </div>
              <div className="p-2.5 rounded-md bg-slate-950 border border-slate-800">
                <span className="text-slate-500 block text-[10px]">Control Plane</span>
                <span className="font-semibold text-sky-400 font-mono text-base">SR-MPLS</span>
              </div>
            </div>
          </Panel>
        </div>
      )}

      {activeTab === 'model' && (
        <Panel
          title="Active ML Model: Hybrid XGBoost + MLP"
          subtitle="Evaluated alongside Random Forest, XGBoost, and Multilayer Perceptron (MLP)"
          icon={Cpu}
          actions={<StatusPill status="SERVING" variant="success" />}
        >
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
            <div className="p-3 rounded-md bg-slate-950 border border-slate-800">
              <span className="text-slate-500 text-[11px] block">Active Ensemble</span>
              <span className="text-sm font-semibold text-slate-100 font-mono">Hybrid XGBoost + MLP</span>
            </div>
            <div className="p-3 rounded-md bg-slate-950 border border-slate-800">
              <span className="text-slate-500 text-[11px] block">Input Features</span>
              <span className="text-sm font-semibold text-sky-400 font-mono">20 Telemetry Metrics</span>
            </div>
            <div className="p-3 rounded-md bg-slate-950 border border-slate-800">
              <span className="text-slate-500 text-[11px] block">Output Classes</span>
              <span className="text-sm font-semibold text-slate-100 font-mono">LOW / MEDIUM / HIGH</span>
            </div>
            <div className="p-3 rounded-md bg-slate-950 border border-slate-800">
              <span className="text-slate-500 text-[11px] block">Current Classification</span>
              <div className="mt-1">
                {isLive ? <CongestionBadge level={prediction} /> : <StatusPill status="STANDBY" variant="neutral" />}
              </div>
            </div>
          </div>
        </Panel>
      )}
    </div>
  );
}
