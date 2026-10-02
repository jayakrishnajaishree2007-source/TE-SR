import React from 'react';
import TopologyCanvas from '../components/TopologyCanvas';
import TrafficControlPanel from '../components/TrafficControlPanel';
import LiveExecutionDashboard from '../components/LiveExecutionDashboard';

export default function TrafficGeneratorPage({
  source,
  setSource,
  destination,
  setDestination,
  nodePath,
  pathMode,
  setPathMode,
  protocol,
  setProtocol,
  rateMbps,
  setRateMbps,
  durationSec,
  setDurationSec,
  trafficMode,
  setTrafficMode,
  autoPattern,
  setAutoPattern,
  initialRate,
  setInitialRate,
  rateIncrement,
  setRateIncrement,
  stepInterval,
  setStepInterval,
  maxRate,
  setMaxRate,
  customSchedule,
  setCustomSchedule,
  bufferSize,
  setBufferSize,
  startDelaySec,
  setStartDelaySec,
  isRunning,
  isPaused,
  loading,
  jobStatus,
  telemetryState,
  trafficTrendHistory,
  predictionTimeline,
  onStartTraffic,
  onPauseTraffic,
  onResumeTraffic,
  onStopTraffic,
  onClearSelection,
  handleNodeClick
}) {
  return (
    <div className="space-y-6">
      
      {/* Top Section: Interactive Topology + Controls Panel */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        
        {/* Left Column: Interactive 10-Router Topology Canvas (7 cols) */}
        <div className="lg:col-span-7">
          <TopologyCanvas
            source={source}
            setSource={setSource}
            destination={destination}
            setDestination={setDestination}
            nodePath={nodePath}
            pathMode={pathMode}
            setPathMode={setPathMode}
            onNodeClick={handleNodeClick}
            onClearSelection={onClearSelection}
            isRunning={isRunning}
            telemetryState={telemetryState}
          />
        </div>

        {/* Right Column: Traffic Generation Controls Panel (5 cols) */}
        <div className="lg:col-span-5">
          <TrafficControlPanel
            source={source}
            setSource={setSource}
            destination={destination}
            setDestination={setDestination}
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
            onStartTraffic={onStartTraffic}
            onPauseTraffic={onPauseTraffic}
            onResumeTraffic={onResumeTraffic}
            onStopTraffic={onStopTraffic}
            onClearSelection={onClearSelection}
          />
        </div>

      </div>

      {/* Bottom Section: Live Execution Dashboard (Shown when active or running) */}
      {(isRunning || isPaused || telemetryState?.isLive) && (
        <div className="pt-2">
          <LiveExecutionDashboard
            jobStatus={jobStatus}
            telemetryState={telemetryState}
            trafficTrendHistory={trafficTrendHistory}
            predictionTimeline={predictionTimeline}
            onPauseTraffic={onPauseTraffic}
            onResumeTraffic={onResumeTraffic}
            onStopTraffic={onStopTraffic}
          />
        </div>
      )}

    </div>
  );
}
