import { ModeToggle } from "./ModeToggle";

type Mode = "personal" | "team";

interface NavProps {
  mode: Mode;
  onModeChange: (mode: Mode) => void;
}

export function Nav({ mode, onModeChange }: NavProps) {
  return (
    <nav className="sticky top-0 z-10 flex items-center justify-between border border-white/10 bg-white/5 px-6 py-3 backdrop-blur-2xl">
      <span className="font-display text-2xl text-pure">DueDash</span>
      <ModeToggle mode={mode} onChange={onModeChange} />
    </nav>
  );
}
