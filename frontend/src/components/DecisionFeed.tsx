// frontend/src/components/DecisionFeed.tsx
import { motion } from "framer-motion";
import type { ApiDecision } from "../api";
import { listContainer, listItem, springHover } from "../motion";

interface DecisionFeedProps {
  decisions: ApiDecision[];
}

export function DecisionFeed({ decisions }: DecisionFeedProps) {
  if (decisions.length === 0) {
    return <p className="text-ash">No decisions yet.</p>;
  }

  return (
    <motion.ul className="flex flex-col gap-3 p-0" initial="hidden" animate="visible" variants={listContainer}>
      {decisions.map((decision) => (
        <motion.li
          key={decision.id}
          variants={listItem}
          whileHover={{ y: -3 }}
          transition={springHover}
          className="chrome-surface list-none rounded-2xl p-6"
        >
          <strong className="font-mono text-xs font-medium uppercase tracking-wide text-cloud">
            {decision.verdict.replace("_", " ")}
          </strong>
          <p className="mt-2 font-sans text-base font-light leading-relaxed text-ash">{decision.reasoning}</p>
        </motion.li>
      ))}
    </motion.ul>
  );
}
