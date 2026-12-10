import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api } from "./api/client";
import { Panel, State } from "./components";
import { useQuery } from "./hooks";

export type Playbook = { id: number; name: string; description: string; steps: string[]; archived: boolean; revision: number; updated_at: string };

function PlaybookForm({ item, close }: { item: Playbook | null; close: (saved: boolean) => void }) {
  const [name, setName] = useState(item?.name ?? "");
  const [description, setDescription] = useState(item?.description ?? "");
  const [steps, setSteps] = useState(item?.steps.join("\n") ?? "");
  const [archived, setArchived] = useState(item?.archived ?? false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const dirty = name !== (item?.name ?? "") || description !== (item?.description ?? "")
    || steps !== (item?.steps.join("\n") ?? "") || archived !== (item?.archived ?? false);
  async function save(event: FormEvent) {
    event.preventDefault();
    const lines = steps.split("\n").map(line => line.trim()).filter(Boolean);
    if (!lines.length || lines.length > 20 || lines.some(line => line.length > 500)) {
      setError("Enter 1 to 20 steps, each up to 500 characters.");
      return;
    }
    setBusy(true); setError("");
    try {
      await api(item ? `/playbooks/${item.id}` : "/playbooks", {
        method: item ? "PATCH" : "POST",
        body: JSON.stringify({ name, description, steps: lines, archived, ...(item ? { revision: item.revision } : {}) }),
      });
      close(true);
    } catch (err) { setError((err as Error).message); setBusy(false); }
  }
  return <Panel title={item ? "Edit playbook" : "New playbook"}>
    <form className="case-form" onSubmit={save}>
      <label>Name<input required maxLength={80} value={name} onChange={event => setName(event.target.value)} /></label>
      <label>Description<textarea maxLength={500} value={description} onChange={event => setDescription(event.target.value)} /></label>
      <label>Task steps, one per line<textarea required rows={8} value={steps} onChange={event => setSteps(event.target.value)} /></label>
      <label><input type="checkbox" checked={archived} onChange={event => setArchived(event.target.checked)} /> Archived</label>
      {error && <p className="inline-error" role="alert">{error}</p>}
      <div className="review-actions"><button className="primary" disabled={busy || !name.trim()}>Save playbook</button>
        <button type="button" disabled={busy} onClick={() => { if (!dirty || window.confirm("Discard unsaved playbook changes?")) close(false); }}>Cancel</button></div>
    </form>
  </Panel>;
}

export function PlaybooksPage() {
  const query = useQuery<{ items: Playbook[] }>("/playbooks");
  const [editing, setEditing] = useState<Playbook | null | undefined>(undefined);
  const [archived, setArchived] = useState(false);
  const [notice, setNotice] = useState("");
  if (editing !== undefined) return <PlaybookForm item={editing} close={saved => {
    setEditing(undefined); setNotice(saved ? "Playbook saved." : ""); query.reload();
  }} />;
  const items = query.data?.items.filter(item => item.archived === archived) ?? [];
  return <>
    <div className="review-heading"><div><h1>Response playbooks</h1><p>Define reusable follow-up steps for incident cases.</p></div>
      <div className="review-actions"><button onClick={query.reload}>Refresh</button>
        <button className="primary" disabled={(query.data?.items.length ?? 0) >= 50} onClick={() => setEditing(null)}>New playbook</button></div></div>
    <p className="muted">Playbooks are shared. Applying one adds tasks to a case.</p>
    {query.data && <p>{query.data.items.length}/50 playbooks</p>}
    {notice && <p role="status">{notice}</p>}
    <div className="review-tabs"><button aria-pressed={!archived} onClick={() => setArchived(false)}>Active</button>
      <button aria-pressed={archived} onClick={() => setArchived(true)}>Archived</button></div>
    <State loading={!query.data && query.loading} error={query.error} hasData={!!query.data} retry={query.reload}>
      {query.data && !items.length && <p>No playbooks in this view.</p>}
      {items.map(item => <Panel title={item.name} key={item.id} aside={<button onClick={() => setEditing(item)}>Edit</button>}>
        {item.description && <p>{item.description}</p>}<ol>{item.steps.map((step, index) => <li key={index}>{step}</li>)}</ol>
      </Panel>)}
    </State>
    <Link to="/incidents">Open incidents</Link>
  </>;
}
