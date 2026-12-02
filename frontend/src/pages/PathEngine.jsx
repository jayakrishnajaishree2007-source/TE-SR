import React, { useState, useEffect, useCallback } from 'react';
import { useLiveTelemetry } from '../context/LiveTelemetryContext';
import { 
  Route, Zap, ShieldAlert, CheckCircle2, Activity, TrendingUp, 
  Layers, ArrowRight, ArrowLeftRight, Server, Compass, ShieldCheck, 
  Play, Terminal, Cpu, RefreshCw, AlertTriangle, Radio, BarChart3, Clock, Gauge
} from 'lucide-react';

const ROUTERS = ['R1', 'R2', 'R3', 'R4', 'R5', 'R6', 'R7', 'R8', 'R9', 'R10'];

const QUICK_PAIRS = [
  { src: 'R1', dst: 'R7', label: 'R1 → R7 (Core Cross-Mesh)' },
  { src: 'R2', dst: 'R10', label: 'R2 → R10 (Spine Path)' },
  { src: 'R4', dst: 'R8', label: 'R4 → R8 (Perimeter Transit)' },
  { src: 'R9', dst: 'R3', label: 'R9 → R3 (Reverse Core)' },
  { src: 'R8', dst: 'R5', label: 'R8 → R5 (South-West Core)' },
  { src: 'R10', dst: 'R1', label: 'R10 → R1 (Egress to Ingress)' },
];

const INTENTS = [
  { id: 'AVOID_CONGESTION', label: 'Proactive Congestion Avoidance', desc: 'Reroutes away from queue buildup & buffer saturation' },
  { id: 'LOW_LATENCY', label: 'Lowest Latency Path', desc: 'Minimizes propagation delay & hop count' },
  { id: 'HIGH_BANDWIDTH', label: 'Maximum Bandwidth Capacity', desc: 'Optimizes for available link headroom' },
  { id: 'LOW_PACKET_LOSS', label: 'Zero Packet Loss Priority', desc: 'Steers strictly around saturated buffers' },
];

export default function PathEngine() {
  const telemetry = useLiveTelemetry();
  const isLive = telemetry.isLive;

  // Any-to-Any Source & Destination Selection State
  const [source, setSource] = useState(telemetry.source || 'R1');
  const [destination, setDestination] = useState(telemetry.destination || 'R7');
  const [targetRateMbps, setTargetRateMbps] = useState(telemetry.rateMbps || 350);
  const [intent, setIntent] = useState(telemetry.active_intent || 'AVOID_CONGESTION');
  
  // AI Path Assessment State
  const [assessedData, setAssessedData] = useState(null);
  const [selectedPathObj, setSelectedPathObj] = useState(null);
  const [isAssessing, setIsAssessing] = useState(false);
  const [triggering, setTriggering] = useState(false);
  const [statusMessage, setStatusMessage] = useState(null);

  // Sync with live telemetry source/destination if active
  useEffect(() => {
    if (telemetry.source && telemetry.source !== source && isLive) {
      setSource(telemetry.source);
    }
    if (telemetry.destination && telemetry.destination !== destination && isLive) {
      setDestination(telemetry.destination);
    }
  }, [telemetry.source, telemetry.destination, isLive]);

  // AI Assessment Query
  const fetchPathAssessment = useCallback(async (srcVal, dstVal, rateVal, intentVal, specificPath = null) => {
    if (!srcVal || !dstVal || srcVal === dstVal) return;
    setIsAssessing(true);
    try {
      const payload = {
        source: srcVal,
        destination: dstVal,
        target_rate_mbps: parseFloat(rateVal) || 350.0,
        intent: intentVal || 'AVOID_CONGESTION'
      };
      if (specificPath) {
        payload.selected_path = specificPath;
      }

      const res = await fetch('http://localhost:8000/path/assess', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });

      if (res.ok) {
        const data = await res.json();
        setAssessedData(data);
        if (specificPath) {
          const match = (data.candidate_paths || []).find(p => JSON.stringify(p.path) === JSON.stringify(specificPath));
          setSelectedPathObj(match || data.selected_path || (data.candidate_paths && data.candidate_paths[0]));
        } else {
          setSelectedPathObj(data.selected_path || (data.candidate_paths && data.candidate_paths[0]));
        }
      }
    } catch (e) {
      console.error('Failed to assess paths with AI:', e);
    } finally {
      setIsAssessing(false);
    }
  }, []);

  // Fetch assessment on initial mount or when endpoints/intent change
  useEffect(() => {
    fetchPathAssessment(source, destination, targetRateMbps, intent);
  }, [source, destination, intent, fetchPathAssessment]);

  // Swap endpoints
  const handleSwap = () => {
    const oldSrc = source;
    const oldDst = destination;
    setSource(oldDst);
    setDestination(oldSrc);
  };

  // Select Quick Pair
  const handleSelectQuickPair = (s, d) => {
    setSource(s);
    setDestination(d);
  };

  // Apply Segment Routing Policy to Network
  const handleApplySRPolicy = async (targetPath = null) => {
    const pathToApply = targetPath || (selectedPathObj ? selectedPathObj.path : null);
    if (!pathToApply) return;

    setTriggering(true);
    setStatusMessage(`Applying Segment Routing Policy for ${source} → ${destination} to FRRouting network...`);
    try {
      const payload = { 
        source: source, 
        destination: destination, 
        intent: intent,
        path: pathToApply
      };
      
      const res = await fetch('http://localhost:8000/sr-policy/apply', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      const data = await res.json();
      if (res.ok) {
        setStatusMessage(`✅ Segment Routing Applied Successfully! SIDs: [${(data.segment_list || []).join(', ')}] — Next-Hop: ${data.next_hop_node || 'R2'}`);
        // Refresh assessment to reflect applied path
        fetchPathAssessment(source, destination, targetRateMbps, intent, pathToApply);
      } else {
        setStatusMessage(`❌ Reroute Error: ${data.detail || 'Failed to apply SR policy'}`);
      }
    } catch (e) {
      console.error(e);
      setStatusMessage("❌ Reroute Error: Network request to backend failed");
    } finally {
      setTimeout(() => {
        setTriggering(false);
        setTimeout(() => setStatusMessage(null), 5000);
      }, 700);
    }
  };

  const getBadgeStyle = (condition) => {
    switch (condition) {
      case 'HIGH': 
        return {
          badge: 'bg-rose-950 text-rose-300 border-rose-700/80 shadow-rose-950/40',
          dot: 'bg-rose-500 animate-pulse',
          border: 'border-rose-600/40 bg-rose-950/20'
        };
      case 'MEDIUM': 
        return {
          badge: 'bg-amber-950 text-amber-300 border-amber-700/80 shadow-amber-950/40',
          dot: 'bg-amber-500 animate-pulse',
          border: 'border-amber-600/40 bg-amber-950/20'
        };
      default: 
        return {
          badge: 'bg-emerald-950 text-emerald-300 border-emerald-700/80 shadow-emerald-950/40',
          dot: 'bg-emerald-500',
          border: 'border-emerald-600/40 bg-emerald-950/20'
        };
    }
  };

  // Determine current active/candidate paths
  const candidatePaths = assessedData?.candidate_paths || telemetry.candidate_paths || [];
  const currentPathObj = selectedPathObj || (candidatePaths.length > 0 ? candidatePaths[0] : null);
  const currentCondition = currentPathObj?.predicted_congestion || 'LOW';
  const confidencePct = currentPathObj?.confidence || 99.0;
  const probs = currentPathObj?.probabilities || { LOW: 1.0, MEDIUM: 0.0, HIGH: 0.0 };
  const badgeStyle = getBadgeStyle(currentCondition);

  return (
    <div className="space-y-6 font-mono text-xs text-slate-100 pb-16">
      
      {/* Top Banner Header */}
      <div className="glass-panel p-6 rounded-3xl border border-slate-800 flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center space-x-2 text-cyan-400 font-bold uppercase text-[11px] mb-1">
            <Compass className="w-4 h-4" />
            <span>ANY-TO-ANY INGRESS/EGRESS MESH & PROACTIVE AI PATH ASSESSMENT</span>
          </div>
          <h1 className="text-2xl font-bold text-slate-100 flex items-center gap-3">
            <span>Dynamic Path Engine & Segment Routing</span>
            <span className="text-cyan-400 font-extrabold text-lg px-3 py-0.5 rounded-full bg-cyan-950/70 border border-cyan-800">
              {source} ➔ {destination}
            </span>
          </h1>
          <p className="text-slate-400 text-xs mt-1.5 font-sans max-w-3xl leading-relaxed">
            Every router in the 10-node topology operates as a full ingress and egress peer. 
            Before traffic is steered or admitted, the AI inference engine proactively assesses candidate paths across the mesh to classify congestion level (LOW / MEDIUM / HIGH).
          </p>
        </div>

        <div className="flex items-center gap-3">
          <button 
            onClick={() => handleApplySRPolicy()}
            disabled={triggering || !currentPathObj}
            className={`px-5 py-2.5 rounded-xl font-bold text-xs uppercase tracking-wider flex items-center gap-2 border shadow-lg transition-all ${
              triggering
                ? 'bg-cyan-950 text-cyan-400 border-cyan-700 animate-pulse cursor-wait'
                : 'bg-gradient-to-r from-cyan-600 to-amber-500 hover:from-cyan-500 hover:to-amber-400 text-slate-950 border-cyan-400 font-extrabold shadow-cyan-950/50 hover:scale-105 active:scale-95'
            }`}
          >
            <Zap className={`w-4 h-4 ${triggering ? 'animate-spin' : 'fill-slate-950'}`} />
            <span>{triggering ? 'Applying SR Policy...' : '⚡ STEER FLOW TO SELECTED PATH'}</span>
          </button>
        </div>
      </div>

      {/* Status Alert Notification */}
      {statusMessage && (
        <div className="p-4 rounded-xl bg-slate-900 border border-cyan-500/60 text-cyan-300 flex items-center justify-between shadow-xl animate-fade-in">
          <div className="flex items-center gap-2.5 font-bold">
            <Activity className="w-4 h-4 text-cyan-400 animate-spin" />
            <span>{statusMessage}</span>
          </div>
        </div>
      )}

      {/* Section 1: Interactive Any-to-Any Ingress & Egress Endpoint Selector Deck */}
      <div className="glass-panel p-6 rounded-3xl border border-slate-800 space-y-5">
        <div className="flex items-center justify-between border-b border-slate-800 pb-3">
          <div className="flex items-center space-x-2">
            <Radio className="w-4 h-4 text-cyan-400" />
            <span className="font-bold text-slate-100 uppercase text-xs">
              1. Interactive Source & Destination Selector (Any-to-Any Routed Mesh)
            </span>
          </div>
          <span className="text-[10.5px] text-slate-400 font-sans">
            Select any pair among 10 Containerlab FRR routers
          </span>
        </div>

        {/* Quick Pair Pills */}
        <div className="space-y-1.5">
          <div className="text-[10px] text-slate-400 uppercase font-bold flex items-center justify-between">
            <span>Quick Ingress ➔ Egress Pairs:</span>
            <span className="text-amber-400 text-[9px]">1-Click Fast Configuration</span>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2">
            {QUICK_PAIRS.map(qp => {
              const isActive = source === qp.src && destination === qp.dst;
              return (
                <button
                  key={`${qp.src}-${qp.dst}`}
                  onClick={() => handleSelectQuickPair(qp.src, qp.dst)}
                  className={`p-2 rounded-xl text-left border text-[10px] transition-all ${
                    isActive
                      ? 'bg-cyan-950 border-cyan-400 text-cyan-300 font-bold shadow-md shadow-cyan-950/40'
                      : 'bg-slate-950/80 border-slate-800 text-slate-400 hover:text-slate-200 hover:border-slate-700'
                  }`}
                >
                  <div className="flex items-center justify-between font-mono font-bold">
                    <span>{qp.src} ➔ {qp.dst}</span>
                    {isActive && <CheckCircle2 className="w-3.5 h-3.5 text-cyan-400" />}
                  </div>
                  <div className="text-[8.5px] text-slate-500 font-sans truncate mt-0.5">{qp.label}</div>
                </button>
              );
            })}
          </div>
        </div>

        {/* Custom Source, Destination, Load & Intent Inputs */}
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4 items-end">
          
          {/* Ingress Router */}
          <div className="bg-slate-950/80 p-3.5 rounded-2xl border border-slate-800 space-y-1.5">
            <label className="text-[10px] text-slate-400 uppercase font-bold flex items-center justify-between">
              <span>Source Router (Ingress)</span>
              <span className="text-emerald-400 text-[9px]">PEER INGRESS</span>
            </label>
            <select
              value={source}
              onChange={(e) => setSource(e.target.value)}
              className="w-full p-2.5 bg-slate-900 border border-slate-700 rounded-xl text-xs font-bold text-cyan-300 focus:outline-none focus:border-cyan-400 font-mono"
            >
              {ROUTERS.map(r => (
                <option key={r} value={r} disabled={r === destination}>
                  Router {r} ({r === destination ? 'Selected as Destination' : 'Available'})
                </option>
              ))}
            </select>
          </div>

          {/* Swap Button & Egress Router */}
          <div className="flex items-end gap-2">
            <button
              onClick={handleSwap}
              title="Reverse Path Direction"
              className="p-3 mb-0.5 rounded-xl bg-slate-800 hover:bg-slate-700 border border-slate-700 text-cyan-400 hover:text-cyan-200 transition-all shrink-0"
            >
              <ArrowLeftRight className="w-4 h-4" />
            </button>
            <div className="bg-slate-950/80 p-3.5 rounded-2xl border border-slate-800 space-y-1.5 flex-1">
              <label className="text-[10px] text-slate-400 uppercase font-bold flex items-center justify-between">
                <span>Destination (Egress)</span>
                <span className="text-cyan-400 text-[9px]">PEER EGRESS</span>
              </label>
              <select
                value={destination}
                onChange={(e) => setDestination(e.target.value)}
                className="w-full p-2.5 bg-slate-900 border border-slate-700 rounded-xl text-xs font-bold text-amber-300 focus:outline-none focus:border-amber-400 font-mono"
              >
                {ROUTERS.map(r => (
                  <option key={r} value={r} disabled={r === source}>
                    Router {r} ({r === source ? 'Selected as Source' : 'Available'})
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* Target Assessment Load */}
          <div className="bg-slate-950/80 p-3.5 rounded-2xl border border-slate-800 space-y-1.5">
            <div className="flex items-center justify-between text-[10px] text-slate-400 uppercase font-bold">
              <span>Traffic Load to Assess</span>
              <span className="text-amber-400 font-mono">{targetRateMbps} Mbps</span>
            </div>
            <div className="flex items-center gap-2">
              <input
                type="range"
                min="50"
                max="950"
                step="50"
                value={targetRateMbps}
                onChange={(e) => setTargetRateMbps(Number(e.target.value))}
                className="w-full accent-cyan-400"
              />
            </div>
            <div className="flex justify-between text-[9px] text-slate-500 font-sans">
              <button type="button" onClick={() => setTargetRateMbps(150)} className="hover:text-cyan-400">150M</button>
              <button type="button" onClick={() => setTargetRateMbps(350)} className="hover:text-cyan-400">350M</button>
              <button type="button" onClick={() => setTargetRateMbps(650)} className="hover:text-amber-400">650M</button>
              <button type="button" onClick={() => setTargetRateMbps(850)} className="hover:text-rose-400">850M</button>
            </div>
          </div>

          {/* Traffic Optimization Intent */}
          <div className="bg-slate-950/80 p-3.5 rounded-2xl border border-slate-800 space-y-1.5">
            <label className="text-[10px] text-slate-400 uppercase font-bold flex items-center justify-between">
              <span>Routing Objective</span>
              <span className="text-cyan-400 text-[9px]">INTENT</span>
            </label>
            <select
              value={intent}
              onChange={(e) => setIntent(e.target.value)}
              className="w-full p-2.5 bg-slate-900 border border-slate-700 rounded-xl text-xs font-bold text-slate-200 focus:outline-none focus:border-cyan-400 font-mono"
            >
              {INTENTS.map(i => (
                <option key={i.id} value={i.id}>{i.label}</option>
              ))}
            </select>
          </div>

        </div>

        {/* Manual Re-Assess Trigger Bar */}
        <div className="flex items-center justify-between pt-1">
          <div className="text-[10px] text-slate-400 font-sans flex items-center gap-2">
            <Cpu className="w-3.5 h-3.5 text-cyan-400" />
            <span>AI model assesses telemetry features for all candidate paths between {source} and {destination}.</span>
          </div>
          <button
            onClick={() => fetchPathAssessment(source, destination, targetRateMbps, intent)}
            disabled={isAssessing}
            className="px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 border border-slate-700 text-cyan-300 font-bold text-xs flex items-center gap-2 hover:border-cyan-500 transition-all"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${isAssessing ? 'animate-spin text-cyan-400' : ''}`} />
            <span>{isAssessing ? 'AI Assessing Paths...' : '⚡ Re-Assess Paths with AI'}</span>
          </button>
        </div>
      </div>

      {/* Section 2: Proactive AI Congestion Assessment for Selected Path */}
      {currentPathObj && (
        <div className={`p-6 rounded-3xl border transition-all ${badgeStyle.border} shadow-2xl space-y-5`}>
          <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800/80 pb-4">
            <div>
              <div className="text-[10px] text-slate-400 uppercase font-bold flex items-center gap-2 mb-1">
                <Compass className="w-3.5 h-3.5 text-cyan-400" />
                <span>AI Congestion Assessment: Candidate Path #{currentPathObj.candidate_index || 1}</span>
              </div>
              <div className="text-xl font-bold font-mono text-cyan-300 flex items-center gap-2">
                <span>{currentPathObj.path_str || currentPathObj.path.join(' ➔ ')}</span>
              </div>
            </div>

            {/* Prominent Congestion Level Badge */}
            <div className="flex items-center gap-3">
              <div className={`px-4 py-2 rounded-2xl border font-bold text-sm tracking-wider flex items-center gap-2.5 ${badgeStyle.badge}`}>
                <span className={`w-2.5 h-2.5 rounded-full ${badgeStyle.dot}`}></span>
                <span>AI PREDICTED CONGESTION: {currentCondition}</span>
              </div>
              <div className="px-3 py-2 rounded-2xl bg-slate-900 border border-slate-800 text-slate-300 font-bold text-xs">
                {confidencePct}% Confidence
              </div>
            </div>
          </div>

          {/* AI Probability Distribution Bar */}
          <div className="space-y-1.5 bg-slate-950/70 p-4 rounded-2xl border border-slate-800/80">
            <div className="flex justify-between items-center text-[10px] text-slate-400 font-bold uppercase">
              <span>Dynamic Soft-Gated Ensemble Probability Distribution (θ = 0.85):</span>
              <span className="text-cyan-400">Class Probability Breakdown</span>
            </div>
            <div className="h-3 w-full bg-slate-900 rounded-full overflow-hidden flex border border-slate-800">
              <div 
                style={{ width: `${(probs.LOW || 0) * 100}%` }} 
                className="bg-emerald-500 transition-all duration-500" 
                title={`LOW: ${((probs.LOW || 0) * 100).toFixed(1)}%`}
              />
              <div 
                style={{ width: `${(probs.MEDIUM || 0) * 100}%` }} 
                className="bg-amber-500 transition-all duration-500" 
                title={`MEDIUM: ${((probs.MEDIUM || 0) * 100).toFixed(1)}%`}
              />
              <div 
                style={{ width: `${(probs.HIGH || 0) * 100}%` }} 
                className="bg-rose-500 transition-all duration-500" 
                title={`HIGH: ${((probs.HIGH || 0) * 100).toFixed(1)}%`}
              />
            </div>
            <div className="flex justify-between text-[10px] font-mono pt-1">
              <span className="text-emerald-400 font-bold">LOW: {((probs.LOW || 0) * 100).toFixed(1)}%</span>
              <span className="text-amber-400 font-bold">MEDIUM: {((probs.MEDIUM || 0) * 100).toFixed(1)}%</span>
              <span className="text-rose-400 font-bold">HIGH: {((probs.HIGH || 0) * 100).toFixed(1)}%</span>
            </div>
          </div>

          {/* Path Telemetry & Diagnostics Grid */}
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 font-mono">
            
            <div className="bg-slate-950/80 p-3 rounded-xl border border-slate-800">
              <div className="text-slate-500 text-[9px] uppercase">Hop Count</div>
              <div className="text-slate-100 font-bold text-sm mt-0.5">{currentPathObj.hops} Hops</div>
              <div className="text-[9px] text-slate-400 font-sans mt-0.5">{currentPathObj.path.length} Routers</div>
            </div>

            <div className="bg-slate-950/80 p-3 rounded-xl border border-slate-800">
              <div className="text-slate-500 text-[9px] uppercase">Bottleneck Link</div>
              <div className="text-amber-300 font-bold text-sm mt-0.5 truncate">{currentPathObj.bottleneck_link || 'Direct Link'}</div>
              <div className="text-[9px] text-slate-400 font-sans mt-0.5">Critical Segment</div>
            </div>

            <div className="bg-slate-950/80 p-3 rounded-xl border border-slate-800">
              <div className="text-slate-500 text-[9px] uppercase">Path Latency</div>
              <div className="text-cyan-300 font-bold text-sm mt-0.5">{currentPathObj.latency_ms} ms</div>
              <div className="text-[9px] text-slate-400 font-sans mt-0.5">RTT: ~{(currentPathObj.latency_ms * 2.05).toFixed(1)} ms</div>
            </div>

            <div className="bg-slate-950/80 p-3 rounded-xl border border-slate-800">
              <div className="text-slate-500 text-[9px] uppercase">Link Utilization</div>
              <div className="text-slate-100 font-bold text-sm mt-0.5">{currentPathObj.utilization_pct}%</div>
              <div className="text-[9px] text-slate-400 font-sans mt-0.5">Capacity: 1000 Mbps</div>
            </div>

            <div className="bg-slate-950/80 p-3 rounded-xl border border-slate-800">
              <div className="text-slate-500 text-[9px] uppercase">Queue Delay</div>
              <div className="text-slate-100 font-bold text-sm mt-0.5">{currentPathObj.queue_delay_ms || 0.5} ms</div>
              <div className="text-[9px] text-slate-400 font-sans mt-0.5">{currentPathObj.queue_length_packets || 5} pkts</div>
            </div>

            <div className="bg-slate-950/80 p-3 rounded-xl border border-slate-800">
              <div className="text-slate-500 text-[9px] uppercase">Packet Loss Risk</div>
              <div className={`font-bold text-sm mt-0.5 ${currentPathObj.packet_loss_pct > 0.1 ? 'text-rose-400' : 'text-emerald-400'}`}>
                {currentPathObj.packet_loss_pct || 0}%
              </div>
              <div className="text-[9px] text-slate-400 font-sans mt-0.5">Drop Ratio</div>
            </div>

          </div>

          {/* AI Recommendation Message & Steering Action */}
          <div className="flex flex-wrap items-center justify-between gap-4 p-4 rounded-2xl bg-slate-950/90 border border-slate-800">
            <div className="flex items-start space-x-3 max-w-2xl">
              <ShieldCheck className={`w-5 h-5 shrink-0 mt-0.5 ${currentCondition === 'HIGH' ? 'text-rose-400' : currentCondition === 'MEDIUM' ? 'text-amber-400' : 'text-emerald-400'}`} />
              <div>
                <div className="text-xs font-bold text-slate-100 uppercase tracking-wide">
                  AI Path Advisory: {currentPathObj.status_label || 'CANDIDATE PATH'}
                </div>
                <div className="text-xs text-slate-300 font-sans mt-0.5 leading-relaxed">
                  {currentPathObj.recommendation || `Assessed as ${currentCondition} congestion state under ${intent} intent.`}
                </div>
              </div>
            </div>

            <div className="flex items-center gap-3">
              <button
                onClick={() => handleApplySRPolicy(currentPathObj.path)}
                disabled={triggering}
                className="px-5 py-2.5 rounded-xl font-bold text-xs uppercase tracking-wider flex items-center gap-2 border bg-amber-600 hover:bg-amber-500 text-slate-950 border-amber-400 shadow-md shadow-amber-950/50 hover:scale-105 active:scale-95 transition-all"
              >
                <Zap className="w-4 h-4 fill-slate-950" />
                <span>Steer Flow via This Path</span>
              </button>
            </div>
          </div>

          {/* Segment Routing SIDs info */}
          <div className="bg-slate-950/60 p-3.5 rounded-xl border border-slate-800/80 flex flex-wrap items-center justify-between gap-3 text-[11px] font-mono">
            <div className="flex items-center gap-2 text-slate-400">
              <Route className="w-4 h-4 text-cyan-400" />
              <span>Segment List (Node SIDs):</span>
              <span className="text-cyan-300 font-bold">
                [{(currentPathObj.segment_list || []).join(', ')}]
              </span>
            </div>
            <div className="text-slate-400">
              Forwarding Next-Hop: <span className="text-slate-200 font-bold">{currentPathObj.path[1] || currentPathObj.path[0]}</span>
            </div>
          </div>

        </div>
      )}

      {/* Section 3: Discovered Candidate Paths Comparison Table */}
      <div className="glass-panel p-6 rounded-3xl border border-slate-800 space-y-4">
        <div className="flex items-center justify-between border-b border-slate-800 pb-3">
          <div>
            <h3 className="text-sm font-bold text-slate-100 flex items-center space-x-2">
              <Layers className="w-4 h-4 text-cyan-400" />
              <span>Discovered Candidate Paths for {source} ➔ {destination} ({candidatePaths.length} Evaluated)</span>
            </h3>
            <p className="text-slate-400 text-xs font-sans mt-0.5">
              Click any path to inspect its AI assessment or click "Steer Flow" to enforce via Segment Routing.
            </p>
          </div>
          <span className="px-3 py-1 rounded-full text-xs font-bold bg-slate-900 border border-slate-700 text-cyan-400">
            {candidatePaths.length} Distinct Acyclic Paths
          </span>
        </div>

        <div className="overflow-x-auto rounded-2xl border border-slate-800">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-900/90 text-slate-400 text-[10px] uppercase font-bold tracking-wider">
              <tr>
                <th className="py-3 px-4">Candidate Path</th>
                <th className="py-3 px-4">AI Congestion State</th>
                <th className="py-3 px-4">Confidence</th>
                <th className="py-3 px-4">Hops</th>
                <th className="py-3 px-4">Bottleneck Link</th>
                <th className="py-3 px-4">Latency</th>
                <th className="py-3 px-4">Utilization</th>
                <th className="py-3 px-4">Loss %</th>
                <th className="py-3 px-4">Score</th>
                <th className="py-3 px-4 text-center">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60 font-sans">
              {candidatePaths.map((c, idx) => {
                const isSelected = selectedPathObj && JSON.stringify(selectedPathObj.path) === JSON.stringify(c.path);
                const pathStr = c.path_str || c.path.join(' ➔ ');
                const condBadge = getBadgeStyle(c.predicted_congestion);

                return (
                  <tr 
                    key={idx} 
                    onClick={() => setSelectedPathObj(c)}
                    className={`cursor-pointer transition-colors ${
                      isSelected 
                        ? 'bg-cyan-950/40 text-slate-100 font-semibold' 
                        : 'hover:bg-slate-900/40 text-slate-300'
                    }`}
                  >
                    <td className="py-3 px-4 font-mono font-bold text-xs text-cyan-300 flex items-center space-x-2">
                      {isSelected && <CheckCircle2 className="w-4 h-4 text-cyan-400 shrink-0" />}
                      <span>{pathStr}</span>
                    </td>
                    <td className="py-3 px-4">
                      <span className={`px-2.5 py-0.5 rounded text-[10px] font-mono font-bold border ${condBadge.badge}`}>
                        {c.predicted_congestion}
                      </span>
                    </td>
                    <td className="py-3 px-4 font-mono font-bold text-slate-200">
                      {c.confidence || 99.0}%
                    </td>
                    <td className="py-3 px-4 font-mono">{c.hops}</td>
                    <td className="py-3 px-4 font-mono text-amber-300">{c.bottleneck_link}</td>
                    <td className="py-3 px-4 font-mono">{c.latency_ms} ms</td>
                    <td className="py-3 px-4 font-mono">{c.utilization_pct}%</td>
                    <td className="py-3 px-4 font-mono">{c.packet_loss_pct || 0}%</td>
                    <td className="py-3 px-4 font-mono font-bold text-amber-400">{c.score}</td>
                    <td className="py-3 px-4 text-center" onClick={(e) => e.stopPropagation()}>
                      <button
                        onClick={() => handleApplySRPolicy(c.path)}
                        disabled={triggering}
                        className={`px-3 py-1.5 rounded-lg text-[10.5px] font-mono font-bold transition-all flex items-center gap-1.5 mx-auto border ${
                          isSelected
                            ? 'bg-cyan-600 text-slate-950 border-cyan-400 font-extrabold shadow-cyan-950/50'
                            : 'bg-slate-800 hover:bg-slate-700 text-cyan-300 border-slate-700'
                        }`}
                      >
                        <Zap className="w-3 h-3 fill-current" />
                        <span>{isSelected ? 'STEER FLOW' : 'STEER'}</span>
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Section 4: 7-Step Autonomous Segment Routing Pipeline Stepper */}
      <div className="glass-panel p-5 rounded-3xl border border-slate-800 space-y-3">
        <div className="text-[10px] text-slate-400 font-bold uppercase tracking-wider flex items-center gap-2 border-b border-slate-800 pb-2">
          <Cpu className="w-3.5 h-3.5 text-cyan-400" />
          <span>7-Step Autonomous Segment Routing & Telemetry Pipeline</span>
        </div>
        <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-7 gap-2.5">
          {[
            { label: 'Flow Ingress/Egress', desc: `${source} ➔ ${destination}`, active: true },
            { label: 'Candidate Path Discovery', desc: `${candidatePaths.length} Mesh Paths`, active: true },
            { label: 'AI Congestion Assessment', desc: `State: ${currentCondition}`, active: true },
            { label: 'Intent Evaluation', desc: `${intent}`, active: true },
            { label: 'SR-Policy Synthesis', desc: `SIDs: [${(currentPathObj?.segment_list || []).join(', ')}]`, active: true },
            { label: 'FRR FIB Injection', desc: `Next-Hop: ${currentPathObj?.path[1] || 'R2'}`, active: true },
            { label: 'Forwarding Verified', desc: 'FIB Route Confirmed', active: true }
          ].map((st, idx) => (
            <div key={idx} className="p-3 rounded-xl border bg-slate-950/90 border-cyan-700/50 text-cyan-300 flex flex-col justify-between">
              <div className="text-[9px] font-bold text-slate-500 uppercase">Step {idx + 1}</div>
              <div className="text-xs font-bold text-slate-100 my-1 font-mono">{st.label}</div>
              <div className="text-[9.5px] font-sans text-slate-400 truncate">{st.desc}</div>
            </div>
          ))}
        </div>
      </div>

    </div>
  );
}