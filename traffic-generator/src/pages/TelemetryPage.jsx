import React, { useState } from 'react';
import { 
  Activity, 
  Gauge, 
  Radio, 
  Cpu, 
  Layers, 
  TrendingUp, 
  ShieldCheck, 
  AlertTriangle, 
  CheckCircle2, 
  Search, 
  Database, 
  Sparkles,
  Zap,
  Server,
  Filter
} from 'lucide-react';

export default function TelemetryPage({ telemetryState }) {
  const [searchFilter, setSearchFilter] = useState('');
  const [selectedCategory, setSelectedCategory] = useState('ALL');

  const isLive = telemetryState?.isLive && !!telemetryState?.features;
  const features = telemetryState?.features || {};

  // Mock baseline features if not actively streaming so user can explore schema
  const displayFeatures = isLive ? features : {
    traffic_demand_mbps: 100.0,
    throughput_mbps: 98.4,
    bandwidth_mbps: 2000.0,
    link_utilization_pct: 5.2,
    packet_rate_pps: 8250.0,
    active_flow_count: 14.0,
    flow_duration_sec: 15.0,
    average_packet_size_bytes: 1492.0,
    latency_ms: 10.2,
    rtt_ms: 20.4,
    jitter_ms: 0.8,
    packet_loss_pct: 0.0,
    tx_errors: 0.0,
    rx_errors: 0.0,
    dropped_packets: 0.0,
    queue_length_packets: 12.0,
    queue_size_bytes: 17904.0,
    queue_utilization_pct: 1.5,
    queue_delay_ms: 0.2,
    traffic_growth_rate_pct: 0.0
  };

  const categories = [
    {
      id: 'volume',
      name: 'Traffic Volume & Rate',
      icon: Zap,
      color: 'text-amber-400',
      border: 'border-amber-500/30',
      bg: 'from-amber-950/20',
      keys: ['traffic_demand_mbps', 'throughput_mbps', 'bandwidth_mbps', 'packet_rate_pps', 'average_packet_size_bytes']
    },
    {
      id: 'delay',
      name: 'Delay, Loss & QoS',
      icon: Activity,
      color: 'text-cyan-400',
      border: 'border-cyan-500/30',
      bg: 'from-cyan-950/20',
      keys: ['latency_ms', 'rtt_ms', 'jitter_ms', 'packet_loss_pct', 'traffic_growth_rate_pct']
    },
    {
      id: 'buffer',
      name: 'Buffer & Queue Saturation',
      icon: Layers,
      color: 'text-purple-400',
      border: 'border-purple-500/30',
      bg: 'from-purple-950/20',
      keys: ['queue_length_packets', 'queue_size_bytes', 'queue_utilization_pct', 'queue_delay_ms', 'dropped_packets']
    },
    {
      id: 'interface',
      name: 'Interface Health & Dynamics',
      icon: Server,
      color: 'text-emerald-400',
      border: 'border-emerald-500/30',
      bg: 'from-emerald-950/20',
      keys: ['link_utilization_pct', 'active_flow_count', 'flow_duration_sec', 'tx_errors', 'rx_errors']
    }
  ];

  const getMetricFormat = (key, val) => {
    const num = typeof val === 'number' ? val : 0;
    if (key.includes('pct')) return { value: `${num.toFixed(1)}%`, pct: Math.min(100, num) };
    if (key.includes('mbps')) return { value: `${num.toFixed(1)} Mbps`, pct: Math.min(100, (num / 2000) * 100) };
    if (key.includes('ms')) return { value: `${num.toFixed(2)} ms`, pct: Math.min(100, (num / 50) * 100) };
    if (key.includes('pps')) return { value: `${num.toLocaleString(undefined, { maximumFractionDigits: 0 })} pps`, pct: Math.min(100, (num / 100000) * 100) };
    if (key.includes('bytes')) return { value: `${num.toLocaleString(undefined, { maximumFractionDigits: 0 })} B`, pct: Math.min(100, (num / 1000000) * 100) };
    return { value: `${num.toFixed(0)}`, pct: Math.min(100, num * 5) };
  };

  const filteredCategories = categories.map(cat => ({
    ...cat,
    keys: cat.keys.filter(k => {
      const matchCategory = selectedCategory === 'ALL' || selectedCategory === cat.id;
      const matchSearch = k.toLowerCase().includes(searchFilter.toLowerCase());
      return matchCategory && matchSearch;
    })
  })).filter(cat => cat.keys.length > 0);

  return (
    <div className="space-y-6 font-mono text-xs text-slate-100 pb-12">
      
      {/* Top Banner */}
      <div className="relative rounded-3xl border border-cyan-500/30 bg-gradient-to-r from-[#0b1222] via-[#090d18] to-[#050811] p-6 shadow-2xl overflow-hidden">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 relative z-10">
          <div>
            <div className="flex items-center space-x-2 text-cyan-400 text-xs font-bold uppercase tracking-widest mb-1">
              <Activity className="w-4 h-4" />
              <span>Containerlab Link-State Telemetry Matrix</span>
            </div>
            <h1 className="text-2xl font-black text-slate-100 tracking-tight font-['Outfit',sans-serif]">
              Real Network Telemetry Stream
            </h1>
            <p className="text-slate-400 text-xs font-sans mt-0.5">
              Live streaming 20 high-resolution interface features sampled across active FRRouting / Containerlab router nodes.
            </p>
          </div>

          <div className="flex items-center space-x-3">
            <span className={`px-3.5 py-1.5 rounded-xl border text-xs font-bold flex items-center space-x-2 ${
              isLive 
                ? 'bg-emerald-950/80 text-emerald-300 border-emerald-500/50 shadow-lg shadow-emerald-950/30 animate-pulse' 
                : 'bg-slate-900/80 text-slate-400 border-slate-800'
            }`}>
              <span className={`w-2 h-2 rounded-full ${isLive ? 'bg-emerald-400 animate-ping' : 'bg-slate-500'}`} />
              <span>{isLive ? 'LIVE SAMPLING (2s INTERVAL)' : 'STANDBY (BASELINE DISPLAY)'}</span>
            </span>
          </div>
        </div>
      </div>

      {/* Filter and Search Toolbar */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-slate-900/60 p-4 rounded-2xl border border-slate-800">
        
        {/* Category Pills */}
        <div className="flex flex-wrap items-center gap-1.5">
          {['ALL', 'volume', 'delay', 'buffer', 'interface'].map(catId => (
            <button
              key={catId}
              onClick={() => setSelectedCategory(catId)}
              className={`px-3 py-1.5 rounded-xl text-xs font-bold transition-all ${
                selectedCategory === catId
                  ? 'bg-cyan-500 text-slate-950 shadow-md shadow-cyan-500/30'
                  : 'bg-slate-800/80 text-slate-400 hover:text-slate-200'
              }`}
            >
              {catId === 'ALL' ? 'ALL 20 FEATURES' : catId.toUpperCase()}
            </button>
          ))}
        </div>

        {/* Search Bar */}
        <div className="relative min-w-[220px]">
          <Search className="w-3.5 h-3.5 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={searchFilter}
            onChange={(e) => setSearchFilter(e.target.value)}
            placeholder="Search metric name..."
            className="w-full pl-9 pr-3 py-1.5 bg-slate-950 rounded-xl border border-slate-800 text-slate-200 text-xs focus:outline-none focus:border-cyan-500 font-mono"
          />
        </div>

      </div>

      {/* Categorized Telemetry Metric Grid */}
      <div className="space-y-6">
        {filteredCategories.map(cat => {
          const Icon = cat.icon;
          return (
            <div key={cat.id} className="rounded-3xl border border-slate-800 bg-slate-900/50 backdrop-blur p-6 shadow-xl space-y-4">
              
              {/* Category Header */}
              <div className="flex items-center space-x-2.5 pb-3 border-b border-slate-800/80">
                <div className={`p-2 rounded-xl bg-slate-950 border ${cat.border} ${cat.color}`}>
                  <Icon className="w-4 h-4" />
                </div>
                <div>
                  <h2 className="text-sm font-bold text-slate-100 uppercase tracking-wider font-['Outfit',sans-serif]">
                    {cat.name}
                  </h2>
                  <div className="text-[10px] text-slate-500 font-sans">
                    {cat.keys.length} Monitored Features
                  </div>
                </div>
              </div>

              {/* Metric Cards Grid */}
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 gap-3.5">
                {cat.keys.map(key => {
                  const val = displayFeatures[key] || 0;
                  const format = getMetricFormat(key, val);

                  return (
                    <div 
                      key={key} 
                      className="bg-slate-950/90 rounded-2xl p-4 border border-slate-800/80 hover:border-cyan-500/40 transition-all space-y-2 flex flex-col justify-between"
                    >
                      <div>
                        <div className="text-[10px] text-slate-400 font-mono font-medium truncate mb-1" title={key}>
                          {key}
                        </div>
                        <div className="text-lg font-black text-slate-100 font-mono tracking-tight">
                          {format.value}
                        </div>
                      </div>

                      <div className="space-y-1 pt-1">
                        <div className="w-full bg-slate-900 rounded-full h-1.5 overflow-hidden">
                          <div 
                            className={`h-full rounded-full transition-all duration-300 ${
                              format.pct > 75 
                                ? 'bg-rose-400' 
                                : format.pct > 40 
                                ? 'bg-amber-400' 
                                : 'bg-cyan-400'
                            }`} 
                            style={{ width: `${Math.max(5, format.pct)}%` }} 
                          />
                        </div>
                        <div className="flex justify-between text-[8.5px] text-slate-500 font-mono">
                          <span>0</span>
                          <span>{key.includes('pct') ? '100%' : 'Max Cap'}</span>
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>

            </div>
          );
        })}
      </div>

    </div>
  );
}
