import React, { useEffect, useRef, useState } from 'react';
import Sidebar from '../components/Sidebar';
import Navbar from '../components/Navbar';

// App shell: fixed-height viewport, sidebar pinned on the left, slim top bar,
// and a single scroll container for page content so headers never overlap it.
export default function MainLayout({ activeTab, setActiveTab, children }) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const scrollRef = useRef(null);

  // Start each page at the top
  useEffect(() => {
    scrollRef.current?.scrollTo({ top: 0 });
  }, [activeTab]);

  return (
    <div className="h-screen flex overflow-hidden bg-canvas text-slate-100">
      <Sidebar
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />

      <div className="flex-1 flex flex-col min-w-0">
        <Navbar activeTab={activeTab} onOpenMenu={() => setMobileOpen(true)} />
        <main ref={scrollRef} className="flex-1 overflow-y-auto">
          <div className="max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-8 py-6 lg:py-8">{children}</div>
        </main>
      </div>
    </div>
  );
}
