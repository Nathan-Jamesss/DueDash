type Mode = "personal" | "team";

interface ModeToggleProps {
  mode: Mode;
  onChange: (mode: Mode) => void;
}

const base = "rounded-lg px-4 py-2 font-mono text-xs uppercase tracking-wider transition-colors duration-200";
const active = "bg-pure text-void";
const inactive = "border border-white/15 bg-white/10 text-ash hover:text-pure";

export function ModeToggle({ mode, onChange }: ModeToggleProps) {
  return (
    <div role="tablist" aria-label="Mode" className="flex gap-2">
      <button
        role="tab"
        aria-selected={mode === "personal"}
        onClick={() => onChange("personal")}
        className={`${base} ${mode === "personal" ? active : inactive}`}
      >
        Personal
      </button>
      <button
        role="tab"
        aria-selected={mode === "team"}
        onClick={() => onChange("team")}
        className={`${base} ${mode === "team" ? active : inactive}`}
      >
        Team
      </button>
    </div>
  );
}
