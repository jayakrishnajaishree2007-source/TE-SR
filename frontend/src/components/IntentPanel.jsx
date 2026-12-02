import React, { useState } from 'react';
import { Target, CheckCircle2, AlertCircle, Plus } from 'lucide-react';

export default function IntentPanel({ intents, isRerouted }) {
  const [customIntent, setCustomIntent] = useState('');
  const [userIntents, setUserIntents] = useState(intents);

  const handleAddIntent = (e) => {
    e.preventDefault();
    if (!customIntent.trim()) return;
    setUserIntents(prev => [
      ...prev,
      {
        id: `INT-0${prev.length + 1}`,
        name: 'Custom User Intent',
        constraint: customIntent,
        status: 'VALIDATED',
        category: 'Custom'
      }
    ]);
    setCustomIntent('');
  };

  return (
    <div className="glass-panel rounded-2xl p-5 flex flex-col justify-between h-full">
      
      <div>
        {/* Header */}
        <div className="flex items-center justify-between mb-3">
          <div className="flex items-center space-x-2">
            <Target className="w-5 h-5 text-cyan-400" />
            <h3 className="text-sm font-bold text-slate-100 tracking-wide">
              Intent-Based Networking (IBN)
            </h3>
          </div>
          <span className="px-2.5 py-0.5 text-[11px] font-mono rounded-full bg-cyan-950/80 text-cyan-300 border border-cyan-800/60">
            4 Active Constraints
          </span>
        </div>

        {/* Intents List */}
        <div className="space-y-2 mb-4">
          {userIntents.map((intent) => {
            const isTriggered = intent.id === 'INT-02' && !isRerouted;

            return (
              <div 
                key={intent.id}
                className={`p-3 rounded-xl border text-xs font-mono flex items-center justify-between transition-all ${
                  isTriggered 
                    ? 'bg-amber-950/40 border-amber-800/70 text-amber-200'
                    : 'bg-slate-900/60 border-slate-800 text-slate-300'
                }`}
              >
                <div className="flex items-center space-x-2.5">
                  {isTriggered ? (
                    <AlertCircle className="w-4 h-4 text-amber-400 animate-pulse flex-shrink-0" />
                  ) : (
                    <CheckCircle2 className="w-4 h-4 text-emerald-400 flex-shrink-0" />
                  )}
                  <div>
                    <div className="font-semibold text-slate-200">{intent.name}</div>
                    <div className="text-[11px] text-slate-400">{intent.constraint}</div>
                  </div>
                </div>

                <span className={`px-2 py-0.5 text-[10px] font-bold rounded ${
                  isTriggered 
                    ? 'bg-amber-900/80 text-amber-300'
                    : 'bg-emerald-950/80 text-emerald-400 border border-emerald-800/60'
                }`}>
                  {isTriggered ? 'REROUTE REQUIRED' : 'COMPLIANT'}
                </span>
              </div>
            );
          })}
        </div>
      </div>

      {/* Add Custom Intent Form */}
      <form onSubmit={handleAddIntent} className="flex gap-2">
        <input
          type="text"
          value={customIntent}
          onChange={(e) => setCustomIntent(e.target.value)}
          placeholder="e.g. Avoid link R3-R6 if utilization > 70%"
          className="flex-1 bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-xs font-mono text-slate-200 focus:outline-none focus:border-cyan-500 transition"
        />
        <button
          type="submit"
          className="px-3 py-2 bg-cyan-600 hover:bg-cyan-500 text-slate-950 font-bold rounded-xl text-xs flex items-center space-x-1 transition"
        >
          <Plus className="w-3.5 h-3.5" />
          <span>Add</span>
        </button>
      </form>

    </div>
  );
}
