import { FormEvent, useEffect, useState } from "react";
import { api } from "../api/client";
import { HudPanel } from "../components/HudPanel";

type Domain = { id: string; name: string };
type Concept = { id: string; title: string; topic: string; explanation: string; source_reference: string | null; is_outdated: boolean };

export function DomainLearningView() {
  const [domains, setDomains] = useState<Domain[]>([]);
  const [selected, setSelected] = useState("");
  const [concepts, setConcepts] = useState<Concept[]>([]);
  const [gaps, setGaps] = useState<string[]>([]);
  const [name, setName] = useState("");
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.request<Domain[]>("/domains").then(setDomains).catch((error: Error) => setStatus(error.message));
  }, []);

  async function act(callback: () => Promise<void>) {
    setStatus("");
    setBusy(true);
    try { await callback(); }
    catch (error) { setStatus(error instanceof Error ? error.message : "The learning request failed."); }
    finally { setBusy(false); }
  }

  async function select(id: string) {
    setSelected(id);
    setConcepts([]);
    setGaps([]);
    if (id) setConcepts(await api.request<Concept[]>("/domains/" + id + "/concepts"));
  }

  function createDomain(event: FormEvent) {
    event.preventDefault();
    void act(async () => {
      const row = await api.request<Domain>("/domains", { method: "POST", body: JSON.stringify({ name: name.trim() }) });
      setDomains((items) => items.some((item) => item.id === row.id) ? items : [...items, row]);
      setName("");
      await select(row.id);
    });
  }

  function addConcept(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    void act(async () => {
      const fields = new FormData(form);
      const row = await api.request<Concept>("/domains/" + selected + "/concepts", {
        method: "POST", body: JSON.stringify({
          topic: fields.get("topic"), title: fields.get("title"), explanation: fields.get("explanation"),
          source_reference: fields.get("source") || null,
        }),
      });
      setConcepts((items) => [...items, row]);
      setGaps((missing) => missing.filter((title) => title.toLowerCase() !== row.title.toLowerCase()));
      form.reset();
    });
  }

  return <HudPanel title="Learning library" subtitle="Save what you learn and review missing or outdated concepts">
    <div className="a-stack">
      <form className="a-actions" onSubmit={createDomain}>
        <input className="a-field" aria-label="New topic area" placeholder="Topic area"
          required maxLength={120} value={name} onChange={(event) => setName(event.target.value)} />
        <button className="a-button" disabled={busy || !name.trim()}>Add topic area</button>
      </form>
      <label className="a-stack">Topic area
        <select className="a-field" disabled={busy} value={selected} onChange={(event) => {
          const id = event.target.value;
          void act(() => select(id));
        }}>
          <option value="">Choose an area</option>
          {domains.map((domain) => <option key={domain.id} value={domain.id}>{domain.name}</option>)}
        </select>
      </label>
      {selected && <>
        <details className="tool-form">
          <summary>Add a concept</summary>
          <form className="a-stack mt-3" onSubmit={addConcept}>
            <label>Title<input name="title" className="a-field" required maxLength={180} /></label>
            <label>Topic<input name="topic" className="a-field" required maxLength={120} /></label>
            <label>Explanation<textarea name="explanation" className="a-field" required maxLength={6000} rows={3} /></label>
            <label>Source reference<input name="source" className="a-field" maxLength={255} /></label>
            <button className="a-button" disabled={busy}>Save concept</button>
          </form>
        </details>
        <div className="a-actions">
          <button className="a-button" disabled={busy} onClick={() => void act(async () => {
            const result = await api.request<{ missing_concept: string }[]>("/domains/" + selected + "/gaps", { method: "POST" });
            setGaps(result.map((item) => item.missing_concept));
            setStatus(result.length + " gaps in the topic’s checklist.");
          })}>Find topic gaps</button>
          <button className="a-button" disabled={busy} onClick={() => void act(async () => {
            const result = await api.request<{ flagged_outdated: number }>("/domains/" + selected + "/freshness", { method: "POST" });
            setConcepts(await api.request<Concept[]>("/domains/" + selected + "/concepts"));
            setStatus(result.flagged_outdated + " concepts due for review.");
          })}>Check freshness</button>
        </div>
        {!!gaps.length && <ul className="list-disc ml-5">{gaps.map((gap) => <li key={gap}>{gap}</li>)}</ul>}
        {concepts.map((row) => <details className="tool-result" key={row.id}>
          <summary>{row.title} <span className="a-muted">{row.topic}{row.is_outdated ? " · Review due" : ""}</span></summary>
          <p>{row.explanation}</p>
          {row.source_reference && <p className="a-muted">Source {row.source_reference}</p>}
        </details>)}
      </>}
      {status && <p className="a-muted" role="status">{status}</p>}
    </div>
  </HudPanel>;
}
