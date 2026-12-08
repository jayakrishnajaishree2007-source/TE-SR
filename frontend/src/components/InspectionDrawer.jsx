import React from 'react';
import { 
  Server, 
  Network, 
  X, 
  Activity, 
  Cpu, 
  ShieldAlert, 
  CheckCircle2, 
  Radio, 
  ArrowRight, 
  Layers, 
  Zap, 
  Gauge
} from 'lucide-react';
import { useLabTopology } from '../data/labTopology';

const ROUTER_DETAILS = {
  R1: { label: 'R1 (Edge Src)', role: 'Ingress Edge', loopback: '10.0.0.1', sid: '16001', cpu: 12.4, ram: 28.1, interfaces: [{ name: 'eth1', neighbor: 'R2', ip: '10.1.2.1/24', speed: '1000 Mbps' }] },
  R2: { label: 'R2 (Core)', role: 'Core Backbone', loopback: '10.0.0.2', sid: '16002', cpu: 18.9, ram: 42.5, interfaces: [{ name: 'eth1', neighbor: 'R1', ip: '10.1.2.2/24', speed: '1000 Mbps' }, { name: 'eth2', neighbor: 'R3', ip: '10.2.3.2/24', speed: '1000 Mbps' }, { name: 'eth3', neighbor: 'R4', ip: '10.2.4.2/24', speed: '1000 Mbps' }, { name: 'eth4', neighbor: 'R8', ip: '10.2.8.2/24', speed: '1000 Mbps' }] },
  R3: { label: 'R3 (Core)', role: 'Core Backbone', loopback: '10.0.0.3', sid: '16003', cpu: 14.1, ram: 31.0, interfaces: [{ name: 'eth1', neighbor: 'R2', ip: '10.2.3.3/24', speed: '1000 Mbps' }, { name: 'eth2', neighbor: 'R6', ip: '10.3.6.3/24', speed: '1000 Mbps' }, { name: 'eth3', neighbor: 'R4', ip: '10.3.4.3/24', speed: '1000 Mbps' }] },
  R4: { label: 'R4 (Core)', role: 'Core Backbone', loopback: '10.0.0.4', sid: '16004', cpu: 15.6, ram: 34.8, interfaces: [{ name: 'eth1', neighbor: 'R2', ip: '10.2.4.4/24', speed: '1000 Mbps' }, { name: 'eth2', neighbor: 'R5', ip: '10.4.5.4/24', speed: '1000 Mbps' }, { name: 'eth3', neighbor: 'R3', ip: '10.3.4.4/24', speed: '1000 Mbps' }] },
  R5: { label: 'R5 (Core)', role: 'Core Backbone', loopback: '10.0.0.5', sid: '16005', cpu: 16.2, ram: 36.4, interfaces: [{ name: 'eth1', neighbor: 'R4', ip: '10.4.5.5/24', speed: '1000 Mbps' }, { name: 'eth2', neighbor: 'R7', ip: '10.5.7.5/24', speed: '1000 Mbps' }, { name: 'eth3', neighbor: 'R6', ip: '10.5.6.5/24', speed: '1000 Mbps' }] },
  R6: { label: 'R6 (Core)', role: 'Core Backbone', loopback: '10.0.0.6', sid: '16006', cpu: 17.5, ram: 38.2, interfaces: [{ name: 'eth1', neighbor: 'R3', ip: '10.3.6.6/24', speed: '1000 Mbps' }, { name: 'eth2', neighbor: 'R7', ip: '10.6.7.6/24', speed: '1000 Mbps' }, { name: 'eth3', neighbor: 'R5', ip: '10.5.6.6/24', speed: '1000 Mbps' }] },
  R7: { label: 'R7 (Edge Dst)', role: 'Egress Edge', loopback: '10.0.0.7', sid: '16007', cpu: 19.1, ram: 44.0, interfaces: [{ name: 'eth1', neighbor: 'R6', ip: '10.6.7.7/24', speed: '1000 Mbps' }, { name: 'eth2', neighbor: 'R5', ip: '10.5.7.7/24', speed: '1000 Mbps' }, { name: 'eth3', neighbor: 'R9', ip: '10.7.9.7/24', speed: '1000 Mbps' }, { name: 'eth4', neighbor: 'R10', ip: '10.7.10.7/24', speed: '1000 Mbps' }] },
  R8: { label: 'R8 (Core)', role: 'Core Backbone', loopback: '10.0.0.8', sid: '16008', cpu: 13.8, ram: 29.5, interfaces: [{ name: 'eth1', neighbor: 'R2', ip: '10.2.8.8/24', speed: '1000 Mbps' }, { name: 'eth2', neighbor: 'R9', ip: '10.8.9.8/24', speed: '1000 Mbps' }, { name: 'eth3', neighbor: 'R10', ip: '10.8.10.8/24', speed: '1000 Mbps' }] },
  R9: { label: 'R9 (Core)', role: 'Core Backbone', loopback: '10.0.0.9', sid: '16009', cpu: 15.0, ram: 33.1, interfaces: [{ name: 'eth1', neighbor: 'R8', ip: '10.8.9.9/24', speed: '1000 Mbps' }, { name: 'eth2', neighbor: 'R7', ip: '10.7.9.9/24', speed: '1000 Mbps' }, { name: 'eth3', neighbor: 'R10', ip: '10.9.10.9/24', speed: '1000 Mbps' }] },
  R10: { label: 'R10 (Edge Dst)', role: 'Egress Edge', loopback: '10.0.0.10', sid: '16010', cpu: 11.9, ram: 26.3, interfaces: [{ name: 'eth1', neighbor: 'R8', ip: '10.8.10.10/24', speed: '1000 Mbps' }, { name: 'eth2', neighbor: 'R7', ip: '10.7.10.10/24', speed: '1000 Mbps' }, { name: 'eth3', neighbor: 'R9', ip: '10.9.10.10/24', speed: '1000 Mbps' }] }
};

const LINK_DETAILS = {
  L1: { id: 'L1', source: 'R1', target: 'R2', sIp: '10.1.2.1', tIp: '10.1.2.2', cost: 10, capacity: 1000 },
  L2: { id: 'L2', source: 'R2', target: 'R3', sIp: '10.2.3.2', tIp: '10.2.3.3', cost: 10, capacity: 1000 },
  L3: { id: 'L3', source: 'R3', target: 'R6', sIp: '10.3.6.3', tIp: '10.3.6.6', cost: 10, capacity: 1000 },
  L4: { id: 'L4', source: 'R6', target: 'R7', sIp: '10.6.7.6', tIp: '10.6.7.7', cost: 10, capacity: 1000 },
  L5: { id: 'L5', source: 'R2', target: 'R4', sIp: '10.2.4.2', tIp: '10.2.4.4', cost: 10, capacity: 1000 },
  L6: { id: 'L6', source: 'R4', target: 'R5', sIp: '10.4.5.4', tIp: '10.4.5.5', cost: 10, capacity: 1000 },
  L7: { id: 'L7', source: 'R5', target: 'R7', sIp: '10.5.7.5', tIp: '10.5.7.7', cost: 10, capacity: 1000 },
  L8: { id: 'L8', source: 'R2', target: 'R8', sIp: '10.2.8.2', tIp: '10.2.8.8', cost: 10, capacity: 1000 },
  L9: { id: 'L9', source: 'R8', target: 'R9', sIp: '10.8.9.8', tIp: '10.8.9.9', cost: 10, capacity: 1000 },
  L10: { id: 'L10', source: 'R7', target: 'R9', sIp: '10.7.9.7', tIp: '10.7.9.9', cost: 10, capacity: 1000 },
  L11: { id: 'L11', source: 'R8', target: 'R10', sIp: '10.8.10.8', tIp: '10.8.10.10', cost: 10, capacity: 1000 },
  L12: { id: 'L12', source: 'R7', target: 'R10', sIp: '10.7.10.7', tIp: '10.7.10.10', cost: 10, capacity: 1000 },
  L13: { id: 'L13', source: 'R3', target: 'R4', sIp: '10.3.4.3', tIp: '10.3.4.4', cost: 10, capacity: 1000 },
  L14: { id: 'L14', source: 'R5', target: 'R6', sIp: '10.5.6.5', tIp: '10.5.6.6', cost: 10, capacity: 1000 },
  L15: { id: 'L15', source: 'R9', target: 'R10', sIp: '10.9.10.9', tIp: '10.9.10.10', cost: 10, capacity: 1000 },
};

export default function InspectionDrawer({ 
  selection, 
  onClose, 
  telemetryState, 
  onSelectAsSource, 
  onSelectAsDestination 
}) {
  const topo = useLabTopology();
  if (!selection) return null;

  const isLive = telemetryState?.isLive && telemetryState?.features;
  const activePath = (telemetryState?.primaryPath && telemetryState.primaryPath.length >= 2)
    ? telemetryState.primaryPath
    : (telemetryState?.path && telemetryState.path.length >= 2 ? telemetryState.path : ['R1', 'R2', 'R8', 'R10']);

  if (selection.type === 'NODE') {
    const topoNode = topo.nodeById?.[selection.id];
    const topoInterfaces = topoNode
      ? topo.links
          .filter(l => l.source === selection.id || l.target === selection.id)
          .map(l => ({
            name: l.source === selection.id ? (l.src_intf || 'eth1') : (l.tgt_intf || 'eth1'),
            neighbor: l.source === selection.id ? l.target : l.source,
            ip: l.id,
            speed: l.capacity || `${l.capacity_mbps || 1000} Mbps`,
          }))
      : [];
    const node = ROUTER_DETAILS[selection.id] || {
      label: `${selection.id} (${topoNode?.role || 'Router'})`,
      role: topoNode?.role || 'Backbone Router',
      loopback: topoNode?.loopback || '10.0.0.X',
      sid: topoNode?.sid || '—',
      cpu: 14.2,
      ram: 31.4,
      interfaces: topoInterfaces,
    };

    const isSource = telemetryState?.source === selection.id;
    const isDest = telemetryState?.destination === selection.id;
    const isInPath = activePath.includes(selection.id);

    return (
      <div className="fixed top-20 right-6 w-96 glass-panel rounded-2xl border border-cyan-500/40 p-5 text-xs font-mono z-50 shadow-2xl backdrop-blur-xl animate-fade-in text-slate-100 space-y-4 max-h-[85vh] overflow-y-auto">
        
        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-800 pb-3">
          <div className="flex items-center space-x-3">
            <div className="p-2.5 rounded-xl bg-cyan-950/80 border border-cyan-700/50 text-cyan-400">
              <Server className="w-5 h-5" />
            </div>
            <div>
              <div className="flex items-center space-x-2">
                <h3 className="text-base font-bold text-slate-100 uppercase tracking-wide">{selection.id}</h3>
                <span className="px-2 py-0.5 rounded text-[9.5px] font-bold bg-emerald-950 text-emerald-400 border border-emerald-800 flex items-center space-x-1">
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>
                  <span>ONLINE</span>
                </span>
              </div>
              <div className="text-[10.5px] text-slate-400">{node.role} • Loopback {node.loopback}</div>
            </div>
          </div>

          <button 
            onClick={onClose}
            className="p-1.5 rounded-lg hover:bg-slate-800 text-slate-400 hover:text-slate-200 transition"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Status / Traffic Role Badge */}
        <div className="bg-slate-950/80 p-3 rounded-xl border border-slate-800 space-y-2">
          <div className="text-[10px] text-slate-400 uppercase font-bold tracking-wider">Active Flow Context</div>
          <div className="flex items-center justify-between">
            <span className="text-slate-400">Flow Role:</span>
            <span className="font-bold text-cyan-300">
              {isSource ? 'Ingress (Source)' : (isDest ? 'Egress (Destination)' : (isInPath ? 'Transit Router' : 'Idle Backbone'))}
            </span>
          </div>
          <div className="flex items-center justify-between text-[11px]">
            <span className="text-slate-400">SR-MPLS Node SID:</span>
            <span className="text-purple-400 font-bold">{node.sid}</span>
          </div>
          <div className="flex items-center justify-between text-[11px]">
            <span className="text-slate-400">IS-IS Protocol Area:</span>
            <span className="text-slate-300">49.0001 (Level-2)</span>
          </div>
        </div>

        {/* System Load */}
        <div className="grid grid-cols-2 gap-3">
          <div className="bg-slate-950/70 p-3 rounded-xl border border-slate-800 space-y-1">
            <div className="flex items-center space-x-1.5 text-slate-400 text-[10px]">
              <Cpu className="w-3.5 h-3.5 text-cyan-400" />
              <span>Control Plane CPU</span>
            </div>
            <div className="text-sm font-bold text-slate-100">{node.cpu}%</div>
            <div className="w-full bg-slate-900 rounded-full h-1.5">
              <div className="bg-cyan-400 h-1.5 rounded-full" style={{ width: `${node.cpu}%` }}></div>
            </div>
          </div>

          <div className="bg-slate-950/70 p-3 rounded-xl border border-slate-800 space-y-1">
            <div className="flex items-center space-x-1.5 text-slate-400 text-[10px]">
              <Layers className="w-3.5 h-3.5 text-purple-400" />
              <span>Memory Utilization</span>
            </div>
            <div className="text-sm font-bold text-slate-100">{node.ram}%</div>
            <div className="w-full bg-slate-900 rounded-full h-1.5">
              <div className="bg-purple-400 h-1.5 rounded-full" style={{ width: `${node.ram}%` }}></div>
            </div>
          </div>
        </div>

        {/* Interfaces Table */}
        <div className="space-y-2">
          <div className="font-bold text-slate-300 text-[11px] uppercase tracking-wider flex items-center justify-between">
            <span>Physical Interfaces ({node.interfaces.length})</span>
            <span className="text-[10px] text-slate-500 font-normal">All 1000 Mbps Full-Duplex</span>
          </div>

          <div className="space-y-1.5">
            {node.interfaces.map((iface, idx) => (
              <div key={idx} className="bg-slate-950/90 p-2.5 rounded-xl border border-slate-900 flex items-center justify-between">
                <div className="flex items-center space-x-2">
                  <span className="w-2 h-2 rounded-full bg-emerald-400"></span>
                  <div>
                    <div className="font-bold text-slate-200">{iface.name} <span className="text-slate-500 font-normal">↔ {iface.neighbor}</span></div>
                    <div className="text-[10px] text-slate-400">{iface.ip}</div>
                  </div>
                </div>
                <span className="text-[10px] px-2 py-0.5 rounded bg-slate-900 text-slate-300 border border-slate-800">UP</span>
              </div>
            ))}
          </div>
        </div>

        {/* Selection Actions for Traffic Generator */}
        {(onSelectAsSource || onSelectAsDestination) && (
          <div className="grid grid-cols-2 gap-2 border-t border-slate-800 pt-3">
            {onSelectAsSource && (
              <button
                onClick={() => { onSelectAsSource(selection.id); onClose(); }}
                className="px-3 py-2 rounded-xl bg-emerald-950/80 hover:bg-emerald-900 text-emerald-300 font-bold border border-emerald-700/60 transition flex items-center justify-center space-x-1.5"
              >
                <Radio className="w-3.5 h-3.5 text-emerald-400" />
                <span>Set as Source</span>
              </button>
            )}

            {onSelectAsDestination && (
              <button
                onClick={() => { onSelectAsDestination(selection.id); onClose(); }}
                className="px-3 py-2 rounded-xl bg-purple-950/80 hover:bg-purple-900 text-purple-300 font-bold border border-purple-700/60 transition flex items-center justify-center space-x-1.5"
              >
                <ArrowRight className="w-3.5 h-3.5 text-purple-400" />
                <span>Set as Dest</span>
              </button>
            )}
          </div>
        )}

      </div>
    );
  }

  if (selection.type === 'LINK') {
    const topoLink = topo.links?.find(l => l.id === selection.id);
    const link = LINK_DETAILS[selection.id] || {
      id: selection.id,
      source: topoLink?.source || selection.source || 'R1',
      target: topoLink?.target || selection.target || 'R2',
      sIp: topoLink?.src_intf || '10.X.X.1',
      tIp: topoLink?.tgt_intf || '10.X.X.2',
      cost: topoLink?.metric ?? topoLink?.cost ?? 10,
      capacity: topoLink?.capacity_mbps ?? 1000
    };

    // Check if this link is part of current active path
    let isActiveLink = false;
    for (let i = 0; i < activePath.length - 1; i++) {
      const u = activePath[i];
      const v = activePath[i + 1];
      if ((link.source === u && link.target === v) || (link.source === v && link.target === u)) {
        isActiveLink = true;
        break;
      }
    }

    const utilPct = isLive && isActiveLink 
      ? (telemetryState?.features?.link_utilization_pct || 0)
      : 0;

    const currentRateMbps = isLive && isActiveLink
      ? (telemetryState?.features?.throughput_mbps || telemetryState?.rate_mbps || 0)
      : 0;

    const isBottleneck = (link.source === 'R2' && link.target === 'R8') || (link.source === 'R8' && link.target === 'R2');
    const prediction = telemetryState?.prediction || 'LOW';
    const isCongested15m = isLive && isBottleneck && prediction === 'HIGH';

    return (
      <div className="fixed top-20 right-6 w-96 glass-panel rounded-2xl border border-cyan-500/40 p-5 text-xs font-mono z-50 shadow-2xl backdrop-blur-xl animate-fade-in text-slate-100 space-y-4 max-h-[85vh] overflow-y-auto">
        
        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-800 pb-3">
          <div className="flex items-center space-x-3">
            <div className="p-2.5 rounded-xl bg-cyan-950/80 border border-cyan-700/50 text-cyan-400">
              <Network className="w-5 h-5" />
            </div>
            <div>
              <div className="flex items-center space-x-2">
                <h3 className="text-base font-bold text-slate-100 uppercase tracking-wide">LINK {link.id}</h3>
                <span className="px-2 py-0.5 rounded text-[9.5px] font-bold bg-emerald-950 text-emerald-400 border border-emerald-800 flex items-center space-x-1">
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>
                  <span>UP / ACTIVE</span>
                </span>
              </div>
              <div className="text-[10.5px] text-slate-400">Trunk Link {link.source} ↔ {link.target}</div>
            </div>
          </div>

          <button 
            onClick={onClose}
            className="p-1.5 rounded-lg hover:bg-slate-800 text-slate-400 hover:text-slate-200 transition"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Link Path Context */}
        <div className="bg-slate-950/80 p-3 rounded-xl border border-slate-800 space-y-2">
          <div className="text-[10px] text-slate-400 uppercase font-bold tracking-wider">Trunk Status</div>
          <div className="flex items-center justify-between">
            <span className="text-slate-400">SR-TE Flow Status:</span>
            <span className={`font-bold ${isActiveLink ? 'text-cyan-400' : 'text-slate-400'}`}>
              {isActiveLink ? 'Active Forwarding Path' : 'Standby / Alternate Path'}
            </span>
          </div>
          <div className="flex items-center justify-between text-[11px]">
            <span className="text-slate-400">IS-IS Metric Cost:</span>
            <span className="text-slate-200 font-bold">{link.cost}</span>
          </div>
          <div className="flex items-center justify-between text-[11px]">
            <span className="text-slate-400">Physical Capacity:</span>
            <span className="text-slate-200 font-bold">{link.capacity} Mbps</span>
          </div>
        </div>

        {/* Live Telemetry / Forecast Bar */}
        <div className="bg-slate-950/70 p-3.5 rounded-xl border border-slate-800 space-y-2">
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-1.5 text-slate-400 text-[10.5px] font-bold">
              <Gauge className="w-4 h-4 text-amber-400" />
              <span>LIVE UTILIZATION & PREDICTION</span>
            </div>
            <span className="text-amber-400 font-bold">{utilPct.toFixed(1)}%</span>
          </div>

          <div className="w-full bg-slate-900 rounded-full h-2 overflow-hidden">
            <div 
              className={`h-2 rounded-full transition-all duration-500 ${
                isCongested15m ? 'bg-rose-500' : (utilPct > 50 ? 'bg-amber-400' : 'bg-cyan-400')
              }`} 
              style={{ width: `${Math.max(utilPct, 3)}%` }}
            ></div>
          </div>

          <div className="flex items-center justify-between pt-1 border-t border-slate-900 text-[11px]">
            <span className="text-slate-400">Current Throughput:</span>
            <span className="font-bold text-slate-100">{currentRateMbps.toFixed(0)} Mbps</span>
          </div>

          <div className="flex items-center justify-between text-[11px]">
            <span className="text-slate-400">Early Warning Forecast:</span>
            <span className={`px-2 py-0.5 rounded font-bold uppercase ${
              isCongested15m 
                ? 'bg-rose-950 text-rose-300 border border-rose-800 animate-pulse' 
                : 'bg-emerald-950 text-emerald-300 border border-emerald-800'
            }`}>
              {isCongested15m ? 'HIGH CONGESTION' : 'LOW / STABLE'}
            </span>
          </div>
        </div>

        {/* Endpoints Detail */}
        <div className="space-y-2">
          <div className="font-bold text-slate-300 text-[11px] uppercase tracking-wider">Interface Connections</div>
          <div className="grid grid-cols-2 gap-2">
            <div className="bg-slate-950/90 p-2.5 rounded-xl border border-slate-900 space-y-1">
              <div className="text-[10px] text-slate-400 uppercase font-bold">Local Endpoint</div>
              <div className="font-bold text-cyan-300">{link.source}</div>
              <div className="text-[10px] text-slate-400">{link.sIp}</div>
            </div>

            <div className="bg-slate-950/90 p-2.5 rounded-xl border border-slate-900 space-y-1">
              <div className="text-[10px] text-slate-400 uppercase font-bold">Remote Endpoint</div>
              <div className="font-bold text-purple-300">{link.target}</div>
              <div className="text-[10px] text-slate-400">{link.tIp}</div>
            </div>
          </div>
        </div>

        {/* Close Button */}
        <div className="border-t border-slate-800 pt-3 flex justify-end">
          <button
            onClick={onClose}
            className="px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 font-bold transition"
          >
            Close Inspection
          </button>
        </div>

      </div>
    );
  }

  return null;
}
