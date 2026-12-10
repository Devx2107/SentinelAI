import { useState } from "react";
import { Link } from "react-router-dom";
import { absolute, title } from "./api/helpers";
import { Panel, State } from "./components";
import { useQuery } from "./hooks";
import "./activity.css";

export type Digest = {
  format_version: number; generated_at: string; range: string; since: string; until: string;
  events: { total: number; warning: number; critical: number };
  top_devices: { node_id: string; count: number }[];
  open_reviews: number; cases: { open: number; closed: number }; tasks: { open: number; overdue: number };
  recent_cases: { id: number; title: string; state: string; updated_at: string }[];
};

export function DigestPage() {
  const [range, setRange] = useState("24h");
  const query = useQuery<Digest>("/operations-digest?range=" + range);
  const data = query.data;
  function download() {
    if (!data) return;
    const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = `sentinel-operations-${data.range}.json`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  return <>
    <div className="review-heading"><div><h1>Operations digest</h1><p>Review recorded activity and current investigation workload.</p></div>
      <div className="review-actions"><Link to="/digest/handoffs">Shift handoffs</Link><button onClick={query.reload}>Refresh</button>
        <button disabled={!data || query.loading} onClick={download}>Download JSON</button></div></div>
    <label>Activity period <select value={range} onChange={event => setRange(event.target.value)}>
      <option value="24h">Last 24 hours</option><option value="7d">Last 7 days</option><option value="30d">Last 30 days</option>
    </select></label>
    <State loading={!data && query.loading} error={query.error} hasData={!!data} retry={query.reload}>
      {data && <DigestSnapshot data={data} />}
    </State>
  </>;
}

export function DigestSnapshot({ data }: { data: Digest }) {
  return <>
    <p className="muted">Snapshot {absolute(data.generated_at)} · Activity from {absolute(data.since)} to {absolute(data.until)}</p>
    <div className="activity-grid">
      <Panel title="Recorded activity">
        <p><strong>{data.events.total}</strong> total events</p>
        <p>{data.events.warning} warning · {data.events.critical} critical</p>
        <Link to={`/events?${new URLSearchParams({ since: data.since, until: data.until })}`}>Open timeline</Link>
      </Panel>
      <Panel title="Review backlog">
        <p><strong>{data.open_reviews}</strong> open warning and critical reviews</p><Link to="/reviews">Open review queue</Link>
      </Panel>
      <Panel title="Case workload">
        <p><strong>{data.cases.open}</strong> open · {data.cases.closed} closed</p><Link to="/incidents">Open cases</Link>
      </Panel>
      <Panel title="Follow-up workload">
        <p><strong>{data.tasks.open}</strong> open · {data.tasks.overdue} overdue</p><Link to="/tasks">Open follow-up queue</Link>
      </Panel>
    </div>
    <div className="activity-grid">
      <Panel title="Most active devices in period">
        {!data.top_devices.length && <p>No events recorded in this period.</p>}
        {data.top_devices.map(device => <Link className="case-row" key={device.node_id} to={`/events?${new URLSearchParams({ since: data.since, until: data.until, node_id: device.node_id })}`}>
          <strong>{device.node_id}</strong><span>{device.count} events</span>
        </Link>)}
      </Panel>
      <Panel title="Cases updated in period">
        {!data.recent_cases.length && <p>No cases updated in this period.</p>}
        {data.recent_cases.map(item => <Link className="case-row" key={item.id} to={`/incidents?incident=${item.id}`}>
          <strong>{item.title}</strong><span>{title(item.state)}</span><small>{absolute(item.updated_at)}</small>
        </Link>)}
        {data.recent_cases.length === 10 && <p className="muted">Showing up to 10 recently updated cases.</p>}
      </Panel>
    </div>
  </>;
}
