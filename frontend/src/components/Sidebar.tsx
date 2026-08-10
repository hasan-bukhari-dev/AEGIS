import {
  Activity,
  FileText,
  Home,
  ListChecks,
  Settings,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import logo from "../assets/aegis-mark.png";
import type { PageKey } from "../App";

const nav: Array<{ key: PageKey; label: string; icon: typeof Home }> = [
  { key: "home", label: "Home", icon: Home },
  { key: "documents", label: "Documents", icon: FileText },
  { key: "changes", label: "Changes", icon: Activity },
  { key: "actions", label: "Actions", icon: ListChecks },
  { key: "intelligence", label: "Intelligence", icon: Sparkles },
];

export function Sidebar({ page, onNavigate }: { page: PageKey; onNavigate: (page: PageKey) => void }) {
  return (
    <aside className="sidebar">
      <div className="brand">
        <img src={logo} alt="AEGIS" />
        <div>
          <strong>AEGIS</strong>
          <span>Document Intelligence</span>
        </div>
      </div>

      <nav aria-label="Primary navigation">
        {nav.map(({ key, label, icon: Icon }) => (
          <button
            key={key}
            className={page === key ? "nav-item active" : "nav-item"}
            onClick={() => onNavigate(key)}
            aria-current={page === key ? "page" : undefined}
          >
            <Icon size={18} />
            <span>{label}</span>
          </button>
        ))}
      </nav>

      <div className="sidebar-spacer" />
      <button
        className={page === "settings" ? "nav-item active" : "nav-item"}
        onClick={() => onNavigate("settings")}
        aria-current={page === "settings" ? "page" : undefined}
      >
        <Settings size={18} />
        <span>Settings</span>
      </button>
      <div className="protection-mark"><ShieldCheck size={15} /> Protection active</div>
    </aside>
  );
}
