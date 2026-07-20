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
    return <p className="text-ash">The agent hasn't learned anything yet.</p>;
  }

  return (
    <ul className="flex flex-col gap-3 p-0">
      {memories.map((memory) => (
        <li key={memory.id} className="list-none rounded-2xl bg-graphite p-6">
          <span className="font-mono text-xs uppercase tracking-wide text-cloud">
            {KIND_LABELS[memory.kind] ?? memory.kind} · {memory.scope}
          </span>
          <p className="mt-2 font-sans text-base font-light text-ash">{memory.content}</p>
        </li>
      ))}
    </ul>
  );
}
