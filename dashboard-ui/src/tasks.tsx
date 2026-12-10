import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api } from "./api/client";
import { absolute, title } from "./api/helpers";
import { Panel, State } from "./components";
import { useQuery } from "./hooks";

type Task = { id: number; incident_id: number; incident_title: string; incident_state: string;
  description: string; completed: number; revision: number; created_at: string; due_at: string | null };
type Queue = { items: Task[]; counts: { open: number; completed: number }; next_cursor: number | null };

export function TasksPage() {
  const [status, setStatus] = useState("open");
  const [caseState, setCaseState] = useState("");
  const [search, setSearch] = useState("");
  const [applied, setApplied] = useState("");
  const [cursors, setCursors] = useState<number[]>([]);
  const [busy, setBusy] = useState<number | null>(null);
  const [error, setError] = useState("");
  const cursor = cursors.at(-1);
  const query = useQuery<Queue>(`/tasks?status=${status}&${applied}${cursor ? "&cursor=" + cursor : ""}`);
  function filter(event: FormEvent) {
    event.preventDefault();
    setCursors([]);
    setError("");
    setApplied(new URLSearchParams({ q: search.trim(), case_state: caseState }).toString());
  }
  async function toggle(task: Task) {
    setBusy(task.id);
    setError("");
    try {
      await api(`/incidents/${task.incident_id}/tasks/${task.id}`, {
        method: "PATCH", body: JSON.stringify({ completed: !task.completed, revision: task.revision }),
      });
      query.reload();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(null);
    }
  }
  return <>
    <div className="review-heading"><div><h1>Follow-up queue</h1><p>Track actions across incident cases.</p></div>
      <button onClick={query.reload} disabled={busy !== null}>Refresh</button></div>
    <form className="case-filters" onSubmit={filter}>
      <label>Search task or case<input maxLength={120} value={search} onChange={event => setSearch(event.target.value)} /></label>
      <label>Case status<select value={caseState} onChange={event => setCaseState(event.target.value)}>
        <option value="">All cases</option><option value="open">Open cases</option><option value="closed">Closed cases</option>
      </select></label>
      <button>Apply filters</button>
    </form>
    <div className="review-tabs" aria-label="Task status">
      {(["open", "overdue", "completed", "all"] as const).map(value => <button key={value} aria-pressed={status === value}
        onClick={() => { setStatus(value); setCursors([]); setError(""); }}>
        {title(value)} {(value === "open" || value === "completed") && query.data ? `(${query.data.counts[value]})` : ""}
      </button>)}
    </div>
    {error && <p className="inline-error" role="alert">{error}</p>}
    <Panel title="Tasks">
      <State loading={!query.data && query.loading} error={query.error} hasData={!!query.data} retry={query.reload}>
        {query.data?.items.length === 0 && <p>No matching tasks.</p>}
        {query.data?.items.map(task => <div className="case-event" key={task.id}>
          <label className="case-event-text">
            <span><input type="checkbox" checked={!!task.completed} disabled={busy !== null || query.loading}
              onChange={() => toggle(task)} /> {task.description}</span>
            <small>{title(task.incident_state)} case · Created {absolute(task.created_at)}{task.due_at ? ` · Due ${absolute(task.due_at)}` : ""}</small>
          </label>
          <Link to={`/incidents?incident=${task.incident_id}`}>{task.incident_title}</Link>
        </div>)}
        <div className="review-pagination">
          <button disabled={!cursor || query.loading || busy !== null} onClick={() => setCursors(previous => previous.slice(0, -1))}>Previous tasks</button>
          <button disabled={!query.data?.next_cursor || query.loading || busy !== null} onClick={() => setCursors(previous => [...previous, query.data!.next_cursor!])}>Next tasks</button>
        </div>
      </State>
    </Panel>
  </>;
}
