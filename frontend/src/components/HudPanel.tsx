import { ReactNode } from "react";

interface HudPanelProps {
  title: string;
  subtitle?: string;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
}

export function HudPanel({ title, subtitle, actions, children, className = "" }: HudPanelProps) {
  return (
    <section
      className={`relative rounded-xl border border-cyan-500/20 bg-slate-950/70 backdrop-blur-md p-4 shadow-[0_0_24px_rgba(6,182,212,0.06)] ${className}`}
    >
      <div className="flex items-center justify-between gap-2 border-b border-cyan-500/15 pb-2.5 mb-3">
        <div>
          <h2 className="text-xs font-semibold uppercase tracking-[0.18em] text-cyan-300">
            {title}
          </h2>
          {subtitle && <p className="text-[11px] text-slate-400 mt-0.5">{subtitle}</p>}
        </div>
        {actions}
      </div>
      {children}
    </section>
  );
}
