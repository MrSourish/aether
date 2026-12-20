import { useEffect, useState } from "react";
import { api } from "../api/client";
import { HudPanel } from "../components/HudPanel";

export function OperationsView({ section }: { section: string }) {
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  function load() {
    setError(null);
    if (section === "training") {
      api.listExports().then(setData).catch((e) => setError(e.message));
    } else if (section === "analytics") {
      api.analyticsSummary().then(setData).catch((e) => setError(e.message));
    } else {
      setData(null);
    }
  }

  useEffect(() => {
    load();
  }, [section]);

  async function handleAction() {
    setBusy(true);
    setError(null);
    try {
      if (section === "training") {
        await api.createExport();
      }
      load();
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <HudPanel
      title={section.toUpperCase()}
      subtitle="Live backend module"
      actions={
        section === "training" && (
          <button
            type="button"
            disabled={busy}
            onClick={handleAction}
            className="px-3 py-1 text-xs font-mono rounded bg-cyan-500/20 border border-cyan-400/40 text-cyan-200"
          >
            {busy ? "Running..." : "Generate Export"}
          </button>
        )
      }
    >
      {error && <p className="text-xs font-mono text-rose-400 mb-2">{error}</p>}
      {data ? (
        <pre className="text-xs font-mono text-cyan-200 bg-slate-900/80 p-3 rounded-lg overflow-x-auto">
          {JSON.stringify(data, null, 2)}
        </pre>
      ) : section === "deployment" ? (
        <p className="text-sm text-slate-300">Live deployment and database backup require an external runner.</p>
      ) : (
        <p className="text-xs text-slate-400">
          Connected to AETHER `/api/v1/{section}` backend services.
        </p>
      )}
    </HudPanel>
  );
}
