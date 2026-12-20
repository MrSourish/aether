import { useEffect, useState } from "react";
import { api } from "../api/client";
import { HudPanel } from "../components/HudPanel";

export function LearningCenterView() {
  const [overview, setOverview] = useState<any>(null);
  const [hypotheses, setHypotheses] = useState<any[]>([]);
  const [versions, setVersions] = useState<any[]>([]);
  const [error, setError] = useState<string | null>(null);

  function load() {
    setError(null);
    api.request<any>("/learning/overview").then(setOverview).catch((e) => setError(e.message));
    api.request<any[]>("/learning/hypotheses").then(setHypotheses).catch((e) => setError(e.message));
    api.request<any[]>("/learning/profile/versions").then(setVersions).catch((e) => setError(e.message));
  }

  useEffect(() => {
    load();
  }, []);

  async function review(id: string, status: "confirmed" | "rejected") {
    try {
      await api.request(`/learning/hypotheses/${id}/review`, {
        method: "POST",
        body: JSON.stringify({ status }),
      });
      load();
    } catch (e: any) {
      setError(e.message);
    }
  }

  async function togglePause() {
    try {
      await api.request(overview?.is_paused ? "/learning/controls/resume" : "/learning/controls/pause", {
        method: "POST",
      });
      load();
    } catch (e: any) {
      setError(e.message);
    }
  }

  return (
    <div className="space-y-4">
      <HudPanel
        title="Personal Learning & Understanding (PLUE)"
        subtitle="Evidence-backed hypotheses & profile evolution"
        actions={
          <button
            type="button"
            onClick={togglePause}
            className="px-3 py-1 text-xs font-mono rounded border border-cyan-400/40 text-cyan-200 bg-cyan-500/15"
          >
            {overview?.is_paused ? "Resume Learning" : "Pause Learning"}
          </button>
        }
      >
        {error && <p className="text-xs font-mono text-rose-400 mb-2">{error}</p>}
        <div className="grid grid-cols-2 md:grid-cols-5 gap-3 text-xs font-mono">
          <div className="p-2.5 rounded bg-slate-900/70 border border-cyan-500/15">
            Observations: <span className="text-cyan-300">{overview?.total_observations ?? 0}</span>
          </div>
          <div className="p-2.5 rounded bg-slate-900/70 border border-cyan-500/15">
            Signals: <span className="text-cyan-300">{overview?.total_signals ?? 0}</span>
          </div>
          <div className="p-2.5 rounded bg-slate-900/70 border border-cyan-500/15">
            Hypotheses: <span className="text-cyan-300">{overview?.active_hypotheses ?? 0}</span>
          </div>
          <div className="p-2.5 rounded bg-slate-900/70 border border-cyan-500/15">
            Confirmed: <span className="text-emerald-300">{overview?.confirmed_insights ?? 0}</span>
          </div>
          <div className="p-2.5 rounded bg-slate-900/70 border border-cyan-500/15">
            Pending Review: <span className="text-amber-300">{overview?.pending_reviews ?? 0}</span>
          </div>
        </div>
      </HudPanel>

      <HudPanel title="Hypothesis Review">
        {hypotheses.length === 0 ? (
          <p className="text-xs text-slate-400">No hypotheses generated yet.</p>
        ) : (
          <div className="space-y-2">
            {hypotheses.map((h) => (
              <div key={h.id} className="p-3 rounded-lg border border-cyan-500/20 bg-slate-900/60 flex flex-col md:flex-row md:items-center justify-between gap-2">
                <div>
                  <span className="text-[10px] font-mono uppercase text-cyan-300">
                    {h.domain} · {h.status} · Calibrated {(h.calibrated_confidence * 100).toFixed(0)}%
                  </span>
                  <p className="text-xs text-slate-200 mt-0.5">{h.proposed_interpretation}</p>
                </div>
                <div className="flex gap-2 shrink-0">
                  <button
                    type="button"
                    onClick={() => review(h.id, "confirmed")}
                    className="px-2.5 py-1 text-[11px] font-mono rounded bg-emerald-500/15 border border-emerald-500/40 text-emerald-300"
                  >
                    Confirm
                  </button>
                  <button
                    type="button"
                    onClick={() => review(h.id, "rejected")}
                    className="px-2.5 py-1 text-[11px] font-mono rounded bg-rose-500/15 border border-rose-500/40 text-rose-300"
                  >
                    Reject
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </HudPanel>

      <HudPanel title="Profile Evolution">
        {versions.length === 0 ? (
          <p className="text-xs text-slate-400">No profile versions saved yet.</p>
        ) : (
          <div className="space-y-2">
            {versions.map((v) => (
              <div key={v.id} className="p-2.5 rounded border border-cyan-500/15 bg-slate-900/60 text-xs">
                <span className="font-mono text-cyan-300">v{v.version_number}</span> — {v.summary_notes}
              </div>
            ))}
          </div>
        )}
      </HudPanel>
    </div>
  );
}
