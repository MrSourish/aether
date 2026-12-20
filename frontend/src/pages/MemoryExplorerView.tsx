import { useEffect, useState } from "react";
import { api } from "../api/client";
import { HudPanel } from "../components/HudPanel";
import { MemoryItem } from "../types/aether";

export function MemoryExplorerView() {
  const [items, setItems] = useState<MemoryItem[]>([]);
  const [q, setQ] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  function load(search?: string) {
    setLoading(true);
    setError(null);
    api
      .listMemories(undefined, search)
      .then(setItems)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }

  useEffect(() => {
    load();
  }, []);

  return (
    <HudPanel
      title="Memory Explorer"
      subtitle="PostgreSQL + pgvector permanent memory"
      actions={
        <div className="flex gap-2">
          <input
            type="text"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Search memories..."
            className="bg-slate-900 border border-cyan-500/30 rounded px-2.5 py-1 text-xs text-slate-100"
          />
          <button
            type="button"
            onClick={() => load(q)}
            className="px-3 py-1 text-xs font-mono rounded bg-cyan-500/20 border border-cyan-400/40 text-cyan-200"
          >
            Search
          </button>
        </div>
      }
    >
      {loading && <p className="text-xs font-mono text-cyan-300">Loading memories...</p>}
      {error && <p className="text-xs font-mono text-rose-400">{error}</p>}
      {!loading && !error && items.length === 0 && (
        <p className="text-xs text-slate-400">No memories stored yet.</p>
      )}
      <div className="space-y-2">
        {items.map((m) => (
          <div key={m.id} className="p-3 rounded-lg border border-cyan-500/15 bg-slate-900/60">
            <div className="flex items-center justify-between text-[10px] font-mono text-cyan-300 mb-1">
              <span>{m.category}</span>
              <span>Confidence {(m.confidence * 100).toFixed(0)}% · {m.verification_status}</span>
            </div>
            <p className="text-xs text-slate-200">{m.content}</p>
          </div>
        ))}
      </div>
    </HudPanel>
  );
}
