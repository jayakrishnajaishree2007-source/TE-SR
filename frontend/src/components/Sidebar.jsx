import React, { useEffect, useState } from 'react';
import { ChevronsLeft, ChevronsRight, ExternalLink, Zap, X } from 'lucide-react';
import { NAV_GROUPS, FOOTER_ITEMS, TRAFFIC_GENERATOR_URL } from '../config/navigation';
import { useLiveTelemetry } from '../context/LiveTelemetryContext';

function cx(...c) {
  return c.filter(Boolean).join(' ');
}

function NavItem({ item, active, collapsed, onSelect }) {
  const Icon = item.icon;
  return (
    <button
      type="button"
      onClick={() => onSelect(item.id)}
      title={collapsed ? item.label : undefined}
      aria-current={active ? 'page' : undefined}
      className={cx(
        'group relative w-full flex items-center gap-3 rounded-lg text-[13px] transition-colors',
        collapsed ? 'h-10 justify-center' : 'h-9 px-3',
        active
          ? 'text-white bg-[rgba(79,118,240,0.14)]'
          : 'text-slate-400 hover:text-slate-100 hover:bg-white/[0.04]'
      )}
    >
      {active && <span className="absolute left-0 top-2 bottom-2 w-[3px] rounded-r bg-brand-400" />}
      <Icon className={cx('w-[18px] h-[18px] shrink-0', active ? 'text-brand-300' : 'text-slate-500 group-hover:text-slate-300')} strokeWidth={1.75} />
      {!collapsed && (
        <>
          <span className={cx('truncate flex-1 text-left', active && 'font-medium')}>{item.label}</span>
          {item.live && <span className="dot bg-emerald-400" title="Live data" />}
          {item.meta && <span className="font-mono text-2xs text-slate-500">{item.meta}</span>}
        </>
      )}
    </button>
  );
}

export default function Sidebar({ activeTab, setActiveTab, mobileOpen, onCloseMobile }) {
  const [collapsed, setCollapsed] = useState(() => {
    try { return localStorage.getItem('sr_sidebar_collapsed') === 'true'; } catch { return false; }
  });
  const telemetry = useLiveTelemetry();

  const toggle = () => {
    setCollapsed((prev) => {
      const next = !prev;
      try { localStorage.setItem('sr_sidebar_collapsed', String(next)); } catch { /* ignore */ }
      return next;
    });
  };

  // Ctrl/Cmd + [ collapses the sidebar
  useEffect(() => {
    const onKey = (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key === '[') {
        e.preventDefault();
        toggle();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  const select = (id) => {
    setActiveTab(id);
    onCloseMobile?.();
  };

  const isCollapsed = collapsed && !mobileOpen;
  const online = telemetry?.backendOnline;

  return (
    <>
      {/* Mobile backdrop */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 bg-black/60 lg:hidden" onClick={onCloseMobile} aria-hidden="true" />
      )}

      <aside
        aria-label="Main navigation"
        className={cx(
          'flex flex-col shrink-0 h-full z-50 border-r border-line bg-[#0c111a] transition-[width,transform] duration-200',
          isCollapsed ? 'w-[68px]' : 'w-[248px]',
          'fixed inset-y-0 left-0 lg:static',
          mobileOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        )}
      >
        {/* Brand */}
        <div className={cx('h-14 flex items-center border-b border-line shrink-0', isCollapsed ? 'justify-center px-2' : 'px-4 gap-3')}>
          <div className="w-8 h-8 rounded-lg bg-brand-500 flex items-center justify-center shrink-0">
            <svg viewBox="0 0 24 24" className="w-[18px] h-[18px] text-white" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <circle cx="5" cy="6" r="2" /><circle cx="19" cy="6" r="2" /><circle cx="12" cy="18" r="2" />
              <path d="M7 6h10M6 8l5 8.5M18 8l-5 8.5" />
            </svg>
          </div>
          {!isCollapsed && (
            <div className="min-w-0 flex-1">
              <div className="text-sm font-semibold text-slate-100 leading-tight">TE-SR Console</div>
              <div className="text-2xs text-slate-500 leading-tight">Intent-driven Segment Routing</div>
            </div>
          )}
          {mobileOpen && (
            <button className="btn-ghost w-8 px-0 lg:hidden" onClick={onCloseMobile} aria-label="Close menu">
              <X className="w-4 h-4" />
            </button>
          )}
        </div>

        {/* Groups */}
        <nav className={cx('flex-1 overflow-y-auto scroll-thin py-4', isCollapsed ? 'px-2' : 'px-3')}>
          {NAV_GROUPS.map((group, gi) => (
            <div key={group.id} className={gi > 0 ? 'mt-5' : ''}>
              {isCollapsed ? (
                gi > 0 && <div className="mx-2 mb-3 border-t border-line" />
              ) : (
                <div className="px-3 mb-1.5 eyebrow text-slate-500">{group.label}</div>
              )}
              <div className="space-y-0.5">
                {group.items.map((item) => (
                  <NavItem
                    key={item.id}
                    item={item}
                    collapsed={isCollapsed}
                    active={activeTab === item.id || (item.id === 'copilot' && activeTab === 'agent') || (item.id === 'prediction' && activeTab === 'ai')}
                    onSelect={select}
                  />
                ))}
              </div>
            </div>
          ))}
        </nav>

        {/* Footer */}
        <div className={cx('border-t border-line py-3 space-y-0.5 shrink-0', isCollapsed ? 'px-2' : 'px-3')}>
          <a
            href={TRAFFIC_GENERATOR_URL}
            target="_blank"
            rel="noreferrer"
            title={isCollapsed ? 'Traffic Generator' : undefined}
            className={cx(
              'group w-full flex items-center gap-3 rounded-lg text-[13px] text-slate-400 hover:text-slate-100 hover:bg-white/[0.04] transition-colors',
              isCollapsed ? 'h-10 justify-center' : 'h-9 px-3'
            )}
          >
            <Zap className="w-[18px] h-[18px] text-slate-500 group-hover:text-amber-300 shrink-0" strokeWidth={1.75} />
            {!isCollapsed && (
              <>
                <span className="flex-1 text-left">Traffic Generator</span>
                <ExternalLink className="w-3.5 h-3.5 text-slate-600" />
              </>
            )}
          </a>
          {FOOTER_ITEMS.map((item) => (
            <NavItem key={item.id} item={item} collapsed={isCollapsed} active={activeTab === item.id} onSelect={select} />
          ))}

          {!isCollapsed && (
            <div className="mt-2 mx-1 px-3 py-2.5 rounded-lg bg-surface-2 border border-line flex items-center gap-2.5">
              <span className={cx('dot', online ? 'bg-emerald-400' : online === false ? 'bg-rose-400' : 'bg-slate-500')} />
              <div className="min-w-0 flex-1">
                <div className="text-xs text-slate-200 leading-tight">
                  {online ? 'Backend connected' : online === false ? 'Backend offline' : 'Connecting…'}
                </div>
                <div className="text-2xs text-slate-500 leading-tight font-mono truncate">localhost:8000</div>
              </div>
            </div>
          )}

          <button
            type="button"
            onClick={toggle}
            className={cx(
              'hidden lg:flex w-full items-center gap-3 rounded-lg text-xs text-slate-500 hover:text-slate-200 hover:bg-white/[0.04] transition-colors mt-1',
              isCollapsed ? 'h-10 justify-center' : 'h-8 px-3'
            )}
            title={isCollapsed ? 'Expand sidebar (Ctrl+[)' : 'Collapse sidebar (Ctrl+[)'}
          >
            {isCollapsed ? <ChevronsRight className="w-4 h-4" /> : <><ChevronsLeft className="w-4 h-4" /><span>Collapse</span></>}
          </button>
        </div>
      </aside>
    </>
  );
}
