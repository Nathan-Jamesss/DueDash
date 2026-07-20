import { useState } from "react";
import { Nav } from "./components/Nav";
import "./theme.css";

type Mode = "personal" | "team";

export default function App() {
  const [mode, setMode] = useState<Mode>("personal");
  return (
    <div>
      <Nav mode={mode} onModeChange={setMode} />
    </div>
  );
}
