import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api } from "./api/client";
import { absolute } from "./api/helpers";
import { Panel, State } from "./components";
import { useQuery } from "./hooks";

type Filters = { node_id: string; sensor: string; severity: string; status: string; q: string };
type Watchlist = { id: number; name: string; filters: Filters; period: string; enabled: boolean;
  revision: number; updated_at: string; count: number; since: string; until: string };
const emptyFilters = (): Filters => ({ node_id: "", sensor: "", severity: "", status: "", q: "" });

function WatchlistForm({ item, close }: { item: Watchlist | null; close: (saved: boolean) => void }) {
  const [name, setName] = useState(item?.name ?? "");
  const [filters, setFilters] = useState<Filters>(item?.filters ?? emptyFilters());
  const [period, setPeriod] = useState(item?.period ?? "24h");
  const [enabled, setEnabled] = useState(item?.enabled ?? true);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const change = (key: keyof Filters, value: string) => setFilters(previous => ({ ...previous, [key]: value }));
  const dirty = name !== (item?.name ?? "") || period !== (item?.period ?? "24h") || enabled !== (item?.enabled ?? true)
    || JSON.stringify(filters) !== JSON.stringify(item?.filters ?? emptyFilters());
  async function save(event: FormEvent) {
    event.preventDefault();
    setBusy(true); setError("");
    try {
      await api(item ? `/watchlists/${item.id}` : "/watchlists", {
        method: item ? "PATCH" : "POST",
        body: JSON.stringify({ name, filters, period, enabled, ...(item ? { revision: item.revision } : {}) }),
      });
      close(true);
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  }
  return <Panel title={item ? "Edit watchlist" : "New watchlist"}>
    <form className="case-filters" onSubmit={save}>
      <label>Name<input maxLength={80} required value={name} onChange={event => setName(event.target.value)} /></label>
      <label>Device ID<input maxLength={128} value={filters.node_id} onChange={event => change("node_id", event.target.value)} /></label>
      <label>Sensor<input maxLength={128} value={filters.sensor} onChange={event => change("sensor", event.target.value)} /></label>
      <label>Severity<select value={filters.severity} onChange={event => change("severity", event.target.value)}>
        <option value="">Any severity</option><option value="info">Info</option><option value="warning">Warning</option><option value="critical">Critical</option>
      </select></label>
      <label>Status<input maxLength={128} value={filters.status} onChange={event => change("status", event.target.value)} /></label>
      <label>Message contains<input maxLength={128} value={filters.q} onChange={event => change("q", event.target.value)} /></label>
      <label>Period<select value={period} onChange={event => setPeriod(event.target.value)}>
        <option value="24h">Last 24 hours</option><option value="7d">Last 7 days</option>
      </select></label>
      <label><input type="checkbox" checked={enabled} onChange={event => setEnabled(event.target.checked)} /> Active</label>
      <button className="primary" disabled={busy || !name.trim()}>{busy ? "Saving…" : "Save watchlist"}</button>
      <button type="button" disabled={busy} onClick={() => { if (!dirty || window.confirm("Discard unsaved watchlist changes?")) close(false); }}>Cancel</button>
      {error && <p role="alert" className="inline-error">{error}</p>}
    </form>
  </Panel>;
}

export function WatchlistsPage() {
  const query = useQuery<{ generated_at: string; items: Watchlist[] }>("/watchlists");
  const [editing, setEditing] = useState<Watchlist | null | undefined>(undefined);
  const [showArchived, setShowArchived] = useState(false);
  const [notice, setNotice] = useState("");
  if (editing !== undefined) return <WatchlistForm item={editing} close={saved => {
    setEditing(undefined); setNotice(saved ? "Watchlist saved." : ""); query.reload();
  }} />;
  const items = query.data?.items.filter(item => item.enabled !== showArchived) ?? [];
  return <>
    <div className="review-heading"><div><h1>Event watchlists</h1>
      <p>Track matching recorded events using shared filters.</p></div>
      <div className="review-actions"><button onClick={query.reload}>Refresh</button>
        <button className="primary" onClick={() => setEditing(null)} disabled={(query.data?.items.length ?? 0) >= 50}>New watchlist</button></div>
    </div>
    <p className="muted">Counts update when refreshed. Watchlists do not send notifications.</p>
    {query.data && <p className="muted">Snapshot {absolute(query.data.generated_at)} · {query.data.items.length}/50 watchlists</p>}
    {notice && <p role="status">{notice}</p>}
    <div className="review-tabs"><button aria-pressed={!showArchived} onClick={() => setShowArchived(false)}>Active</button>
      <button aria-pressed={showArchived} onClick={() => setShowArchived(true)}>Archived</button></div>
    <Panel title={showArchived ? "Archived watchlists" : "Active watchlists"}>
      <State loading={!query.data && query.loading} error={query.error} hasData={!!query.data} retry={query.reload}>
        {query.data && !items.length && <p>No watchlists in this view.</p>}
        {items.map(item => <div className="review-card" key={item.id}>
          <h3>{item.name}</h3>
          <p><strong>{item.count}</strong> matching events · {item.period === "24h" ? "last 24 hours" : "last 7 days"}</p>
          <p className="muted">Device {item.filters.node_id || "any"} · Sensor {item.filters.sensor || "any"} · Severity {item.filters.severity || "any"}</p>
          <div className="review-actions">
            <Link to={`/events?${new URLSearchParams({ ...item.filters, since: item.since, until: item.until })}`}>View matching events</Link>
            <button onClick={() => setEditing(item)}>Edit</button>
          </div>
        </div>)}
      </State>
    </Panel>
  </>;
}
