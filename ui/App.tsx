import React, { useState, useEffect } from 'react';
import { ViewState } from './types';
import { ConnectView } from './components/ConnectView';
import { HistoryView } from './components/HistoryView';
import { ChatView } from './components/ChatView';
import { IconLink, IconHistory, IconBrain } from './components/Icons';
import { botApi } from './services/botApiService';

const NavItem: React.FC<{
  active: boolean;
  onClick: () => void;
  icon: React.ReactNode;
  label: string;
  badge?: number;
}> = ({ active, onClick, icon, label, badge }) => (
  <button
    onClick={onClick}
    className={`group relative flex items-center justify-center w-12 h-12 md:w-full md:h-14 md:px-4 md:justify-start gap-3 rounded-2xl transition-all duration-300 ${
      active
        ? 'bg-white/10 text-white shadow-[0_0_20px_rgba(255,255,255,0.05)]'
        : 'text-zinc-500 hover:bg-white/5 hover:text-zinc-300'
    }`}
  >
    <div className="relative z-10">
      {icon}
      {badge !== undefined && badge > 0 && (
        <span className="absolute -top-1 -right-1 w-4 h-4 bg-red-500 rounded-full text-[10px] font-bold text-white flex items-center justify-center animate-pulse">
          {badge}
        </span>
      )}
    </div>
    <span className={`hidden md:block font-medium text-sm transition-opacity ${active ? 'opacity-100' : 'opacity-70 group-hover:opacity-100'}`}>
      {label}
    </span>
    {badge !== undefined && badge > 0 && (
      <span className="hidden md:flex ml-auto items-center gap-1.5 px-2 py-0.5 rounded-full bg-red-500/10 border border-red-500/20 text-red-400 text-xs">
        <span className="w-1.5 h-1.5 rounded-full bg-red-500 animate-pulse"></span>
        {badge}
      </span>
    )}
    {active && !badge && (
      <div className="absolute left-0 top-1/2 -translate-y-1/2 w-1 h-6 bg-indigo-500 rounded-r-full hidden md:block shadow-[0_0_10px_#6366f1]" />
    )}
  </button>
);

const App: React.FC = () => {
  const [view, setView] = useState<ViewState>(ViewState.CONNECT);
  const [activeCount, setActiveCount] = useState(0);

  // Fetch active recordings count periodically
  useEffect(() => {
    const fetchActiveCount = async () => {
      try {
        const protocols = await botApi.listProtocols();
        const active = protocols.filter(p =>
          p.status === 'recording' || p.status === 'processing' || p.status === 'starting'
        );
        setActiveCount(active.length);
      } catch (e) {
        console.error('Failed to fetch protocols:', e);
      }
    };

    fetchActiveCount();
    const interval = setInterval(fetchActiveCount, 5000);
    return () => clearInterval(interval);
  }, []);

  return (
    <div className="flex h-screen w-full overflow-hidden bg-zinc-950 text-zinc-200 selection:bg-indigo-500/30 selection:text-indigo-200">

      {/* Sidebar Navigation */}
      <aside className="w-20 md:w-64 flex flex-col items-center md:items-stretch py-8 px-4 border-r border-white/5 bg-zinc-950/50 backdrop-blur-xl z-50">
        <div className="mb-12 flex items-center justify-center md:justify-start px-2">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center shadow-lg shadow-indigo-500/20">
                <span className="font-bold text-white text-sm">P</span>
            </div>
            <span className="hidden md:block ml-3 font-semibold text-lg tracking-tight text-white">Protocol.ai</span>
        </div>

        <nav className="flex flex-col gap-4 w-full">
          <NavItem
            active={view === ViewState.CONNECT}
            onClick={() => setView(ViewState.CONNECT)}
            icon={<IconLink />}
            label="Подключение"
          />
          <NavItem
            active={view === ViewState.HISTORY}
            onClick={() => setView(ViewState.HISTORY)}
            icon={<IconHistory />}
            label="История"
            badge={activeCount}
          />
          <NavItem
            active={view === ViewState.CHAT}
            onClick={() => setView(ViewState.CHAT)}
            icon={<IconBrain />}
            label="Ассистент"
          />
        </nav>

        <div className="mt-auto px-2">
            <div className="hidden md:block p-4 rounded-2xl bg-gradient-to-br from-zinc-900 to-black border border-white/5">
                <div className="text-xs text-zinc-500 mb-2">Статус системы</div>
                <div className="flex items-center gap-2 text-xs font-medium text-green-400">
                    <div className="w-1.5 h-1.5 rounded-full bg-green-500 animate-pulse"></div>
                    Online
                </div>
            </div>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 relative overflow-hidden bg-dot-pattern">
        {/* Subtle Gradient background mesh */}
        <div className="absolute top-0 left-0 w-full h-full overflow-hidden pointer-events-none">
            <div className="absolute top-[-10%] right-[-5%] w-[500px] h-[500px] bg-purple-900/10 blur-[100px] rounded-full mix-blend-screen" />
            <div className="absolute bottom-[-10%] left-[10%] w-[600px] h-[600px] bg-indigo-900/10 blur-[120px] rounded-full mix-blend-screen" />
        </div>

        <div className="relative h-full z-10 transition-all duration-500 ease-in-out">
          {view === ViewState.CONNECT && <ConnectView />}
          {view === ViewState.HISTORY && <HistoryView />}
          {view === ViewState.CHAT && <ChatView />}
        </div>
      </main>
    </div>
  );
};

export default App;
