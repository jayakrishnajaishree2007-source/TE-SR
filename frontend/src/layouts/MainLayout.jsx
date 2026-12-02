import React from 'react';
import Sidebar from '../components/Sidebar';
import Navbar from '../components/Navbar';

export default function MainLayout({ activeTab, setActiveTab, isRerouted, onResetDemo, children }) {
  return (
    <div className="min-h-screen bg-[#070b14] text-slate-100 flex font-['Outfit',sans-serif]">
      {/* Persistent Left Sidebar */}
      <Sidebar activeTab={activeTab} setActiveTab={setActiveTab} />

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        <Navbar isRerouted={isRerouted} onResetDemo={onResetDemo} />
        
        <main className="flex-1 p-5 overflow-y-auto">
          {children}
        </main>
      </div>
    </div>
  );
}
