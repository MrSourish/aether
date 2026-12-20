import { FormEvent, useEffect, useState } from "react";
import { api } from "../api/client";
import { HudPanel } from "../components/HudPanel";

const fields = [
  ["problem_statement", "Problem"],
  ["purpose", "Purpose"],
  ["expected_benefits", "Expected result"],
  ["implementation_plan", "Implementation plan"],
  ["test_plan", "Test plan"],
  ["risk_assessment", "Risks"],
  ["rollback_plan", "Rollback plan"],
] as const;

type Proposal = {
  id: string; feature_name: string; status: string;
} & Record<(typeof fields)[number][0], string>;

export function DevelopmentReview() {
  const [proposals, setProposals] = useState<Proposal[]>([]);
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState("");

  async function download(id: string) {
    setBusy(true);
    setStatus("");
    try {
      const result = await api.request<{ base64: string }>(`/development/proposals/${id}/scaffold`);
      const link = document.createElement("a");
      link.href = "data:application/zip;base64," + result.base64;
      link.download = "aether-scaffold.zip";
      link.click();
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Could not download the scaffold.");
    } finally { setBusy(false); }
  }

  useEffect(() => {
    api.listProposals().then(setProposals).catch((error: Error) => setStatus(error.message));
  }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = Object.fromEntries([...new FormData(form)].map(([key, value]) => [key, String(value).trim()]));
    if (Object.values(data).some((value) => !value)) return;
    setBusy(true);
    setStatus("");
    try {
      const proposal = await api.request<Proposal>("/development/proposals", {
        method: "POST", body: JSON.stringify(data),
      });
      setProposals((rows) => [proposal, ...rows]);
      form.reset();
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Could not save the proposal.");
    } finally {
      setBusy(false);
    }
  }

  async function act(id: string, action: "approve" | "reject" | "execute") {
    setBusy(true);
    setStatus("");
    try {
      if (action === "execute") {
        const result = await api.request<{ status: string; test_results: { passed: boolean } }>(
          `/development/proposals/${id}/execute`, { method: "POST" }, 25000,
        );
        setProposals((rows) => rows.map((row) => row.id === id ? { ...row, status: result.status } : row));
        setStatus(result.test_results.passed ? "Standalone scaffold smoke test passed." : "Standalone scaffold smoke test failed.");
      } else {
        const result = await api.request<Proposal>(`/development/proposals/${id}/${action}`, {
          method: "POST", body: JSON.stringify({}),
        });
        setProposals((rows) => rows.map((row) => row.id === id ? result : row));
      }
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Could not update the proposal.");
    } finally {
      setBusy(false);
    }
  }

  return <HudPanel title="Development review" subtitle="Review proposals before running an isolated scaffold smoke test">
    <div className="a-stack">
      <details className="tool-form">
        <summary>New proposal</summary>
        <form onSubmit={submit} className="a-stack mt-3">
          <label>Feature name<input className="a-field" name="feature_name" maxLength={255} required /></label>
          {fields.map(([key, label]) => <label key={key}>{label}
            <textarea className="a-field" name={key} rows={2} maxLength={6000} required />
          </label>)}
          <button className="a-button" disabled={busy}>Submit for review</button>
        </form>
      </details>
      {status && <p className="a-muted" role="status">{status}</p>}
      {proposals.map((proposal) => <details className="tool-result" key={proposal.id}>
        <summary>{proposal.feature_name} <small className="a-muted">{proposal.status.replaceAll("_", " ")}</small></summary>
        <dl className="a-stack mt-3">
          {fields.map(([key, label]) => <div key={key}>
            <dt className="a-label">{label}</dt><dd className="detail-answer">{proposal[key]}</dd>
          </div>)}
        </dl>
        <div className="a-actions">
          {["proposed", "awaiting_approval"].includes(proposal.status) && <>
            <button className="a-button" disabled={busy} onClick={() => void act(proposal.id, "approve")}>Approve proposal</button>
            <button className="a-button" disabled={busy} onClick={() => void act(proposal.id, "reject")}>Reject proposal</button>
          </>}
          {proposal.status === "approved" && <button className="a-button" disabled={busy}
            onClick={() => void act(proposal.id, "execute")}>Run scaffold smoke test</button>}
          {proposal.status === "ready_for_review" && <button className="a-button" disabled={busy}
            onClick={() => void download(proposal.id)}>Download tested scaffold</button>}
        </div>
      </details>)}
    </div>
  </HudPanel>;
}
