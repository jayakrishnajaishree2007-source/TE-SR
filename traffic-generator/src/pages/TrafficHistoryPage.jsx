import React from 'react';
import { Clock, CheckCircle2, AlertTriangle, ArrowRight, FileText } from 'lucide-react';

export default function TrafficHistoryPage({ jobStatus, predictionTimeline = [] }) {
  // Generate sample history rows plus live active run
  const sampleHistory = [
    { id: 'job-9f3a1b', source: 'R1', destination: 'R10', protocol: 'TCP', rate: '300 Mbps', duration: '300s', status: 'COMPLETED', peakUtil: '31.2%', forecast: 'LOW' },
    { id: 'job-8c2d4e', source: 'R3', destination: 'R9', protocol: 'TCP', rate: '500 Mbps', duration: '180s', status: 'COMPLETED', peakUtil: '52.8%', forecast: 'MEDIUM' },
    { id: 'job-7b1e9c', source: 'R2', destination: 'R7', protocol: 'UDP', rate: '750 Mbps', duration: '120s', status: 'COMPLETED', peakUtil: '79.4%', forecast: 'HIGH' }
  ];

  return (
    <div className="space-y-6 font-mono text-xs text-slate-100">
      
      {/* Header */}
      <div className="glass-panel p-5 rounded-2xl border border-slate-800 flex items-center justify-between shadow-xl">
        <div className="flex items-center space-x-3">
          <div className="p-2.5 rounded-xl bg-amber-950/80 border border-amber-800/50 text-amber-400">
            <Clock className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-sm font-bold text-slate-100 uppercase tracking-wider">
              Traffic Generation Execution History
            </h2>
            <div className="text-[10px] text-slate-400">
              Audit log of previous iPerf3 traffic runs and peak metrics
            </div>
          </div>
        </div>
      </div>

      {/* Main Table */}
      <div className="glass-panel p-5 rounded-2xl border border-slate-800 space-y-3 shadow-xl">
        <div className="overflow-x-auto rounded-xl border border-slate-900 bg-slate-950/90">
          <table className="w-full text-left border-collapse text-[11px]">
            <thead>
              <tr className="border-b border-slate-800 bg-slate-900 text-slate-400 uppercase font-bold">
                <th className="p-3">Job ID</th>
                <th className="p-3">Route</th>
                <th className="p-3">Protocol</th>
                <th className="p-3">Target Rate</th>
                <th className="p-3">Duration</th>
                <th className="p-3">Peak Util</th>
                <th className="p-3">15m Forecast</th>
                <th className="p-3">Status</th>
              </tr>
            </thead>
            <tbody>
              {jobStatus?.job_id && (
                <tr className="border-b border-slate-800/80 bg-cyan-950/20 font-bold">
                  <td className="p-3 text-cyan-300">{jobStatus.job_id}</td>
                  <td className="p-3 text-slate-100">{jobStatus.source || 'R1'} → {jobStatus.destination || 'R10'}</td>
                  <td className="p-3 text-purple-300 uppercase">{jobStatus.protocol || 'TCP'}</td>
                  <td className="p-3 text-amber-300">{jobStatus.rate_mbps || 300} Mbps</td>
                  <td className="p-3 text-slate-300">{jobStatus.duration_sec || 300}s</td>
                  <td className="p-3 text-amber-400">Live</td>
                  <td className="p-3"><span className="px-2 py-0.5 rounded text-[9.5px] font-bold bg-cyan-950 text-cyan-300 border border-cyan-800 uppercase">RUNNING</span></td>
                  <td className="p-3 text-emerald-400 font-bold flex items-center space-x-1">
                    <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse"></span>
                    <span>ACTIVE</span>
                  </td>
                </tr>
              )}

              {sampleHistory.map((row) => (
                <tr key={row.id} className="border-b border-slate-900/80 hover:bg-slate-900/50 transition">
                  <td className="p-3 text-slate-400">{row.id}</td>
                  <td className="p-3 text-slate-200">{row.source} → {row.destination}</td>
                  <td className="p-3 text-slate-400 uppercase">{row.protocol}</td>
                  <td className="p-3 text-amber-300 font-bold">{row.rate}</td>
                  <td className="p-3 text-slate-400">{row.duration}</td>
                  <td className="p-3 text-slate-300">{row.peakUtil}</td>
                  <td className="p-3">
                    <span className={`px-2 py-0.5 rounded text-[9.5px] font-bold uppercase ${
                      row.forecast === 'HIGH' ? 'bg-rose-950 text-rose-300 border border-rose-800' :
                      (row.forecast === 'MEDIUM' ? 'bg-amber-950 text-amber-300 border border-amber-800' : 'bg-emerald-950 text-emerald-300 border border-emerald-800')
                    }`}>
                      {row.forecast}
                    </span>
                  </td>
                  <td className="p-3 text-slate-400 flex items-center space-x-1">
                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                    <span>{row.status}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

    </div>
  );
}
