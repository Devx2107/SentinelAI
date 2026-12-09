import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api } from "./api/client";
import { absolute, title } from "./api/helpers";
import type { EventRecord } from "./api/types";
import { Panel, Pill, State } from "./components";
import { useQuery } from "./hooks";

type Review = { state: "open" | "resolved"; note: string; revision: number; updated_at: string | null };
type Item = { event: EventRecord; review: Review };
type Queue = { items: Item[]; counts: { open: number; resolved: number }; next_cursor: number | null };
type Filters = { node_id: string; sensor: string; severity: string; since: string; until: string };
const emptyFilters = (): Filters => ({ node_id: "", sensor: "", severity: "", since: "", until: "" });

function ReviewCard({ item, saved }: { item: Item; saved: () => void }) {
  const { event, review } = item;
  const [state, setState] = useState(review.state);
  const [note, setNote] = useState(review.note);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api<Review>(`/reviews/${event.id}`, {
        method: "PATCH",
        body: JSON.stringify({ state, note, revision: review.revision }),
      });
      saved();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <details className="review-card">
      <summary className="review-card-heading">
        <div><h3>{title(event.status)}</h3><p>{title(event.sensor)} · {event.node_id} · {absolute(event.timestamp)}</p></div>
        <Pill value={event.severity} />
      </summary>
      <p>{event.message}</p>
      <form onSubmit={submit}>
        <label>Review status
          <select value={state} onChange={(e) => setState(e.target.value as Review["state"])}>
            <option value="open">Open</option><option value="resolved">Resolved</option>
          </select>
        </label>
        <label>Investigation note <span className="muted">(optional, up to 1,000 characters)</span>
          <textarea rows={3} maxLength={1000} value={note} onChange={(e) => setNote(e.target.value)} />
        </label>
        {error && <p className="inline-error" role="alert">{error}</p>}
        <div className="review-actions">
          <button className="primary" disabled={busy || (state === review.state && note === review.note)}>{busy ? "Saving…" : "Save review"}</button>
          <Link to={`/events?node_id=${encodeURIComponent(event.node_id)}&sensor=${encodeURIComponent(event.sensor)}`}>Related activity</Link>
        </div>
        <small className="muted">{review.updated_at ? `Last updated ${absolute(review.updated_at)}` : "Not reviewed yet"} · Event #{event.id}</small>
      </form>
    </details>
  );
}

export function ReviewsPage() {
  const [state, setState] = useState<Review["state"]>("open");
  const [cursors, setCursors] = useState<number[]>([]);
  const [notice, setNotice] = useState("");
  const [filters, setFilters] = useState<Filters>(emptyFilters);
  const [applied, setApplied] = useState("");
  const [filterError, setFilterError] = useState("");
  const cursor = cursors.at(-1);
  const query = useQuery<Queue>(`/reviews?state=${state}${applied ? `&${applied}` : ""}${cursor ? `&cursor=${cursor}` : ""}`);
  const switchState = (next: Review["state"]) => { setState(next); setCursors([]); setNotice(""); };
  const change = (key: keyof Filters, value: string) => setFilters((old) => ({ ...old, [key]: value }));
  const apply = (e: FormEvent) => {
    e.preventDefault();
    const since = filters.since ? new Date(filters.since) : null;
    const until = filters.until ? new Date(filters.until) : null;
    if ((since && !Number.isFinite(since.getTime())) || (until && !Number.isFinite(until.getTime())) || (since && until && since >= until)) {
      setFilterError("Choose a valid date range with From before Until.");
      return;
    }
    const params = new URLSearchParams();
    if (filters.node_id.trim()) params.set("node_id", filters.node_id.trim());
    if (filters.sensor.trim()) params.set("sensor", filters.sensor.trim());
    if (filters.severity) params.set("severity", filters.severity);
    if (since) params.set("since", since.toISOString());
    if (until) params.set("until", until.toISOString());
    setFilterError(""); setCursors([]); setApplied(params.toString()); setNotice("");
  };
  const reset = () => { setFilters(emptyFilters()); setApplied(""); setFilterError(""); setCursors([]); setNotice(""); };
  const exportPage = () => {
    if (!query.data) return;
    const snapshot = {
      exported_at: new Date().toISOString(),
      state,
      filters: Object.fromEntries(new URLSearchParams(applied)),
      items: query.data.items,
    };
    const url = URL.createObjectURL(new Blob([JSON.stringify(snapshot, null, 2)], { type: "application/json" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = "sentinelai-review-page.json";
    link.click();
    URL.revokeObjectURL(url);
  };
  return (
    <>
      <div className="review-heading"><div><div className="eyebrow">SECURITY WORKFLOW</div><h1>Event review</h1>
        <p>Track warning and critical events, record context, and mark reviewed activity as resolved.</p></div>
        <button onClick={query.reload}>Refresh</button></div>
      <p className="muted">Reviews are shared on this hub. Refresh to see changes from another session; save or copy any draft note first.</p>
      <form className="review-filters" onSubmit={apply} aria-label="Filter reviews">
        <label>Device<input value={filters.node_id} maxLength={128} placeholder="Any node" onChange={(e) => change("node_id", e.target.value)} /></label>
        <label>Sensor<input value={filters.sensor} maxLength={128} placeholder="Any sensor" onChange={(e) => change("sensor", e.target.value)} /></label>
        <label>Severity<select value={filters.severity} onChange={(e) => change("severity", e.target.value)}><option value="">All severities</option><option value="warning">Warning</option><option value="critical">Critical</option></select></label>
        <label>From<input type="datetime-local" value={filters.since} onChange={(e) => change("since", e.target.value)} /></label>
        <label>Until<input type="datetime-local" value={filters.until} onChange={(e) => change("until", e.target.value)} /></label>
        <div className="review-filter-actions"><button type="submit">Apply filters</button><button type="button" onClick={reset}>Clear filters</button></div>
        {filterError && <p className="inline-error" role="alert">{filterError}</p>}
      </form>
      {applied && <p className="muted">Counts reflect the applied filters.</p>}
      <div className="review-tabs" aria-label="Review status filter">
        <button aria-pressed={state === "open"} onClick={() => switchState("open")}>Open {query.data && `(${query.data.counts.open})`}</button>
        <button aria-pressed={state === "resolved"} onClick={() => switchState("resolved")}>Resolved {query.data && `(${query.data.counts.resolved})`}</button>
      </div>
      <button type="button" onClick={exportPage} disabled={!query.data?.items.length || query.loading}>
        Export this page as JSON
      </button>
      <p className="muted">Exports the currently displayed page and its saved review notes.</p>
      {notice && <p role="status">{notice}</p>}
      <Panel title={state === "open" ? "Needs review" : "Resolved events"}>
        <State loading={!query.data && query.loading} error={query.error} hasData={!!query.data} retry={query.reload}>
          {query.data && (query.data.items.length ? <div className="review-list">{query.data.items.map((item) =>
            <ReviewCard key={`${item.event.id}:${item.review.revision}`} item={item} saved={() => { setNotice("Review saved."); query.reload(); }} />
          )}</div> : <p className="state">No {state} warning or critical events on this page.</p>)}
          <div className="review-pagination">
            <button disabled={!cursors.length} onClick={() => setCursors((v) => v.slice(0, -1))}>Previous</button>
            <button disabled={!query.data?.next_cursor} onClick={() => setCursors((v) => [...v, query.data!.next_cursor!])}>Next</button>
          </div>
        </State>
      </Panel>
    </>
  );
}

