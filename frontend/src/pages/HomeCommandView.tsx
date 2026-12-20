import { FormEvent, useEffect, useRef, useState } from "react";
import { api } from "../api/client";
import { LocalPeripherals } from "../components/LocalPeripherals";
import { GadgetPanel } from "../components/GadgetPanel";
import { MarketWatch } from "../components/MarketWatch";
import { WorkBoard } from "../components/WorkBoard";
import { speakLocally, stopLocalSpeech } from "../components/speakLocally";
import { useWakeVoice } from "../components/useWakeVoice";
import { WakeProfile, WakeVoicePanel } from "../components/WakeVoicePanel";
import { findWidgetIntent, parseWakePhrase, WidgetId, WidgetIntent, widgetLabels } from "../components/widgetIntent";

type Domain = "personal" | "professional";
type Bot = { id: string; name: string; purpose: string; allowed_domains: Domain[]; is_active: boolean };
type Exchange = { id: string; prompt: string; answer: string; provider: string; model: string };
type Source = { title: string; url: string; description: string };
type Note = { id: string; title: string; category: string; content: string };
type ModelStatus = { provider: string; model: string | null; model_defaults: Record<string, string>; available_providers: string[] };
function post<T>(path: string, payload: object, timeout = 15000) {
  return api.request<T>(path, { method: "POST", body: JSON.stringify(payload) }, timeout);
}

export function HomeCommandView({ voiceLang, voiceGender, initialDomain = "personal", widgetRequest }: {
  voiceLang: "en-US" | "hi-IN";
  voiceGender: "male" | "female";
  initialDomain?: Domain;
  widgetRequest?: { id: WidgetId } | null;
}) {
  const [domain, setDomain] = useState<Domain>(initialDomain);
  const [name, setName] = useState("Aether");
  const [status, setStatus] = useState<ModelStatus | null>(null);
  const [provider, setProvider] = useState("");
  const [bots, setBots] = useState<Bot[]>([]);
  const [botId, setBotId] = useState("");
  const [exchanges, setExchanges] = useState<Exchange[]>([]);
  const [pendingPrompt, setPendingPrompt] = useState("");
  const [input, setInput] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [tool, setTool] = useState<WidgetId | null>(null);
  const [minimized, setMinimized] = useState<WidgetId | null>(null);
  const [wakeProfile, setWakeProfile] = useState<WakeProfile | null>(null);
  const [feedback, setFeedback] = useState("");
  const wakeUntil = useRef(0);
  const [detail, setDetail] = useState<Exchange | null>(null);
  const [clearConfirm, setClearConfirm] = useState(false);
  const transcript = useRef<HTMLDivElement>(null);
  const composer = useRef<HTMLTextAreaElement>(null);
  const mounted = useRef(false);
  const scope = new URLSearchParams({ domain, ...(botId ? { bot_id: botId } : {}) }).toString();
  const scopedBots = bots.filter((bot) => bot.is_active && bot.allowed_domains.includes(domain));
  const agentName = scopedBots.find((bot) => bot.id === botId)?.name ?? name;
  const shownWidget = tool ?? minimized;
  const effectiveProvider = provider || status?.provider;
  const chosenModel = effectiveProvider && (effectiveProvider === status?.provider
    ? status?.model || status?.model_defaults[effectiveProvider]
    : status?.model_defaults[effectiveProvider]);
  const voice = useWakeVoice(onVoice, busy, () => {
    wakeUntil.current = Math.max(wakeUntil.current, Date.now() + 12000);
  });
  useEffect(() => { if (voice.state === "off") wakeUntil.current = 0; }, [voice.state]);
  const listeningHint = voice.state === "starting" ? "Starting microphone…"
    : voice.state === "off" ? wakeProfile?.enrolled ? "Voice is off · Control → Voice control" : ""
    : voice.activity === "checking" ? "Checking your voice…"
    : voice.activity === "speech" ? "Speech detected…"
    : voice.activity === "wake_candidate" ? "Wake phrase heard. Say your request so I can verify your voice."
    : voice.activity === "speaker_mismatch" ? "Voice didn’t match. Try Test my voice in Control → Voice control."
    : voice.activity === "audio_too_short" || voice.activity === "no_words" ? "Speech was too short or unclear. Try the wake phrase and request together."
    : voice.activity === "wake_missed" ? `Your voice matched. Waiting for “${wakeProfile?.phrase ?? "Hey Aether"}”.`
    : `Listening for “${wakeProfile?.phrase ?? "Hey Aether"}”`;

  useEffect(() => {
    mounted.current = true;
    api.request<WakeProfile>("/voice/wake").then(setWakeProfile).catch((cause: Error) => setError(cause.message));
    api.request<{ ai_name: string }>("/ai/persona").then((persona) => {
      setName(persona.ai_name === "AETHER" ? "Aether" : persona.ai_name);
    }).catch(() => {});
    api.request<ModelStatus>("/assistant/status").then(setStatus).catch((cause: Error) => setError(cause.message));
    api.request<Bot[]>("/sub-bots").then(setBots).catch((cause: Error) => setError(cause.message));
    return () => {
      mounted.current = false;
      stopLocalSpeech();
    };
  }, []);

  useEffect(() => {
    let current = true;
    setLoading(true);
    setExchanges([]);
    api.request<Exchange[]>(`/assistant/history?${scope}`)
      .then((rows) => { if (current) setExchanges(rows); })
      .catch((cause: Error) => { if (current) setError(cause.message); })
      .finally(() => { if (current) setLoading(false); });
    return () => { current = false; };
  }, [scope]);

  useEffect(() => {
    if (transcript.current) transcript.current.scrollTop = transcript.current.scrollHeight;
  }, [exchanges, pendingPrompt]);

  useEffect(() => {
    if (widgetRequest) {
      setTool(widgetRequest.id);
      setMinimized(null);
      setClearConfirm(false);
    }
  }, [widgetRequest]);

  useEffect(() => {
    if (!tool) return;
    const escape = (event: KeyboardEvent) => {
      if (!event.defaultPrevented && event.key === "Escape") setTool(null);
    };
    window.addEventListener("keydown", escape);
    return () => window.removeEventListener("keydown", escape);
  }, [tool]);

  function switchScope(nextDomain: Domain, nextBot: string) {
    if (busy) return;
    stopLocalSpeech();
    setError("");
    setInput("");
    setDetail(null);
    setClearConfirm(false);
    setDomain(nextDomain);
    setBotId(nextBot);
  }

  function announce(message: string, spoken: boolean) {
    setFeedback(message);
    if (spoken) play(message);
  }

  async function handleWidget(intent: WidgetIntent, spoken: boolean) {
    if (intent.action === "open") {
      setTool(intent.widget);
      setMinimized(null);
      setClearConfirm(false);
      if (intent.widget === "context") setDetail(exchanges.at(-1) ?? null);
      if (intent.widget === "work" && spoken) {
        const summary = await api.request<{ open: number; due: number; due_titles: string[] }>(
          `/operations/briefing?domain=${domain}`,
        ).catch(() => null);
        if (summary && mounted.current) {
          const titles = summary.due_titles.length ? " Due items include " + summary.due_titles.join(", ") + "." : "";
          announce(`You have ${summary.open} open items, with ${summary.due} due.${titles}`, true);
          return;
        }
      }
      announce(intent.widget === "model"
        ? effectiveProvider ? `I’m using ${chosenModel || effectiveProvider}${chosenModel ? ` through ${effectiveProvider}` : ""}.` : "The model route is loading."
        : `Opened ${widgetLabels[intent.widget].toLowerCase()}.`, spoken);
    } else if (intent.action === "minimize") {
      if (tool) {
        setMinimized(tool);
        setTool(null);
        announce("Minimized.", spoken);
      } else {
        announce("There’s no open widget to minimize.", spoken);
      }
    } else if (intent.action === "restore") {
      if (minimized) {
        setTool(minimized);
        setMinimized(null);
        announce("Widget restored.", spoken);
      } else {
        announce("There’s no minimized widget.", spoken);
      }
    } else {
      const hadWidget = Boolean(tool || minimized);
      setMinimized(null);
      setTool(null);
      setClearConfirm(false);
      announce(hadWidget ? intent.action === "clean" ? "Screen cleared." : "Widget closed." : "The screen is already clear.", spoken);
    }
  }

  async function onVoice(words: string) {
    const wake = parseWakePhrase(words, wakeProfile?.phrase ?? "Hey Aether");
    if (wake === "") {
      announce("I’m listening.", true);
      wakeUntil.current = Date.now() + 18_000;
      return true;
    }
    if (wake === null && Date.now() > wakeUntil.current) return false;
    const command = wake ?? words;
    wakeUntil.current = Date.now() + 18_000;
    if (/^(?:stop|pause|turn off)(?: hands free)? listening[.!]?$/i.test(command.trim())) {
      voice.stop();
      wakeUntil.current = 0;
      announce("Hands-free listening stopped.", true);
      return true;
    }
    await submit(command, true);
    return true;
  }

  function send(event: FormEvent) {
    event.preventDefault();
    const prompt = input.trim();
    if (!prompt) return;
    setInput("");
    void submit(prompt, false);
  }

  async function submit(prompt: string, spoken: boolean) {
    const intent = findWidgetIntent(prompt, Boolean(tool || minimized));
    if (intent) {
      await handleWidget(intent, spoken);
      return;
    }
    if (busy || loading) {
      if (!spoken) setInput(prompt);
      return;
    }
    setBusy(true);
    setError("");
    setInput("");
    try {
      if (prompt.length <= 600 && /\b(widget|panel|window|screen|model|provider|toolbar|box|clutter)\b/i.test(prompt)) {
        const decision = await post<{ action: WidgetIntent["action"] | "none"; widget: WidgetId | null }>(
          "/assistant/widget-intent", { text: prompt, visible: tool, minimized, provider: provider || null }, 7000,
        ).catch(() => null);
        if (!mounted.current) return;
        if (decision?.action === "open" && decision.widget && decision.widget in widgetLabels) {
          await handleWidget({ action: "open", widget: decision.widget }, spoken);
          return;
        }
        if (decision && decision.action !== "none" && decision.action !== "open") {
          await handleWidget({ action: decision.action }, spoken);
          return;
        }
      }
      setPendingPrompt(prompt);
      const row = await post<Exchange>("/assistant/chat", {
        prompt, domain, bot_id: botId || null, provider: provider || null,
      }, 75000);
      if (!mounted.current) return;
      setExchanges((rows) => [...rows, row]);
      if (spoken) play(row.answer);
    } catch (cause) {
      if (!mounted.current) return;
      setError(cause instanceof Error ? cause.message : "Aether could not respond.");
      setInput(prompt);
    } finally {
      if (mounted.current) {
        setBusy(false);
        setPendingPrompt("");
      }
    }
  }

  async function clearHistory() {
    setBusy(true);
    try {
      await api.request(`/assistant/history?${scope}`, { method: "DELETE" });
      setExchanges([]);
      setDetail(null);
      setTool(null);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not clear the conversation.");
    } finally {
      setBusy(false);
      setClearConfirm(false);
    }
  }

  async function play(text: string) {
    try {
      await speakLocally(text, voiceLang, voiceGender);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Speech playback failed.");
    }
  }

  return <div className="command-workspace clean-workspace">
    <section className="command-deck" aria-label="Assistant conversation">
      <div className={`core-stage ${tool ? "has-widget" : ""} ${exchanges.length || pendingPrompt ? "has-chat" : ""}`}>
        <div className="core-presence">
          <div className={`a-orbit ${voice.state === "listening" || pendingPrompt ? "is-listening" : ""}`} aria-hidden="true">
            <div className="orbit-cross" /><div className="orbit-outer" />
            <div className="orbit-track" /><div className="orbit-inner" /><div className="orbit-core" />
          </div>
          <h1>{agentName}</h1>
          <p className="a-label">{domain === "personal" ? "Personal" : "Business"}</p>
          <p className="core-feedback" role="status">{voice.state === "listening" && voice.activity !== "accepted" ? listeningHint : feedback || listeningHint}</p>
          {voice.state === "listening" && <button type="button" className="a-text-button" onClick={() => { voice.stop(); wakeUntil.current = 0; setFeedback(""); }}>Stop listening</button>}
        </div>
        {shownWidget && <section className="active-widget" hidden={!tool} aria-labelledby="tool-title">
          <header>
            <h2 id="tool-title">{widgetLabels[shownWidget]}</h2>
            <div className="a-actions">
              <button type="button" className="a-button widget-icon-button" aria-label="Minimize widget"
                onClick={() => { setMinimized(shownWidget); setTool(null); }}>−</button>
              <button type="button" className="a-button widget-icon-button" aria-label="Close widget"
                onClick={() => { setTool(null); setMinimized(null); }}>×</button>
            </div>
          </header>
          <div className="tool-content">
          {shownWidget === "model" && <div className="a-stack">
            <div><p className="a-label">Model in use</p><h3>{chosenModel || effectiveProvider || "Loading model route"}</h3>
              {chosenModel && <p className="a-muted">{effectiveProvider}</p>}
            </div>
            <label className="a-stack"><span className="a-label">Change provider</span>
              <select className="a-field" aria-label="Model provider" value={provider} disabled={busy || !status}
                onChange={(event) => setProvider(event.target.value)}>
                <option value="">Default{status ? ` · ${status.provider}` : ""}</option>
                {status?.available_providers.map((item) => <option key={item}>{item}</option>)}
              </select>
            </label>
            {!!exchanges.length && <p className="a-muted">Last reply used {exchanges.at(-1)?.model}.</p>}
          </div>}
          {shownWidget === "voice" && <WakeVoicePanel profile={wakeProfile} onProfile={setWakeProfile} voice={voice} />}
          {shownWidget === "work" && <WorkBoard key={domain} domain={domain} />}
          {shownWidget === "markets" && <MarketWatch />}
          {shownWidget === "gadgets" && <GadgetPanel />}
          {shownWidget === "agents" && <AgentsPanel bots={scopedBots} domain={domain} name={name}
            active={botId} locked={busy} onSelect={(id) => { switchScope(domain, id); setTool(null); }}
            onCreated={(bot) => setBots((current) => [...current, bot])} />}
          {shownWidget === "research" && <ResearchPanel onAdd={(source) => {
            const reference = [source.title, source.url, source.description].filter(Boolean).join("\n");
            setInput((current) => [current.trim(), reference].filter(Boolean).join("\n\n").slice(0, 6000));
            setTool(null);
          }} />}
          {shownWidget === "notes" && <NotesPanel key={domain} domain={domain} />}
          {shownWidget === "device" && <LocalPeripherals onUseFile={(filename, content) => {
            setInput((current) => [current.trim(), filename, content].filter(Boolean).join("\n\n").slice(0, 6000));
            setTool(null);
          }} />}
          {shownWidget === "context" && <div className="a-stack">
            {detail ? <>
              <span className="a-label">{detail.provider} / {detail.model}</span>
              <h3>{detail.prompt}</h3><p className="detail-answer">{detail.answer}</p>
            </> : <p className="a-muted">Send a message to begin this conversation.</p>}
            {!!exchanges.length && <div className="a-actions">
              <button className="a-button" disabled={busy} onClick={() => setClearConfirm(true)}>Clear conversation…</button>
              {clearConfirm && <button className="a-button" disabled={busy}
                onClick={() => void clearHistory()}>Confirm clear</button>}
            </div>}
          </div>}
          </div>
        </section>}
      </div>

      {(exchanges.length > 0 || pendingPrompt) && (
        <div className="deck-transcript" ref={transcript} aria-live="polite" aria-busy={Boolean(pendingPrompt)}>
          {exchanges.map((item) => <div className="conversation-pair" key={item.id}>
            <p className="owner-message">{item.prompt}</p>
            <article className="assistant-message">
              <p>{item.answer}</p>
              <div className="a-actions">
                <button className="a-text-button" onClick={() => { setDetail(item); setTool("context"); setMinimized(null); }}>Details</button>
                <button className="a-text-button" onClick={() => play(item.answer)}>Read aloud</button>
              </div>
            </article>
          </div>)}
          {pendingPrompt && <><p className="owner-message">{pendingPrompt}</p><p className="thinking">Thinking…</p></>}
        </div>
      )}

      <div className="deck-footer">
        {(error || voice.error) && <p className="a-error" role="alert">{error || voice.error}</p>}
        <form className="command-composer" onSubmit={send}>
          <textarea ref={composer} className="composer-input" aria-label="Message Aether" placeholder={`Message ${agentName}…`}
            rows={1} maxLength={6000} value={input} onChange={(event) => setInput(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
                event.preventDefault();
                event.currentTarget.form?.requestSubmit();
              }
            }} />
          <button className="send-button" disabled={!input.trim() || busy || loading}>Send <span aria-hidden="true">↗</span></button>
        </form>
      </div>
    </section>
    {minimized && <button className="minimized-widget" type="button" aria-label={`Restore ${widgetLabels[minimized]}`}
      onClick={() => { setTool(minimized); setMinimized(null); }}>
      <span className="signal-dot" aria-hidden="true" /><span>{widgetLabels[minimized]}</span>
    </button>}
  </div>;

}

function AgentsPanel({ bots, domain, name, active, locked, onSelect, onCreated }: {
  bots: Bot[]; domain: Domain; name: string; active: string; locked: boolean;
  onSelect: (id: string) => void; onCreated: (bot: Bot) => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const fields = new FormData(form);
    const bot = {
      name: String(fields.get("name") ?? "").trim(), purpose: String(fields.get("purpose") ?? "").trim(),
      allowed_domains: [domain],
      allowed_categories: String(fields.get("categories") ?? "").split(",").map((item) => item.trim()).filter(Boolean),
    };
    if (!bot.name || !bot.purpose) return;
    setBusy(true);
    setError("");
    try {
      const data = await post<{ id: string }>("/sub-bots", bot);
      onCreated({ ...bot, id: data.id, is_active: true });
      form.reset();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not add the agent.");
    } finally {
      setBusy(false);
    }
  }
  return <div className="a-stack">
    <button className="a-button agent-entry" aria-pressed={active === ""} disabled={locked} onClick={() => onSelect("")}>{name} · Main assistant</button>
    {bots.map((bot) => <button key={bot.id} className="a-button agent-entry" aria-pressed={active === bot.id}
      disabled={locked} onClick={() => onSelect(bot.id)}><strong>{bot.name}</strong><small>{bot.purpose}</small></button>)}
    <form className="a-stack tool-form" onSubmit={create}>
      <h3>New {domain === "personal" ? "personal" : "business"} agent</h3>
      <label>Name<input className="a-field" name="name" maxLength={100} required /></label>
      <label>Task focus<textarea className="a-field" name="purpose" rows={2} maxLength={2000} required /></label>
      <label>Allowed note categories <span className="a-muted">(optional)</span>
        <input className="a-field" name="categories" maxLength={240} placeholder="marketing, plans" />
      </label>
      <button className="a-button" disabled={busy}>Create agent</button>
    </form>
    {error && <p role="alert" className="a-error">{error}</p>}
  </div>;
}

function ResearchPanel({ onAdd }: { onAdd: (source: Source) => void }) {
  const [query, setQuery] = useState("");
  const [searched, setSearched] = useState("");
  const [results, setResults] = useState<Source[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function search(event: FormEvent) {
    event.preventDefault();
    const value = query.trim();
    if (!value || busy) return;
    setBusy(true);
    setError("");
    setResults([]);
    setSearched(value);
    try {
      setResults(await post<Source[]>("/assistant/research", { query: value }));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Search unavailable.");
    } finally {
      setBusy(false);
    }
  }
  return <div className="a-stack">
    <form onSubmit={search} className="a-actions">
      <input className="a-field" aria-label="Public research query" placeholder="Look up a public topic" required maxLength={240}
        value={query} onChange={(event) => setQuery(event.target.value)} />
      <button className="a-button" disabled={!query.trim() || busy}>{busy ? "Searching…" : "Search"}</button>
    </form>
    {searched && <a className="a-text-button" href={`https://duckduckgo.com/?q=${encodeURIComponent(searched)}`}
      target="_blank" rel="noopener noreferrer">Open broader web search ↗</a>}
    {error && <p role="alert" className="a-error">{error}</p>}
    {searched && !busy && !error && !results.length && <p className="a-muted">No topic summary found. Try the broader web search.</p>}
    {results.map((source) => <article key={source.url} className="tool-result">
      <a href={source.url} target="_blank" rel="noopener noreferrer">{source.title} ↗</a><p>{source.description}</p>
      <button className="a-text-button" onClick={() => onAdd(source)}>Add to message draft</button>
    </article>)}
  </div>;
}

function NotesPanel({ domain }: { domain: Domain }) {
  const [notes, setNotes] = useState<Note[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => {
    api.request<Note[]>(`/knowledge/entries?domain=${domain}`).then(setNotes)
      .catch((cause: Error) => setError(cause.message));
  }, [domain]);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const fields = new FormData(form);
    const note = {
      domain, title: String(fields.get("title") ?? "").trim(),
      content: String(fields.get("content") ?? "").trim(), category: String(fields.get("category") ?? "").trim(),
    };
    if (!note.title || !note.content || !note.category) return;
    setBusy(true);
    setError("");
    try {
      const created = await post<{ id: string }>("/knowledge/entries", note);
      setNotes((rows) => [{ ...note, id: created.id }, ...rows]);
      form.reset();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not save the note.");
    } finally {
      setBusy(false);
    }
  }
  return <div className="a-stack">
    <form className="a-stack tool-form" onSubmit={save}>
      <h3>Save to {domain === "personal" ? "Personal" : "Business"}</h3>
      <label>Title<input className="a-field" name="title" maxLength={255} required /></label>
      <label>Category<input className="a-field" name="category" maxLength={64} placeholder="ideas, marketing, plans" required /></label>
      <label>Note<textarea className="a-field" name="content" rows={3} maxLength={8000} required /></label>
      <button className="a-button" disabled={busy}>Save note</button>
    </form>
    {error && <p role="alert" className="a-error">{error}</p>}
    {notes.map((note) => <details className="tool-result" key={note.id}>
      <summary>{note.title} <small className="a-muted">{note.category}</small></summary><p>{note.content}</p>
    </details>)}
  </div>;
}
