type Mode = "personal" | "team";

interface ModeToggleProps {
  mode: Mode;
  onChange: (mode: Mode) => void;
}

export function ModeToggle({ mode, onChange }: ModeToggleProps) {
  return (
    <div role="tablist" aria-label="Mode">
      <button role="tab" aria-selected={mode === "personal"} onClick={() => onChange("personal")} className={mode === "personal" ? "btn-primary" : ""}>
        Personal
      </button>
      <button role="tab" aria-selected={mode === "team"} onClick={() => onChange("team")} className={mode === "team" ? "btn-primary" : ""}>
        Team
      </button>
    </div>
  );
}
