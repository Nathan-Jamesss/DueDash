import { useEffect, useState, useCallback } from "react";
import { motion } from "framer-motion";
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
    <div className="min-h-dvh bg-obsidian">
      <Nav mode={mode} onModeChange={setMode} />

      <main className="mx-auto max-w-[1200px] px-6 py-12">
        <motion.div
          className="flex items-center justify-between"
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 2.5, ease: [0.455, 0.03, 0.515, 0.955] }}
        >
          <h1 className="text-5xl">Own your recurring costs.</h1>
          <button
            className="rounded-lg bg-pure px-5 py-3 font-sans text-base font-medium text-void transition-transform duration-200 active:scale-[0.98]"
            onClick={handleRunNow}
          >
            Run Now
          </button>
        </motion.div>

        <section className="mt-16">
          <h2 className="mb-4 text-3xl">Pending approvals</h2>
          <PendingApprovals items={items} onResolved={refresh} />
        </section>

        <section className="mt-16">
          <h2 className="mb-4 text-3xl">Items</h2>
          <ItemList items={items} />
        </section>

        <section className="mt-16">
          <h2 className="mb-4 text-3xl">Decision feed</h2>
          <DecisionFeed decisions={decisions} />
        </section>

        <section className="mt-16">
          <h2 className="mb-4 text-3xl">Transactions</h2>
          <TransactionLog transactions={transactions} />
        </section>

        <section className="mt-16">
          <h2 className="mb-4 text-3xl">What the agent has learned</h2>
          <MemoryPanel memories={memories} />
        </section>

        {stats && (
          <section className="mt-16">
            <h2 className="mb-4 text-3xl">Stats</h2>
            <StatsDashboard stats={stats} />
          </section>
        )}
      </main>
    </div>
  );
}
