import { ModeToggle } from "./ModeToggle";

type Mode = "personal" | "team";

interface NavProps {
  mode: Mode;
  onModeChange: (mode: Mode) => void;
}

export function Nav({ mode, onModeChange }: NavProps) {
  return (
    <nav>
      <span style={{ color: "var(--color-electric-iris)", fontWeight: 400 }}>DueDash</span>
      <ModeToggle mode={mode} onChange={onModeChange} />
    </nav>
  );
}
