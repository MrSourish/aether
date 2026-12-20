import { useEffect, useState } from "react";
import { api } from "../api/client";
import { HudPanel } from "../components/HudPanel";

export function PredictiveIntelligenceView() {
  const [history, setHistory] = useState<any[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.request<any[]>("/predictions/history").then(setHistory).catch((e) => setError(e.message));
  }, []);

  return (
    <HudPanel title="Predictive Intelligence (PPIFE)" subtitle="Evidence-backed forecasts, needs & risk assessment">
      {error && <p className="text-xs font-mono text-rose-400 mb-2">{error}</p>}
      {history.length === 0 ? (
        <p className="text-xs text-slate-400">No predictions recorded yet.</p>
      ) : (
        <div className="space-y-2">
          {history.map((p) => (
            <div key={p.id} className="p-3 rounded-lg border border-cyan-500/20 bg-slate-900/60 text-xs">
              <div className="flex justify-between font-mono text-[10px] text-cyan-300">
                <span>{p.prediction_type}</span>
                <span>Confidence {(p.confidence_level * 100).toFixed(0)}%</span>
              </div>
              <p className="text-slate-200 mt-1">{p.description}</p>
              <p className="text-cyan-200 font-mono mt-1">Predicted: {p.predicted_outcome}</p>
              {p.actual_outcome && (
                <p className="text-emerald-300 font-mono mt-0.5">
                  Actual: {p.actual_outcome} (Brier: {p.evaluation_score})
                </p>
              )}
            </div>
          ))}
        </div>
      )}
    </HudPanel>
  );
}
