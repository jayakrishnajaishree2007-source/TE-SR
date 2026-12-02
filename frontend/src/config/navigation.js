import {
  LayoutDashboard,
  Network,
  Activity,
  Share2,
  Target,
  Bot,
  Cpu,
  Award,
  Trees,
  Brain,
  GitMerge,
  BarChart3,
  Settings2,
  Workflow,
} from 'lucide-react';

// Single source of truth for the console's information architecture.
// The sidebar renders these groups; the top bar uses them for breadcrumbs.
export const NAV_GROUPS = [
  {
    id: 'operate',
    label: 'Operate',
    items: [
      { id: 'overview', label: 'Overview', icon: LayoutDashboard, description: 'Network health, link status and active policies' },
      { id: 'topology', label: 'Topology Console', icon: Network, description: 'Routers, links and SR path overlay' },
      { id: 'telemetry', label: 'Live Telemetry', icon: Activity, live: true, description: 'Streaming interface counters' },
      { id: 'isis', label: 'IS-IS Routing', icon: Share2, description: 'Link-state database and SPF paths' },
    ],
  },
  {
    id: 'intent',
    label: 'Intent',
    items: [
      { id: 'intents', label: 'Intent Translation', icon: Target, description: 'Natural-language intents to SR policies' },
      { id: 'workflow', label: 'Intent Workflow', icon: Workflow, description: 'Closed-loop pipeline for the latest intent' },
      { id: 'copilot', label: 'AI Copilot', icon: Bot, description: 'Chat with the network assistant (Ollama)' },
    ],
  },
  {
    id: 'models',
    label: 'Prediction models',
    items: [
      { id: 'prediction', label: 'AI Prediction', icon: Cpu, live: true, description: 'Real-time congestion inference' },
      { id: 'training', label: 'XGBoost', icon: Award, description: 'Production gradient-boosted classifier' },
      { id: 'rf-training', label: 'Random Forest', icon: Trees, description: 'Baseline ensemble classifier' },
      { id: 'mlp-training', label: 'MLP Classifier', icon: Brain, description: 'Multi-layer perceptron' },
      { id: 'hybrid', label: 'Hybrid Ensembles', icon: GitMerge, description: 'Stacked and blended models' },
      { id: 'comparison', label: 'Model Benchmarks', icon: BarChart3, description: 'Side-by-side model comparison' },
    ],
  },
];

export const FOOTER_ITEMS = [
  { id: 'system', label: 'System Diagnostics', icon: Settings2, description: 'Services, containers and health checks' },
];

const ALIASES = { agent: 'copilot', ai: 'prediction' };

export function findNavItem(tabId) {
  const id = ALIASES[tabId] || tabId;
  for (const group of NAV_GROUPS) {
    const item = group.items.find((i) => i.id === id);
    if (item) return { group, item };
  }
  const footer = FOOTER_ITEMS.find((i) => i.id === id);
  if (footer) return { group: { id: 'system', label: 'System' }, item: footer };
  return null;
}

export const TRAFFIC_GENERATOR_URL =
  import.meta.env.VITE_TRAFFIC_GENERATOR_URL || 'http://localhost:3001';
