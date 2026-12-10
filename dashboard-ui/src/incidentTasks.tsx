import { useState, type FormEvent } from "react";
import { api } from "./api/client";
import { Panel, State } from "./components";
import { useQuery } from "./hooks";

type Task = { id: number; description: string; completed: number; revision: number };

export function IncidentTasks({ incidentId }: { incidentId: number }) {
  const query = useQuery<{ tasks: Task[] }>(`/incidents/${incidentId}/tasks`);
  const [description, setDescription] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function add(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api(`/incidents/${incidentId}/tasks`, { method: "POST", body: JSON.stringify({ description }) });
      setDescription("");
      query.reload();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function toggle(task: Task) {
    setBusy(true);
    setError("");
    try {
      await api(`/incidents/${incidentId}/tasks/${task.id}`, {
        method: "PATCH", body: JSON.stringify({ completed: !task.completed, revision: task.revision }),
      });
      query.reload();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return <Panel title="Follow-up tasks" aside={<button type="button" disabled={busy} onClick={query.reload}>Refresh tasks</button>}>
    <p className="muted">Tasks are shared and saved separately from case notes.</p>
    <State loading={!query.data && query.loading} error={query.error} hasData={!!query.data} retry={query.reload}>
      {query.data && <>
        <p>{query.data.tasks.filter(task => !task.completed).length} open · {query.data.tasks.length} total</p>
        {!query.data.tasks.length && <p>No follow-up tasks yet.</p>}
        {query.data.tasks.map(task => <label className="case-event" key={task.id}>
          <input type="checkbox" checked={!!task.completed} disabled={busy || query.loading}
            onChange={() => toggle(task)} />
          <span>{task.description}</span>
        </label>)}
        <form className="case-filters" onSubmit={add}>
          <label>New task<input required maxLength={500} value={description} onChange={event => setDescription(event.target.value)} /></label>
          <button disabled={busy || query.loading || !description.trim() || query.data.tasks.length >= 100}>Add task</button>
        </form>
        {query.data.tasks.length >= 100 && <p className="muted">This case has reached its limit of 100 tasks.</p>}
      </>}
    </State>
    {error && <p className="inline-error" role="alert">{error}</p>}
  </Panel>;
}
