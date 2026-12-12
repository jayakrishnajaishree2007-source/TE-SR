import React, { useState } from 'react';
import MainLayout from './layouts/MainLayout';

import Overview from './pages/Overview';
import Topology from './pages/Topology';
import Telemetry from './pages/Telemetry';
import AIPrediction from './pages/AIPrediction';
import XGBoostTraining from './pages/XGBoostTraining';
import RandomForestTraining from './pages/RandomForestTraining';
import MLPTraining from './pages/MLPTraining';
import HybridModel from './pages/HybridModel';
import ModelComparison from './pages/ModelComparison';
import PathEngine from './pages/PathEngine';
import ISISRouting from './pages/ISISRouting';
import Intents from './pages/Intents';
import PolicyManagement from './pages/PolicyManagement';
import Assurance from './pages/Assurance';
import IntentWorkflow from './pages/IntentWorkflow';
import AICopilot from './pages/AICopilot';
import LinkForecast from './pages/LinkForecast';
import LiveDemo from './pages/LiveDemo';
import System from './pages/System';

import { LiveTelemetryProvider } from './context/LiveTelemetryContext';
import {
  INITIAL_NODES,
  INITIAL_LINKS,
  MOCK_AI_METRICS,
  MOCK_SR_POLICY,
} from './data/topologyData';

export default function App() {
  const [activeTab, setActiveTab] = useState('overview');
  const [nodes] = useState(INITIAL_NODES);
  const [links] = useState(INITIAL_LINKS);
  const [isRerouted, setIsRerouted] = useState(false);

  const handleToggleReroute = () => {
    setIsRerouted(prev => !prev);
  };

  const handleResetDemo = () => {
    setIsRerouted(false);
  };

  return (
    <LiveTelemetryProvider>
      <MainLayout
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        isRerouted={isRerouted}
        onResetDemo={handleResetDemo}
      >
        {activeTab === 'overview' && (
          <Overview
            nodes={nodes}
            links={links}
            isRerouted={isRerouted}
            onToggleReroute={handleToggleReroute}
            aiMetrics={MOCK_AI_METRICS}
            srPolicy={MOCK_SR_POLICY}
          />
        )}

        {activeTab === 'topology' && (
          <Topology
            nodes={nodes}
            links={links}
            isRerouted={isRerouted}
            onToggleReroute={handleToggleReroute}
          />
        )}

        {activeTab === 'telemetry' && <Telemetry />}

        {(activeTab === 'prediction' || activeTab === 'ai') && (
          <AIPrediction
            aiMetrics={MOCK_AI_METRICS}
            isRerouted={isRerouted}
          />
        )}

        {activeTab === 'training' && <XGBoostTraining />}
        {activeTab === 'rf-training' && <RandomForestTraining />}
        {activeTab === 'mlp-training' && <MLPTraining />}
        {activeTab === 'hybrid' && <HybridModel />}
        {activeTab === 'comparison' && <ModelComparison />}

        {activeTab === 'forecast' && <LinkForecast />}
        {activeTab === 'demo' && <LiveDemo />}

        {activeTab === 'segment-routing' && <PathEngine />}
        {activeTab === 'isis' && <ISISRouting />}

        {activeTab === 'intents' && <Intents />}
        {activeTab === 'policies' && <PolicyManagement />}
        {activeTab === 'assurance' && <Assurance />}
        {activeTab === 'workflow' && <IntentWorkflow onOpenIntents={() => setActiveTab('intents')} />}
        {(activeTab === 'copilot' || activeTab === 'agent') && <AICopilot />}

        {(activeTab === 'events' || activeTab === 'system') && <System />}
      </MainLayout>
    </LiveTelemetryProvider>
  );
}
