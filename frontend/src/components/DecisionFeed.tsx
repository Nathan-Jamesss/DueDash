// frontend/src/components/DecisionFeed.tsx
import type { ApiDecision } from "../api";

interface DecisionFeedProps {
  decisions: ApiDecision[];
}

export function DecisionFeed({ decisions }: DecisionFeedProps) {
  if (decisions.length === 0) {
    return <p style={{ color: "var(--color-ash-gray)" }}>No decisions yet.</p>;
  }

  return (
    <ul style={{ listStyle: "none", padding: 0 }}>
      {decisions.map((decision) => (
        <li key={decision.id} className="card" style={{ marginBottom: "var(--space-12)" }}>
          <strong style={{ color: "var(--color-electric-iris)" }}>{decision.verdict.replace("_", " ")}</strong>
          <p style={{ color: "var(--color-silver-mist)", fontWeight: 200 }}>{decision.reasoning}</p>
        </li>
      ))}
    </ul>
  );
}
