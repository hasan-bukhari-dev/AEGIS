import type { LucideIcon } from "lucide-react";

export function PlaceholderPage({ icon: Icon, title, copy }: { icon: LucideIcon; title: string; copy: string }) {
  return (
    <section className="placeholder-card">
      <div className="placeholder-icon"><Icon size={26} /></div>
      <p className="eyebrow">AEGIS</p>
      <h2>{title}</h2>
      <p>{copy}</p>
      <span className="coming-soon">Core foundation ready · focused feature implementation follows</span>
    </section>
  );
}
