import { FormEvent, useEffect, useState } from "react";
import { api } from "../api/client";
import { AdminUsers } from "../components/AdminUsers";
import { DeviceIdentity } from "../components/DeviceIdentity";
import { HudPanel } from "../components/HudPanel";
import { speakLocally } from "../components/speakLocally";
import { AssistantPreferences } from "../types/aether";

interface ConfigCenterViewProps {
  voiceLang: "en-US" | "hi-IN";
  voiceGender: "male" | "female";
  onVoiceLangChange: (lang: "en-US" | "hi-IN") => void;
  onVoiceGenderChange: (gender: "male" | "female") => void;
}

export function ConfigCenterView({
  voiceLang,
  voiceGender,
  onVoiceLangChange,
  onVoiceGenderChange,
}: ConfigCenterViewProps) {
  const [instruction, setInstruction] = useState("");
  const [reply, setReply] = useState<string | null>(null);
  const [configs, setConfigs] = useState<any[]>([]);
  const [requests, setRequests] = useState<any[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [canAdminister, setCanAdminister] = useState(false);
  const [isAdmin, setIsAdmin] = useState(false);
  const [preferences, setPreferences] = useState<AssistantPreferences | null>(null);
  const [voiceStatus, setVoiceStatus] = useState("");
  const [savingPreferences, setSavingPreferences] = useState(false);

  function load() {
    api.request<any[]>("/nlsa/configs").then(setConfigs).catch((e) => setError(e.message));
    api.request<any[]>("/nlsa/requests").then(setRequests).catch((e) => setError(e.message));
  }

  useEffect(() => {
    let active = true;
    api.request<{ role: string }>("/auth/me").then(({ role }) => {
      if (!active || (role !== "owner" && role !== "admin")) return;
      setIsAdmin(role === "admin");
      setCanAdminister(true);
      load();
    }).catch(() => {});
    api.request<AssistantPreferences>("/operations/preferences")
      .then(setPreferences).catch((cause: Error) => setVoiceStatus(cause.message));
    return () => { active = false; };
  }, []);

  async function savePreferences(event: FormEvent) {
    event.preventDefault();
    if (!preferences) return;
    setSavingPreferences(true);
    setVoiceStatus("");
    try {
      const saved = await api.request<AssistantPreferences>("/operations/preferences", {
        method: "PUT", body: JSON.stringify({ ...preferences, voice_language: voiceLang, voice_gender: voiceGender }),
      });
      setPreferences(saved);
      setVoiceStatus("Preferences saved for this account.");
    } catch (cause) {
      setVoiceStatus(cause instanceof Error ? cause.message : "Could not save preferences.");
    } finally { setSavingPreferences(false); }
  }

  async function handleCommand(e: FormEvent) {
    e.preventDefault();
    if (!instruction.trim()) return;
    setError(null);
    setReply(null);
    try {
      const res = await api.request<any>("/nlsa/command", {
        method: "POST",
        body: JSON.stringify({ instruction: instruction.trim() }),
      });
      setReply(
        res.clarification
          ? res.clarification
          : `Status: ${res.status} (${res.target_key ?? ""})`
      );
      setInstruction("");
      load();
    } catch (err: any) {
      setError(err.message);
    }
  }

  async function approve(id: string) {
    await api.request(`/nlsa/requests/${id}/approve`, { method: "POST" });
    load();
  }

  async function rollback(key: string) {
    await api.request("/nlsa/configs/rollback", {
      method: "POST",
      body: JSON.stringify({ key }),
    });
    load();
  }

  return (
    <div className="space-y-4">
      <HudPanel title="Personalization" subtitle="Assistant name, startup workspace, and local reply voice">
        <p className="text-sm text-slate-300 mb-3">Manage the microphone and wake phrase under Control → Voice control.</p>
        <form className="flex flex-wrap gap-4 text-xs" onSubmit={savePreferences}>
          {preferences && <>
            <label className="a-stack">Assistant name
              <input className="a-field" value={preferences.name} maxLength={64} required
                onChange={(event) => setPreferences({ ...preferences, name: event.target.value })} />
            </label>
            <label className="a-stack">Workspace at sign-in
              <select className="a-field" value={preferences.default_workspace}
                onChange={(event) => setPreferences({ ...preferences, default_workspace: event.target.value as AssistantPreferences["default_workspace"] })}>
                <option value="personal">Personal</option><option value="professional">Business</option>
              </select>
            </label>
          </>}
          <label className="flex items-center gap-2 text-slate-300">
            <span className="font-mono text-cyan-300">Language:</span>
            <select
              value={voiceLang}
              onChange={(e) => onVoiceLangChange(e.target.value as "en-US" | "hi-IN")}
              className="px-3 py-1.5 rounded bg-slate-900 border border-cyan-500/30 text-cyan-200 font-mono"
            >
              <option value="en-US">English (en-US)</option>
              <option value="hi-IN">Hindi (hi-IN)</option>
            </select>
          </label>
          <label className="flex items-center gap-2 text-slate-300">
            <span className="font-mono text-cyan-300">Voice:</span>
            <select
              value={voiceGender}
              onChange={(e) => onVoiceGenderChange(e.target.value as "male" | "female")}
              className="px-3 py-1.5 rounded bg-slate-900 border border-cyan-500/30 text-cyan-200 font-mono"
            >
              <option value="female">Female</option>
              <option value="male">Male</option>
            </select>
          </label>
          <button className="a-button" disabled={!preferences || savingPreferences}>Save preferences</button>
          <button type="button" className="a-button" onClick={() => {
            void speakLocally(voiceLang === "hi-IN" ? "आपका सहायक तैयार है।" : "Your assistant is ready.", voiceLang, voiceGender)
              .then(() => setVoiceStatus("Playing local speech."))
              .catch((cause: Error) => setVoiceStatus(cause.message));
          }}>Preview voice</button>
        </form>
        {voiceStatus && <p className="a-muted mt-3" role="status">{voiceStatus}</p>}
      </HudPanel>

      <DeviceIdentity />
      {isAdmin && <AdminUsers />}

      {canAdminister && <><HudPanel title="Natural Language System Administration (NLSA)" subtitle="Configure AETHER via natural language">
        <form onSubmit={handleCommand} className="flex gap-2">
          <input
            type="text"
            value={instruction}
            onChange={(e) => setInstruction(e.target.value)}
            placeholder="e.g. Change AETHER's name to AETHER PRIME."
            className="flex-1 bg-slate-900 border border-cyan-500/30 rounded px-3 py-2 text-xs text-slate-100"
          />
          <button
            type="submit"
            className="px-4 py-2 text-xs font-mono rounded bg-cyan-500/20 border border-cyan-400/40 text-cyan-200"
          >
            Execute
          </button>
        </form>
        {reply && <p className="text-xs font-mono text-cyan-300 mt-2">{reply}</p>}
        {error && <p className="text-xs font-mono text-rose-400 mt-2">{error}</p>}
      </HudPanel>

      <HudPanel title="Pending Approvals">
        {requests.filter((r) => r.status === "pending_approval").length === 0 ? (
          <p className="text-xs text-slate-400">No pending approvals.</p>
        ) : (
          <div className="space-y-2">
            {requests
              .filter((r) => r.status === "pending_approval")
              .map((r) => (
                <div key={r.id} className="p-2.5 rounded border border-amber-500/30 bg-slate-900/60 flex justify-between items-center text-xs">
                  <span>{r.instruction} (Risk L{r.risk_level})</span>
                  <button
                    type="button"
                    onClick={() => approve(r.id)}
                    className="px-2.5 py-1 text-[11px] font-mono rounded bg-emerald-500/15 border border-emerald-500/40 text-emerald-300"
                  >
                    Approve
                  </button>
                </div>
              ))}
          </div>
        )}
      </HudPanel>

      <HudPanel title="Configuration Registry">
        {configs.length === 0 ? (
          <p className="text-xs text-slate-400">No custom configurations stored yet.</p>
        ) : (
          <div className="space-y-2">
            {configs.map((c) => (
              <div key={c.id} className="p-2.5 rounded border border-cyan-500/15 bg-slate-900/60 flex justify-between items-center text-xs">
                <div>
                  <span className="font-mono text-cyan-300">{c.key}</span>{" "}
                  <span className="text-slate-400">v{c.version}</span>
                  <span className="ml-2 text-slate-200">{JSON.stringify(c.value)}</span>
                </div>
                {c.version > 1 && (
                  <button
                    type="button"
                    onClick={() => rollback(c.key)}
                    className="px-2 py-0.5 text-[10px] font-mono rounded border border-amber-500/40 text-amber-300"
                  >
                    Rollback
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </HudPanel>
      </>}
    </div>
  );
}
