import { useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { absolute, title } from "./api/helpers";
import { Panel, State } from "./components";
import { useQuery } from "./hooks";

type SearchResults = {
  query: string;
  events: { id: number; timestamp: string; node_id: string; sensor: string; severity: string; message: string }[];
  incidents: { id: number; title: string; state: string; updated_at: string }[];
  devices: { node_id: string; status: string; last_seen: string | null; display_name: string; location: string }[];
  events_more: boolean; incidents_more: boolean; devices_more: boolean;
};

function Results({ query }: { query: string }) {
  const result = useQuery<SearchResults>("/search?q=" + encodeURIComponent(query));
  const data = result.data;
  return <State loading={!data && result.loading} error={result.error} hasData={!!data} retry={result.reload}>
    {data && <>
      <Panel title="Event messages" aside={<Link to={"/events?q=" + encodeURIComponent(data.query)}>Open event timeline</Link>}>
        {!data.events.length && <p>No matching events.</p>}
        {data.events.map(item => <div className="case-event" key={item.id}>
          <div className="case-event-text"><strong>{item.message}</strong>
            <small>#{item.id} · {item.node_id} · {title(item.sensor)} · {title(item.severity)} · {absolute(item.timestamp)}</small></div>
          <Link to={`/events?${new URLSearchParams({ q: data.query, node_id: item.node_id, sensor: item.sensor })}`}>Related events</Link>
        </div>)}
        {data.events_more && <p className="muted">Showing the newest 20 matches. Use the event timeline for more.</p>}
      </Panel>
      <Panel title="Incident titles and notes">
        {!data.incidents.length && <p>No matching incidents.</p>}
        {data.incidents.map(item => <Link className="case-row" key={item.id} to={`/incidents?incident=${item.id}`}>
          <strong>{item.title}</strong><span>{title(item.state)}</span><small>Updated {absolute(item.updated_at)}</small>
        </Link>)}
        {data.incidents_more && <p className="muted">Showing the newest 20 matches.</p>}
      </Panel>
      <Panel title="Devices">
        {!data.devices.length && <p>No matching devices.</p>}
        {data.devices.map(item => <Link className="case-row" key={item.node_id} to={"/devices/" + encodeURIComponent(item.node_id)}>
          <strong>{item.display_name || item.node_id}</strong><span>{item.location || item.node_id} · {title(item.status)}</span>
        </Link>)}
        {data.devices_more && <p className="muted">Showing the first 20 matches.</p>}
      </Panel>
    </>}
  </State>;
}

export function SearchPage() {
  const [params, setParams] = useSearchParams();
  const query = params.get("q")?.trim() ?? "";
  const [input, setInput] = useState(query);
  function submit(event: FormEvent) {
    event.preventDefault();
    if (input.trim()) setParams({ q: input.trim() });
  }
  return <><h1>Search</h1><p>Find recorded activity, investigations, and devices.</p>
    <form className="case-filters" onSubmit={submit}>
      <label>Search text<input required maxLength={120} value={input} onChange={event => setInput(event.target.value)} /></label>
      <button className="primary">Search</button>
    </form>
    {query && (query.length <= 120 ? <Results key={query} query={query} /> : <p role="alert">Search text must be at most 120 characters.</p>)}
  </>;
}
