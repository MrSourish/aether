import { useEffect, useState } from "react";
import { api } from "../api/client";
import { HudPanel } from "../components/HudPanel";
import { IntelligenceRecord } from "../types/aether";

export function IntelligenceCategoryView({ category, title }: { category?: string; title: string }) {
  const [records, setRecords] = useState<IntelligenceRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  function load() {
    setLoading(true);
    setError(null);
    api
      .listIntelligence(category)
      .then(setRecords)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }

  useEffect(() => {
    load();
  }, [category]);

  async function handleVerify(id: string, status: string) {
    try {
      await api.verifyIntelligence(id, status);
      load();
    } catch (e: any) {
      setError(e.message);
    }
  }

  return (
    <HudPanel title={title} subtitle="Evidence-backed personal intelligence">
      {loading && <p className="text-xs font-mono text-cyan-300">Loading records...</p>}
      {error && <p className="text-xs font-mono text-rose-400">{error}</p>}
      {!loading && !error && records.length === 0 && (
        <p className="text-xs text-slate-400">No records in this category yet.</p>
      )}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        {records.map((r) => (
          <div key={r.id} className="p-3 rounded-lg border border-cyan-500/20 bg-slate-900/60 space-y-2">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-semibold text-cyan-200">{r.title}</span>
              <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-cyan-500/10 text-cyan-300">
                {r.verification_status}
              </span>
            </div>
            <p className="text-xs text-slate-300">{r.description}</p>
            <div className="flex items-center justify-between pt-1">
              <span className="text-[10px] font-mono text-slate-500">
                Confidence: {(r.confidence_score * 100).toFixed(0)}%
              </span>
              {r.verification_status !== "confirmed" && (
                <button
                  type="button"
                  onClick={() => handleVerify(r.id, "confirmed")}
                  className="px-2 py-0.5 text-[10px] font-mono rounded bg-emerald-500/15 border border-emerald-500/40 text-emerald-300"
                >
                  Confirm
                </button>
              )}
            </div>
          </div>
        ))}
      </div>
    </HudPanel>
  );
}
