import { motion, useReducedMotion } from "framer-motion";
import { CoreState } from "../types/aether";

interface AetherCoreProps {
  state: CoreState;
  statusLabel?: string;
}

const STATE_COLORS: Record<CoreState, { ring: string; glow: string; text: string }> = {
  idle: { ring: "border-cyan-400/50", glow: "bg-cyan-500/15", text: "text-cyan-300" },
  listening: { ring: "border-sky-300/80", glow: "bg-sky-400/25", text: "text-sky-200" },
  processing: { ring: "border-indigo-400/80", glow: "bg-indigo-500/25", text: "text-indigo-200" },
  speaking: { ring: "border-emerald-400/70", glow: "bg-emerald-500/20", text: "text-emerald-200" },
  error: { ring: "border-rose-500/80", glow: "bg-rose-500/20", text: "text-rose-300" },
};

export function AetherCore({ state, statusLabel }: AetherCoreProps) {
  const reduced = useReducedMotion();
  const palette = STATE_COLORS[state];

  return (
    <div className="flex flex-col items-center justify-center py-6 select-none">
      <div className="relative flex items-center justify-center w-44 h-44">
        <motion.div
          animate={reduced ? undefined : { rotate: 360 }}
          transition={{ duration: state === "processing" ? 3 : 14, repeat: Infinity, ease: "linear" }}
          className={`absolute inset-0 rounded-full border border-dashed ${palette.ring}`}
        />
        <motion.div
          animate={
            reduced
              ? undefined
              : { scale: state === "listening" || state === "speaking" ? [1, 1.08, 1] : [1, 1.02, 1] }
          }
          transition={{ duration: 2.2, repeat: Infinity, ease: "easeInOut" }}
          className={`absolute inset-4 rounded-full border ${palette.ring} ${palette.glow} backdrop-blur-sm`}
        />
        <div className="relative z-10 flex flex-col items-center text-center">
          <span className={`text-xs font-mono uppercase tracking-[0.25em] ${palette.text}`}>
            AETHER
          </span>
          <span className="text-[11px] font-mono uppercase tracking-widest text-slate-400 mt-1">
            {statusLabel || state}
          </span>
        </div>
      </div>
    </div>
  );
}
