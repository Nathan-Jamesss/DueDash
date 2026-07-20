// frontend/src/components/DecisionFeed.tsx
import type { ApiDecision } from "../api";

interface DecisionFeedProps {
  decisions: ApiDecision[];
}

export function DecisionFeed({ decisions }: DecisionFeedProps) {
  if (decisions.length === 0) {
    return <p className="text-ash">No decisions yet.</p>;
  }

  return (
    <ul className="flex flex-col gap-3 p-0">
      {decisions.map((decision) => (
        <li key={decision.id} className="list-none rounded-2xl bg-graphite p-6">
          <strong className="font-mono text-xs font-medium uppercase tracking-wide text-cloud">
            {decision.verdict.replace("_", " ")}
          </strong>
          <p className="mt-2 font-sans text-base font-light leading-relaxed text-ash">{decision.reasoning}</p>
        </li>
      ))}
    </ul>
  );
}
