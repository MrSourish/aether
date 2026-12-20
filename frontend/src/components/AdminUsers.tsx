import { FormEvent, useEffect, useState } from "react";
import { api } from "../api/client";
import { HudPanel } from "./HudPanel";

type User = { id: string; email: string; full_name: string; role: string; is_active: boolean };

export function AdminUsers() {
  const [users, setUsers] = useState<User[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api.request<User[]>("/admin/users").then(setUsers).catch((cause: Error) => setError(cause.message));
  }, []);

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const fields = new FormData(form);
    setBusy(true);
    setError("");
    try {
      const user = await api.request<User>("/admin/users", {
        method: "POST", body: JSON.stringify(Object.fromEntries(fields)),
      });
      setUsers((previous) => [user, ...previous.filter((entry) => entry.id !== user.id)]);
      form.reset();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not create the account.");
    } finally {
      setBusy(false);
    }
  }

  async function toggle(user: User) {
    setBusy(true);
    setError("");
    try {
      const updated = await api.request<User>(`/admin/users/${user.id}`, {
        method: "PATCH", body: JSON.stringify({ is_active: !user.is_active }),
      });
      setUsers((previous) => previous.map((entry) => entry.id === updated.id ? updated : entry));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not update the account.");
    } finally {
      setBusy(false);
    }
  }

  return <HudPanel title="User accounts">
    <div className="a-stack">
      <form className="a-stack tool-form" onSubmit={create}>
        <label>Full name<input className="a-field" name="full_name" maxLength={255} required /></label>
        <label>Email<input className="a-field" name="email" type="email" autoComplete="off" maxLength={254} required /></label>
        <label>Password<input className="a-field" name="password" type="password" autoComplete="new-password" minLength={15} maxLength={72} required /></label>
        <p className="a-muted">Use at least 15 characters.</p>
        <button type="submit" className="a-button" disabled={busy}>Create user</button>
      </form>
      {error && <p className="a-error" role="alert">{error}</p>}
      {users.map((user) => <div className="a-actions justify-between" key={user.id}>
        <div><strong>{user.full_name}</strong><p className="a-muted">{user.email} · {user.role} · {user.is_active ? "Active" : "Disabled"}</p></div>
        {user.role !== "admin" && <button type="button" className="a-button" disabled={busy} onClick={() => void toggle(user)}>
          {user.is_active ? "Disable" : "Enable"}
        </button>}
      </div>)}
    </div>
  </HudPanel>;
}
