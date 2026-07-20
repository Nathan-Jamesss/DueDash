// frontend/src/components/MemoryPanel.tsx
import { motion } from "framer-motion";
import type { ApiMemory } from "../api";
import { listContainer, listItem, springHover } from "../motion";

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
    <motion.ul className="flex flex-col gap-3 p-0" initial="hidden" animate="visible" variants={listContainer}>
      {memories.map((memory) => (
        <motion.li
          key={memory.id}
          variants={listItem}
          whileHover={{ y: -3 }}
          transition={springHover}
          className="chrome-surface list-none rounded-2xl p-6"
        >
          <span className="font-mono text-xs uppercase tracking-wide text-cloud">
            {KIND_LABELS[memory.kind] ?? memory.kind} · {memory.scope}
          </span>
          <p className="mt-2 font-sans text-base font-light text-ash">{memory.content}</p>
        </motion.li>
      ))}
    </motion.ul>
  );
}
