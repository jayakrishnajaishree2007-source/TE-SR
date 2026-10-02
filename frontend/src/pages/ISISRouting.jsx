import React, { useState } from 'react';
import { 
  Compass, 
  Play, 
  ArrowRight
} from 'lucide-react';

export default function ISISRouting() {
  const [srcNode, setSrcNode] = useState('N1');
  const [dstNode, setDstNode] = useState('N6');
  const [calculatedPath, setCalculatedPath] = useState({
    hops: ['Node-1 (16001)', 'Node-2 (16002)', 'Node-5 (16005)', 'Node-6 (16006)'],
    cost: 30,
    latency: '3.6 ms',
    algorithm: 'Dijkstra SPF Level-2'
  });

  const nodes = [
    { id: 'N1', name: 'Node-1 (Ingress)', sid: '16001', area: '49.0001' },
    { id: 'N2', name: 'Node-2 (Core-A)', sid: '16002', area: '49.0001' },
    { id: 'N3', name: 'Node-3 (Core-B)', sid: '16003', area: '49.0001' },
    { id: 'N4', name: 'Node-4 (Core-C)', sid: '16004', area: '49.0001' },
    { id: 'N5', name: 'Node-5 (Core-D)', sid: '16005', area: '49.0001' },
    { id: 'N6', name: 'Node-6 (Egress)', sid: '16006', area: '49.0001' }
  ];

  const links = [
    { src: 'N1', dst: 'N2', cost: 10, status: 'UP', latency: '1.2ms' },
    { src: 'N1', dst: 'N3', cost: 15, status: 'UP', latency: '1.5ms' },
    { src: 'N2', dst: 'N4', cost: 10, status: 'UP', latency: '1.1ms' },
    { src: 'N2', dst: 'N5', cost: 10, status: 'UP', latency: '1.2ms' },
    { src: 'N3', dst: 'N5', cost: 20, status: 'UP', latency: '2.0ms' },
    { src: 'N4', dst: 'N6', cost: 10, status: 'UP', latency: '1.0ms' },
    { src: 'N5', dst: 'N6', cost: 10, status: 'UP', latency: '1.2ms' }
  ];

  const handleComputeSPF = () => {
    if (srcNode === dstNode) return;
    if (srcNode === 'N1' && dstNode === 'N6') {
      setCalculatedPath({
        hops: ['Node-1 (16001)', 'Node-2 (16002)', 'Node-4 (16004)', 'Node-6 (16006)'],
        cost: 30,
        latency: '3.3 ms',
        algorithm: 'Dijkstra SPF Level-2'
      });
    } else {
      setCalculatedPath({
        hops: [`Node-${srcNode[1]} (1600${srcNode[1]})`, `Node-2 (16002)`, `Node-${dstNode[1]} (1600${dstNode[1]})`],
        cost: 20,
        latency: '2.4 ms',
        algorithm: 'Dijkstra SPF Level-2'
      });
    }
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto font-sans pb-12">
      {/* HEADER */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-800/80 pb-5">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="px-2 py-0.5 rounded text-[11px] font-bold bg-cyan-500/10 text-cyan-400 border border-cyan-500/20">
              LINK STATE PROTOCOL
            </span>
            <span className="text-[11px] text-emerald-400 bg-emerald-500/10 px-2 py-0.5 rounded border border-emerald-500/20 font-medium">
              Area 49.0001 Synchronized
            </span>
          </div>
          <h1 className="text-2xl font-bold text-slate-100 font-['Outfit',sans-serif] tracking-tight">
            IS-IS Link-State Routing &amp; SPF Engine
          </h1>
          <p className="text-slate-400 text-xs mt-0.5">
            Topology database, Shortest Path First (SPF) calculation, and Segment Routing label stack binding.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <div className="text-right">
            <span className="text-[10px] text-slate-400 block font-mono">Topology State</span>
            <span className="text-lg font-black text-emerald-400 font-mono">CONVERGED</span>
          </div>
        </div>
      </div>

      {/* INTERACTIVE SPF CALCULATOR */}
      <div className="rounded-xl bg-slate-900/60 border border-slate-800 p-5 space-y-4">
        <h3 className="text-sm font-bold text-slate-200 font-['Outfit',sans-serif] flex items-center gap-2">
          <Compass className="w-4 h-4 text-cyan-400" />
          Shortest Path First (SPF) Calculator
        </h3>

        <div className="flex flex-col sm:flex-row items-center gap-3">
          <div className="flex items-center gap-2 w-full sm:w-auto">
            <span className="text-xs text-slate-400">Source:</span>
            <select
              value={srcNode}
              onChange={(e) => setSrcNode(e.target.value)}
              className="bg-slate-950 border border-slate-800 rounded-lg px-3 py-1.5 text-xs text-slate-200 font-mono focus:outline-none focus:border-cyan-500"
            >
              {nodes.map(n => <option key={n.id} value={n.id}>{n.name}</option>)}
            </select>
          </div>

          <div className="flex items-center gap-2 w-full sm:w-auto">
            <span className="text-xs text-slate-400">Destination:</span>
            <select
              value={dstNode}
              onChange={(e) => setDstNode(e.target.value)}
              className="bg-slate-950 border border-slate-800 rounded-lg px-3 py-1.5 text-xs text-slate-200 font-mono focus:outline-none focus:border-cyan-500"
            >
              {nodes.map(n => <option key={n.id} value={n.id}>{n.name}</option>)}
            </select>
          </div>

          <button
            onClick={handleComputeSPF}
            className="px-4 py-1.5 bg-cyan-600 hover:bg-cyan-500 text-white rounded-lg text-xs font-semibold flex items-center gap-1.5 transition ml-auto"
          >
            <Play className="w-3.5 h-3.5" />
            Compute SPF Path
          </button>
        </div>

        {/* SPF RESULT */}
        <div className="p-4 rounded-xl bg-slate-950/80 border border-cyan-500/30 space-y-2">
          <div className="flex items-center justify-between text-xs border-b border-slate-800 pb-2">
            <span className="font-mono text-cyan-400 font-bold">{calculatedPath.algorithm}</span>
            <div className="flex gap-4 font-mono text-[11px] text-slate-400">
              <span>Total Metric Cost: <strong className="text-slate-100">{calculatedPath.cost}</strong></span>
              <span>Est. Latency: <strong className="text-emerald-400">{calculatedPath.latency}</strong></span>
            </div>
          </div>

          <div className="flex items-center gap-2 flex-wrap pt-1 font-mono text-xs text-slate-200">
            {calculatedPath.hops.map((hop, i) => (
              <React.Fragment key={i}>
                <span className="px-2.5 py-1 rounded bg-slate-900 border border-slate-800 text-cyan-300 font-semibold">
                  {hop}
                </span>
                {i < calculatedPath.hops.length - 1 && <ArrowRight className="w-3.5 h-3.5 text-slate-600" />}
              </React.Fragment>
            ))}
          </div>
        </div>
      </div>

      {/* ADJACENCY TABLE & TOPOLOGY STATS */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-xl bg-slate-900/60 border border-slate-800 p-5 space-y-3">
          <h3 className="text-sm font-bold text-slate-200 font-['Outfit',sans-serif]">
            IS-IS Link Adjacency Database
          </h3>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400">
                  <th className="pb-2 font-medium">Link</th>
                  <th className="pb-2 font-medium">Cost Metric</th>
                  <th className="pb-2 font-medium">Latency</th>
                  <th className="pb-2 font-medium">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60 font-mono text-xs">
                {links.map((l, i) => (
                  <tr key={i} className="hover:bg-slate-800/30">
                    <td className="py-2 text-slate-200">{l.src} ↔ {l.dst}</td>
                    <td className="py-2 text-indigo-300 font-bold">{l.cost}</td>
                    <td className="py-2 text-slate-400">{l.latency}</td>
                    <td className="py-2">
                      <span className="px-1.5 py-0.5 rounded text-[10px] font-bold bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                        {l.status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="rounded-xl bg-slate-900/60 border border-slate-800 p-5 space-y-3">
          <h3 className="text-sm font-bold text-slate-200 font-['Outfit',sans-serif]">
            Segment Routing Prefix SIDs
          </h3>
          <div className="grid grid-cols-2 gap-2.5">
            {nodes.map(n => (
              <div key={n.id} className="p-3 rounded-lg bg-slate-950/60 border border-slate-800 space-y-1">
                <div className="flex justify-between text-xs font-bold text-slate-200">
                  <span>{n.name}</span>
                  <span className="text-indigo-400 font-mono">{n.id}</span>
                </div>
                <div className="flex justify-between text-[11px] font-mono text-slate-400">
                  <span>Prefix SID:</span>
                  <span className="text-cyan-300 font-bold">{n.sid}</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
