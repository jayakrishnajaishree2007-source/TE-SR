import React, { useState } from 'react';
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
  Palette
} from 'lucide-react';

const THEMES = [
  {
    id: 'deep-indigo',
    name: 'Electric Indigo',
    bg: 'bg-gradient-to-b from-[#151c38] via-[#10162e] to-[#0c1124]',
    border: 'border-r border-indigo-500/30 shadow-[6px_0_30px_rgba(0,0,0,0.7)]',
    headerBg: 'bg-[#1a2346]/80 border-b border-indigo-500/20',
    logoGrad: 'from-indigo-500 via-purple-500 to-pink-500',
    activeBg: 'bg-indigo-600 text-white shadow-lg shadow-indigo-600/40 border border-indigo-400/30',
    activeIcon: 'text-white',
    activeDot: 'bg-white',
    badgeActive: 'bg-indigo-800 text-white border-indigo-400/40',
    badgeInactive: 'bg-slate-800/90 text-indigo-300 border-indigo-900/40',
    sectionHeader: 'text-indigo-300 font-bold',
    itemHover: 'text-slate-300 hover:text-white hover:bg-indigo-950/60'
  },
  {
    id: 'cyber-cyan',
    name: 'Cyber Teal',
    bg: 'bg-gradient-to-b from-[#0e2730] via-[#091d24] to-[#06141a]',
    border: 'border-r border-cyan-500/30 shadow-[6px_0_30px_rgba(0,0,0,0.7)]',
    headerBg: 'bg-[#133440]/80 border-b border-cyan-500/20',
    logoGrad: 'from-cyan-400 via-teal-500 to-emerald-500',
    activeBg: 'bg-cyan-600 text-white shadow-lg shadow-cyan-600/40 border border-cyan-400/30',
    activeIcon: 'text-white',
    activeDot: 'bg-white',
    badgeActive: 'bg-cyan-800 text-white border-cyan-400/40',
    badgeInactive: 'bg-slate-800/90 text-cyan-300 border-cyan-900/40',
    sectionHeader: 'text-cyan-300 font-bold',
    itemHover: 'text-slate-300 hover:text-white hover:bg-cyan-950/60'
  },
  {
    id: 'royal-purple',
    name: 'Royal Violet',
    bg: 'bg-gradient-to-b from-[#24133d] via-[#1a0c2e] to-[#120722]',
    border: 'border-r border-purple-500/30 shadow-[6px_0_30px_rgba(0,0,0,0.7)]',
    headerBg: 'bg-[#2f194f]/80 border-b border-purple-500/20',
    logoGrad: 'from-purple-500 via-fuchsia-500 to-pink-500',
    activeBg: 'bg-purple-600 text-white shadow-lg shadow-purple-600/40 border border-purple-400/30',
    activeIcon: 'text-white',
    activeDot: 'bg-white',
    badgeActive: 'bg-purple-800 text-white border-purple-400/40',
    badgeInactive: 'bg-slate-800/90 text-purple-300 border-purple-900/40',
    sectionHeader: 'text-purple-300 font-bold',
    itemHover: 'text-slate-300 hover:text-white hover:bg-purple-950/60'
  },
  {
    id: 'nordic-slate',
    name: 'Midnight Navy',
    bg: 'bg-gradient-to-b from-[#1e293b] via-[#172033] to-[#0f172a]',
    border: 'border-r border-slate-700/80 shadow-[6px_0_30px_rgba(0,0,0,0.7)]',
    headerBg: 'bg-[#27354d]/80 border-b border-slate-700/50',
    logoGrad: 'from-blue-500 via-indigo-500 to-sky-400',
    activeBg: 'bg-blue-600 text-white shadow-lg shadow-blue-600/40 border border-blue-400/30',
    activeIcon: 'text-white',
    activeDot: 'bg-white',
    badgeActive: 'bg-blue-800 text-white border-blue-400/40',
    badgeInactive: 'bg-slate-800/90 text-blue-300 border-blue-900/40',
    sectionHeader: 'text-blue-300 font-bold',
    itemHover: 'text-slate-300 hover:text-white hover:bg-slate-800/80'
  }
];

export default function Sidebar({ activeTab, setActiveTab }) {
  const [currentThemeId, setCurrentThemeId] = useState(() => {
    return localStorage.getItem('sr_sidebar_color_theme') || 'deep-indigo';
  });

  const theme = THEMES.find(t => t.id === currentThemeId) || THEMES[0];

  const handleSelectTheme = (themeId) => {
    setCurrentThemeId(themeId);
    localStorage.setItem('sr_sidebar_color_theme', themeId);
  };

  const navCategories = [
    {
      title: "OPERATIONS & INTENT",
      items: [
        { id: 'overview', label: 'Overview', icon: LayoutDashboard },
        { id: 'intents', label: 'AI Copilot (ChatGPT)', icon: Bot, badge: 'GPT-4o' },
        { id: 'topology', label: 'Topology Console', icon: Server },
        { id: 'telemetry', label: 'Live Telemetry', icon: Activity }
      ]
    },
    {
      title: "AI & ML MODELS",
      items: [
        { id: 'prediction', label: 'AI Prediction', icon: Cpu, badge: 'Live' },
        { id: 'training', label: 'XGBoost Training', icon: Award, badge: '96.78%' },
        { id: 'rf-training', label: 'Random Forest', icon: Trees, badge: '96.39%' },
        { id: 'mlp-training', label: 'MLP Classifier', icon: Brain, badge: '96.70%' },
        { id: 'hybrid', label: 'XGBoost + MLP Hybrid', icon: GitMerge, badge: '👑 96.83%' },
        { id: 'comparison', label: 'Model Benchmarks', icon: GitCompare, badge: '4 Models' }
      ]
    },
    {
      title: "ROUTING PROTOCOLS",
      items: [
        { id: 'isis', label: 'IS-IS Routing', icon: Share2 }
      ]
    }
  ];

  return (
    <aside className={`w-64 ${theme.bg} ${theme.border} flex flex-col h-screen select-none font-sans transition-colors duration-500 relative z-20`}>
      
      {/* BRANDING HEADER */}
      <div className={`p-4 ${theme.headerBg} backdrop-blur-md`}>
        <div className="flex items-center gap-3">
          <div className={`w-9 h-9 rounded-2xl bg-gradient-to-tr ${theme.logoGrad} flex items-center justify-center text-white shadow-xl shadow-indigo-500/30 ring-1 ring-white/30 flex-shrink-0`}>
            <Zap className="w-4 h-4 text-white" />
          </div>
          <div className="overflow-hidden">
            <div className="text-xs font-black text-white font-['Outfit',sans-serif] tracking-wider uppercase truncate">
              SR-TE NOC PLATFORM
            </div>
            <div className="text-[10px] text-emerald-400 font-mono flex items-center gap-1.5 mt-0.5">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>
              Autonomous Core
            </div>
          </div>
        </div>

        {/* Quick Theme Swatches */}
        <div className="flex items-center justify-between mt-3 pt-2.5 border-t border-white/10">
          <span className="text-[9px] font-semibold text-slate-300 uppercase tracking-wider flex items-center gap-1">
            <Palette className="w-3 h-3 text-slate-400" />
            Theme Accent
          </span>
          <div className="flex items-center gap-1.5">
            {THEMES.map(t => (
              <button
                key={t.id}
                onClick={() => handleSelectTheme(t.id)}
                title={t.name}
                className={`w-3.5 h-3.5 rounded-full transition-transform ${
                  t.id === 'deep-indigo' ? 'bg-indigo-500' :
                  t.id === 'cyber-cyan' ? 'bg-cyan-400' :
                  t.id === 'royal-purple' ? 'bg-purple-500' : 'bg-blue-500'
                } ${currentThemeId === t.id ? 'ring-2 ring-white ring-offset-2 ring-offset-slate-950 scale-110' : 'opacity-60 hover:opacity-100'}`}
              />
            ))}
          </div>
        </div>
      </div>

      {/* NAVIGATION SECTIONS */}
      <div className="flex-1 overflow-y-auto p-3 space-y-4">
        {navCategories.map((section, sIdx) => (
          <div key={sIdx} className="space-y-1">
            <div className={`text-[9.5px] font-bold ${theme.sectionHeader} px-2.5 py-1 uppercase tracking-wider font-mono`}>
              {section.title}
            </div>
            {section.items.map((item) => {
              const Icon = item.icon;
              const isActive = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => setActiveTab(item.id)}
                  className={`w-full flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-xs font-medium transition-all ${
                    isActive
                      ? `${theme.activeBg} font-semibold`
                      : `${theme.itemHover} border border-transparent`
                  }`}
                >
                  <Icon className={`w-3.5 h-3.5 flex-shrink-0 ${isActive ? theme.activeIcon : 'text-slate-400'}`} />
                  <span className="truncate">{item.label}</span>
                  {item.badge && (
                    <span className={`ml-auto text-[9px] px-1.5 py-0.5 rounded font-mono font-bold border ${
                      isActive 
                        ? theme.badgeActive
                        : `${theme.badgeInactive}`
                    }`}>
                      {item.badge}
                    </span>
                  )}
                  {isActive && !item.badge && (
                    <span className={`ml-auto w-1.5 h-1.5 rounded-full ${theme.activeDot} flex-shrink-0 animate-pulse`} />
                  )}
                </button>
              );
            })}
          </div>
        ))}
      </div>

      {/* SYSTEM STATUS FOOTER */}
      <div className={`p-3 border-t border-white/10 ${theme.headerBg} backdrop-blur-md`}>
        <button
          onClick={() => setActiveTab('system')}
          className={`w-full flex items-center justify-between px-3 py-2 rounded-xl text-xs transition-all ${
            activeTab === 'system'
              ? `${theme.activeBg} font-semibold`
              : `${theme.itemHover} border border-transparent`
          }`}
        >
          <div className="flex items-center gap-2">
            <Sliders className={`w-3.5 h-3.5 ${activeTab === 'system' ? theme.activeIcon : 'text-slate-400'}`} />
            <span className="font-medium">System Status</span>
          </div>
          <span className="text-[10px] text-emerald-300 font-mono font-bold bg-emerald-500/20 px-1.5 py-0.5 rounded border border-emerald-500/30">
            Healthy
          </span>
        </button>
      </div>

    </aside>
  );
}
