import React, { useState, useMemo } from 'react';
import { useLiveTelemetry } from '../context/LiveTelemetryContext';
import { Activity, Search, Gauge, Clock, ShieldCheck, Database } from 'lucide-react';
import { PageHeader, Panel, MetricCard, StatusPill } from '../components/ui/NocUI';

const FEATURE_CLASSIFICATION = [
  { name: 'traffic_demand_mbps', type: 'MEASURED', source: 'Control Rate Target', desc: 'Requested bandwidth demand in Mbps' },
  { name: 'throughput_mbps', type: 'MEASURED', source: 'Interface Receive Counter', desc: 'Sampled receive rate on interface' },
  { name: 'bandwidth_mbps', type: 'STATIC', source: 'Physical Link Capacity', desc: 'Configured physical interface bandwidth' },
  { name: 'link_utilization_pct', type: 'DERIVED', source: 'Calculated Load Ratio', desc: 'Current interface load percentage' },
  { name: 'packet_rate_pps', type: 'DERIVED', source: 'Packet Rate Estimator', desc: 'Instantaneous packets per second throughput' },
  { name: 'active_flow_count', type: 'IMPUTED', source: 'Flow Table Estimator', desc: 'Estimated concurrent active L4 flows' },
  { name: 'flow_duration_sec', type: 'IMPUTED', source: 'Flow Lifetime Counter', desc: 'Time elapsed since traffic flow initiation' },
  { name: 'average_packet_size_bytes', type: 'DERIVED', source: 'TCP MTU Frame Size', desc: 'Average packet payload size in bytes' },
  { name: 'latency_ms', type: 'MEASURED', source: 'Probing Latency', desc: 'Direct forward path delay in milliseconds' },
  { name: 'rtt_ms', type: 'MEASURED', source: 'TCP Round Trip Time', desc: 'Measured bidirectional transport round-trip delay' },
  { name: 'jitter_ms', type: 'MEASURED', source: 'RTT Standard Deviation', desc: 'Packet arrival time variance along path' },
  { name: 'packet_loss_pct', type: 'MEASURED', source: 'Dropped Packet Ratio', desc: 'Percentage of dropped packets observed on link' },
  { name: 'tx_errors', type: 'MEASURED', source: 'Error Counter', desc: 'Transmit error frame count' },
  { name: 'rx_errors', type: 'MEASURED', source: 'Error Counter', desc: 'Receive error frame count' },
  { name: 'queue_length_packets', type: 'MEASURED', source: 'Egress Buffer Counter', desc: 'Current queue buffer occupancy in packets' },
  { name: 'queue_size_bytes', type: 'DERIVED', source: 'Queue Memory Size', desc: 'Instantaneous queue memory consumption' },
  { name: 'queue_utilization_pct', type: 'DERIVED', source: 'Buffer Saturation Ratio', desc: 'Buffer occupancy relative to max buffer capacity' },
  { name: 'traffic_growth_rate_pct', type: 'DERIVED', source: 'Rate of Change Vector', desc: 'Instantaneous demand acceleration percentage' },
  { name: 'flow_burstiness_ratio', type: 'DERIVED', source: 'Peak-to-Average Ratio', desc: 'Traffic burstiness metric' },
  { name: 'sla_headroom_pct', type: 'DERIVED', source: 'SLA Buffer Calculation', desc: 'Remaining latency headroom before SLA breach' },
];

export default function Telemetry() {
  const telemetry = useLiveTelemetry();
  const [searchTerm, setSearchTerm] = useState('');
  const [typeFilter, setTypeFilter] = useState('ALL');

  const features = telemetry?.features || {};
  const isLive = telemetry?.isLive;

  const currentThroughput = features.throughput_mbps ?? (isLive ? telemetry?.rateMbps : 0) ?? 0;
  const currentUtil = features.link_utilization_pct ?? 0;
  const currentRtt = features.rtt_ms ?? 0;
  const currentLoss = features.packet_loss_pct ?? 0;

  const filteredFeatures = useMemo(() => {
    return FEATURE_CLASSIFICATION.filter(f => {
      const matchesSearch =
        f.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
        f.desc.toLowerCase().includes(searchTerm.toLowerCase());
      const matchesType = typeFilter === 'ALL' || f.type === typeFilter;
      return matchesSearch && matchesType;
    });
  }, [searchTerm, typeFilter]);

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-12">
      <PageHeader
        category="LIVE TELEMETRY"
        title="Live Link Telemetry & Feature Schema"
        subtitle="Directly measured interface counters and derived/estimated metrics sampled at 1.5s intervals."
        status={
          <StatusPill
            status={isLive ? 'STREAMING ACTIVE' : 'STANDBY (NO ACTIVE FLOW)'}
            variant={isLive ? 'success' : 'neutral'}
          />
        }
      />

      {/* TOP 4 TELEMETRY CARDS */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          label="Throughput (Measured)"
          value={Number(currentThroughput).toFixed(1)}
          unit="Mbps"
          subtext={isLive ? `Demand: ${(features.traffic_demand_mbps ?? 0).toFixed(1)} Mbps` : 'Awaiting active flow'}
          icon={Gauge}
          status={isLive ? 'info' : 'neutral'}
        />

        <MetricCard
          label="Link Utilization (Derived)"
          value={Number(currentUtil).toFixed(1)}
          unit="%"
          subtext={`Capacity: ${features.bandwidth_mbps ?? 1000} Mbps`}
          icon={Activity}
          status={currentUtil > 80 ? 'danger' : currentUtil > 60 ? 'warning' : 'success'}
        />

        <MetricCard
          label="RTT Latency (Measured)"
          value={isLive ? Number(currentRtt).toFixed(2) : '—'}
          unit={isLive ? 'ms' : ''}
          subtext="Bidirectional transport RTT"
          icon={Clock}
          status="info"
        />

        <MetricCard
          label="Packet Loss (Measured)"
          value={isLive ? Number(currentLoss).toFixed(2) : '—'}
          unit={isLive ? '%' : ''}
          subtext={`TX/RX Errors: ${(features.tx_errors ?? 0) + (features.rx_errors ?? 0)}`}
          icon={ShieldCheck}
          status={currentLoss > 0.5 ? 'danger' : 'success'}
        />
      </div>

      {/* FEATURE SCHEMA TABLE */}
      <Panel
        title="20-Feature Telemetry Matrix"
        subtitle="Distinguishes directly measured counters from derived, static, and imputed values"
        icon={Database}
        noPadding
        actions={
          <div className="flex items-center gap-2">
            <div className="relative">
              <Search className="w-3.5 h-3.5 absolute left-2.5 top-2 text-slate-500" />
              <input
                type="text"
                placeholder="Search metrics..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="bg-slate-950 border border-slate-800 rounded-md pl-8 pr-3 py-1 text-xs text-slate-200 placeholder-slate-500 focus:outline-none focus:border-sky-500"
              />
            </div>

            <select
              value={typeFilter}
              onChange={(e) => setTypeFilter(e.target.value)}
              className="bg-slate-950 border border-slate-800 rounded-md px-2.5 py-1 text-xs text-slate-200 focus:outline-none focus:border-sky-500 font-mono"
            >
              <option value="ALL">All Types</option>
              <option value="MEASURED">Measured</option>
              <option value="DERIVED">Derived</option>
              <option value="STATIC">Static</option>
              <option value="IMPUTED">Imputed</option>
            </select>
          </div>
        }
      >
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 bg-slate-950/60 text-slate-400 font-mono text-[11px]">
                <th className="py-2.5 px-4 font-medium">Metric Name</th>
                <th className="py-2.5 px-4 font-medium">Live Value</th>
                <th className="py-2.5 px-4 font-medium">Origin</th>
                <th className="py-2.5 px-4 font-medium">Source</th>
                <th className="py-2.5 px-4 font-medium">Description</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70 text-xs">
              {filteredFeatures.map((f, idx) => {
                const rawVal = features[f.name];
                const displayVal = rawVal !== undefined && rawVal !== null
                  ? (typeof rawVal === 'number' ? rawVal.toFixed(2) : String(rawVal))
                  : '—';

                const originVariant =
                  f.type === 'MEASURED' ? 'success' :
                  f.type === 'DERIVED' ? 'info' :
                  f.type === 'IMPUTED' ? 'warning' : 'neutral';

                return (
                  <tr key={idx} className="hover:bg-slate-800/30">
                    <td className="py-2.5 px-4 font-mono text-sky-300 font-medium">{f.name}</td>
                    <td className="py-2.5 px-4 font-mono font-semibold text-slate-100 tabular-nums">{displayVal}</td>
                    <td className="py-2.5 px-4">
                      <StatusPill status={f.type} variant={originVariant} />
                    </td>
                    <td className="py-2.5 px-4 text-slate-400 text-[11px]">{f.source}</td>
                    <td className="py-2.5 px-4 text-slate-500 text-[11px]">{f.desc}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Panel>
    </div>
  );
}
