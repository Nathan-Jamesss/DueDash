// frontend/src/components/StatsDashboard.tsx
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, PieChart, Pie, Cell } from "recharts";
import type { ApiStats } from "../api";

interface StatsDashboardProps {
  stats: ApiStats;
}

const CATEGORY_COLORS = ["#8052ff", "#ffb829", "#15846e", "#bdbdbd"];

export function StatsDashboard({ stats }: StatsDashboardProps) {
  const categoryData = Object.entries(stats.spend_by_category).map(([name, value]) => ({ name, value }));

  return (
    <div>
      <div className="card" style={{ marginBottom: "var(--space-24)" }}>
        <h3>Spend under management</h3>
        <p data-testid="spend-total">${stats.spend_under_management.total.toFixed(2)}</p>
        <p style={{ color: "var(--color-ash-gray)" }}>
          Personal ${stats.spend_under_management.personal.toFixed(2)} · Team ${stats.spend_under_management.team.toFixed(2)}
        </p>
      </div>

      <div className="card" style={{ marginBottom: "var(--space-24)" }}>
        <h3>Savings</h3>
        <p data-testid="savings-total" style={{ color: "var(--color-saffron-spark)" }}>${stats.savings.toFixed(2)}</p>
      </div>

      <div className="card" style={{ marginBottom: "var(--space-24)" }}>
        <h3>Spend by category</h3>
        <ResponsiveContainer width="100%" height={220}>
          <PieChart>
            <Pie data={categoryData} dataKey="value" nameKey="name" outerRadius={80}>
              {categoryData.map((entry, index) => (
                <Cell key={entry.name} fill={CATEGORY_COLORS[index % CATEGORY_COLORS.length]} />
              ))}
            </Pie>
            <Tooltip />
          </PieChart>
        </ResponsiveContainer>
      </div>

      <div className="card" style={{ marginBottom: "var(--space-24)" }}>
        <h3>Top vendors by spend</h3>
        <ResponsiveContainer width="100%" height={220}>
          <BarChart data={stats.top_vendors}>
            <XAxis dataKey="vendor" stroke="var(--color-ash-gray)" />
            <YAxis stroke="var(--color-ash-gray)" />
            <Tooltip />
            <Bar dataKey="amount" fill="#8052ff" />
          </BarChart>
        </ResponsiveContainer>
      </div>

      <div className="card">
        <h3>Upcoming renewals</h3>
        {stats.upcoming_renewals.length === 0 ? (
          <p style={{ color: "var(--color-ash-gray)" }}>Nothing due in the next 30 days.</p>
        ) : (
          <ul>
            {stats.upcoming_renewals.map((renewal) => (
              <li key={`${renewal.vendor}-${renewal.due_date}`}>
                {renewal.vendor} — ${renewal.amount.toFixed(2)} on {new Date(renewal.due_date).toLocaleDateString()}
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
