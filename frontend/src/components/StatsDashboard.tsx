// frontend/src/components/StatsDashboard.tsx
import { motion } from "framer-motion";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, PieChart, Pie, Cell } from "recharts";
import type { ApiStats } from "../api";
import { listContainer, listItem } from "../motion";

interface StatsDashboardProps {
  stats: ApiStats;
}

const CATEGORY_COLORS = ["#847dff", "#00b3dd", "#dd90d8", "#90b8f0"];

export function StatsDashboard({ stats }: StatsDashboardProps) {
  const categoryData = Object.entries(stats.spend_by_category).map(([name, value]) => ({ name, value }));

  return (
    <motion.div className="flex flex-col gap-6" initial="hidden" animate="visible" variants={listContainer}>
      <motion.div variants={listItem} className="rounded-[30px] bg-silver p-8">
        <h3 className="text-xs font-medium uppercase tracking-wide text-void/60">Spend under management</h3>
        <p data-testid="spend-total" className="font-tabular font-display text-6xl text-void">
          ${stats.spend_under_management.total.toFixed(2)}
        </p>
        <p className="mt-2 font-mono text-sm text-void/70">
          Personal ${stats.spend_under_management.personal.toFixed(2)} · Team ${stats.spend_under_management.team.toFixed(2)}
        </p>
      </motion.div>

      <motion.div variants={listItem} className="rounded-[30px] bg-cyan-signal p-8">
        <h3 className="text-xs font-medium uppercase tracking-wide text-void/60">Savings</h3>
        <p data-testid="savings-total" className="font-tabular font-display text-6xl text-void">
          ${stats.savings.toFixed(2)}
        </p>
      </motion.div>

      <motion.div variants={listItem} className="chrome-surface rounded-2xl p-8">
        <h3 className="mb-4 font-sans text-xl font-light text-pure">Spend by category</h3>
        <ResponsiveContainer width="100%" height={220}>
          <PieChart>
            <Pie data={categoryData} dataKey="value" nameKey="name" outerRadius={80}>
              {categoryData.map((entry, index) => (
                <Cell key={entry.name} fill={CATEGORY_COLORS[index % CATEGORY_COLORS.length]} />
              ))}
            </Pie>
            <Tooltip contentStyle={{ background: "#0f1011", border: "1px solid rgba(255,255,255,0.1)" }} />
          </PieChart>
        </ResponsiveContainer>
      </motion.div>

      <motion.div variants={listItem} className="chrome-surface rounded-2xl p-8">
        <h3 className="mb-4 font-sans text-xl font-light text-pure">Top vendors by spend</h3>
        <ResponsiveContainer width="100%" height={220}>
          <BarChart data={stats.top_vendors}>
            <XAxis dataKey="vendor" stroke="#9f9fa0" tick={{ fill: "#9f9fa0", fontSize: 12 }} />
            <YAxis stroke="#9f9fa0" tick={{ fill: "#9f9fa0", fontSize: 12 }} />
            <Tooltip contentStyle={{ background: "#0f1011", border: "1px solid rgba(255,255,255,0.1)" }} />
            <Bar dataKey="amount" fill="#00b3dd" radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </motion.div>

      <motion.div variants={listItem} className="chrome-surface rounded-2xl p-8">
        <h3 className="mb-4 font-sans text-xl font-light text-pure">Upcoming renewals</h3>
        {stats.upcoming_renewals.length === 0 ? (
          <p className="text-ash">Nothing due in the next 30 days.</p>
        ) : (
          <ul className="flex flex-col gap-2 p-0 font-mono text-sm text-ash">
            {stats.upcoming_renewals.map((renewal) => (
              <li key={`${renewal.vendor}-${renewal.due_date}`} className="font-tabular list-none">
                {renewal.vendor} — ${renewal.amount.toFixed(2)} on {new Date(renewal.due_date).toLocaleDateString()}
              </li>
            ))}
          </ul>
        )}
      </motion.div>
    </motion.div>
  );
}
