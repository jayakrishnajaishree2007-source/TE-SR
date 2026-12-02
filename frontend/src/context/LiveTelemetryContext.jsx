import React, { createContext, useContext, useState, useEffect } from 'react';

const LiveTelemetryContext = createContext();

export const LiveTelemetryProvider = ({ children }) => {
  const [telemetryState, setTelemetryState] = useState({
    backendOnline: null,
    isLive: false,
    status: 'WAITING_FOR_LIVE_TELEMETRY',
    jobId: null,
    source: null,
    destination: null,
    protocol: null,
    rateMbps: null,
    durationSec: null,
    path: [],
    features: null,
    prediction: null,
    probabilities: null,
    lastUpdated: null,
    loading: true,
  });

  useEffect(() => {
    let isMounted = true;

    const fetchLiveTelemetry = async () => {
      try {
        const res = await fetch('http://localhost:8000/telemetry/live');
        if (!res.ok) {
          if (isMounted) {
            setTelemetryState(prev => ({
              ...prev,
              backendOnline: true,
              loading: false,
              isLive: false,
              status: 'WAITING_FOR_LIVE_TELEMETRY'
            }));
          }
          return;
        }

        const data = await res.json();
        if (!isMounted) return;

        if (data.is_live && data.features) {
          try {
            const predRes = await fetch('http://localhost:8000/predict', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify(data.features)
            });
            const predData = predRes.ok ? await predRes.json() : null;
            if (isMounted) {
              setTelemetryState({
                backendOnline: true,
                isLive: true,
                status: 'REAL_NETWORK_DATA',
                jobId: data.job_id,
                source: data.source || 'R1',
                destination: data.destination || 'R10',
                protocol: data.protocol || 'tcp',
                rateMbps: data.rate_mbps || 0,
                durationSec: data.duration_sec || 180,
                currentStage: data.current_stage || 1,
                totalStages: data.total_stages || 8,
                path: data.path || [],
                primaryPath: data.primary_path || data.path || [],
                alternatePath: data.alternate_path || (data.optimal_path?.path) || [],
                optimalPath: data.optimal_path || null,
                candidatePaths: data.candidate_paths || [],
                earlyWarningActive: data.early_warning_active || false,
                features: data.features,
                prediction: predData?.prediction || data.prediction || 'LOW',
                predictedCongestion: data.predicted_congestion || predData?.prediction || 'LOW',
                currentCongestion: data.current_congestion || 'LOW',
                probabilities: predData?.probabilities || data.probabilities || { LOW: 1.0, MEDIUM: 0.0, HIGH: 0.0 },
                multiModelPredictions: data.multi_model_predictions || null,
                lastUpdated: data.last_updated || Date.now(),
                loading: false
              });
            }
            return;
          } catch (predErr) {
            console.error('Failed to post to /predict:', predErr);
          }
        }

        if (isMounted) {
          setTelemetryState({
            backendOnline: true,
            isLive: false,
            status: 'WAITING_FOR_LIVE_TELEMETRY',
            jobId: null,
            source: data.source || 'R1',
            destination: data.destination || 'R10',
            protocol: null,
            rateMbps: 0,
            durationSec: null,
            currentStage: 1,
            totalStages: 8,
            path: data.path || [],
            primaryPath: data.primary_path || data.path || [],
            alternatePath: data.alternate_path || (data.optimal_path?.path) || [],
            optimalPath: data.optimal_path || null,
            candidatePaths: data.candidate_paths || [],
            earlyWarningActive: false,
            features: null,
            prediction: 'LOW',
            predictedCongestion: 'LOW',
            currentCongestion: 'LOW',
            probabilities: { LOW: 1.0, MEDIUM: 0.0, HIGH: 0.0 },
            multiModelPredictions: null,
            lastUpdated: data.last_updated || Date.now(),
            loading: false
          });
        }
      } catch (err) {
        if (isMounted) {
          setTelemetryState(prev => ({
            ...prev,
            backendOnline: false,
            loading: false,
            isLive: false,
            status: 'WAITING_FOR_LIVE_TELEMETRY'
          }));
        }
      }
    };

    fetchLiveTelemetry();
    const interval = setInterval(fetchLiveTelemetry, 1500);

    return () => {
      isMounted = false;
      clearInterval(interval);
    };
  }, []);

  return (
    <LiveTelemetryContext.Provider value={telemetryState}>
      {children}
    </LiveTelemetryContext.Provider>
  );
};

export const useLiveTelemetry = () => {
  const context = useContext(LiveTelemetryContext);
  if (!context) {
    return {
      isLive: false,
      status: 'WAITING_FOR_LIVE_TELEMETRY',
      jobId: null,
      source: null,
      destination: null,
      protocol: null,
      rateMbps: null,
      durationSec: null,
      path: [],
      features: null,
      prediction: null,
      probabilities: null,
      lastUpdated: null,
      loading: false
    };
  }
  return context;
};
