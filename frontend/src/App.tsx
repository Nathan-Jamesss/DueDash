import { useEffect, useState, useCallback } from "react";
import { Nav } from "./components/Nav";
import { ItemList } from "./components/ItemList";
import { DecisionFeed } from "./components/DecisionFeed";
import { PendingApprovals } from "./components/PendingApprovals";
import { TransactionLog } from "./components/TransactionLog";
import { MemoryPanel } from "./components/MemoryPanel";
import { StatsDashboard } from "./components/StatsDashboard";
import { api } from "./api";
import type { ApiItem, ApiDecision, ApiTransaction, ApiMemory, ApiStats } from "./api";
import "./theme.css";

type Mode = "personal" | "team";

export default function App() {
  const [mode, setMode] = useState<Mode>("personal");
  const [items, setItems] = useState<ApiItem[]>([]);
  const [decisions, setDecisions] = useState<ApiDecision[]>([]);
  const [transactions, setTransactions] = useState<ApiTransaction[]>([]);
  const [memories, setMemories] = useState<ApiMemory[]>([]);
  const [stats, setStats] = useState<ApiStats | null>(null);

  const refresh = useCallback(async () => {
    const [itemsData, decisionsData, txData, memData, statsData] = await Promise.all([
      api.listItems(mode),
      api.listDecisions(),
      api.listTransactions(),
      api.listMemory(),
      api.getStats(),
    ]);
    setItems(itemsData);
    setDecisions(decisionsData);
    setTransactions(txData);
    setMemories(memData);
    setStats(statsData);
  }, [mode]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  async function handleRunNow() {
    await api.runNow();
    await refresh();
  }

  return (
    <div style={{ maxWidth: 960, margin: "0 auto", padding: "var(--space-24)" }}>
      <Nav mode={mode} onModeChange={setMode} />
      <button className="btn-primary" onClick={handleRunNow} style={{ margin: "var(--space-18) 0" }}>Run Now</button>

      <h2>Pending approvals</h2>
      <PendingApprovals items={items} onResolved={refresh} />

      <h2>Items</h2>
      <ItemList items={items} />

      <h2>Decision feed</h2>
      <DecisionFeed decisions={decisions} />

      <h2>Transactions</h2>
      <TransactionLog transactions={transactions} />

      <h2>What the agent has learned</h2>
      <MemoryPanel memories={memories} />

      {stats && (
        <>
          <h2>Stats</h2>
          <StatsDashboard stats={stats} />
        </>
      )}
    </div>
  );
}
