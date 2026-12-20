import { FormEvent, useEffect, useState } from "react";
import { api } from "../api/client";
import { HudPanel } from "../components/HudPanel";

type Provider = { is_active: boolean; requests: number; errors: number };

export function ProviderControl() {
  const [providers, setProviders] = useState<Record<string, Provider>>({});
  const [current, setCurrent] = useState("");
  const [provider, setProvider] = useState("");
  const [model, setModel] = useState("");
  const [working, setWorking] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => {
    api.listProviders().then(setProviders).catch((error: Error) => setMessage(error.message));
    api.request<{ provider: string; model: string | null }>("/assistant/status").then((route) => {
      setCurrent(route.provider);
      setProvider(route.provider);
      setModel(route.model ?? "");
    }).catch((error: Error) => setMessage(error.message));
  }, []);

  async function probe(name: string) {
    setWorking(name);
    try {
      const result = await api.request<{ healthy: boolean }>(`/ai/providers/${encodeURIComponent(name)}/health`);
      setMessage(`${name} ${result.healthy ? "responded" : "is unreachable or requires configuration"}.`);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Provider check failed.");
    } finally {
      setWorking("");
    }
  }

  async function route(event: FormEvent) {
    event.preventDefault();
    setWorking(provider);
    try {
      await api.request("/ai/routing", {
        method: "POST", body: JSON.stringify({ task: "reasoning", provider_name: provider, model: model.trim() || null }),
      });
      setCurrent(provider);
      setMessage("Default reasoning route updated for the running server.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Could not update the route.");
    } finally {
      setWorking("");
    }
  }

  return <HudPanel title="Model providers" subtitle="Route Aether to a configured local or hosted model">
    <div className="a-stack">
      {Object.entries(providers).map(([name, info]) => <div className="a-actions" key={name}>
        <strong>{name}</strong>
        <span className="a-muted">{name === current ? "Default reasoning route" : info.is_active ? "Enabled" : "Disabled"}</span>
        <button className="a-button" disabled={!!working || !info.is_active} onClick={() => void probe(name)}>Check connection</button>
      </div>)}
      <form onSubmit={route} className="a-actions">
        <select aria-label="Default model provider" className="a-field" value={provider}
          onChange={(event) => { setProvider(event.target.value); setModel(""); }}>
          <option value="">Select a provider</option>
          {Object.entries(providers).filter(([, info]) => info.is_active).map(([name]) => <option key={name}>{name}</option>)}
        </select>
        <input aria-label="Model override" className="a-field" value={model} maxLength={128}
          onChange={(event) => setModel(event.target.value)} placeholder="Model override (optional)" />
        <button className="a-button" disabled={!provider || !!working}>Set default</button>
      </form>
      {message && <p role="status" className="a-muted">{message}</p>}
    </div>
  </HudPanel>;
}
