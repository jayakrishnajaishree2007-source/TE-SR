import React, { createContext, useContext, useState, useEffect } from 'react';

const LiveTelemetryContext = createContext();

export const LiveTelemetryProvider = ({ children }) => {
  const [telemetryState, setTelemetryState] = useState({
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
            if (predRes.ok) {
              const predData = await predRes.json();
              if (isMounted) {
                setTelemetryState({
                  isLive: true,
                  status: 'REAL_NETWORK_DATA',
                  jobId: data.job_id,
                  source: data.source,
                  destination: data.destination,
                  protocol: data.protocol || 'tcp',
                  rateMbps: data.rate_mbps || 0,
                  durationSec: data.duration_sec || 30,
                  path: data.path || [],
                  features: data.features,
                  prediction: predData.prediction || 'LOW',
                  probabilities: predData.probabilities || { LOW: 1.0, MEDIUM: 0.0, HIGH: 0.0 },
                  lastUpdated: data.last_updated || Date.now(),
                  loading: false
                });
              }
              return;
            }
          } catch (predErr) {
            console.error('Failed to post to /predict:', predErr);
          }
        }

        if (isMounted) {
          setTelemetryState({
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
            lastUpdated: data.last_updated || Date.now(),
            loading: false
          });
        }
      } catch (err) {
        if (isMounted) {
          setTelemetryState(prev => ({
            ...prev,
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
