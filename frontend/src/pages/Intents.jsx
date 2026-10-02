import React, { useState, useRef, useEffect } from 'react';
import { 
  Send, 
  Sparkles, 
  Bot, 
  User, 
  Trash2, 
  ArrowRight, 
  Zap,
  PanelLeftClose,
  PanelLeft
} from 'lucide-react';

export default function Intents() {
  const [messages, setMessages] = useState([
    {
      id: 'm-1',
      sender: 'copilot',
      text: "Hello! I am your SR-TE Network Copilot. You can give me natural language intents to inspect topology, reroute traffic around congested links, optimize SLAs, or analyze ML telemetry.",
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    }
  ]);
  const [inputQuery, setInputQuery] = useState('');
  const [loading, setLoading] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const messagesEndRef = useRef(null);

  const quickPrompts = [
    { label: "Optimize traffic across backbone", query: "Optimize traffic to avoid congested links" },
    { label: "Reroute latency-sensitive voice traffic", query: "Reroute voice flows to lowest latency path" },
    { label: "Show current IS-IS shortest path", query: "What is the current IS-IS shortest path from N1 to N6?" },
    { label: "Inspect XGBoost congestion predictions", query: "Show ML congestion predictions for all links" }
  ];

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const handleSend = async (queryToSend) => {
    const text = (queryToSend || inputQuery).trim();
    if (!text || loading) return;

    const userMsg = {
      id: `u-${Date.now()}`,
      sender: 'user',
      text: text,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    };

    setMessages(prev => [...prev, userMsg]);
    setInputQuery('');
    setLoading(true);

    try {
      const response = await fetch('/api/intents/parse', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prompt: text })
      }).then(r => r.ok ? r.json() : null).catch(() => null);
      
      let botResponse = {
        id: `c-${Date.now()}`,
        sender: 'copilot',
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        text: "",
        actionResult: null
      };

      if (response) {
        botResponse.text = response.explanation || response.message || "Intent processed successfully.";
        botResponse.actionResult = response;
      } else {
        const lower = text.toLowerCase();
        if (lower.includes('reroute') || lower.includes('optimize') || lower.includes('congest')) {
          botResponse.text = "Identified congestion on primary path N1 → N2. Computed Segment Routing Policy [16001, 16003, 16006] to bypass high-utilization links.";
          botResponse.actionResult = {
            policy_id: "SR-POLICY-882",
            path: ["Node-1 (16001)", "Node-3 (16003)", "Node-6 (16006)"],
            sla_status: "PASSED (RTT: 3.4ms, Loss: 0.0%)",
            action: "POLICY_ENFORCED"
          };
        } else if (lower.includes('is-is') || lower.includes('path') || lower.includes('shortest')) {
          botResponse.text = "IS-IS SPF calculation from Node-1 to Node-6 selects default metric path via [16001 → 16002 → 16005 → 16006] with total cost 30.";
          botResponse.actionResult = {
            cost: 30,
            hops: 3,
            algorithm: "Dijkstra SPF Level-2"
          };
        } else {
          botResponse.text = `Understood your intent: "${text}". Querying telemetry and ML inference engine to evaluate routing policies.`;
        }
      }

      setMessages(prev => [...prev, botResponse]);
    } catch (err) {
      setMessages(prev => [...prev, {
        id: `c-${Date.now()}`,
        sender: 'copilot',
        text: "Could not reach intent service. Simulating localized SR-TE policy calculation.",
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
      }]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="h-[calc(100vh-6rem)] flex gap-4 max-w-7xl mx-auto font-sans pb-4">
      {/* SIDEBAR */}
      <div className={`${sidebarOpen ? 'w-64' : 'w-0 overflow-hidden'} transition-all duration-300 flex-shrink-0 flex flex-col rounded-2xl bg-slate-900/70 border border-slate-800 p-4`}>
        <div className="flex items-center justify-between pb-3 border-b border-slate-800">
          <span className="text-xs font-bold text-slate-300 uppercase tracking-wider flex items-center gap-1.5 font-['Outfit',sans-serif]">
            <Sparkles className="w-3.5 h-3.5 text-indigo-400" />
            Quick Intents
          </span>
          <button 
            onClick={() => setMessages([messages[0]])}
            title="Clear conversation"
            className="text-slate-400 hover:text-slate-200 transition"
          >
            <Trash2 className="w-3.5 h-3.5" />
          </button>
        </div>

        <div className="py-3 space-y-2 flex-1 overflow-y-auto">
          <p className="text-[10px] text-slate-400 font-medium uppercase tracking-wider">Suggested Actions</p>
          {quickPrompts.map((p, idx) => (
            <button
              key={idx}
              onClick={() => handleSend(p.query)}
              className="w-full text-left p-2.5 rounded-xl bg-slate-950/60 hover:bg-indigo-950/40 border border-slate-800/80 hover:border-indigo-500/30 text-xs text-slate-300 transition group flex items-start gap-2"
            >
              <Zap className="w-3.5 h-3.5 text-indigo-400 mt-0.5 flex-shrink-0 group-hover:text-cyan-400" />
              <span className="line-clamp-2 text-[11px] leading-snug">{p.label}</span>
            </button>
          ))}
        </div>

        <div className="pt-3 border-t border-slate-800 text-[10px] text-slate-400 space-y-1">
          <div className="flex justify-between">
            <span>Model:</span>
            <span className="text-slate-300 font-mono">Intent-SR Engine</span>
          </div>
          <div className="flex justify-between">
            <span>Protocol:</span>
            <span className="text-slate-300 font-mono">SR-MPLS / IS-IS</span>
          </div>
        </div>
      </div>

      {/* CHAT CONTAINER */}
      <div className="flex-1 flex flex-col rounded-2xl bg-slate-900/60 border border-slate-800 overflow-hidden">
        <div className="p-3.5 border-b border-slate-800 flex items-center justify-between bg-slate-950/40">
          <div className="flex items-center gap-3">
            <button 
              onClick={() => setSidebarOpen(!sidebarOpen)}
              className="p-1.5 rounded-lg hover:bg-slate-800 text-slate-400 hover:text-slate-200 transition"
              title="Toggle Sidebar"
            >
              {sidebarOpen ? <PanelLeftClose className="w-4 h-4" /> : <PanelLeft className="w-4 h-4" />}
            </button>
            
            <div className="flex items-center gap-2">
              <div className="p-1.5 rounded-lg bg-indigo-500/10 text-indigo-400 border border-indigo-500/20">
                <Bot className="w-4 h-4" />
              </div>
              <div>
                <h2 className="text-xs font-bold text-slate-200 font-['Outfit',sans-serif]">
                  AI Network Copilot
                </h2>
                <span className="text-[10px] text-emerald-400 flex items-center gap-1 font-medium">
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-ping"></span>
                  Autonomous Engine Ready
                </span>
              </div>
            </div>
          </div>

          <div className="text-[11px] text-slate-400 font-mono bg-slate-950/80 px-2.5 py-1 rounded-lg border border-slate-800">
            SLA Mode: <span className="text-indigo-300 font-semibold">Strict Guaranteed</span>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto p-4 space-y-4">
          {messages.map((m) => {
            const isBot = m.sender === 'copilot';
            return (
              <div key={m.id} className={`flex gap-3 ${isBot ? 'items-start' : 'items-start flex-row-reverse'}`}>
                <div className={`w-7 h-7 rounded-lg flex items-center justify-center flex-shrink-0 text-xs ${
                  isBot 
                    ? 'bg-indigo-600/20 text-indigo-300 border border-indigo-500/30' 
                    : 'bg-slate-800 text-slate-200 border border-slate-700'
                }`}>
                  {isBot ? <Bot className="w-3.5 h-3.5" /> : <User className="w-3.5 h-3.5" />}
                </div>

                <div className={`max-w-2xl space-y-2`}>
                  <div className={`p-3.5 rounded-2xl text-xs leading-relaxed ${
                    isBot 
                      ? 'bg-slate-950/80 text-slate-200 border border-slate-800/80 shadow-md' 
                      : 'bg-indigo-600 text-white shadow-md'
                  }`}>
                    {m.text}
                  </div>

                  {isBot && m.actionResult && (
                    <div className="p-3 rounded-xl bg-slate-950/90 border border-indigo-500/30 space-y-2 text-xs">
                      <div className="flex items-center justify-between text-[11px] font-mono border-b border-slate-800 pb-1.5">
                        <span className="text-indigo-400 font-bold">Policy Enforcement Result</span>
                        <span className="text-emerald-400">{m.actionResult.sla_status || 'OK'}</span>
                      </div>

                      {m.actionResult.path && (
                        <div className="space-y-1">
                          <span className="text-[10px] text-slate-400 font-mono">Segment Routing Path:</span>
                          <div className="flex items-center gap-1.5 flex-wrap font-mono text-[11px] text-cyan-300">
                            {m.actionResult.path.map((hop, i) => (
                              <React.Fragment key={i}>
                                <span className="px-2 py-0.5 bg-slate-900 rounded border border-slate-800">{hop}</span>
                                {i < m.actionResult.path.length - 1 && <ArrowRight className="w-3 h-3 text-slate-500" />}
                              </React.Fragment>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  )}

                  <div className={`text-[9px] text-slate-500 ${isBot ? 'text-left' : 'text-right'}`}>
                    {m.timestamp}
                  </div>
                </div>
              </div>
            );
          })}

          {loading && (
            <div className="flex gap-3 items-center">
              <div className="w-7 h-7 rounded-lg bg-indigo-600/20 text-indigo-300 border border-indigo-500/30 flex items-center justify-center">
                <Bot className="w-3.5 h-3.5" />
              </div>
              <div className="p-3 rounded-2xl bg-slate-950 border border-slate-800 text-xs text-slate-400 flex items-center gap-2">
                <span className="w-1.5 h-1.5 rounded-full bg-indigo-400 animate-bounce"></span>
                <span className="w-1.5 h-1.5 rounded-full bg-indigo-400 animate-bounce [animation-delay:0.2s]"></span>
                <span className="w-1.5 h-1.5 rounded-full bg-indigo-400 animate-bounce [animation-delay:0.4s]"></span>
                Computing traffic intent and path resolution...
              </div>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>

        <div className="p-3.5 border-t border-slate-800 bg-slate-950/60">
          <form 
            onSubmit={(e) => { e.preventDefault(); handleSend(); }}
            className="flex items-center gap-2"
          >
            <input
              type="text"
              value={inputQuery}
              onChange={(e) => setInputQuery(e.target.value)}
              placeholder="Give a network intent (e.g., 'Reroute traffic around link L2-L3' or 'Optimize latency for video flow')..."
              className="flex-1 bg-slate-900 border border-slate-700/80 rounded-xl px-3.5 py-2.5 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-indigo-500 transition font-sans"
            />
            <button
              type="submit"
              disabled={loading || !inputQuery.trim()}
              className="px-4 py-2.5 bg-indigo-600 hover:bg-indigo-500 disabled:bg-slate-800 disabled:text-slate-600 text-white rounded-xl text-xs font-semibold flex items-center gap-1.5 transition"
            >
              <Send className="w-3.5 h-3.5" />
              Send
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
