import { useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "./api/client";
import { absolute, title as readable } from "./api/helpers";
import type { EventRecord, EventsPage } from "./api/types";
import { Panel, Pill, State } from "./components";
import { useQuery } from "./hooks";
import { IncidentTasks } from "./incidentTasks";
import { IncidentTriage } from "./incidentTriage";
import { IncidentActivity } from "./incidentActivity";
import "./incidents.css";

type Incident = { id: number; title: string; state: "open" | "closed"; note: string; revision: number; updated_at: string; events: EventRecord[]; priority?: string; category?: string };

function EventDetails({ event }: { event: EventRecord }) {
  return <div className="case-event-text">
    <strong>{event.message || readable(event.status)}</strong>
    <small>#{event.id} · {event.node_id} · {readable(event.sensor)} · {absolute(event.timestamp)}</small>
  </div>;
}

function EventPicker({ selected, add }: { selected: EventRecord[]; add: (event: EventRecord) => void }) {
  const [message, setMessage] = useState("");
  const [device, setDevice] = useState("");
  const [severity, setSeverity] = useState("");
  const [filters, setFilters] = useState("");
  const [cursors, setCursors] = useState<number[]>([]);
  const cursor = cursors.at(-1);
  const query = useQuery<EventsPage>(`/events?limit=10&${filters}${cursor ? "&cursor=" + cursor : ""}`);
  function search(event: FormEvent) {
    event.preventDefault();
    setFilters(new URLSearchParams({ q: message.trim(), node_id: device.trim(), severity }).toString());
    setCursors([]);
  }
  return <section aria-label="Find recorded events" className="case-picker">
    <h3>Find recorded events</h3>
    <form className="case-filters" onSubmit={search}>
      <label>Message contains<input maxLength={500} value={message} onChange={e => setMessage(e.target.value)} /></label>
      <label>Device ID<input value={device} onChange={e => setDevice(e.target.value)} /></label>
      <label>Severity<select value={severity} onChange={e => setSeverity(e.target.value)}>
        <option value="">Any</option><option value="info">Info</option><option value="warning">Warning</option><option value="critical">Critical</option>
      </select></label>
      <button>Search events</button>
    </form>
    <State loading={query.loading} error={query.error} hasData={!!query.data} retry={query.reload}>
      {query.data && <><p>{query.data.total_matching} matching events</p>
        {query.data.events.map(event => {
          const linked = selected.some(item => item.id === event.id);
          return <div className="case-event" key={event.id}><EventDetails event={event} /><Pill value={event.severity} />
            <button type="button" aria-label={`${linked ? "Linked" : "Link"} event ${event.id}`} disabled={linked || selected.length >= 100} onClick={() => add(event)}>{linked ? "Linked" : "Link"}</button>
          </div>;
        })}
        <div className="review-pagination">
          <button disabled={!cursor || query.loading} onClick={() => setCursors(previous => previous.slice(0, -1))}>Previous events</button>
          <button disabled={!query.data.next_cursor || query.loading} onClick={() => setCursors([...cursors, query.data!.next_cursor!])}>Next events</button>
        </div></>}
    </State>
  </section>;
}

type HistoryEntry = { revision: number; title: string; state: string; note: string; event_ids: number[]; updated_at: string };

function RelatedEvents({ incidentId, selected, add }: { incidentId: number; selected: EventRecord[]; add: (event: EventRecord) => void }) {
  const [minutes, setMinutes] = useState("15");
  const [cursors, setCursors] = useState<number[]>([]);
  const cursor = cursors.at(-1);
  const query = useQuery<{ items: EventRecord[]; anchors: number; next_cursor: number | null }>(
    `/incidents/${incidentId}/related-events?minutes=${minutes}${cursor ? "&cursor=" + cursor : ""}`,
  );
  return <section aria-label="Related activity" className="case-picker">
    <h3>Related activity</h3>
    <p className="muted">Events from the same devices near saved case events. Save changes to update the reference events.</p>
    <label>Time window <select value={minutes} onChange={event => { setMinutes(event.target.value); setCursors([]); }}>
      <option value="5">5 minutes</option><option value="15">15 minutes</option><option value="60">1 hour</option><option value="1440">24 hours</option>
    </select></label>
    <State loading={!query.data && query.loading} error={query.error} hasData={!!query.data} retry={query.reload}>
      {query.data && <>
        {!query.data.anchors && <p>Save a case with a timestamped event to find related activity.</p>}
        {query.data.anchors > 0 && !query.data.items.length && <p>No related events found in this window.</p>}
        {query.data.items.map(event => {
          const linked = selected.some(item => item.id === event.id);
          return <div className="case-event" key={event.id}><EventDetails event={event} /><Pill value={event.severity} />
            <button type="button" aria-label={`${linked ? "Linked" : "Link"} related event ${event.id}`}
              disabled={linked || selected.length >= 100 || query.loading} onClick={() => add(event)}>{linked ? "Linked" : "Link"}</button>
          </div>;
        })}
        <div className="review-pagination">
          <button disabled={!cursor || query.loading} onClick={() => setCursors(previous => previous.slice(0, -1))}>Previous related events</button>
          <button disabled={!query.data.next_cursor || query.loading} onClick={() => setCursors(previous => [...previous, query.data!.next_cursor!])}>Next related events</button>
        </div>
      </>}
    </State>
  </section>;
}

function CaseHistory({ id }: { id: number }) {
  const [cursors, setCursors] = useState<number[]>([]);
  const cursor = cursors.at(-1);
  const query = useQuery<{ items: HistoryEntry[]; next_cursor: number | null }>(
    `/incidents/${id}/history${cursor ? "?cursor=" + cursor : ""}`,
  );
  return <Panel title="Case history">
    <p className="muted">History begins when this feature is installed. Earlier edits cannot be reconstructed.</p>
    <State loading={query.loading} error={query.error} hasData={!!query.data} retry={query.reload}>
      {query.data?.items.length === 0 && <p>No recorded updates yet.</p>}
      {query.data?.items.map(entry => <details className="review-card" key={entry.revision}>
        <summary>Revision {entry.revision} · {readable(entry.state)} · {absolute(entry.updated_at)}</summary>
        <p><strong>{entry.title}</strong></p>
        <p style={{ whiteSpace: "pre-wrap" }}>{entry.note || "No notes"}</p>
        <p>Event IDs: {entry.event_ids.length ? entry.event_ids.join(", ") : "None"}</p>
      </details>)}
      <div className="review-pagination">
        <button disabled={!cursor || query.loading} onClick={() => setCursors(previous => previous.slice(0, -1))}>Newer updates</button>
        <button disabled={!query.data?.next_cursor || query.loading} onClick={() => setCursors(previous => [...previous, query.data!.next_cursor!])}>Older updates</button>
      </div>
    </State>
  </Panel>;
}

function CaseEditor({ incident, close }: { incident: Incident | null; close: (saved: boolean) => void }) {
  const [title, setTitle] = useState(incident?.title ?? "");
  const [state, setState] = useState(incident?.state ?? "open");
  const [note, setNote] = useState(incident?.note ?? "");
  const [events, setEvents] = useState(incident?.events ?? []);
  const [picker, setPicker] = useState(false);
  const [related, setRelated] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [showHistory, setShowHistory] = useState(false);
  const [showActivity, setShowActivity] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState("");
  const dirty = title !== (incident?.title ?? "") || note !== (incident?.note ?? "") || state !== (incident?.state ?? "open")
    || events.map(e => e.id).join() !== (incident?.events ?? []).map(e => e.id).join();
  async function save(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api(incident ? `/incidents/${incident.id}` : "/incidents", {
        method: incident ? "PATCH" : "POST",
        body: JSON.stringify({ title, state, note, event_ids: events.map(event => event.id), ...(incident ? { revision: incident.revision } : {}) }),
      });
      close(true);
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  }
  async function exportReport() {
    if (!incident) return;
    setExporting(true);
    setExportError("");
    try {
      const report = await api<unknown>(`/incidents/${incident.id}/report`);
      const url = URL.createObjectURL(new Blob([JSON.stringify(report, null, 2)], { type: "application/json" }));
      const link = document.createElement("a");
      link.href = url;
      link.download = `sentinel-incident-${incident.id}.json`;
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (err) {
      setExportError((err as Error).message);
    } finally {
      setExporting(false);
    }
  }
  return <>
    <button disabled={busy} onClick={() => { if (!dirty || window.confirm("Discard unsaved case changes?")) close(false); }}>Back to cases</button>
    <h1>{incident ? incident.title : "New incident"}</h1>
    <fieldset className="case-workspace" disabled={busy}>
      <Panel title="Case details"><form className="case-form" onSubmit={save}>
        <label>Title<input required maxLength={120} value={title} onChange={e => setTitle(e.target.value)} /></label>
        <label>Status<select value={state} onChange={e => setState(e.target.value as Incident["state"])}>
          <option value="open">Open</option><option value="closed">Closed</option>
        </select></label>
        <label>Investigation notes<textarea rows={7} maxLength={4000} value={note} onChange={e => setNote(e.target.value)} /></label>
        {error && <p className="inline-error" role="alert">{error}</p>}
        <button className="primary" disabled={!dirty || !title.trim()}>{busy ? "Saving…" : "Save case"}</button>
      </form></Panel>
      <Panel title={`Linked events (${events.length}/100)`}>
        {events.length === 0 && <p>No events linked yet.</p>}
        {events.map(event => <div className="case-event" key={event.id}><EventDetails event={event} />
          <button aria-label={`Remove event ${event.id}`} onClick={() => setEvents(events.filter(item => item.id !== event.id))}>Remove</button></div>)}
        <button aria-expanded={picker} onClick={() => setPicker(!picker)}>{picker ? "Hide event search" : "Find events"}</button>
        {picker && <EventPicker selected={events} add={event => setEvents(previous =>
          previous.length >= 100 || previous.some(item => item.id === event.id) ? previous : [...previous, event])} />}
        {incident && <><button type="button" aria-expanded={related} onClick={() => setRelated(!related)}>
          {related ? "Hide related activity" : "Explore related activity"}
        </button>{related && <RelatedEvents incidentId={incident.id} selected={events} add={event => setEvents(previous =>
          previous.length >= 100 || previous.some(item => item.id === event.id) ? previous : [...previous, event])} />}</>}
      </Panel>
    </fieldset>
    {incident && <IncidentTriage incidentId={incident.id} />}
    {incident && <IncidentTasks incidentId={incident.id} />}
    {incident && <><button type="button" aria-expanded={showActivity} onClick={() => setShowActivity(!showActivity)}>
      {showActivity ? "Hide activity" : "View activity"}
    </button>{showActivity && <IncidentActivity incidentId={incident.id} />}</>}
    {incident && <><button disabled={exporting} onClick={exportReport}>{exporting ? "Preparing report…" : "Download saved case report"}</button>
    {dirty && <p className="muted">The report contains the saved case. Save your changes to include them.</p>}
    {exportError && <p className="inline-error" role="alert">{exportError}</p>}
    <button aria-expanded={showHistory} onClick={() => setShowHistory(!showHistory)}>
      {showHistory ? "Hide case history" : "View case history"}
    </button>{showHistory && <CaseHistory id={incident.id} />}</>}
  </>;
}

function LinkedCase({ id, close }: { id: string; close: (saved: boolean) => void }) {
  const query = useQuery<Incident>(`/incidents/${id}`);
  return <>{!query.data && <Link to="/incidents">Back to cases</Link>}<State loading={!query.data && query.loading} error={query.error} hasData={!!query.data} retry={query.reload}>
    {query.data && <CaseEditor incident={query.data} close={close} />}
  </State></>;
}

export function IncidentsPage() {
  const [urlParams, setUrlParams] = useSearchParams();
  const [editor, setEditor] = useState<Incident | null | undefined>(undefined);
  const [needle, setNeedle] = useState("");
  const [status, setStatus] = useState("");
  const [priority, setPriority] = useState("");
  const [category, setCategory] = useState("");
  const [filters, setFilters] = useState("");
  const [cursors, setCursors] = useState<number[]>([]);
  const cursor = cursors.at(-1);
  const query = useQuery<{ incidents: Incident[]; total_matching: number; next_cursor: number | null }>(
    `/incidents?limit=20&${filters}${cursor ? "&cursor=" + cursor : ""}`,
  );
  const [notice, setNotice] = useState("");
  const linked = urlParams.get("incident");
  if (linked) {
    if (!/^[1-9]\d*$/.test(linked) || !Number.isSafeInteger(Number(linked))) {
      return <><p role="alert">Invalid incident ID.</p><Link to="/incidents">Back to cases</Link></>;
    }
    return <LinkedCase id={linked} close={saved => {
      setUrlParams({}); setNotice(saved ? "Incident saved." : ""); query.reload();
    }} />;
  }
  if (editor !== undefined) return <CaseEditor incident={editor} close={saved => {
    setEditor(undefined); setNotice(saved ? "Incident saved." : ""); query.reload();
  }} />;
  const cases = query.data?.incidents ?? [];
  return <>
    <div className="review-heading"><div><h1>Incidents</h1><p>Search and investigate cases on this hub.</p></div>
      <div className="review-actions"><button onClick={query.reload}>Refresh</button><button className="primary" onClick={() => setEditor(null)}>New incident</button></div></div>
    {notice && <p role="status">{notice}</p>}
    <Panel title="Case directory">
      <form className="case-filters" onSubmit={event => {
        event.preventDefault();
        setCursors([]);
        setFilters(new URLSearchParams({ q: needle.trim(), state: status, priority, category: category.trim() }).toString());
      }}><label>Search case titles<input maxLength={120} value={needle} onChange={e => setNeedle(e.target.value)} /></label>
        <label>Case status<select value={status} onChange={e => setStatus(e.target.value)}><option value="">All cases</option><option value="open">Open</option><option value="closed">Closed</option></select></label>
        <label>Priority filter<select value={priority} onChange={e => setPriority(e.target.value)}>
          <option value="">All priorities</option><option value="unassigned">Unassigned</option><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option><option value="critical">Critical</option>
        </select></label>
        <label>Category filter<input maxLength={64} value={category} onChange={e => setCategory(e.target.value)} /></label>
        <button>Search cases</button>
      </form>
      <State loading={query.loading} error={query.error} hasData={!!query.data} retry={query.reload}>
        {query.data && <p>{query.data.total_matching} matching cases</p>}
        {query.data && !cases.length && <p>No matching cases.</p>}
        {cases.map(item => <button key={item.id} className="case-row" onClick={() => setEditor(item)}>
          <strong>{item.title}</strong><span>{readable(item.state)} · {readable(item.priority || "unassigned")} · {item.events.length} events{item.category ? ` · ${item.category}` : ""}</span><small>Updated {absolute(item.updated_at)}</small>
        </button>)}
        <div className="review-pagination">
          <button disabled={!cursor || query.loading} onClick={() => setCursors(previous => previous.slice(0, -1))}>Previous cases</button>
          <button disabled={!query.data?.next_cursor || query.loading} onClick={() => setCursors(previous => [...previous, query.data!.next_cursor!])}>Next cases</button>
        </div>
      </State>
    </Panel>
  </>;
}
