import React, { useEffect, useState } from 'react';
import Navbar from './components/Navbar';
import Assistant from './pages/Assistant';
import DatabaseExplorer from './pages/DatabaseExplorer';
import { useChat } from './hooks/useChat';
import { fetchHealth } from './services/api';

export default function App() {
  const [activeTab, setActiveTab] = useState('assistant');
  const [health, setHealth] = useState(null);

  const chat = useChat();

  useEffect(() => {
    fetchHealth()
      .then((res) => setHealth(res))
      .catch(() => setHealth({ status: 'degraded' }));
  }, []);

  return (
    <div className="min-h-screen flex flex-col bg-slate-50 text-slate-900">
      <Navbar
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        health={health}
      />
      <main className="flex-1 max-w-6xl w-full mx-auto p-4 sm:p-6">
        {activeTab === 'assistant' ? (
          <Assistant chat={chat} />
        ) : (
          <DatabaseExplorer />
        )}
      </main>
    </div>
  );
}
