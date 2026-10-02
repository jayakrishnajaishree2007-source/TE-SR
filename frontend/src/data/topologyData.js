export const INITIAL_NODES = [
  { 
    id: 'R1', 
    label: 'R1 (Ingress PE)', 
    x: 70, y: 250, 
    role: 'Ingress PE', 
    status: 'online', 
    isIsArea: '49.0001', 
    loopback: '10.255.0.1/32',
    isisStatus: 'UP',
    currentUtil: '62%',
    latency: '2.1 ms',
    prediction: 'LOW',
    interfaces: [
      { name: 'eth1', neighbor: 'R2', status: 'UP', util: '62%', latency: '2.1 ms' }
    ]
  },
  { 
    id: 'R2', 
    label: 'R2 (Core West Hub)', 
    x: 220, y: 250, 
    role: 'Core P Router', 
    status: 'online', 
    isIsArea: '49.0001', 
    loopback: '10.255.0.2/32',
    isisStatus: 'UP',
    currentUtil: '58%',
    latency: '2.4 ms',
    prediction: 'MEDIUM',
    interfaces: [
      { name: 'eth1', neighbor: 'R1', status: 'UP', util: '62%', latency: '2.1 ms' },
      { name: 'eth2', neighbor: 'R3', status: 'UP', util: '74%', latency: '3.4 ms' },
      { name: 'eth3', neighbor: 'R4', status: 'UP', util: '24%', latency: '2.5 ms' },
      { name: 'eth4', neighbor: 'R8', status: 'UP', util: '38%', latency: '4.2 ms' }
    ]
  },
  { 
    id: 'R3', 
    label: 'R3 (Main Upper Path)', 
    x: 440, y: 110, 
    role: 'Core P Router', 
    status: 'warning', 
    isIsArea: '49.0001', 
    loopback: '10.255.0.3/32',
    isisStatus: 'UP',
    currentUtil: '89%',
    latency: '14.8 ms',
    prediction: 'HIGH',
    interfaces: [
      { name: 'eth1', neighbor: 'R2', status: 'UP', util: '74%', latency: '3.4 ms' },
      { name: 'eth2', neighbor: 'R6', status: 'UP', util: '89%', latency: '14.8 ms' },
      { name: 'eth3', neighbor: 'R4', status: 'UP', util: '12%', latency: '1.8 ms' }
    ]
  },
  { 
    id: 'R6', 
    label: 'R6 (Main Upper Path)', 
    x: 680, y: 110, 
    role: 'Core P Router', 
    status: 'warning', 
    isIsArea: '49.0001', 
    loopback: '10.255.0.6/32',
    isisStatus: 'UP',
    currentUtil: '85%',
    latency: '12.4 ms',
    prediction: 'HIGH',
    interfaces: [
      { name: 'eth1', neighbor: 'R3', status: 'UP', util: '89%', latency: '14.8 ms' },
      { name: 'eth2', neighbor: 'R7', status: 'UP', util: '58%', latency: '2.8 ms' },
      { name: 'eth3', neighbor: 'R5', status: 'UP', util: '15%', latency: '1.9 ms' }
    ]
  },
  { 
    id: 'R4', 
    label: 'R4 (Alt-1 Spine)', 
    x: 440, y: 230, 
    role: 'Core P Router', 
    status: 'online', 
    isIsArea: '49.0001', 
    loopback: '10.255.0.4/32',
    isisStatus: 'UP',
    currentUtil: '24%',
    latency: '2.5 ms',
    prediction: 'LOW',
    interfaces: [
      { name: 'eth1', neighbor: 'R2', status: 'UP', util: '24%', latency: '2.5 ms' },
      { name: 'eth2', neighbor: 'R5', status: 'UP', util: '28%', latency: '3.1 ms' },
      { name: 'eth3', neighbor: 'R3', status: 'UP', util: '12%', latency: '1.8 ms' }
    ]
  },
  { 
    id: 'R5', 
    label: 'R5 (Alt-1 Spine)', 
    x: 680, y: 230, 
    role: 'Core P Router', 
    status: 'online', 
    isIsArea: '49.0001', 
    loopback: '10.255.0.5/32',
    isisStatus: 'UP',
    currentUtil: '26%',
    latency: '2.3 ms',
    prediction: 'LOW',
    interfaces: [
      { name: 'eth1', neighbor: 'R4', status: 'UP', util: '28%', latency: '3.1 ms' },
      { name: 'eth2', neighbor: 'R7', status: 'UP', util: '22%', latency: '2.3 ms' },
      { name: 'eth3', neighbor: 'R6', status: 'UP', util: '15%', latency: '1.9 ms' }
    ]
  },
  { 
    id: 'R8', 
    label: 'R8 (Alt-2 Spine)', 
    x: 440, y: 360, 
    role: 'Core P Router', 
    status: 'online', 
    isIsArea: '49.0001', 
    loopback: '10.255.0.8/32',
    isisStatus: 'UP',
    currentUtil: '38%',
    latency: '4.2 ms',
    prediction: 'LOW',
    interfaces: [
      { name: 'eth1', neighbor: 'R2', status: 'UP', util: '38%', latency: '4.2 ms' },
      { name: 'eth2', neighbor: 'R9', status: 'UP', util: '35%', latency: '4.8 ms' },
      { name: 'eth3', neighbor: 'R10', status: 'UP', util: '18%', latency: '5.4 ms' }
    ]
  },
  { 
    id: 'R9', 
    label: 'R9 (Alt-2 Spine)', 
    x: 680, y: 360, 
    role: 'Core P Router', 
    status: 'online', 
    isIsArea: '49.0001', 
    loopback: '10.255.0.9/32',
    isisStatus: 'UP',
    currentUtil: '35%',
    latency: '4.8 ms',
    prediction: 'LOW',
    interfaces: [
      { name: 'eth1', neighbor: 'R8', status: 'UP', util: '35%', latency: '4.8 ms' },
      { name: 'eth2', neighbor: 'R7', status: 'UP', util: '31%', latency: '4.1 ms' },
      { name: 'eth3', neighbor: 'R10', status: 'UP', util: '11%', latency: '2.0 ms' }
    ]
  },
  { 
    id: 'R10', 
    label: 'R10 (Alt-3 South)', 
    x: 560, y: 460, 
    role: 'Core P Router', 
    status: 'online', 
    isIsArea: '49.0001', 
    loopback: '10.255.0.10/32',
    isisStatus: 'UP',
    currentUtil: '19%',
    latency: '5.1 ms',
    prediction: 'LOW',
    interfaces: [
      { name: 'eth1', neighbor: 'R8', status: 'UP', util: '18%', latency: '5.4 ms' },
      { name: 'eth2', neighbor: 'R7', status: 'UP', util: '19%', latency: '5.1 ms' },
      { name: 'eth3', neighbor: 'R9', status: 'UP', util: '11%', latency: '2.0 ms' }
    ]
  },
  { 
    id: 'R7', 
    label: 'R7 (Egress PE)', 
    x: 860, y: 250, 
    role: 'Egress PE', 
    status: 'online', 
    isIsArea: '49.0001', 
    loopback: '10.255.0.7/32',
    isisStatus: 'UP',
    currentUtil: '52%',
    latency: '2.8 ms',
    prediction: 'LOW',
    interfaces: [
      { name: 'eth1', neighbor: 'R6', status: 'UP', util: '58%', latency: '2.8 ms' },
      { name: 'eth2', neighbor: 'R5', status: 'UP', util: '22%', latency: '2.3 ms' },
      { name: 'eth3', neighbor: 'R9', status: 'UP', util: '31%', latency: '4.1 ms' },
      { name: 'eth4', neighbor: 'R10', status: 'UP', util: '19%', latency: '5.1 ms' }
    ]
  },
];

export const INITIAL_LINKS = [
  // Main path
  { id: 'L1', source: 'R1', target: 'R2', sPort: 'eth1', tPort: 'eth1', util: 62, capacity: 1000, latency: 2.1, status: 'normal', isCurrentPath: true },
  { id: 'L2', source: 'R2', target: 'R3', sPort: 'eth2', tPort: 'eth1', util: 74, capacity: 1000, latency: 3.4, status: 'normal', isCurrentPath: true },
  { id: 'L3', source: 'R3', target: 'R6', sPort: 'eth2', tPort: 'eth1', util: 89, capacity: 1000, latency: 14.8, status: 'congested', isCurrentPath: true, predictedCongestion: 96.4 },
  { id: 'L4', source: 'R6', target: 'R7', sPort: 'eth2', tPort: 'eth1', util: 58, capacity: 1000, latency: 2.8, status: 'normal', isCurrentPath: true },

  // Alternate path 1 (Recommended Reroute Target)
  { id: 'L5', source: 'R2', target: 'R4', sPort: 'eth3', tPort: 'eth1', util: 24, capacity: 1000, latency: 2.5, status: 'optimal', isCandidatePath: true },
  { id: 'L6', source: 'R4', target: 'R5', sPort: 'eth2', tPort: 'eth1', util: 28, capacity: 1000, latency: 3.1, status: 'optimal', isCandidatePath: true },
  { id: 'L7', source: 'R5', target: 'R7', sPort: 'eth2', tPort: 'eth2', util: 22, capacity: 1000, latency: 2.3, status: 'optimal', isCandidatePath: true },

  // Alternate path 2
  { id: 'L8', source: 'R2', target: 'R8', sPort: 'eth4', tPort: 'eth1', util: 38, capacity: 1000, latency: 4.2, status: 'normal' },
  { id: 'L9', source: 'R8', target: 'R9', sPort: 'eth2', tPort: 'eth1', util: 35, capacity: 1000, latency: 4.8, status: 'normal' },
  { id: 'L10', source: 'R9', target: 'R7', sPort: 'eth2', tPort: 'eth3', util: 31, capacity: 1000, latency: 4.1, status: 'normal' },

  // Alternate path 3
  { id: 'L11', source: 'R8', target: 'R10', sPort: 'eth3', tPort: 'eth1', util: 18, capacity: 1000, latency: 5.4, status: 'normal' },
  { id: 'L12', source: 'R10', target: 'R7', sPort: 'eth2', tPort: 'eth4', util: 19, capacity: 1000, latency: 5.1, status: 'normal' },

  // Cross links
  { id: 'L13', source: 'R3', target: 'R4', sPort: 'eth3', tPort: 'eth3', util: 12, capacity: 1000, latency: 1.8, status: 'normal' },
  { id: 'L14', source: 'R5', target: 'R6', sPort: 'eth3', tPort: 'eth3', util: 15, capacity: 1000, latency: 1.9, status: 'normal' },
  { id: 'L15', source: 'R9', target: 'R10', sPort: 'eth3', tPort: 'eth3', util: 11, capacity: 1000, latency: 2.0, status: 'normal' },
];

export const MOCK_INTENTS = [
  { id: 'INT-01', name: 'Ultra-Low Latency SLA', constraint: 'Maintain Latency < 20.0 ms', status: 'VALIDATED', category: 'SLA' },
  { id: 'INT-02', name: 'Zero Congestion Policy', constraint: 'Avoid Links with > 75% Util', status: 'TRIGGERED', category: 'Predictive TE' },
  { id: 'INT-03', name: 'High-Throughput Trunk', constraint: 'Guaranteed Bandwidth >= 500 Mbps', status: 'VALIDATED', category: 'Bandwidth' },
  { id: 'INT-04', name: 'Reliability Guarantee', constraint: 'Packet Loss < 0.05%', status: 'VALIDATED', category: 'QoS' },
];

// EXACT trained XGBoost model feature importance values
export const MOCK_AI_METRICS = {
  modelName: 'XGBoost Congestion Predictor (Early Warning Horizon)',
  confidenceScore: 96.4,
  predictionHorizon: 'Proactive Early Warning',
  riskLevel: 'HIGH CONGESTION WARNING',
  targetLink: 'R3 → R6 (eth2/eth1)',
  currentUtil: 89.4,
  predictedUtil15m: 96.8,
  classes: ['Low', 'Medium', 'High'],
  totalFeatures: 20,
  featureImportances: [
    { name: 'traffic_demand_mbps', importance: 0.4452, pct: '44.52%' },
    { name: 'throughput_mbps', importance: 0.4078, pct: '40.78%' },
    { name: 'packet_rate_pps', importance: 0.0430, pct: '4.30%' },
    { name: 'traffic_growth_rate_pct', importance: 0.0283, pct: '2.83%' },
    { name: 'packet_loss_pct', importance: 0.0054, pct: '0.54%' },
    { name: 'queue_size_bytes', importance: 0.0053, pct: '0.53%' },
    { name: 'queue_length_packets', importance: 0.0051, pct: '0.51%' },
    { name: 'rtt_ms', importance: 0.0051, pct: '0.51%' },
  ]
};

export const MOCK_SR_POLICY = {
  policyName: 'PREDICTIVE_TE_R1_R7',
  color: '100',
  endpoint: '10.255.0.7',
  activeBsid: 'fc00:0:1::100',
  currentPath: ['R1', 'R2', 'R3', 'R6', 'R7'],
  currentPathSids: ['10.255.0.2', '10.255.0.3', '10.255.0.6', '10.255.0.7'],
  candidatePath: ['R1', 'R2', 'R4', 'R5', 'R7'],
  candidatePathSids: ['10.255.0.2', '10.255.0.4', '10.255.0.5', '10.255.0.7'],
  candidateLatency: '7.9 ms',
  candidateUtil: '24.6%',
  status: 'SIMULATED_REROUTE_RECOMMENDED'
};
