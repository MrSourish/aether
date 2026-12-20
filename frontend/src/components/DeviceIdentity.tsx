import { FormEvent, useEffect, useState } from "react";
import { api } from "../api/client";
import { enrollPasskey } from "../api/passkeys";
import { HudPanel } from "./HudPanel";

type Passkey = { id: string; created_at: string };

export function DeviceIdentity() {
  const [keys, setKeys] = useState<Passkey[]>([]);
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState("");
  const [platformReady, setPlatformReady] = useState<boolean | null>(null);

  useEffect(() => {
    api.request<Passkey[]>("/auth/passkeys").then(setKeys).catch((error: Error) => setStatus(error.message));
    window.PublicKeyCredential?.isUserVerifyingPlatformAuthenticatorAvailable?.()
      .then(setPlatformReady).catch(() => setPlatformReady(false));
  }, []);

  async function add(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setStatus("");
    try {
      await enrollPasskey(password);
      setKeys(await api.request<Passkey[]>("/auth/passkeys"));
      setStatus("Passkey enrolled.");
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Passkey enrollment failed.");
    } finally {
      setPassword("");
      setBusy(false);
    }
  }

  async function remove(id: string) {
    setBusy(true);
    setStatus("");
    try {
      await api.request(`/auth/passkeys/${id}`, { method: "DELETE" });
      setKeys((current) => current.filter((key) => key.id !== id));
      setStatus("Passkey revoked.");
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Passkey revocation failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <HudPanel title="Device sign-in" subtitle="Use Windows Hello or another platform passkey">
      <p className="text-sm text-slate-300 mb-3">Your device chooses face, fingerprint, or PIN. Aether stores the passkey’s public credential.</p>
      {platformReady !== null && <p className="a-muted mb-3">
        {platformReady ? "A platform authenticator is available on this device." : "Set up a platform authenticator in your device’s sign-in settings."}
        {" On Windows, face recognition uses Windows Hello and a compatible infrared camera."}
      </p>}
      <form onSubmit={add} className="flex flex-wrap gap-2">
        <input type="password" className="a-field" aria-label="Current password" placeholder="Current password"
          value={password} onChange={(event) => setPassword(event.target.value)} required autoComplete="current-password" />
        <button className="a-button" disabled={busy}>Add device passkey</button>
      </form>
      <ul className="mt-3 space-y-2">
        {keys.map((key) => <li key={key.id} className="flex items-center gap-3 text-sm">
          <span>Added {new Date(key.created_at).toLocaleString()}</span>
          <button className="a-button" disabled={busy} onClick={() => void remove(key.id)}>Revoke</button>
        </li>)}
      </ul>
      {status && <p className="mt-3 text-sm" role="status">{status}</p>}
    </HudPanel>
  );
}
