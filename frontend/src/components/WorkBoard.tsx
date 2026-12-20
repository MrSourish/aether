import { FormEvent, useEffect, useState } from "react";
import { api } from "../api/client";

type Domain = "personal" | "professional";
type Kind = "task" | "routine" | "lead";
type Status = "open" | "waiting" | "done";
type Item = {
  id: string; title: string; kind: Kind; notes: string; contact: string;
  status: Status; due_at: string | null; recurrence_days: number | null; completions: number;
};

export function WorkBoard({ domain }: { domain: Domain }) {
  const [items, setItems] = useState<Item[]>([]);
  const [kind, setKind] = useState<Kind>("task");
  const [editing, setEditing] = useState(false);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const [now, setNow] = useState(Date.now());

  useEffect(() => {
    const interval = window.setInterval(() => setNow(Date.now()), 30000);
    let active = true;
    api.request<Item[]>(`/operations/items?domain=${domain}`)
      .then((value) => { if (active) setItems(value); })
      .catch((cause: Error) => { if (active) setError(cause.message); })
      .finally(() => { if (active) setBusy(false); });
    return () => { active = false; clearInterval(interval); };
  }, [domain]);

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    const due = String(fields.get("due") ?? "");
    setError("");
    setBusy(true);
    try {
      const item = await api.request<Item>("/operations/items", {
        method: "POST", body: JSON.stringify({
          domain, kind, title: fields.get("title"), notes: fields.get("notes"),
          contact: fields.get("contact") || "", due_at: due ? new Date(due).toISOString() : null,
          recurrence_days: kind === "routine" ? Number(fields.get("recurrence")) : null,
        }),
      });
      setItems((previous) => [...previous, item]);
      setEditing(false);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not save this item.");
    } finally {
      setBusy(false);
    }
  }

  async function advance(item: Item, action: "complete" | "waiting" | "reopen") {
    setError("");
    setBusy(true);
    try {
      const updated = await api.request<Item>(`/operations/items/${item.id}`, {
        method: "PATCH", body: JSON.stringify({
          action, expected_completions: item.completions, expected_status: item.status,
        }),
      });
      setItems((previous) => previous.map((row) => row.id === item.id ? updated : row));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not update this item.");
      api.request<Item[]>(`/operations/items?domain=${domain}`).then(setItems).catch(() => {});
    } finally {
      setBusy(false);
    }
  }

  async function remove(item: Item) {
    if (!window.confirm(`Remove “${item.title}” from this work board?`)) return;
    setError("");
    setBusy(true);
    try {
      await api.request(`/operations/items/${item.id}`, { method: "DELETE" });
      setItems((previous) => previous.filter((row) => row.id !== item.id));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not remove this item.");
    } finally {
      setBusy(false);
    }
  }

  const pending = items.filter((item) => item.status !== "done");
  const overdue = pending.filter((item) => item.due_at && Date.parse(item.due_at) <= now).length;
  const sorted = [...items].sort((a, b) => Number(a.status === "done") - Number(b.status === "done")
    || (a.due_at ? Date.parse(a.due_at) : Infinity) - (b.due_at ? Date.parse(b.due_at) : Infinity));
  return <div className="a-stack">
    <div className="a-actions justify-between">
      <span className="a-muted">{domain === "professional" ? "Business" : "Personal"} · {pending.length} open · {overdue} due</span>
      <button className="a-button" onClick={() => setEditing((value) => !value)}>{editing ? "Cancel" : "Add item"}</button>
    </div>
    {editing && <form className="a-stack tool-form" onSubmit={create}>
      <label>Type<select className="a-field" value={kind} onChange={(event) => setKind(event.target.value as Kind)}>
        <option value="task">Task</option><option value="routine">Routine</option>
        {domain === "professional" && <option value="lead">Lead or follow-up</option>}
      </select></label>
      <label>Title<input className="a-field" name="title" required maxLength={200} /></label>
      {kind === "lead" && <label>Contact or company<input className="a-field" name="contact" maxLength={200} /></label>}
      <label>Due at<input className="a-field" name="due" type="datetime-local" required={kind === "routine"} /></label>
      {kind === "routine" && <label>Repeat<select className="a-field" name="recurrence">
        <option value="1">Daily</option><option value="7">Weekly</option>
      </select></label>}
      <label>Notes<textarea className="a-field" name="notes" rows={2} maxLength={4000} /></label>
      <button className="send-button" disabled={busy}>Save</button>
    </form>}
    {error && <p className="a-error" role="alert">{error}</p>}
    {!sorted.length && !busy && <p className="a-muted">Your board is clear.</p>}
    {sorted.map((item) => <article className="tool-result a-stack" key={item.id}>
      <div><p className="a-label">{item.kind} · {item.status}</p><h3>{item.title}</h3>
        {item.contact && <p>{item.contact}</p>}
        {item.notes && <p>{item.notes}</p>}
        <div className="a-actions a-muted">
          {item.due_at && <time dateTime={item.due_at}>{new Date(item.due_at).toLocaleString()}
            {Date.parse(item.due_at) <= now && item.status !== "done" && " · Due"}</time>}
          {!!item.recurrence_days && <span>Repeats {item.recurrence_days === 1 ? "daily" : "weekly"} · {item.completions} completed</span>}
        </div>
      </div>
      <div className="a-actions">
        {item.status !== "done" && <button className="a-button" disabled={busy} onClick={() => void advance(item, "complete")}>
          {item.kind === "routine" ? "Mark this occurrence done" : "Complete"}
        </button>}
        {item.kind === "lead" && item.status === "open" && <button className="a-button" disabled={busy}
          onClick={() => void advance(item, "waiting")}>Awaiting reply</button>}
        {item.status !== "open" && <button className="a-button" disabled={busy} onClick={() => void advance(item, "reopen")}>Reopen</button>}
        <button className="a-text-button" disabled={busy} onClick={() => void remove(item)}>Remove</button>
      </div>
    </article>)}
  </div>;
}
