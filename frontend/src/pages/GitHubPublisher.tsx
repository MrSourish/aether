import { FormEvent, useEffect, useState } from "react";
import { api } from "../api/client";
import { HudPanel } from "../components/HudPanel";

type Draft = { repository: string; head: string; base: string; title: string; body: string };

export function GitHubPublisher() {
  const [repository, setRepository] = useState<string | null>();
  const [review, setReview] = useState<Draft | null>(null);
  const [published, setPublished] = useState<{ url: string; number: number } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api.request<{ repository: string | null }>("/github/publisher")
      .then((result) => setRepository(result.repository))
      .catch((cause: Error) => setError(cause.message));
  }, []);

  function preview(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!repository) return;
    const form = new FormData(event.currentTarget);
    const fields = {
      repository, head: String(form.get("head")).trim(), base: String(form.get("base")).trim(),
      title: String(form.get("title")).trim(), body: String(form.get("body")).trim(),
    };
    if (!fields.head || !fields.base || !fields.title) return;
    setPublished(null);
    setError("");
    setReview(fields);
  }

  async function publish() {
    if (!review || busy) return;
    setBusy(true);
    setError("");
    try {
      setPublished(await api.request("/github/publisher/draft", {
        method: "POST", body: JSON.stringify({ ...review, approved: true }),
      }));
      setReview(null);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "GitHub could not confirm publication.");
    } finally {
      setBusy(false);
    }
  }

  return <HudPanel title="GitHub draft publisher" subtitle="Review a draft pull request for an existing feature branch">
    {repository === null && <p className="a-muted">Publishing is unavailable for this account. Configure a repository and designated publisher on the server.</p>}
    {repository && <>
      <p className="a-label mb-3">{repository}</p>
      <form className="a-stack tool-form" hidden={!!review} onSubmit={preview}>
        <label>Feature branch<input name="head" className="a-field" placeholder="feature/my-change" maxLength={180} required /></label>
        <label>Base branch<input name="base" className="a-field" defaultValue="main" maxLength={180} required /></label>
        <label>Title<input name="title" className="a-field" maxLength={200} required /></label>
        <label>Description<textarea name="body" className="a-field" rows={4} maxLength={12000} /></label>
        <button className="a-button">Review draft</button>
      </form>
    </>}
    {review && <div className="a-stack tool-form">
      <h3>{review.title}</h3>
      <p className="a-muted">{review.head} → {review.base}</p>
      <p className="detail-answer">{review.body}</p>
      <div className="a-actions">
        <button className="a-button" disabled={busy} onClick={() => setReview(null)}>Back to draft</button>
        <button className="send-button" disabled={busy} onClick={() => void publish()}>Approve and publish draft</button>
      </div>
    </div>}
    {published && <a className="a-text-button" href={published.url} target="_blank" rel="noopener noreferrer">
      View draft pull request #{published.number} ↗
    </a>}
    {error && <p className="a-error" role="alert">{error}</p>}
  </HudPanel>;
}
