import { useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "./api/client";
import { State } from "./components";
import { useQuery } from "./hooks";
import type { Playbook } from "./playbooks";

type Pending = { playbook: number; revision: number; request: string };

export function PlaybookApply({ incidentId, saved }: { incidentId: number; saved: () => void }) {
  const query = useQuery<{ items: Playbook[] }>("/playbooks");
  const [selected, setSelected] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const pending = useRef<Pending | null>(null);
  const storageKey = `sentinel-playbook-application-${incidentId}`;
  const active = query.data?.items.filter(item => !item.archived) ?? [];
  const item = active.find(book => String(book.id) === selected);
  function requestId(book: Playbook) {
    let previous = pending.current;
    try { previous = previous ?? JSON.parse(sessionStorage.getItem(storageKey) || "null"); } catch { /* storage is optional */ }
    if (previous && (previous.playbook !== book.id || previous.revision !== book.revision)) {
      throw new Error("A previous application has an uncertain result. Retry that playbook or clear its retry token after checking the task list.");
    }
    if (!previous) {
      const bytes = crypto.getRandomValues(new Uint8Array(16));
      previous = { playbook: book.id, revision: book.revision,
        request: Array.from(bytes, value => value.toString(16).padStart(2, "0")).join("") };
    }
    pending.current = previous;
    try { sessionStorage.setItem(storageKey, JSON.stringify(previous)); } catch { /* keep the token in memory */ }
    return previous.request;
  }
  function clearPending() {
    if (!window.confirm("Clear the retry token? Check the task list first, because the earlier request may have added tasks.")) return;
    pending.current = null;
    try { sessionStorage.removeItem(storageKey); } catch { /* storage is optional */ }
    setError("");
  }
  async function apply() {
    if (!item) return;
    setBusy(true); setError("");
    try {
      await api(`/incidents/${incidentId}/playbook-applications`, {
        method: "POST", body: JSON.stringify({ playbook_id: item.id, revision: item.revision, request_id: requestId(item) }),
      });
      pending.current = null;
      try { sessionStorage.removeItem(storageKey); } catch { /* storage is optional */ }
      saved();
    } catch (err) { setError((err as Error).message); setBusy(false); }
  }
  return <section aria-label="Apply playbook">
    <h3>Apply a playbook</h3>
    <p>Selected steps will be added as follow-up tasks.</p>
    <State loading={!query.data && query.loading} error={query.error} hasData={!!query.data} retry={query.reload}>
      {!active.length && <p>No active playbooks. <Link to="/playbooks" target="_blank" rel="noopener noreferrer">Manage playbooks</Link></p>}
      {active.length > 0 && <><label>Playbook<select value={selected} disabled={busy} onChange={event => setSelected(event.target.value)}>
        <option value="">Choose a playbook</option>{active.map(book => <option key={book.id} value={book.id}>{book.name}</option>)}
      </select></label>
      {item && <><p>{item.description}</p><ol>{item.steps.map((step, index) => <li key={index}>{step}</li>)}</ol>
        <button type="button" disabled={busy} onClick={apply}>{busy ? "Adding tasks…" : "Add playbook tasks"}</button></>}
      <p><Link to="/playbooks" target="_blank" rel="noopener noreferrer">Manage playbooks</Link></p></>}
      {error && <><p className="inline-error" role="alert">{error}</p>
        <button type="button" onClick={clearPending}>Clear retry token</button></>}
    </State>
  </section>;
}
