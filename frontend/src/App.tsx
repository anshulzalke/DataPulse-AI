import React, { useCallback, useEffect, useState } from "react";
import { AiAssistantDrawer } from "./components/chat/AiAssistantDrawer";
import { Header } from "./components/layout/Header";
import { Sidebar } from "./components/layout/Sidebar";
import { DataQualityPage } from "./pages/DataQualityPage";
import { ExecutiveDashboard } from "./pages/ExecutiveDashboard";
import { KnowledgeBasePage } from "./pages/KnowledgeBasePage";
import { PipelineMonitoringPage } from "./pages/PipelineMonitoringPage";
import { monitoringApi } from "./services/api";
import type { PageKey } from "./types";

export const App: React.FC = () => {
  const [activePage, setActivePage] = useState<PageKey>("dashboard");
  const [copilotOpen, setCopilotOpen] = useState<boolean>(false);
  const [refreshSignal, setRefreshSignal] = useState<number>(0);
  const [dbConnected, setDbConnected] = useState<boolean | null>(null);

  const checkHealth = useCallback(async () => {
    try {
      const res = await monitoringApi.getHealth();
      setDbConnected(res.database === "connected");
    } catch {
      setDbConnected(false);
    }
  }, []);

  useEffect(() => {
    void checkHealth();
  }, [checkHealth, refreshSignal]);

  const handleRefresh = () => {
    setRefreshSignal((prev) => prev + 1);
  };

  return (
    <div className="flex h-screen w-full overflow-hidden bg-slate-50">
      <Sidebar
        activePage={activePage}
        onSelectPage={setActivePage}
        onOpenCopilot={() => setCopilotOpen(true)}
        dbConnected={dbConnected}
      />

      <div className="flex flex-1 flex-col min-w-0 overflow-hidden">
        <Header
          activePage={activePage}
          onRefresh={handleRefresh}
          onOpenCopilot={() => setCopilotOpen(true)}
        />

        <main className="flex-1 overflow-y-auto p-6">
          {activePage === "dashboard" && (
            <ExecutiveDashboard refreshSignal={refreshSignal} />
          )}
          {activePage === "quality" && (
            <DataQualityPage refreshSignal={refreshSignal} />
          )}
          {activePage === "monitoring" && (
            <PipelineMonitoringPage refreshSignal={refreshSignal} />
          )}
          {activePage === "knowledge" && (
            <KnowledgeBasePage refreshSignal={refreshSignal} />
          )}
        </main>
      </div>

      <AiAssistantDrawer
        isOpen={copilotOpen}
        onClose={() => setCopilotOpen(false)}
      />
    </div>
  );
};

export default App;
