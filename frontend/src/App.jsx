import React, { useState } from 'react';
import MainLayout from './layouts/MainLayout';

import Overview from './pages/Overview';
import Intents from './pages/Intents';
import IntentWorkflow from './pages/IntentWorkflow';
import AICopilot from './pages/AICopilot';
import XGBoostTraining from './pages/XGBoostTraining';
import RandomForestTraining from './pages/RandomForestTraining';
import MLPTraining from './pages/MLPTraining';
import HybridModel from './pages/HybridModel';
import ModelComparison from './pages/ModelComparison';
import ISISRouting from './pages/ISISRouting';
import Topology from './pages/Topology';
import Telemetry from './pages/Telemetry';
import AIPrediction from './pages/AIPrediction';
import LinkForecast from './pages/LinkForecast';
import System from './pages/System';

import { LiveTelemetryProvider } from './context/LiveTelemetryContext';

import { 
  INITIAL_NODES, 
  INITIAL_LINKS, 
  MOCK_AI_METRICS, 
  MOCK_SR_POLICY 
} from './data/topologyData';

export default function App() {
  const [activeTab, setActiveTab] = useState('overview');
  const [nodes, setNodes] = useState(INITIAL_NODES);
  const [links, setLinks] = useState(INITIAL_LINKS);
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

        {activeTab === 'intents' && <Intents />}
        {activeTab === 'workflow' && <IntentWorkflow onOpenIntents={() => setActiveTab('intents')} />}
        {(activeTab === 'copilot' || activeTab === 'agent') && (
          <AICopilot />
        )}

        {activeTab === 'training' && <XGBoostTraining />}

        {activeTab === 'rf-training' && <RandomForestTraining />}

        {activeTab === 'mlp-training' && <MLPTraining />}

        {activeTab === 'hybrid' && <HybridModel />}

        {activeTab === 'comparison' && <ModelComparison />}

        {activeTab === 'isis' && <ISISRouting />}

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

        {activeTab === 'forecast' && <LinkForecast />}

        {activeTab === 'system' && <System />}
      </MainLayout>
    </LiveTelemetryProvider>
  );
}
