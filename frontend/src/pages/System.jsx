import React from 'react';
import { Server, Cpu, Activity, Route, Code, Boxes } from 'lucide-react';
import { PageHeader, Badge } from '../components/ui';
import { useLiveTelemetry } from '../context/LiveTelemetryContext';

const COMPONENTS = [
  { name: 'Containerlab topology', status: 'Configured', tone: 'success', detail: '10 FRR routers (R1–R10), 15 links', icon: Boxes },
  { name: 'FRR router runtimes', status: 'Configured', tone: 'success', detail: 'frrouting/frr:latest containers', icon: Server },
  { name: 'IS-IS dynamic routing', status: 'Converged', tone: 'success', detail: 'Area 49.0001, IPv4 / IPv6 reachable', icon: Activity },
  { name: 'XGBoost ML artifact', status: 'Model loaded', tone: 'brand', detail: 'xgboost_imminent_congestion.json · 20 features', icon: Cpu },
  { name: 'Segment Routing deployment', status: 'Simulation only', tone: 'warning', detail: 'Policies applied as static routes, no FRR SR config yet', icon: Route },
];

export default function System() {
  const telemetry = useLiveTelemetry();
  const online = telemetry?.backendOnline;
  const backend = {
    name: 'Backend API service',
    status: online ? 'Online' : online === false ? 'Offline' : 'Checking…',
    tone: online ? 'success' : online === false ? 'danger' : 'neutral',
    detail: 'FastAPI telemetry collector and intent endpoints · localhost:8000',
    icon: Code,
  };
  const rows = [backend, ...COMPONENTS];

  return (
    <div className="space-y-6 pb-12">
      <PageHeader
        eyebrow="System"
        title="System diagnostics"
        description="Readiness of each part of the lab: containers, routing, models and the backend API."
      />

      <div className="card overflow-hidden">
        <table>
          <thead>
            <tr>
              <th className="px-5 py-2.5">Component</th>
              <th className="px-5 py-2.5 hidden md:table-cell">Details</th>
              <th className="px-5 py-2.5 text-right">Status</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((c) => {
              const Icon = c.icon;
              return (
                <tr key={c.name}>
                  <td className="px-5 py-3.5">
                    <div className="flex items-center gap-3">
                      <div className="w-8 h-8 rounded-lg bg-surface-2 border border-line flex items-center justify-center">
                        <Icon className="w-4 h-4 text-slate-400" strokeWidth={1.75} />
                      </div>
                      <div>
                        <div className="text-sm text-slate-100">{c.name}</div>
                        <div className="text-xs text-slate-500 md:hidden">{c.detail}</div>
                      </div>
                    </div>
                  </td>
                  <td className="px-5 py-3.5 text-sm text-slate-400 hidden md:table-cell">{c.detail}</td>
                  <td className="px-5 py-3.5 text-right">
                    <Badge tone={c.tone} dot>{c.status}</Badge>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
