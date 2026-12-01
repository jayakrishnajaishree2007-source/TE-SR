import React, { useState, useEffect, useMemo } from 'react';
import Sidebar from './components/Sidebar';
import TrafficGeneratorPage from './pages/TrafficGeneratorPage';
import LiveTrafficPage from './pages/LiveTrafficPage';
import TelemetryPage from './pages/TelemetryPage';
import { findShortestPath, ADJACENCY_MAP, DEFAULT_FLOW } from './data/topologyData';
import { Radio, Zap } from 'lucide-react';

const API_URL = 'http://localhost:8000';

export default function App() {
  const [activeTab, setActiveTab] = useState('generator'); // Default to main Traffic Generator tab

  // Authoritative user flow selections (never silently overwritten)
  const [source, setSource] = useState(DEFAULT_FLOW[0]);
  const [destination, setDestination] = useState(DEFAULT_FLOW[1]);
  const [pathMode, setPathMode] = useState('AUTO');
  const [manualPath, setManualPath] = useState([]);

  // Traffic parameters (Default to PROGRESSIVE AUTOMATIC RAMP)
  const [protocol, setProtocol] = useState('tcp');
  const [rateMbps, setRateMbps] = useState(300);
  const [durationSec, setDurationSec] = useState(180);
  const [trafficMode, setTrafficMode] = useState('AUTOMATIC');
  const [autoPattern, setAutoPattern] = useState('RAMP_UP');

  // Automatic Progressive Ramp parameters
  const [initialRate, setInitialRate] = useState(100);
  const [rateIncrement, setRateIncrement] = useState(100);
  const [stepInterval, setStepInterval] = useState(15);
  const [maxRate, setMaxRate] = useState(800);
  
  // Custom schedule table rows
  const [customSchedule, setCustomSchedule] = useState([
    { stage: 1, rate: 100, intervalSec: 15 },
    { stage: 2, rate: 250, intervalSec: 15 },
    { stage: 3, rate: 450, intervalSec: 15 },
    { stage: 4, rate: 650, intervalSec: 15 },
    { stage: 5, rate: 800, intervalSec: 15 }
  ]);

  const [bufferSize, setBufferSize] = useState('256K');
  const [startDelaySec, setStartDelaySec] = useState(0);

  // Runtime State
  const [isRunning, setIsRunning] = useState(false);
  const [isPaused, setIsPaused] = useState(false);
  const [loading, setLoading] = useState(false);
  const [jobStatus, setJobStatus] = useState(null);
  
  // Live Telemetry & Prediction State
  const [telemetryState, setTelemetryState] = useState({
    isLive: false,
    features: null,
    prediction: null,
    probabilities: null,
    rate_mbps: 0,
    current_stage: 1,
    total_stages: 8
  });

  // History tracking for trend charts & prediction timeline
  const [trafficTrendHistory, setTrafficTrendHistory] = useState([]);
  const [predictionTimeline, setPredictionTimeline] = useState([]);

  // Calculate forward path strictly between the selected source and destination
  const nodePath = useMemo(() => {
    if (!source || !destination) return [];
    if (source === destination) return [source];
    if (pathMode === 'AUTO') {
      return findShortestPath(source, destination);
    }
    return (manualPath.length > 0 && manualPath[0] === source && manualPath[manualPath.length - 1] === destination)
      ? manualPath
      : findShortestPath(source, destination);
  }, [source, destination, pathMode, manualPath]);

  // Synchronize flow selection with backend so Website 1 and Website 2 stay in sync
  useEffect(() => {
    if (source && destination && source !== destination && !isRunning) {
      fetch(`${API_URL}/flow/select`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ source, destination, path: nodePath })
      }).catch(() => {});
    }
  }, [source, destination, nodePath, isRunning]);

  // Handle topology router node clicks without destroying existing selections
  const handleNodeClick = (nodeId) => {
    if (isRunning) return;

    if (pathMode === 'AUTO') {
      if (!source) {
        setSource(nodeId);
        setManualPath([]);
      } else if (source && !destination) {
        if (nodeId === source) {
          setSource('');
        } else {
          setDestination(nodeId);
          setManualPath([]);
        }
      } else {
        // Both source and destination exist:
        if (nodeId === source) {
          setSource('');
        } else if (nodeId === destination) {
          setDestination('');
        } else {
          // Setting new destination while preserving source
          setDestination(nodeId);
          setManualPath([]);
        }
      }
    } else {
      // MANUAL PATH MODE: Step-by-step path builder
      if (manualPath.length === 0) {
        setSource(nodeId);
        setManualPath([nodeId]);
      } else {
        const lastNode = manualPath[manualPath.length - 1];
        if (nodeId === lastNode) return;

        const neighbors = ADJACENCY_MAP[lastNode] || [];
        if (neighbors.includes(nodeId)) {
          const newPath = [...manualPath, nodeId];
          setManualPath(newPath);
          setDestination(nodeId);
        } else {
          alert(`Invalid step: ${nodeId} is not directly connected to ${lastNode}. Follow physical topology links!`);
        }
      }
    }
  };

  const handleClearSelection = () => {
    if (isRunning) return;
    setSource('');
    setDestination('');
    setManualPath([]);
  };

  const handleSetSource = (nodeId) => {
    if (isRunning) return;
    setSource(nodeId);
    setManualPath([]);
  };

  const handleSetDestination = (nodeId) => {
    if (isRunning) return;
    setDestination(nodeId);
    setManualPath([]);
  };

  // Poll live backend status & telemetry (Never overwrites user selected source/destination)
  useEffect(() => {
    let isMounted = true;

    const fetchLiveState = async () => {
      try {
        const statusRes = await fetch(`${API_URL}/traffic/status`);
        let currentJob = null;
        if (statusRes.ok) {
          const statusData = await statusRes.json();
          if (isMounted) {
            currentJob = statusData;
            setJobStatus(statusData);
            if (statusData.status === 'RUNNING') {
              setIsRunning(true);
              setIsPaused(false);
            } else if (statusData.status === 'PAUSED') {
              setIsRunning(true);
              setIsPaused(true);
            } else if (statusData.status === 'COMPLETED' || statusData.status === 'STOPPED') {
              setIsRunning(false);
              setIsPaused(false);
            }
          }
        }

        const res = await fetch(`${API_URL}/telemetry/live`);
        if (!res.ok) return;
        const data = await res.json();

        if (!isMounted) return;

        if (data.is_live && data.features) {
          let predLabel = data.prediction || 'LOW';
          let predProbs = data.probabilities || { LOW: 1.0, MEDIUM: 0.0, HIGH: 0.0 };
          let multiModels = data.multi_model_predictions || null;

          try {
            const predRes = await fetch(`${API_URL}/predict`, {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify(data.features)
            });
            if (predRes.ok) {
              const predData = await predRes.json();
              if (predData?.prediction) {
                predLabel = predData.prediction;
                predProbs = predData.probabilities || predProbs;
              }
            }
          } catch (e) {
            // fallback to telemetry data
          }

          if (isMounted) {
            setTelemetryState({
              isLive: true,
              features: data.features,
              prediction: predLabel,
              probabilities: predProbs,
              models: multiModels,
              rate_mbps: data.rate_mbps,
              mode: data.mode,
              source: data.source || source,
              destination: data.destination || destination,
              path: data.path || nodePath,
              current_stage: currentJob?.current_stage || data.current_stage || 1,
              total_stages: currentJob?.total_stages || data.total_stages || 8
            });

            const nowStr = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
            const currentTarget = data.rate_mbps || (currentJob?.rate_mbps) || rateMbps;
            const measured = data.features.throughput_mbps || (currentTarget * 0.98);

            setTrafficTrendHistory(prev => {
              const updated = [...prev, { timeStr: nowStr, targetRate: currentTarget, measuredThroughput: measured }];
              return updated.slice(-40);
            });

            setPredictionTimeline(prev => {
              const updated = [...prev, {
                timeStr: nowStr,
                targetRate: currentTarget,
                measured,
                util: data.features.link_utilization_pct || 0,
                prediction: predLabel,
                probHigh: predProbs?.HIGH || 0
              }];
              return updated.slice(-40);
            });
          }
          return;
        }

        if (isMounted && !data.is_live && !isRunning) {
          setTelemetryState({
            isLive: false,
            features: null,
            prediction: null,
            probabilities: null,
            rate_mbps: 0,
            current_stage: 1,
            total_stages: 8
          });
        }
      } catch (err) {
        if (isMounted) {
          setTelemetryState(prev => ({ ...prev, isLive: false }));
        }
      }
    };

    fetchLiveState();
    const interval = setInterval(fetchLiveState, 1500);

    return () => {
      isMounted = false;
      clearInterval(interval);
    };
  }, [rateMbps, isRunning, source, destination, nodePath]);

  // Start Traffic API Call using EXACT selected source and destination
  const handleStartTraffic = async () => {
    if (!source || !destination) {
      alert('Please select both a Source and a Destination router before starting traffic.');
      return;
    }
    if (source === destination) {
      alert('Source Router and Destination Router must be different. Please select different endpoints.');
      return;
    }
    if (nodePath.length < 2) {
      alert(`No valid forwarding path found between ${source} and ${destination}.`);
      return;
    }

    setLoading(true);

    try {
      let payloadMode = "MANUAL";
      let payloadRate = Number(rateMbps) || 300;
      let payloadInc = Number(rateIncrement) || 100;
      let payloadInterval = Number(stepInterval) || 15;
      let payloadMax = Number(maxRate) || 800;

      if (trafficMode === 'AUTOMATIC') {
        payloadMode = autoPattern;
        if (autoPattern === 'RAMP_UP') {
          payloadRate = Number(initialRate) || 100;
          payloadInc = Number(rateIncrement) || 100;
          payloadInterval = Number(stepInterval) || 15;
          payloadMax = Number(maxRate) || 800;
        } else if (autoPattern === 'CUSTOM' && customSchedule.length > 0) {
          payloadRate = customSchedule[0].rate;
          payloadInc = (customSchedule[1]?.rate || 200) - customSchedule[0].rate;
          payloadInterval = customSchedule[0].intervalSec || 15;
          payloadMax = customSchedule[customSchedule.length - 1].rate;
        }
      }

      const payload = {
        source,              // User-selected source
        destination,         // User-selected destination
        protocol,
        mode: payloadMode,
        duration_sec: durationSec,
        rate_mbps: payloadRate,
        initial_rate: payloadRate,
        rate_increment_mbps: payloadInc,
        step_interval_sec: payloadInterval,
        max_rate_mbps: payloadMax,
        path: nodePath
      };

      const res = await fetch(`${API_URL}/traffic/start`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });

      if (!res.ok) {
        const err = await res.json();
        alert(`Failed to start traffic: ${err.detail || 'Unknown error'}`);
        return;
      }

      const data = await res.json();
      setJobStatus(data);
      setIsRunning(true);
      setIsPaused(false);
      setTrafficTrendHistory([]);
      setPredictionTimeline([]);
    } catch (err) {
      alert(`Error connecting to traffic controller: ${err.message}`);
    } finally {
      setLoading(false);
    }
  };

  // Pause Traffic API Call
  const handlePauseTraffic = async () => {
    setLoading(true);
    try {
      const res = await fetch(`${API_URL}/traffic/pause`, { method: 'POST' });
      if (res.ok) {
        setIsPaused(true);
      }
    } catch (err) {
      console.error('Error pausing traffic:', err);
    } finally {
      setLoading(false);
    }
  };

  // Resume Traffic API Call
  const handleResumeTraffic = async () => {
    setLoading(true);
    try {
      const res = await fetch(`${API_URL}/traffic/resume`, { method: 'POST' });
      if (res.ok) {
        setIsPaused(false);
      }
    } catch (err) {
      console.error('Error resuming traffic:', err);
    } finally {
      setLoading(false);
    }
  };

  // Stop Traffic API Call
  const handleStopTraffic = async () => {
    setLoading(true);
    try {
      await fetch(`${API_URL}/traffic/stop`, { method: 'POST' });
      setIsRunning(false);
      setIsPaused(false);
      setTelemetryState({
        isLive: false,
        features: null,
        prediction: null,
        probabilities: null,
        rate_mbps: 0,
        current_stage: 1,
        total_stages: 8
      });
    } catch (err) {
      console.error('Error stopping traffic:', err);
    } finally {
      setLoading(false);
    }
  };

  // Titles mapping for persistent header
  const titles = {
    generator: { title: 'TRAFFIC GENERATION CONTROL CENTER', sub: 'Realistic Progressive Traffic Ramp, Live Metrics & Stage Execution' },
    live: { title: 'LIVE TRAFFIC FLOW RUNNER', sub: 'Active Progressive Execution Runner, Real-Time Chart & Stages' },
    telemetry: { title: 'REAL NETWORK TELEMETRY', sub: 'Interface Diagnostics, Bandwidth Counters & Link Performance' }
  };

  const currentHeader = titles[activeTab] || titles.generator;

  return (
    <div className="flex h-screen bg-[#060913] text-slate-100 font-mono overflow-hidden">
      
      {/* Persistent Left Sidebar Navigation */}
      <Sidebar activeTab={activeTab} setActiveTab={setActiveTab} />

      {/* Main Right Content Area */}
      <div className="flex-1 flex flex-col h-screen overflow-y-auto">
        
        {/* Top Header Bar */}
        <header className="p-5 border-b border-slate-800/80 bg-[#090d17]/80 backdrop-blur-md sticky top-0 z-30 flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-base font-bold tracking-wider text-slate-100 uppercase">
              {currentHeader.title}
            </h1>
            <p className="text-xs text-slate-400 font-sans">
              {currentHeader.sub}
            </p>
          </div>

          <div className="flex items-center space-x-3 text-xs">
            <span className={`px-3 py-1.5 rounded-full border font-bold flex items-center space-x-1.5 ${
              isRunning 
                ? isPaused 
                  ? 'bg-amber-950 text-amber-300 border-amber-800'
                  : 'bg-emerald-950 text-emerald-300 border-emerald-800 animate-pulse' 
                : 'bg-slate-900 text-slate-400 border-slate-800'
            }`}>
              <Radio className={`w-3.5 h-3.5 ${isRunning && !isPaused ? 'text-emerald-400 animate-pulse' : 'text-slate-500'}`} />
              <span>{isRunning ? (isPaused ? `RAMP PAUSED: ${source} → ${destination}` : `RAMP ACTIVE: ${source} → ${destination}`) : (source && destination ? `SELECTED: ${source} → ${destination}` : 'STANDBY')}</span>
            </span>
          </div>
        </header>

        {/* Dynamic Main Section Rendering */}
        <main className="p-6 flex-1 space-y-6">
          {activeTab === 'generator' && (
            <TrafficGeneratorPage
              source={source}
              setSource={handleSetSource}
              destination={destination}
              setDestination={handleSetDestination}
              nodePath={nodePath}
              pathMode={pathMode}
              setPathMode={setPathMode}
              protocol={protocol}
              setProtocol={setProtocol}
              rateMbps={rateMbps}
              setRateMbps={setRateMbps}
              durationSec={durationSec}
              setDurationSec={setDurationSec}
              trafficMode={trafficMode}
              setTrafficMode={setTrafficMode}
              autoPattern={autoPattern}
              setAutoPattern={setAutoPattern}
              initialRate={initialRate}
              setInitialRate={setInitialRate}
              rateIncrement={rateIncrement}
              setRateIncrement={setRateIncrement}
              stepInterval={stepInterval}
              setStepInterval={setStepInterval}
              maxRate={maxRate}
              setMaxRate={setMaxRate}
              customSchedule={customSchedule}
              setCustomSchedule={setCustomSchedule}
              bufferSize={bufferSize}
              setBufferSize={setBufferSize}
              startDelaySec={startDelaySec}
              setStartDelaySec={setStartDelaySec}
              isRunning={isRunning}
              isPaused={isPaused}
              loading={loading}
              jobStatus={jobStatus}
              telemetryState={telemetryState}
              trafficTrendHistory={trafficTrendHistory}
              predictionTimeline={predictionTimeline}
              onStartTraffic={handleStartTraffic}
              onPauseTraffic={handlePauseTraffic}
              onResumeTraffic={handleResumeTraffic}
              onStopTraffic={handleStopTraffic}
              onClearSelection={handleClearSelection}
              handleNodeClick={handleNodeClick}
            />
          )}

          {activeTab === 'live' && (
            <LiveTrafficPage
              telemetryState={telemetryState}
              isRunning={isRunning}
              jobStatus={jobStatus}
              trafficTrendHistory={trafficTrendHistory}
              predictionTimeline={predictionTimeline}
              onPauseTraffic={handlePauseTraffic}
              onResumeTraffic={handleResumeTraffic}
              onStopTraffic={handleStopTraffic}
              onNavigateToGenerator={() => setActiveTab('generator')}
            />
          )}

          {activeTab === 'telemetry' && (
            <TelemetryPage telemetryState={telemetryState} />
          )}
        </main>

      </div>

    </div>
  );
}
