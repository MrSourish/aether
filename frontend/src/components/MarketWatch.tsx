import { FormEvent, useEffect, useState } from "react";
import { api } from "../api/client";

type Price = { date: string; close: string };
type SymbolEntry = { id: string; symbol: string; source: string; latest: Price | null; prices?: Price[] };

export function MarketWatch() {
  const [rows, setRows] = useState<SymbolEntry[]>([]);
  const [feed, setFeed] = useState(false);
  const [selection, setSelection] = useState<SymbolEntry | null>(null);
  const [symbol, setSymbol] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api.request<{ items: SymbolEntry[]; remote_enabled: boolean }>("/operations/markets")
      .then((result) => { setRows(result.items); setFeed(result.remote_enabled); })
      .catch((cause: Error) => setError(cause.message));
  }, []);

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError("");
    try { await action(); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "The watchlist request failed."); }
    finally { setBusy(false); }
  }

  function open(row: SymbolEntry) {
    return run(async () => {
      setFile(null);
      setSelection(await api.request<SymbolEntry>(`/operations/markets/${row.id}`));
    });
  }

  function add(event: FormEvent) {
    event.preventDefault();
    if (!symbol.trim()) return;
    void run(async () => {
      const row = await api.request<SymbolEntry>("/operations/markets", {
        method: "POST", body: JSON.stringify({ symbol }),
      });
      setRows((previous) => [...previous, row].sort((a, b) => a.symbol.localeCompare(b.symbol)));
      setSelection(row);
      setSymbol("");
    });
  }

  function update(refresh: boolean) {
    const selected = selection;
    if (!selected || (!refresh && !file)) return;
    void run(async () => {
      if (refresh) {
        await api.request(`/operations/markets/${selected.id}/refresh`, { method: "POST" });
      } else if (file) {
        if (file.size > 64000) throw new Error("Choose a prices CSV under 64 KB.");
        await api.request(`/operations/markets/${selected.id}/prices`, {
          method: "PUT", body: JSON.stringify({ csv: await file.text() }),
        });
      }
      const updated = await api.request<SymbolEntry>(`/operations/markets/${selected.id}`);
      setRows((previous) => previous.map((row) => row.id === updated.id ? updated : row));
      setSelection(updated);
      setFile(null);
    });
  }

  function remove() {
    const selected = selection;
    if (!selected || !window.confirm(`Remove ${selected.symbol} and its saved prices?`)) return;
    void run(async () => {
      await api.request(`/operations/markets/${selected.id}`, { method: "DELETE" });
      setRows((previous) => previous.filter((row) => row.id !== selected.id));
      setSelection(null);
    });
  }

  const history = selection?.prices ?? [];
  const recent = history.slice(-20).map((item) => Number(item.close));
  const last = recent.at(-1);
  const previous = recent.at(-2);
  return <div className="a-stack">
    <form className="a-actions" onSubmit={add}>
      <input className="a-field" aria-label="Ticker symbol" placeholder="Ticker symbol" maxLength={24}
        required value={symbol} onChange={(event) => setSymbol(event.target.value.toUpperCase())} />
      <button className="a-button" disabled={busy}>Add symbol</button>
    </form>
    <div className="a-actions">
      {rows.map((row) => <button key={row.id} className="a-button" disabled={busy} aria-pressed={row.id === selection?.id}
        onClick={() => void open(row)}>{row.symbol}</button>)}
    </div>
    {selection && <>
      <div className="tool-result">
        <h3>{selection.symbol}</h3>
        {selection.latest ? <div className="a-stack">
          <p>Close {selection.latest.close} · {selection.latest.date} · {selection.source}</p>
          {last !== undefined && previous && <p>Previous session change {((last / previous - 1) * 100).toFixed(2)}%</p>}
          {recent.length === 20 && <p>20-session average {(recent.reduce((a, b) => a + b, 0) / 20).toFixed(2)}</p>}
        </div> : <p>No closing prices saved.</p>}
      </div>
      <label className="a-stack"><span className="a-label">Import historical prices</span>
        <input type="file" className="a-field" key={selection.id}
          accept=".csv,text/csv" onChange={(event) => setFile(event.target.files?.[0] ?? null)} />
        <small className="a-muted">CSV headers date,close. Import replaces saved prices for this ticker.</small>
      </label>
      <div className="a-actions">
        <button className="a-button" disabled={!file || busy} onClick={() => update(false)}>Import CSV</button>
        {feed && <button className="a-button" disabled={busy} onClick={() => update(true)}>Fetch daily closes</button>}
        <button className="a-text-button" disabled={busy} onClick={remove}>Remove symbol</button>
      </div>
      {!!history.length && <details className="tool-result">
        <summary>Recent closing prices</summary>
        <table className="w-full text-left mt-2 text-sm"><thead><tr><th>Date</th><th>Close</th></tr></thead>
          <tbody>{[...history].reverse().map((row) => <tr key={row.date}><td>{row.date}</td><td>{row.close}</td></tr>)}</tbody>
        </table>
      </details>}
    </>}
    {error && <p className="a-error" role="alert">{error}</p>}
  </div>;
}
