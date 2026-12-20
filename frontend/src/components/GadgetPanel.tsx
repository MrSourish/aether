import { useEffect, useState } from "react";
import { api } from "../api/client";

type Light = { id: string; name: string; state: string };
type GadgetState = { configured: boolean; lights: Light[] };

export function GadgetPanel() {
  const [data, setData] = useState<GadgetState | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function refresh() {
    setBusy(true);
    setError("");
    try {
      setData(await api.request<GadgetState>("/operations/gadgets"));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not read light states.");
    } finally { setBusy(false); }
  }

  useEffect(() => { void refresh(); }, []);

  async function change(light: Light, state: "on" | "off") {
    setBusy(true);
    setError("");
    try {
      const current = await api.request<Light>("/operations/gadgets/" + encodeURIComponent(light.id), {
        method: "POST", body: JSON.stringify({ state }),
      });
      setData((previous) => previous && ({ ...previous, lights: previous.lights.map((item) => item.id === current.id ? current : item) }));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Light state could not be confirmed.");
    } finally { setBusy(false); }
  }

  return <div className="a-stack">
    {data?.configured === false && <p className="a-muted">Connect Home Assistant and allow specific lights for your account in the server settings.</p>}
    {data?.lights.map((light) => <div className="tool-result a-actions" key={light.id}>
      <div><strong>{light.name}</strong><p>{light.state}</p></div>
      <button className="a-button" disabled={busy || light.state === "on"} onClick={() => void change(light, "on")}>Turn on</button>
      <button className="a-button" disabled={busy || light.state === "off"} onClick={() => void change(light, "off")}>Turn off</button>
    </div>)}
    <button className="a-button" disabled={busy} onClick={() => void refresh()}>Refresh lights</button>
    {error && <p className="a-error" role="alert">{error}</p>}
  </div>;
}
