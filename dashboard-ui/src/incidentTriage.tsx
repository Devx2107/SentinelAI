import { useState, type FormEvent } from "react";
import { api } from "./api/client";
import { Panel, State } from "./components";
import { useQuery } from "./hooks";

type Triage = { priority: string; category: string; revision: number; updated_at: string | null };

function TriageForm({ id, data, saved }: { id: number; data: Triage; saved: () => void }) {
  const [priority, setPriority] = useState(data.priority);
  const [category, setCategory] = useState(data.category);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api(`/incidents/${id}/triage`, { method: "PATCH",
        body: JSON.stringify({ priority, category, revision: data.revision }) });
      saved();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return <form className="case-filters" onSubmit={submit}>
    <label>Priority<select value={priority} onChange={event => setPriority(event.target.value)}>
      <option value="unassigned">Unassigned</option><option value="low">Low</option><option value="medium">Medium</option>
      <option value="high">High</option><option value="critical">Critical</option>
    </select></label>
    <label>Category<input maxLength={64} value={category} onChange={event => setCategory(event.target.value)} /></label>
    <button disabled={busy || (priority === data.priority && category === data.category)}>Save classification</button>
    {error && <p className="inline-error" role="alert">{error}</p>}
  </form>;
}

export function IncidentTriage({ incidentId }: { incidentId: number }) {
  const query = useQuery<Triage>(`/incidents/${incidentId}/triage`);
  return <Panel title="Case classification" aside={<button type="button" onClick={query.reload}>Refresh</button>}>
    <p className="muted">Priority and category are shared and saved separately from case notes.</p>
    <State loading={!query.data && query.loading} error={query.error} hasData={!!query.data} retry={query.reload}>
      {query.data && <TriageForm key={query.data.revision} id={incidentId} data={query.data} saved={query.reload} />}
    </State>
  </Panel>;
}
