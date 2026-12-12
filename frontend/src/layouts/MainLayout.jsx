import React from 'react';
import Sidebar from '../components/Sidebar';
import Navbar from '../components/Navbar';

export default function MainLayout({ activeTab, setActiveTab, isRerouted, onResetDemo, children }) {
  return (
    <div className="h-screen overflow-hidden bg-[#090d16] text-slate-100 flex font-sans">
      <Sidebar activeTab={activeTab} setActiveTab={setActiveTab} />

      <div className="flex-1 flex flex-col min-w-0 h-full overflow-hidden">
        <div className="flex-shrink-0">
          <Navbar isRerouted={isRerouted} onResetDemo={onResetDemo} />
        </div>

        <main className="flex-1 min-h-0 p-5 md:p-6 overflow-y-auto overflow-x-hidden">
          {children}
        </main>
      </div>
    </div>
  );
}
