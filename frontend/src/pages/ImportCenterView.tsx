import { ChangeEvent, useEffect, useState } from "react";
import { api } from "../api/client";
import { HudPanel } from "../components/HudPanel";

export function ImportCenterView() {
  const [jobs, setJobs] = useState<any[]>([]);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function refresh() {
    api.listImports().then(setJobs).catch((e) => setError(e.message));
  }

  useEffect(() => {
    refresh();
  }, []);

  async function handleFile(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setError(null);
    try {
      await api.uploadImport(file);
      refresh();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setUploading(false);
    }
  }

  return (
    <HudPanel title="Import Center" subtitle="Ingest TXT, MD, CSV, JSON, ChatGPT, PDF, DOCX">
      <div className="mb-4 p-4 rounded-lg border border-dashed border-cyan-500/40 bg-slate-900/40 flex items-center justify-between">
        <span className="text-xs text-slate-300">
          {uploading ? "Processing upload..." : "Select a personal data file to ingest"}
        </span>
        <input type="file" onChange={handleFile} disabled={uploading} className="text-xs text-cyan-300" />
      </div>
      {error && <p className="text-xs font-mono text-rose-400 mb-3">{error}</p>}
      <div className="space-y-2">
        {jobs.length === 0 ? (
          <p className="text-xs text-slate-400">No import jobs yet.</p>
        ) : (
          jobs.map((j) => (
            <div key={j.id} className="p-2.5 rounded border border-cyan-500/15 bg-slate-900/60 flex justify-between text-xs">
              <span className="text-slate-200">{j.source_name} ({j.source_type})</span>
              <span className="font-mono text-cyan-300">{j.status}</span>
            </div>
          ))
        )}
      </div>
    </HudPanel>
  );
}
