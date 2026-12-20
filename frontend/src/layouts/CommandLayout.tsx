import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { ReactNode, useEffect, useState } from "react";
import { NavItem, NavSectionId } from "../types/aether";
import { WidgetId, widgetLabels } from "../components/widgetIntent";

export const NAV_ITEMS: NavItem[] = [
  { id: "home", label: "Personal workspace", group: "Core" },
  { id: "workspace", label: "Business workspace", group: "Core" },
  { id: "identity", label: "Identity", group: "Personal Intelligence" },
  { id: "personality", label: "Personality", group: "Personal Intelligence" },
  { id: "behaviour", label: "Behaviour", group: "Personal Intelligence" },
  { id: "interests", label: "Interests", group: "Personal Intelligence" },
  { id: "preferences", label: "Preferences", group: "Personal Intelligence" },
  { id: "values", label: "Values", group: "Personal Intelligence" },
  { id: "relationships", label: "Relationships", group: "Personal Intelligence" },
  { id: "goals", label: "Goals", group: "Personal Intelligence" },
  { id: "experiences", label: "Experiences", group: "Personal Intelligence" },
  { id: "memory", label: "Memory Explorer", group: "Memory & Data" },
  { id: "knowledge", label: "PLUE Learning", group: "Memory & Data" },
  { id: "domains", label: "Domain learning", group: "Memory & Data" },
  { id: "predictions", label: "Prediction history", group: "Memory & Data" },
  { id: "imports", label: "Import Center", group: "Memory & Data" },
  { id: "training", label: "Training Center", group: "Memory & Data" },
  { id: "development", label: "Self-Development", group: "Engineering" },
  { id: "github", label: "GitHub Manager", group: "Engineering" },
  { id: "deployment", label: "Deployment Center", group: "Engineering" },
  { id: "analytics", label: "Analytics", group: "System" },
  { id: "models", label: "Model Management", group: "System" },
  { id: "security", label: "Security & Approvals", group: "System" },
  { id: "settings", label: "Settings and passkeys", group: "System" },
];

const GROUPS = ["Core", "Personal Intelligence", "Memory & Data", "Engineering", "System"];

interface CommandLayoutProps {
  active: NavSectionId;
  onSelect: (id: NavSectionId) => void;
  onLogout: () => void;
  onWidget: (id: WidgetId) => void;
  children: ReactNode;
}

export function CommandLayout({ active, onSelect, onLogout, onWidget, children }: CommandLayoutProps) {
  const [controlOpen, setControlOpen] = useState(false);
  const reduced = useReducedMotion();
  const activeLabel = NAV_ITEMS.find((i) => i.id === active)?.label ?? "AETHER";

  useEffect(() => {
    if (!controlOpen) return;
    function closeOnEscape(event: KeyboardEvent) {
      if (event.key === "Escape") setControlOpen(false);
    }
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [controlOpen]);

  return (
    <div className="a-shell">
      {/* Subtle holographic radial backdrop */}
      <div className="a-shell-glow" />

      {/* Minimalist Top HUD Bar */}
      <header className="a-shell-header">
        <button
          type="button"
          onClick={() => {
            onSelect("home");
            setControlOpen(false);
          }}
          className="flex items-center gap-3 focus:outline-none"
          title="Return to AETHER Home"
        >
          <span className="h-2 w-2 rounded-full bg-cyan-400 shadow-[0_0_10px_#22d3ee]" />
          <span className="font-mono text-sm sm:text-base tracking-[0.28em] text-cyan-300 hover:text-cyan-100 transition">
            AETHER
          </span>
          <span className="hidden sm:inline-block text-[11px] font-mono text-slate-400 border-l border-cyan-500/20 pl-3">
            {active === "home" || active === "workspace" ? "Command center" : activeLabel}
          </span>
        </button>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setControlOpen((v) => !v)}
            className="px-4 py-1.5 rounded-full text-xs font-mono uppercase tracking-[0.2em] border border-cyan-400/50 bg-cyan-500/15 text-cyan-200 hover:bg-cyan-500/25 shadow-[0_0_16px_rgba(6,182,212,0.2)] transition focus:outline-none focus:ring-2 focus:ring-cyan-400"
          >
            {controlOpen ? "Close" : "Control"}
          </button>
        </div>
      </header>

      {/* Full-Screen Holographic Control Matrix */}
      <AnimatePresence>
        {controlOpen && (
          <motion.div
            initial={reduced ? { opacity: 1 } : { opacity: 0, scale: 0.98 }}
            animate={{ opacity: 1, scale: 1 }}
            exit={reduced ? { opacity: 0 } : { opacity: 0, scale: 0.98 }}
            transition={{ duration: 0.22, ease: "easeOut" }}
            className="fixed inset-0 z-40 pt-16 pb-8 px-4 sm:px-8 bg-slate-950/90 backdrop-blur-2xl overflow-y-auto"
          >
            <div className="max-w-5xl mx-auto space-y-6">
              <div className="flex items-center justify-between border-b border-cyan-500/20 pb-3">
                <div>
                  <h2 className="text-xs font-mono uppercase tracking-[0.28em] text-cyan-300">
                    Control center
                  </h2>
                </div>
                <div className="a-actions">
                  <button type="button" onClick={onLogout} className="a-button">Sign out</button>
                  <button
                  type="button"
                  onClick={() => setControlOpen(false)}
                  className="px-3 py-1 rounded-full text-xs font-mono border border-cyan-500/30 text-cyan-300 hover:bg-cyan-500/15"
                >
                  Close
                  </button>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
                <div className="rounded-xl border border-cyan-500/20 bg-slate-900/50 p-4 space-y-2">
                  <h3 className="a-label">Open a widget</h3>
                  {(Object.keys(widgetLabels) as WidgetId[]).map((id) => <button key={id}
                    className="rail-link w-full" type="button" onClick={() => { onWidget(id); setControlOpen(false); }}>
                    {widgetLabels[id]}
                  </button>)}
                </div>
                {GROUPS.map((group) => (
                  <div
                    key={group}
                    className="rounded-xl border border-cyan-500/20 bg-slate-900/50 p-4 space-y-2"
                  >
                    <h3 className="text-[10px] font-mono uppercase tracking-[0.22em] text-cyan-400/80 mb-2">
                      {group}
                    </h3>
                    <div className="grid grid-cols-1 gap-1.5">
                      {NAV_ITEMS.filter((i) => i.group === group).map((item) => {
                        const isActive = active === item.id;
                        return (
                          <button
                            key={item.id}
                            type="button"
                            onClick={() => {
                              onSelect(item.id);
                              setControlOpen(false);
                            }}
                            className={`w-full text-left px-3 py-2 rounded-lg text-xs font-medium transition-all focus:outline-none focus:ring-2 focus:ring-cyan-400 ${
                              isActive
                                ? "bg-cyan-500/20 text-cyan-200 border border-cyan-400/50 shadow-[0_0_12px_rgba(6,182,212,0.18)]"
                                : "text-slate-300 hover:text-cyan-100 hover:bg-cyan-500/10 border border-transparent"
                            }`}
                          >
                            {item.label}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Main Content */}
      <main className="a-shell-main">
        <motion.div
          key={active}
          initial={reduced ? false : { opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.25 }}
        >
          {children}
        </motion.div>
      </main>
    </div>
  );
}
