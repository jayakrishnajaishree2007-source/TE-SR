import React, { useState, useEffect, useRef, useMemo } from 'react';
import { 
  LayoutDashboard, 
  Bot,
  Server, 
  Activity, 
  Cpu, 
  Sliders, 
  Share2, 
  GitCompare, 
  Award,
  Trees,
  Brain,
  GitMerge,
  Zap,
  Palette,
  ChevronLeft,
  ChevronRight,
  ChevronDown,
  Search,
  X,
  Radio,
  CheckCircle2,
  Sparkles,
  ShieldCheck,
  Command,
  Workflow
} from 'lucide-react';

const THEMES = [
  {
    id: 'deep-indigo',
    name: 'Electric Indigo',
    bg: 'bg-gradient-to-b from-[#151c38] via-[#10162e] to-[#0c1124]',
    border: 'border-r border-indigo-500/30 shadow-[6px_0_30px_rgba(0,0,0,0.7)]',
    headerBg: 'bg-[#1a2346]/85 border-b border-indigo-500/20',
    logoGrad: 'from-indigo-500 via-purple-500 to-pink-500',
    activeBg: 'bg-gradient-to-r from-indigo-600 to-indigo-700 text-white shadow-lg shadow-indigo-600/40 border border-indigo-400/40',
    activeIcon: 'text-white',
    activeDot: 'bg-white',
    activePill: 'bg-indigo-400 shadow-[0_0_10px_#818cf8]',
    badgeActive: 'bg-indigo-900/90 text-indigo-100 border-indigo-400/50',
    badgeInactive: 'bg-slate-800/80 text-indigo-300 border-indigo-900/50',
    sectionHeader: 'text-indigo-300 font-bold',
    itemHover: 'text-slate-300 hover:text-white hover:bg-indigo-950/60 hover:border-indigo-800/40',
    ringColor: 'ring-indigo-400',
    glowColor: 'shadow-indigo-500/25',
    tooltipBorder: 'border-indigo-500/40',
    accentDot: 'bg-indigo-500'
  },
  {
    id: 'cyber-cyan',
    name: 'Cyber Teal',
    bg: 'bg-gradient-to-b from-[#0e2730] via-[#091d24] to-[#06141a]',
    border: 'border-r border-cyan-500/30 shadow-[6px_0_30px_rgba(0,0,0,0.7)]',
    headerBg: 'bg-[#133440]/85 border-b border-cyan-500/20',
    logoGrad: 'from-cyan-400 via-teal-500 to-emerald-500',
    activeBg: 'bg-gradient-to-r from-cyan-600 to-teal-700 text-white shadow-lg shadow-cyan-600/40 border border-cyan-400/40',
    activeIcon: 'text-white',
    activeDot: 'bg-white',
    activePill: 'bg-cyan-300 shadow-[0_0_10px_#67e8f9]',
    badgeActive: 'bg-cyan-900/90 text-cyan-100 border-cyan-400/50',
    badgeInactive: 'bg-slate-800/80 text-cyan-300 border-cyan-900/50',
    sectionHeader: 'text-cyan-300 font-bold',
    itemHover: 'text-slate-300 hover:text-white hover:bg-cyan-950/60 hover:border-cyan-800/40',
    ringColor: 'ring-cyan-400',
    glowColor: 'shadow-cyan-500/25',
    tooltipBorder: 'border-cyan-500/40',
    accentDot: 'bg-cyan-400'
  },
  {
    id: 'royal-purple',
    name: 'Royal Violet',
    bg: 'bg-gradient-to-b from-[#24133d] via-[#1a0c2e] to-[#120722]',
    border: 'border-r border-purple-500/30 shadow-[6px_0_30px_rgba(0,0,0,0.7)]',
    headerBg: 'bg-[#2f194f]/85 border-b border-purple-500/20',
    logoGrad: 'from-purple-500 via-fuchsia-500 to-pink-500',
    activeBg: 'bg-gradient-to-r from-purple-600 to-fuchsia-700 text-white shadow-lg shadow-purple-600/40 border border-purple-400/40',
    activeIcon: 'text-white',
    activeDot: 'bg-white',
    activePill: 'bg-purple-300 shadow-[0_0_10px_#d8b4fe]',
    badgeActive: 'bg-purple-900/90 text-purple-100 border-purple-400/50',
    badgeInactive: 'bg-slate-800/80 text-purple-300 border-purple-900/50',
    sectionHeader: 'text-purple-300 font-bold',
    itemHover: 'text-slate-300 hover:text-white hover:bg-purple-950/60 hover:border-purple-800/40',
    ringColor: 'ring-purple-400',
    glowColor: 'shadow-purple-500/25',
    tooltipBorder: 'border-purple-500/40',
    accentDot: 'bg-purple-500'
  },
  {
    id: 'nordic-slate',
    name: 'Midnight Navy',
    bg: 'bg-gradient-to-b from-[#1e293b] via-[#172033] to-[#0f172a]',
    border: 'border-r border-slate-700/80 shadow-[6px_0_30px_rgba(0,0,0,0.7)]',
    headerBg: 'bg-[#27354d]/85 border-b border-slate-700/50',
    logoGrad: 'from-blue-500 via-indigo-500 to-sky-400',
    activeBg: 'bg-gradient-to-r from-blue-600 to-indigo-700 text-white shadow-lg shadow-blue-600/40 border border-blue-400/40',
    activeIcon: 'text-white',
    activeDot: 'bg-white',
    activePill: 'bg-sky-300 shadow-[0_0_10px_#7dd3fc]',
    badgeActive: 'bg-blue-900/90 text-blue-100 border-blue-400/50',
    badgeInactive: 'bg-slate-800/80 text-blue-300 border-blue-900/50',
    sectionHeader: 'text-blue-300 font-bold',
    itemHover: 'text-slate-300 hover:text-white hover:bg-slate-800/80 hover:border-slate-700/60',
    ringColor: 'ring-blue-400',
    glowColor: 'shadow-blue-500/25',
    tooltipBorder: 'border-blue-500/40',
    accentDot: 'bg-blue-500'
  }
];

export default function Sidebar({ activeTab, setActiveTab }) {
  // Collapsed state persisted in localStorage
  const [isCollapsed, setIsCollapsed] = useState(() => {
    return localStorage.getItem('sr_sidebar_collapsed') === 'true';
  });

  // Current theme persisted in localStorage
  const [currentThemeId, setCurrentThemeId] = useState(() => {
    return localStorage.getItem('sr_sidebar_color_theme') || 'deep-indigo';
  });

  // Quick search filter for navigation modules
  const [searchQuery, setSearchQuery] = useState('');
  const searchInputRef = useRef(null);

  // Collapsible categories state
  const [collapsedSections, setCollapsedSections] = useState({});

  // Tooltip hover state for collapsed rail mode
  const [hoveredItem, setHoveredItem] = useState(null);
  const [tooltipPos, setTooltipPos] = useState({ top: 0, left: 0 });

  const theme = THEMES.find(t => t.id === currentThemeId) || THEMES[0];

  const handleToggleCollapse = () => {
    const nextState = !isCollapsed;
    setIsCollapsed(nextState);
    localStorage.setItem('sr_sidebar_collapsed', String(nextState));
    if (nextState) {
      setSearchQuery(''); // Reset search on collapse
    }
  };

  const handleSelectTheme = (themeId) => {
    setCurrentThemeId(themeId);
    localStorage.setItem('sr_sidebar_color_theme', themeId);
  };

  const toggleSection = (title) => {
    setCollapsedSections(prev => ({
      ...prev,
      [title]: !prev[title]
    }));
  };

  const navCategories = [
    {
      title: "OPERATIONS & INTENT",
      items: [
        { id: 'overview', label: 'Overview', icon: LayoutDashboard, shortcut: '1' },
        { id: 'copilot', label: 'AI Copilot (Ollama)', icon: Bot, badge: 'Ollama AI', badgeType: 'purple', shortcut: '2' },
        { id: 'intents', label: 'Intent Translation', icon: Bot, badge: 'NLP', badgeType: 'cyan', shortcut: '0' },
        { id: 'workflow', label: 'Intent Workflow', icon: Workflow, badge: 'Loop', badgeType: 'green' },
        { id: 'topology', label: 'Topology Console', icon: Server, shortcut: '3' },
        { id: 'telemetry', label: 'Live Telemetry', icon: Activity, badge: 'Live', badgeType: 'green', shortcut: '4' }
      ]
    },
    {
      title: "AI & ML MODELS",
      items: [
        { id: 'prediction', label: 'AI Prediction', icon: Cpu, badge: 'Live', badgeType: 'green', shortcut: '5' },
        { id: 'forecast', label: 'Failure Forecast', icon: ShieldCheck, badge: '30 s ahead', badgeType: 'green' },
        { id: 'training', label: 'XGBoost Training', icon: Award, badge: '97.10%', badgeType: 'cyan', shortcut: '6' },
        { id: 'rf-training', label: 'Random Forest', icon: Trees, badge: '97.11%', badgeType: 'emerald', shortcut: '7' },
        { id: 'mlp-training', label: 'MLP Classifier', icon: Brain, badge: '97.03%', badgeType: 'indigo', shortcut: '8' },
        { id: 'hybrid', label: 'Hybrid Ensembles', icon: GitMerge, badge: '👑 97.33%', badgeType: 'crown', shortcut: '9' },
        { id: 'comparison', label: 'Model Benchmarks', icon: GitCompare, badge: '8 Models', badgeType: 'slate' }
      ]
    },
    {
      title: "ROUTING PROTOCOLS",
      items: [
        { id: 'isis', label: 'IS-IS Routing', icon: Share2, badge: 'SPF', badgeType: 'slate' }
      ]
    }
  ];

  // Flattened items for keyboard shortcuts and search
  const allNavItems = useMemo(() => {
    return navCategories.flatMap(c => c.items);
  }, []);

  // Filtered categories based on searchQuery
  const filteredCategories = useMemo(() => {
    if (!searchQuery.trim()) return navCategories;
    const query = searchQuery.toLowerCase().trim();
    return navCategories.map(cat => ({
      ...cat,
      items: cat.items.filter(item => 
        item.label.toLowerCase().includes(query) || 
        (item.badge && item.badge.toLowerCase().includes(query)) ||
        cat.title.toLowerCase().includes(query)
      )
    })).filter(cat => cat.items.length > 0);
  }, [searchQuery]);

  // Global Keyboard Navigation (Alt+1 through Alt+9 to jump, / to focus search)
  useEffect(() => {
    const handleKeyDown = (e) => {
      // Focus search on '/' key when not already in an input
      if (e.key === '/' && !['INPUT', 'TEXTAREA'].includes(document.activeElement.tagName)) {
        if (!isCollapsed) {
          e.preventDefault();
          searchInputRef.current?.focus();
        }
      }
      // Clear search on Escape
      if (e.key === 'Escape' && searchQuery) {
        setSearchQuery('');
        searchInputRef.current?.blur();
      }
      // Alt+Digit jumps
      if (e.altKey && e.key >= '1' && e.key <= '9') {
        const target = allNavItems.find(item => item.shortcut === e.key);
        if (target) {
          e.preventDefault();
          setActiveTab(target.id);
        }
      }
      // Toggle sidebar shortcut: Ctrl + [
      if ((e.ctrlKey || e.metaKey) && e.key === '[') {
        e.preventDefault();
        handleToggleCollapse();
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isCollapsed, searchQuery, allNavItems]);

  const getBadgeStyle = (type, isActive) => {
    if (isActive) {
      if (type === 'crown') return 'bg-amber-500/30 text-amber-200 border-amber-400/60 shadow-[0_0_12px_rgba(245,158,11,0.4)]';
      if (type === 'green') return 'bg-emerald-500/30 text-emerald-200 border-emerald-400/60';
      return theme.badgeActive;
    }
    switch (type) {
      case 'crown':
        return 'bg-amber-950/70 text-amber-300 border-amber-500/40 shadow-[0_0_8px_rgba(245,158,11,0.2)]';
      case 'green':
        return 'bg-emerald-950/70 text-emerald-300 border-emerald-500/40';
      case 'purple':
        return 'bg-purple-950/70 text-purple-300 border-purple-500/40';
      case 'cyan':
        return 'bg-cyan-950/70 text-cyan-300 border-cyan-500/40';
      case 'emerald':
        return 'bg-teal-950/70 text-teal-300 border-teal-500/40';
      case 'indigo':
        return 'bg-indigo-950/70 text-indigo-300 border-indigo-500/40';
      default:
        return theme.badgeInactive;
    }
  };

  const handleMouseEnter = (item, e) => {
    if (!isCollapsed) return;
    const rect = e.currentTarget.getBoundingClientRect();
    setTooltipPos({
      top: rect.top + rect.height / 2,
      left: rect.right + 12
    });
    setHoveredItem(item);
  };

  const handleMouseLeave = () => {
    if (hoveredItem) setHoveredItem(null);
  };

  return (
    <>
      <aside 
        className={`${isCollapsed ? 'w-20' : 'w-68'} ${theme.bg} ${theme.border} flex flex-col h-screen select-none font-sans transition-all duration-300 ease-in-out relative z-30 flex-shrink-0 shadow-2xl`}
        aria-label="Main Navigation Sidebar"
      >
        
        {/* BRANDING HEADER */}
        <div className={`p-3.5 ${theme.headerBg} backdrop-blur-xl relative transition-all duration-300`}>
          <div className={`flex items-center ${isCollapsed ? 'justify-center' : 'justify-between gap-2.5'}`}>
            
            <div className={`flex items-center gap-3 overflow-hidden ${isCollapsed ? 'justify-center' : ''}`}>
              <div 
                className={`w-10 h-10 rounded-2xl bg-gradient-to-tr ${theme.logoGrad} flex items-center justify-center text-white shadow-xl shadow-indigo-500/30 ring-1 ring-white/30 flex-shrink-0 relative group cursor-pointer transition-transform duration-200 active:scale-95`}
                onClick={() => setActiveTab('overview')}
                title="SR-TE Autonomous Core"
              >
                <Zap className="w-5 h-5 text-white animate-pulse" />
                <span className="absolute -bottom-0.5 -right-0.5 w-3 h-3 rounded-full bg-emerald-500 border-2 border-slate-950"></span>
              </div>

              {!isCollapsed && (
                <div className="overflow-hidden min-w-0 animate-fade-in">
                  <div className="text-xs font-black text-white font-['Outfit',sans-serif] tracking-wider uppercase truncate flex items-center gap-1.5">
                    SR-TE PLATFORM
                    <span className="text-[9px] px-1.5 py-0.2 rounded bg-indigo-500/20 text-indigo-300 font-mono border border-indigo-500/30 font-semibold">
                      v2.4
                    </span>
                  </div>
                  <div className="text-[10px] text-emerald-400 font-mono flex items-center gap-1.5 mt-0.5 truncate">
                    <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-ping"></span>
                    Autonomous Core
                  </div>
                </div>
              )}
            </div>

            {/* Collapse/Expand Toggle Button */}
            <button
              onClick={handleToggleCollapse}
              title={isCollapsed ? "Expand Sidebar (Ctrl+[)" : "Collapse to Rail Mode (Ctrl+[)"}
              className={`p-1.5 rounded-xl bg-white/5 hover:bg-white/15 text-slate-300 hover:text-white border border-white/10 transition-all duration-200 flex items-center justify-center ${isCollapsed ? 'absolute -right-3.5 top-6 bg-slate-900 shadow-xl border-slate-700/80 z-40 rounded-full w-7 h-7' : ''}`}
            >
              {isCollapsed ? (
                <ChevronRight className="w-3.5 h-3.5" />
              ) : (
                <ChevronLeft className="w-3.5 h-3.5" />
              )}
            </button>
          </div>

          {/* Expanded-only Quick Actions: Search & Theme Switcher */}
          {!isCollapsed && (
            <div className="mt-3 pt-2.5 border-t border-white/10 space-y-2.5 animate-fade-in">
              {/* Quick Module Filter Input */}
              <div className="relative">
                <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  ref={searchInputRef}
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Filter modules... (/)"
                  className="w-full bg-slate-950/60 hover:bg-slate-950/80 focus:bg-slate-950 text-slate-200 placeholder-slate-500 text-[11px] rounded-xl pl-8 pr-7 py-1.5 border border-white/10 focus:border-indigo-400 focus:outline-none focus:ring-1 focus:ring-indigo-400/30 transition-all font-mono"
                />
                {searchQuery ? (
                  <button
                    onClick={() => setSearchQuery('')}
                    className="absolute right-2 top-1/2 -translate-y-1/2 text-slate-400 hover:text-white p-0.5"
                  >
                    <X className="w-3 h-3" />
                  </button>
                ) : (
                  <span className="absolute right-2 top-1/2 -translate-y-1/2 text-[9px] text-slate-500 font-mono px-1 rounded bg-white/5 border border-white/10">
                    /
                  </span>
                )}
              </div>

              {/* Theme Accent Picker */}
              <div className="flex items-center justify-between pt-0.5">
                <span className="text-[9px] font-semibold text-slate-300 uppercase tracking-wider flex items-center gap-1 font-mono">
                  <Palette className="w-3 h-3 text-slate-400" />
                  Accent: <span className="text-white capitalize">{theme.name.split(' ')[1] || theme.name}</span>
                </span>
                <div className="flex items-center gap-1.5 bg-slate-950/50 p-1 rounded-full border border-white/10">
                  {THEMES.map(t => (
                    <button
                      key={t.id}
                      onClick={() => handleSelectTheme(t.id)}
                      title={t.name}
                      className={`w-3.5 h-3.5 rounded-full transition-transform ${
                        t.id === 'deep-indigo' ? 'bg-indigo-500' :
                        t.id === 'cyber-cyan' ? 'bg-cyan-400' :
                        t.id === 'royal-purple' ? 'bg-purple-500' : 'bg-blue-500'
                      } ${currentThemeId === t.id ? 'ring-2 ring-white ring-offset-2 ring-offset-slate-950 scale-110 shadow-[0_0_8px_rgba(255,255,255,0.4)]' : 'opacity-50 hover:opacity-100 hover:scale-105'}`}
                    />
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>

        {/* NAVIGATION ITEMS */}
        <div className={`flex-1 overflow-y-auto ${isCollapsed ? 'p-2 space-y-3' : 'p-3 space-y-4'} custom-scrollbar`}>
          {filteredCategories.length === 0 ? (
            <div className="text-center py-8 px-2 space-y-2">
              <p className="text-xs text-slate-400">No matching views found</p>
              <button
                onClick={() => setSearchQuery('')}
                className="text-[11px] text-indigo-400 hover:underline font-mono"
              >
                Clear filter
              </button>
            </div>
          ) : (
            filteredCategories.map((section, sIdx) => {
              const isSectionCollapsed = !searchQuery && collapsedSections[section.title];
              return (
                <div key={sIdx} className="space-y-1">
                  
                  {/* Category Section Header */}
                  {!isCollapsed ? (
                    <button
                      onClick={() => toggleSection(section.title)}
                      className={`w-full flex items-center justify-between text-[9.5px] font-bold ${theme.sectionHeader} px-2.5 py-1 uppercase tracking-wider font-mono hover:opacity-80 transition group`}
                    >
                      <span className="flex items-center gap-1.5">
                        <span className={`w-1 h-1 rounded-full ${theme.accentDot}`}></span>
                        {section.title}
                      </span>
                      <div className="flex items-center gap-1.5">
                        <span className="text-[8.5px] px-1.5 py-0.2 rounded-full bg-white/5 text-slate-400 border border-white/5 font-normal">
                          {section.items.length}
                        </span>
                        <ChevronDown className={`w-3 h-3 text-slate-500 transition-transform duration-200 ${isSectionCollapsed ? '-rotate-90' : ''}`} />
                      </div>
                    </button>
                  ) : (
                    sIdx > 0 && <div className="border-t border-white/10 my-2 mx-1" />
                  )}

                  {/* Section Items */}
                  {!isSectionCollapsed && (
                    <div className="space-y-1 animate-fade-in">
                      {section.items.map((item) => {
                        const Icon = item.icon;
                        const isActive = activeTab === item.id;
                        const badgeClass = getBadgeStyle(item.badgeType, isActive);

                        return (
                          <div 
                            key={item.id}
                            className="relative group"
                            onMouseEnter={(e) => handleMouseEnter({ ...item, category: section.title }, e)}
                            onMouseLeave={handleMouseLeave}
                          >
                            <button
                              onClick={() => setActiveTab(item.id)}
                              className={`w-full flex items-center ${
                                isCollapsed 
                                  ? 'justify-center p-2.5 rounded-xl' 
                                  : 'gap-2.5 px-3 py-2.5 rounded-xl text-xs font-medium'
                              } transition-all duration-200 relative ${
                                isActive
                                  ? `${theme.activeBg} font-semibold ${theme.glowColor}`
                                  : `${theme.itemHover} border border-transparent`
                              } active:scale-[0.98]`}
                            >
                              {/* Left Active Glow Indicator Bar (Expanded) */}
                              {isActive && !isCollapsed && (
                                <span className={`absolute left-0 top-1/2 -translate-y-1/2 w-1.5 h-5 rounded-r-md ${theme.activePill}`} />
                              )}

                              <Icon className={`${isCollapsed ? 'w-5 h-5' : 'w-3.5 h-3.5'} flex-shrink-0 transition-transform duration-200 group-hover:scale-110 ${
                                isActive ? theme.activeIcon : 'text-slate-400 group-hover:text-slate-200'
                              }`} />

                              {!isCollapsed && (
                                <>
                                  <span className="truncate">{item.label}</span>

                                  {/* Badge / Indicator */}
                                  {item.badge && (
                                    <span className={`ml-auto text-[9px] px-1.5 py-0.5 rounded font-mono font-bold border transition-colors ${badgeClass}`}>
                                      {item.badge}
                                    </span>
                                  )}

                                  {isActive && !item.badge && (
                                    <span className={`ml-auto w-1.5 h-1.5 rounded-full ${theme.activeDot} flex-shrink-0 animate-pulse`} />
                                  )}
                                </>
                              )}

                              {/* Dot in Collapsed Rail Mode if Active */}
                              {isCollapsed && isActive && (
                                <span className="absolute -top-0.5 -right-0.5 w-2 h-2 rounded-full bg-cyan-400 ring-2 ring-slate-950 animate-ping" />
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

        {/* SYSTEM STATUS FOOTER */}
        <div className={`p-3 border-t border-white/10 ${theme.headerBg} backdrop-blur-xl relative transition-all duration-300`}>
          {isCollapsed ? (
            <button
              onClick={() => setActiveTab('system')}
              onMouseEnter={(e) => handleMouseEnter({ 
                label: 'System Diagnostics', 
                category: 'AUTONOMOUS CORE', 
                badge: '100% HEALTHY', 
                badgeType: 'green',
                desc: 'All 10 backbone nodes operating with zero packet loss' 
              }, e)}
              onMouseLeave={handleMouseLeave}
              className={`w-full flex items-center justify-center p-2.5 rounded-xl transition-all ${
                activeTab === 'system'
                  ? `${theme.activeBg} font-semibold shadow-lg`
                  : `${theme.itemHover} border border-transparent`
              }`}
              title="System Status"
            >
              <div className="relative">
                <Sliders className={`w-5 h-5 ${activeTab === 'system' ? theme.activeIcon : 'text-slate-400'}`} />
                <span className="absolute -bottom-0.5 -right-0.5 w-2 h-2 rounded-full bg-emerald-400 ring-2 ring-slate-950 animate-pulse" />
              </div>
            </button>
          ) : (
            <div className="space-y-2">
              <button
                onClick={() => setActiveTab('system')}
                className={`w-full flex items-center justify-between px-3 py-2.5 rounded-xl text-xs transition-all ${
                  activeTab === 'system'
                    ? `${theme.activeBg} font-semibold shadow-md`
                    : `${theme.itemHover} border border-transparent`
                }`}
              >
                <div className="flex items-center gap-2">
                  <Sliders className={`w-3.5 h-3.5 ${activeTab === 'system' ? theme.activeIcon : 'text-slate-400'}`} />
                  <span className="font-medium">System Status</span>
                </div>
                <span className="text-[10px] text-emerald-300 font-mono font-bold bg-emerald-500/20 px-2 py-0.5 rounded-lg border border-emerald-500/40 flex items-center gap-1 shadow-[0_0_8px_rgba(16,185,129,0.2)]">
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>
                  Healthy
                </span>
              </button>

              {/* Real-time Telemetry Micro-Indicator */}
              <div className="px-2.5 py-1.5 rounded-xl bg-slate-950/60 border border-white/5 text-[9.5px] font-mono text-slate-400 flex items-center justify-between">
                <span className="flex items-center gap-1 text-slate-300">
                  <Radio className="w-3 h-3 text-cyan-400 animate-pulse" />
                  SR Telemetry
                </span>
                <span className="text-emerald-400 font-semibold">10/10 Nodes UP</span>
              </div>
            </div>
          )}
        </div>

      </aside>

      {/* FLOATING HOVER TOOLTIP FOR COLLAPSED RAIL MODE */}
      {isCollapsed && hoveredItem && (
        <div 
          className="fixed z-50 pointer-events-none transform -translate-y-1/2 animate-in fade-in zoom-in-95 duration-150"
          style={{ top: `${tooltipPos.top}px`, left: `${tooltipPos.left}px` }}
        >
          <div className={`bg-slate-950/95 backdrop-blur-xl border ${theme.tooltipBorder} shadow-2xl p-2.5 rounded-xl text-xs font-sans text-slate-100 min-w-[170px] max-w-[240px] space-y-1.5 relative`}>
            
            {/* Left arrow pointer */}
            <div className={`absolute top-1/2 -left-1.5 -translate-y-1/2 w-3 h-3 bg-slate-950 border-l border-b ${theme.tooltipBorder} rotate-45`}></div>

            <div className="flex items-center justify-between gap-2 border-b border-white/10 pb-1">
              <span className="text-[9px] font-mono uppercase tracking-wider text-slate-400 font-bold">
                {hoveredItem.category}
              </span>
              {hoveredItem.shortcut && (
                <span className="text-[9px] font-mono px-1 rounded bg-white/10 text-slate-300">
                  Alt+{hoveredItem.shortcut}
                </span>
              )}
            </div>

            <div className="flex items-center justify-between gap-2">
              <span className="font-semibold text-white text-[12px]">{hoveredItem.label}</span>
              {hoveredItem.badge && (
                <span className={`text-[9px] px-1.5 py-0.5 rounded font-mono font-bold border ${getBadgeStyle(hoveredItem.badgeType, false)}`}>
                  {hoveredItem.badge}
                </span>
              )}
            </div>

            {hoveredItem.desc && (
              <p className="text-[10px] text-slate-400 leading-snug">
                {hoveredItem.desc}
              </p>
            )}
          </div>
        </div>
      )}
    </>
  );
}
