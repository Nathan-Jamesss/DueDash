// frontend/src/components/MemoryPanel.tsx
import type { ApiMemory } from "../api";

interface MemoryPanelProps {
  memories: ApiMemory[];
}

const KIND_LABELS: Record<string, string> = {
  preference: "Learned preference",
  decision_history: "Past decision",
  vendor_pattern: "Vendor pattern",
};

export function MemoryPanel({ memories }: MemoryPanelProps) {
  if (memories.length === 0) {
    return <p style={{ color: "var(--color-ash-gray)" }}>The agent hasn't learned anything yet.</p>;
  }

  return (
    <ul style={{ listStyle: "none", padding: 0 }}>
      {memories.map((memory) => (
        <li key={memory.id} className="card" style={{ marginBottom: "var(--space-12)" }}>
          <span style={{ color: "var(--color-electric-iris)", fontSize: "var(--text-caption)", textTransform: "uppercase" }}>
            {KIND_LABELS[memory.kind] ?? memory.kind} · {memory.scope}
          </span>
          <p style={{ fontWeight: 200 }}>{memory.content}</p>
        </li>
      ))}
    </ul>
  );
}
