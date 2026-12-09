import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api } from "./api/client";
import { absolute } from "./api/helpers";
import type { EventRecord } from "./api/types";
import { Panel, State } from "./components";
import { useQuery } from "./hooks";

type Incident = { id: number; title: string; state: "open" | "closed"; note: string; revision: number; updated_at: string; events: EventRecord[] };

function IncidentForm({ incident, saved }: { incident?: Incident; saved: () => void }) {
  const [title, setTitle] = useState(incident?.title ?? "");
  const [state, setState] = useState<Incident["state"]>(incident?.state ?? "open");
  const [note, setNote] = useState(incident?.note ?? "");
  const [ids, setIds] = useState(incident?.events.map((event) => event.id).join(", ") ?? "");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = async (event: FormEvent) => {
    event.preventDefault();
    const parts = ids.trim() ? ids.split(",").map((value) => value.trim()) : [];
    if (parts.some((value) => !/^[1-9]\d*$/.test(value) || !Number.isSafeInteger(Number(value)))) {
      setError("Enter event IDs as positive numbers separated by commas.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      await api(incident ? `/incidents/${incident.id}` : "/incidents", {
        method: incident ? "PATCH" : "POST",
        body: JSON.stringify({ title, state, note, event_ids: parts.map(Number), ...(incident ? { revision: incident.revision } : {}) }),
      });
      if (!incident) { setTitle(""); setNote(""); setIds(""); setState("open"); }
      saved();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return <form onSubmit={submit}>
    <label>Title<input required maxLength={120} value={title} onChange={(event) => setTitle(event.target.value)} /></label>
    <label>Status<select value={state} onChange={(event) => setState(event.target.value as Incident["state"])}><option value="open">Open</option><option value="closed">Closed</option></select></label>
    <label>Event IDs <span className="muted">(comma separated, up to 100)</span><input value={ids} onChange={(event) => setIds(event.target.value)} /></label>
    <label>Investigation notes<textarea maxLength={4000} rows={4} value={note} onChange={(event) => setNote(event.target.value)} /></label>
    {error && <p className="inline-error" role="alert">{error}</p>}
    <button className="primary" disabled={busy}>{busy ? "Saving…" : incident ? "Save incident" : "Create incident"}</button>
  </form>;
}

export function IncidentsPage() {
  const query = useQuery<{ incidents: Incident[] }>("/incidents");
  const [notice, setNotice] = useState("");
  const saved = () => { setNotice("Incident saved."); query.reload(); };
  return <>
    <div className="review-heading"><div><h1>Incidents</h1><p>Group related recorded events and track an investigation.</p></div><button onClick={query.reload}>Refresh</button></div>
    <p className="muted">Cases are shared on this hub. Save or copy drafts before refreshing. Find event IDs on the Review page. The newest 200 cases are shown.</p>
    <Panel title="New incident"><IncidentForm saved={saved} /></Panel>
    {notice && <p role="status">{notice}</p>}
    <Panel title="Incident cases">
      <State loading={!query.data && query.loading} error={query.error} hasData={!!query.data} retry={query.reload}>
        {query.data?.incidents.length === 0 && <p className="state">No incidents yet.</p>}
        {query.data?.incidents.map((incident) => <details className="review-card" key={`${incident.id}:${incident.revision}`}>
          <summary><strong>{incident.title}</strong> · {incident.state} · {incident.events.length} events</summary>
          <p className="muted">Updated {absolute(incident.updated_at)}</p>
          {incident.events.map((event) => <p key={event.id}>#{event.id} · {absolute(event.timestamp)} · {event.node_id} · {event.sensor} · {event.message}</p>)}
          <Link to="/events">View event timeline</Link>
          <IncidentForm incident={incident} saved={saved} />
        </details>)}
      </State>
    </Panel>
  </>;
}

