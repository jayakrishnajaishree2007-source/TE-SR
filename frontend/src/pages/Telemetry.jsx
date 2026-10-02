import React, { useState, useMemo } from 'react';
import { useLiveTelemetry } from '../context/LiveTelemetryContext';
import { 
  Activity, 
  Database, 
  TrendingUp, 
  Search, 
  Sliders, 
  Clock, 
  Radio, 
  Gauge, 
  ShieldCheck, 
  CheckCircle2,
  Zap,
  RefreshCw,
  SlidersHorizontal
} from 'lucide-react';

const FEATURE_CLASSIFICATION = [
  { name: 'traffic_demand_mbps', type: 'MEASURED', source: 'Control Rate Target', desc: 'Requested bandwidth demand in Mbps' },
  { name: 'throughput_mbps', type: 'MEASURED', source: 'Interface Receive Counter', desc: 'Sampled receive rate on interface' },
  { name: 'bandwidth_mbps', type: 'STATIC', source: 'Physical Link Capacity', desc: 'Fixed physical interface bandwidth (1000 Mbps)' },
  { name: 'link_utilization_pct', type: 'DERIVED', source: 'Calculated Load Ratio', desc: 'Current interface load percentage' },
  { name: 'packet_rate_pps', type: 'DERIVED', source: 'Packet Rate Estimator', desc: 'Instantaneous packets per second throughput' },
  { name: 'active_flow_count', type: 'IMPUTED', source: 'Flow Table Estimator', desc: 'Estimated concurrent active L4 flows' },
  { name: 'flow_duration_sec', type: 'IMPUTED', source: 'Flow Lifetime Counter', desc: 'Time elapsed since traffic flow initiation' },
  { name: 'average_packet_size_bytes', type: 'DERIVED', source: 'TCP MTU Frame Size', desc: 'Average packet payload size in bytes' },
  { name: 'latency_ms', type: 'MEASURED', source: 'Probing Latency', desc: 'Direct forward path delay in milliseconds' },
  { name: 'rtt_ms', type: 'MEASURED', source: 'TCP Round Trip Time', desc: 'Measured bidirectional transport round-trip delay' },
  { name: 'jitter_ms', type: 'MEASURED', source: 'RTT Standard Deviation', desc: 'Packet arrival time variance along path' },
  { name: 'packet_loss_pct', type: 'MEASURED', source: 'Dropped Packet Ratio', desc: 'Percentage of dropped packets observed on link' },
  { name: 'tx_errors', type: 'MEASURED', source: 'Error Counter', desc: 'Hardware/software transmit error frame count' },
  { name: 'rx_errors', type: 'MEASURED', source: 'Error Counter', desc: 'Hardware/software receive error frame count' },
  { name: 'queue_length_packets', type: 'MEASURED', source: 'Egress Buffer Counter', desc: 'Current queue buffer occupancy in packets' },
  { name: 'queue_size_bytes', type: 'DERIVED', source: 'Queue Memory Size', desc: 'Instantaneous queue memory consumption' },
  { name: 'queue_utilization_pct', type: 'DERIVED', source: 'Buffer Saturation Ratio', desc: 'Buffer occupancy relative to max buffer capacity' },
  { name: 'traffic_growth_rate_pct', type: 'DERIVED', source: 'Rate of Change Vector', desc: 'Instantaneous demand acceleration percentage' },
  { name: 'flow_burstiness_ratio', type: 'DERIVED', source: 'Peak-to-Average Ratio', desc: 'Traffic burstiness metric' },
  { name: 'sla_headroom_pct', type: 'DERIVED', source: 'SLA Buffer Calculation', desc: 'Remaining latency headroom before SLA breach' }
];

export default function Telemetry() {
  const telemetry = useLiveTelemetry();
  const [searchTerm, setSearchTerm] = useState('');
  const [typeFilter, setTypeFilter] = useState('ALL');

  const features = telemetry?.features || {};
  const isLive = telemetry?.isLive;

  const currentDemand = features.traffic_demand_mbps || (isLive ? telemetry?.rateMbps : 0) || 0;
  const currentUtil = features.link_utilization_pct || 0;
  const currentRtt = features.rtt_ms || 1.2;
  const currentLoss = features.packet_loss_pct || 0.0;

  const filteredFeatures = useMemo(() => {
    return FEATURE_CLASSIFICATION.filter(f => {
      const matchesSearch = f.name.toLowerCase().includes(searchTerm.toLowerCase()) || 
                            f.desc.toLowerCase().includes(searchTerm.toLowerCase());
      const matchesType = typeFilter === 'ALL' || f.type === typeFilter;
      return matchesSearch && matchesType;
    });
  }, [searchTerm, typeFilter]);

  return (
    <div className="space-y-6 max-w-7xl mx-auto font-sans pb-12">
      
      {/* HEADER */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-800/80 pb-5">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="px-2 py-0.5 rounded text-[11px] font-bold bg-cyan-500/10 text-cyan-400 border border-cyan-500/20">
              TELEMETRY ENGINE
            </span>
            <span className="flex items-center gap-1.5 text-[11px] text-emerald-400 bg-emerald-500/10 px-2 py-0.5 rounded border border-emerald-500/20 font-medium">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-ping"></span>
              Streaming (1 Hz Polling)
            </span>
          </div>
          <h1 className="text-2xl font-bold text-slate-100 font-['Outfit',sans-serif] tracking-tight">
            Live Link Telemetry &amp; Feature Schema
          </h1>
          <p className="text-slate-400 text-xs mt-0.5">
            20-feature real-time telemetry matrix sampled and ingested for XGBoost ML prediction.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <div className="text-right">
            <span className="text-[10px] text-slate-400 block font-mono">Sampling Window</span>
            <span className="text-lg font-black text-cyan-400 font-mono">1,000 ms</span>
          </div>
        </div>
      </div>

      {/* TOP 4 LIVE TELEMETRY CARDS */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        <div className="p-4 rounded-xl bg-slate-900/60 border border-slate-800 backdrop-blur-sm">
          <span className="text-xs text-slate-400">Demand Rate</span>
          <div className="mt-1 text-2xl font-bold text-cyan-300 font-mono">{currentDemand.toFixed(1)} Mbps</div>
          <span className="text-[10px] text-slate-500">Live target rate</span>
        </div>

        <div className="p-4 rounded-xl bg-slate-900/60 border border-slate-800 backdrop-blur-sm">
          <span className="text-xs text-slate-400">Link Utilization</span>
          <div className="mt-1 text-2xl font-bold text-slate-100 font-mono">{currentUtil.toFixed(1)}%</div>
          <span className="text-[10px] text-emerald-400 font-medium">Capacity: 1,000 Mbps</span>
        </div>

        <div className="p-4 rounded-xl bg-slate-900/60 border border-slate-800 backdrop-blur-sm">
          <span className="text-xs text-slate-400">RTT Latency</span>
          <div className="mt-1 text-2xl font-bold text-indigo-300 font-mono">{currentRtt.toFixed(2)} ms</div>
          <span className="text-[10px] text-slate-500">ICMP / TCP Probing</span>
        </div>

        <div className="p-4 rounded-xl bg-slate-900/60 border border-slate-800 backdrop-blur-sm">
          <span className="text-xs text-slate-400">Packet Loss</span>
          <div className="mt-1 text-2xl font-bold text-emerald-400 font-mono">{currentLoss.toFixed(2)}%</div>
          <span className="text-[10px] text-emerald-400 font-medium">Zero Drop Performance</span>
        </div>
      </div>

      {/* FEATURE SCHEMA & SEARCH */}
      <div className="rounded-2xl bg-slate-900/60 border border-slate-800 p-5 space-y-4 shadow-xl">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-800 pb-4">
          <div>
            <h3 className="text-sm font-bold text-slate-200 font-['Outfit',sans-serif]">
              20-Feature Model Telemetry Schema
            </h3>
            <p className="text-xs text-slate-400 mt-0.5">
              Live values streaming to the ML inference engine.
            </p>
          </div>

          {/* FILTER AND SEARCH CONTROLS */}
          <div className="flex items-center gap-2">
            <div className="relative">
              <Search className="w-3.5 h-3.5 absolute left-3 top-2.5 text-slate-500" />
              <input
                type="text"
                placeholder="Search features..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="bg-slate-950 border border-slate-800 rounded-lg pl-8 pr-3 py-1.5 text-xs text-slate-200 placeholder-slate-500 focus:outline-none focus:border-cyan-500 font-sans"
              />
            </div>

            <select
              value={typeFilter}
              onChange={(e) => setTypeFilter(e.target.value)}
              className="bg-slate-950 border border-slate-800 rounded-lg px-2.5 py-1.5 text-xs text-slate-200 focus:outline-none focus:border-cyan-500 font-mono"
            >
              <option value="ALL">All Types</option>
              <option value="MEASURED">Measured</option>
              <option value="DERIVED">Derived</option>
              <option value="STATIC">Static</option>
              <option value="IMPUTED">Imputed</option>
            </select>
          </div>
        </div>

        {/* TELEMETRY TABLE */}
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 text-slate-400">
                <th className="pb-3 font-medium">Feature Name</th>
                <th className="pb-3 font-medium font-mono">Live Value</th>
                <th className="pb-3 font-medium">Type</th>
                <th className="pb-3 font-medium">Telemetry Source</th>
                <th className="pb-3 font-medium">Description</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60 font-mono text-xs">
              {filteredFeatures.map((f, idx) => {
                const rawVal = features[f.name];
                const displayVal = rawVal !== undefined 
                  ? (typeof rawVal === 'number' ? rawVal.toFixed(2) : String(rawVal))
                  : '—';

                return (
                  <tr key={idx} className="hover:bg-slate-800/30 transition">
                    <td className="py-3 text-cyan-300 font-semibold">{f.name}</td>
                    <td className="py-3 font-bold text-slate-100">{displayVal}</td>
                    <td className="py-3">
                      <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                        f.type === 'MEASURED' ? 'bg-cyan-500/10 text-cyan-400 border border-cyan-500/20' :
                        f.type === 'DERIVED' ? 'bg-indigo-500/10 text-indigo-400 border border-indigo-500/20' :
                        f.type === 'STATIC' ? 'bg-slate-800 text-slate-400' :
                        'bg-amber-500/10 text-amber-400 border border-amber-500/20'
                      }`}>
                        {f.type}
                      </span>
                    </td>
                    <td className="py-3 font-sans text-slate-400 text-[11px]">{f.source}</td>
                    <td className="py-3 font-sans text-slate-500 text-[11px]">{f.desc}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

    </div>
  );
}
