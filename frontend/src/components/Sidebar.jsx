import React, { useState, useEffect, useRef, useMemo } from 'react';
import {
  LayoutDashboard,
  Network,
  Activity,
  Cpu,
  Route,
  Share2,
  Languages,
  FileCheck2,
  ShieldCheck,
  Workflow,
  MessageSquare,
  Bell,
  GitCompare,
  GitMerge,
  BarChart3,
  Trees,
  Brain,
  ChevronLeft,
  ChevronRight,
  ChevronDown,
  Search,
  X,
  Radio,
  TrendingDown,
  Presentation,
} from 'lucide-react';
import { useLiveTelemetry } from '../context/LiveTelemetryContext';

export default function Sidebar({ activeTab, setActiveTab }) {
  const telemetry = useLiveTelemetry();
  const isLive = telemetry?.isLive;

  const [isCollapsed, setIsCollapsed] = useState(() => {
    return localStorage.getItem('sr_sidebar_collapsed') === 'true';
  });
  const [searchQuery, setSearchQuery] = useState('');
  const searchInputRef = useRef(null);
  const [collapsedSections, setCollapsedSections] = useState({});
  const [hoveredItem, setHoveredItem] = useState(null);
  const [tooltipPos, setTooltipPos] = useState({ top: 0, left: 0 });

  const handleToggleCollapse = () => {
    const nextState = !isCollapsed;
    setIsCollapsed(nextState);
    localStorage.setItem('sr_sidebar_collapsed', String(nextState));
    if (nextState) setSearchQuery('');
  };

  const toggleSection = (title) => {
    setCollapsedSections(prev => ({
      ...prev,
      [title]: !prev[title],
    }));
  };

  const navCategories = [
    {
      title: 'NETWORK OPERATIONS',
      items: [
        { id: 'overview', label: 'Network Overview', icon: LayoutDashboard, shortcut: '1' },
        { id: 'demo', label: 'Live Demo', icon: Presentation, badge: 'PRESENT', badgeType: 'success' },
        { id: 'topology', label: 'Network Topology', icon: Network, shortcut: '2' },
        { id: 'telemetry', label: 'Live Telemetry', icon: Activity, badge: isLive ? 'LIVE' : null, badgeType: 'success', shortcut: '3' },
      ],
    },
    {
      title: 'CONGESTION PREDICTION',
      items: [
        { id: 'prediction', label: 'Congestion Prediction', icon: Cpu, shortcut: '5' },
        { id: 'forecast', label: 'Failure Forecast', icon: TrendingDown, badge: 'degrading links', badgeType: 'success' },
        { id: 'comparison', label: 'Model Comparison', icon: GitCompare },
        { id: 'hybrid', label: 'Hybrid XGBoost + MLP', icon: GitMerge },
        { id: 'training', label: 'XGBoost', icon: BarChart3 },
        { id: 'rf-training', label: 'Random Forest', icon: Trees },
        { id: 'mlp-training', label: 'Multilayer Perceptron', icon: Brain },
      ],
    },
    {
      title: 'ROUTING & ASSURANCE',
      items: [
        { id: 'segment-routing', label: 'Segment Routing', icon: Route, shortcut: '6' },
        { id: 'isis', label: 'IS-IS Routing', icon: Share2, badge: 'L2' },
        { id: 'intents', label: 'Intent Management', icon: Languages, shortcut: '7' },
        { id: 'policies', label: 'Policy Management', icon: FileCheck2, shortcut: '8' },
        { id: 'assurance', label: 'Network Assurance', icon: ShieldCheck, shortcut: '9' },
        { id: 'workflow', label: 'Closed-Loop Workflow', icon: Workflow },
        { id: 'copilot', label: 'Intent Assistant', icon: MessageSquare, badge: 'Ollama' },
      ],
    },
  ];

  const allNavItems = useMemo(() => navCategories.flatMap(c => c.items), []);

  const filteredCategories = useMemo(() => {
    if (!searchQuery.trim()) return navCategories;
    const query = searchQuery.toLowerCase().trim();
    return navCategories
      .map(cat => ({
        ...cat,
        items: cat.items.filter(
          item =>
            item.label.toLowerCase().includes(query) ||
            (item.badge && item.badge.toLowerCase().includes(query)) ||
            cat.title.toLowerCase().includes(query)
        ),
      }))
      .filter(cat => cat.items.length > 0);
  }, [searchQuery, isLive]);

  useEffect(() => {
    const handleKeyDown = (e) => {
      if (e.key === '/' && !['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement.tagName)) {
        if (!isCollapsed) {
          e.preventDefault();
          searchInputRef.current?.focus();
        }
      }
      if (e.key === 'Escape' && searchQuery) {
        setSearchQuery('');
        searchInputRef.current?.blur();
      }
      if (e.altKey && e.key >= '1' && e.key <= '9') {
        const target = allNavItems.find(item => item.shortcut === e.key);
        if (target) {
          e.preventDefault();
          setActiveTab(target.id);
        }
      }
      if ((e.ctrlKey || e.metaKey) && e.key === '[') {
        e.preventDefault();
        handleToggleCollapse();
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isCollapsed, searchQuery, allNavItems]);

  const handleMouseEnter = (item, e) => {
    if (!isCollapsed) return;
    const rect = e.currentTarget.getBoundingClientRect();
    setTooltipPos({ top: rect.top + rect.height / 2, left: rect.right + 10 });
    setHoveredItem(item);
  };

  const handleMouseLeave = () => {
    if (hoveredItem) setHoveredItem(null);
  };

  return (
    <>
      <aside
        className={`${isCollapsed ? 'w-16' : 'w-64'} bg-[#0b101b] border-r border-slate-800 flex flex-col h-full select-none transition-all duration-200 relative z-30 flex-shrink-0 overflow-hidden`}
        aria-label="Main Navigation Sidebar"
      >
        {/* BRANDING HEADER */}
        <div className="p-3.5 bg-[#0e1525] border-b border-slate-800 relative flex-shrink-0">
          <div className={`flex items-center ${isCollapsed ? 'justify-center' : 'justify-between gap-2'}`}>
            <div
              className="flex items-center gap-2.5 overflow-hidden cursor-pointer"
              onClick={() => setActiveTab('overview')}
              title="SR-TE NOC Platform"
            >
              <div className="w-8 h-8 rounded-lg bg-sky-600/20 border border-sky-500/40 flex items-center justify-center text-sky-400 flex-shrink-0">
                <Network className="w-4 h-4" />
              </div>

              {!isCollapsed && (
                <div className="overflow-hidden min-w-0">
                  <div className="text-xs font-semibold text-slate-100 tracking-wide uppercase truncate">
                    SR-TE NOC
                  </div>
                  <div className="text-[10px] text-slate-400 font-mono truncate">
                    Traffic Engineering
                  </div>
                </div>
              )}
            </div>

            <button
              onClick={handleToggleCollapse}
              title={isCollapsed ? 'Expand Sidebar (Ctrl+[)' : 'Collapse Sidebar (Ctrl+[)'}
              className={`p-1.5 rounded-md bg-slate-900 hover:bg-slate-800 text-slate-400 hover:text-slate-100 border border-slate-800 transition ${
                isCollapsed ? 'absolute -right-3 top-4 z-40 rounded-full w-6 h-6 flex items-center justify-center' : ''
              }`}
            >
              {isCollapsed ? <ChevronRight className="w-3.5 h-3.5" /> : <ChevronLeft className="w-3.5 h-3.5" />}
            </button>
          </div>

          {!isCollapsed && (
            <div className="mt-3 pt-2.5 border-t border-slate-800/80">
              <div className="relative">
                <Search className="w-3.5 h-3.5 text-slate-500 absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  ref={searchInputRef}
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Filter views... (/)"
                  className="w-full bg-slate-950 text-slate-200 placeholder-slate-500 text-[11px] rounded-md pl-8 pr-7 py-1.5 border border-slate-800 focus:border-sky-500 focus:outline-none font-mono"
                />
                {searchQuery ? (
                  <button
                    onClick={() => setSearchQuery('')}
                    className="absolute right-2 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-200"
                  >
                    <X className="w-3 h-3" />
                  </button>
                ) : (
                  <span className="absolute right-2 top-1/2 -translate-y-1/2 text-[9px] text-slate-500 font-mono px-1 rounded bg-slate-900 border border-slate-800">
                    /
                  </span>
                )}
              </div>
            </div>
          )}
        </div>

        {/* NAVIGATION ITEMS */}
        <div className={`flex-1 min-h-0 overflow-y-auto ${isCollapsed ? 'p-2 space-y-2' : 'p-3 space-y-4'}`}>
          {filteredCategories.length === 0 ? (
            <div className="text-center py-8 px-2 space-y-2">
              <p className="text-xs text-slate-400">No matching views</p>
              <button onClick={() => setSearchQuery('')} className="text-[11px] text-sky-400 hover:underline font-mono">
                Clear filter
              </button>
            </div>
          ) : (
            filteredCategories.map((section, sIdx) => {
              const isSectionCollapsed = !searchQuery && collapsedSections[section.title];
              return (
                <div key={sIdx} className="space-y-1">
                  {!isCollapsed ? (
                    <button
                      onClick={() => toggleSection(section.title)}
                      className="w-full flex items-center justify-between text-[10px] font-semibold text-slate-400 px-2 py-1 uppercase tracking-wider font-mono hover:text-slate-200 transition"
                    >
                      <span>{section.title}</span>
                      <ChevronDown className={`w-3 h-3 text-slate-500 transition-transform ${isSectionCollapsed ? '-rotate-90' : ''}`} />
                    </button>
                  ) : (
                    sIdx > 0 && <div className="border-t border-slate-800 my-1.5 mx-1" />
                  )}

                  {!isSectionCollapsed && (
                    <div className="space-y-0.5">
                      {section.items.map((item) => {
                        const Icon = item.icon;
                        const isActive = activeTab === item.id;
                        return (
                          <div
                            key={item.id}
                            className="relative"
                            onMouseEnter={(e) => handleMouseEnter({ ...item, category: section.title }, e)}
                            onMouseLeave={handleMouseLeave}
                          >
                            <button
                              onClick={() => setActiveTab(item.id)}
                              className={`w-full flex items-center ${
                                isCollapsed ? 'justify-center p-2 rounded-md' : 'gap-2.5 px-2.5 py-2 rounded-md text-xs'
                              } transition-colors relative ${
                                isActive
                                  ? 'bg-sky-500/15 text-sky-300 font-medium border border-sky-500/30'
                                  : 'text-slate-400 hover:text-slate-100 hover:bg-slate-800/60 border border-transparent'
                              }`}
                            >
                              <Icon className={`w-4 h-4 flex-shrink-0 ${isActive ? 'text-sky-400' : 'text-slate-400'}`} />

                              {!isCollapsed && (
                                <>
                                  <span className="truncate">{item.label}</span>
                                  {item.badge && (
                                    <span
                                      className={`ml-auto text-[9.5px] px-1.5 py-0.5 rounded font-mono border ${
                                        item.badgeType === 'success'
                                          ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30'
                                          : 'bg-slate-800 text-slate-300 border-slate-700'
                                      }`}
                                    >
                                      {item.badge}
                                    </span>
                                  )}
                                </>
                              )}
                            </button>
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>
              );
            })
          )}
        </div>

        {/* FOOTER: EVENT LOGS & SYSTEM STATUS */}
        <div className="p-2.5 border-t border-slate-800 bg-[#0e1525] flex-shrink-0 mt-auto">
          {isCollapsed ? (
            <button
              onClick={() => setActiveTab('events')}
              onMouseEnter={(e) =>
                handleMouseEnter({ label: 'Event Logs & Alerts', category: 'SYSTEM', badge: 'Status' }, e)
              }
              onMouseLeave={handleMouseLeave}
              className={`w-full flex items-center justify-center p-2 rounded-md transition ${
                activeTab === 'events' || activeTab === 'system'
                  ? 'bg-sky-500/15 text-sky-300 border border-sky-500/30'
                  : 'text-slate-400 hover:text-slate-100 hover:bg-slate-800/60 border border-transparent'
              }`}
              title="Event Logs & Alerts"
            >
              <Bell className="w-4 h-4" />
            </button>
          ) : (
            <div className="space-y-1.5">
              <button
                onClick={() => setActiveTab('events')}
                className={`w-full flex items-center justify-between px-2.5 py-2 rounded-md text-xs transition ${
                  activeTab === 'events' || activeTab === 'system'
                    ? 'bg-sky-500/15 text-sky-300 font-medium border border-sky-500/30'
                    : 'text-slate-300 hover:text-white hover:bg-slate-800/60 border border-transparent'
                }`}
              >
                <span className="flex items-center gap-2">
                  <Bell className="w-4 h-4 text-slate-400" />
                  <span>Event Logs &amp; Alerts</span>
                </span>
                <span className="text-[10px] font-mono text-emerald-400">OK</span>
              </button>

              <div className="px-2.5 py-1.5 rounded-md bg-slate-950 border border-slate-800 text-[10px] font-mono text-slate-400 flex items-center justify-between">
                <span className="flex items-center gap-1.5">
                  <Radio className={`w-3 h-3 ${isLive ? 'text-emerald-400' : 'text-slate-500'}`} />
                  Telemetry
                </span>
                <span className={isLive ? 'text-emerald-400' : 'text-slate-400'}>
                  {isLive ? 'ACTIVE' : 'STANDBY'}
                </span>
              </div>
            </div>
          )}
        </div>
      </aside>

      {/* COLLAPSED RAIL TOOLTIP */}
      {isCollapsed && hoveredItem && (
        <div
          className="fixed z-50 pointer-events-none transform -translate-y-1/2"
          style={{ top: `${tooltipPos.top}px`, left: `${tooltipPos.left}px` }}
        >
          <div className="bg-slate-950 border border-slate-700 shadow-xl px-3 py-2 rounded-md text-xs text-slate-100 min-w-[160px] space-y-1">
            <div className="flex items-center justify-between gap-2 text-[9px] font-mono uppercase text-slate-400">
              <span>{hoveredItem.category}</span>
              {hoveredItem.shortcut && <span>Alt+{hoveredItem.shortcut}</span>}
            </div>
            <div className="font-medium text-slate-100">{hoveredItem.label}</div>
          </div>
        </div>
      )}
    </>
  );
}
