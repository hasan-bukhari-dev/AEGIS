import { Search } from "lucide-react";
import { BackendStatus } from "./BackendStatus";

export function Topbar({ title,onSearch }: { title: string; onSearch:()=>void }) {
  return (
    <header className="topbar">
      <div>
        <p className="eyebrow">CONTROLLED DOCUMENT INTELLIGENCE</p>
        <h1>{title}</h1>
      </div>
      <div className="topbar-actions">
        <button className="search-shell" onClick={onSearch} aria-label="Search AEGIS">
          <Search size={16} />
          <span>Search AEGIS</span>
          <kbd>Ctrl K</kbd>
        </button>
        <BackendStatus />
      </div>
    </header>
  );
}
