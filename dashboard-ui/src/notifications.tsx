import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { absolute, title } from "./api/helpers";
import { Panel, State } from "./components";
import { useQuery } from "./hooks";
import { NotificationDelivery } from "./notificationDelivery";
import { NotificationTest } from "./notificationTest";

type Preview = {
  since: string; until: string; truncated: boolean;
  items: { event_id: number; timestamp: string; node_id: string; sensor: string;
    status: string; severity: string; alert: string | null }[];
};

function Results({ params }: { params: string }) {
  const query = useQuery<Preview>("/notifications/preview?" + params);
  const items = query.data?.items ?? [];
  const alerts = items.filter(item => item.alert !== null).length;
  return <Panel title="Simulation results">
    <State loading={!query.data && query.loading} error={query.error} hasData={!!query.data} retry={query.reload}>
      {query.data && <>
        <p>{alerts} alerts from {items.length} recorded events between {absolute(query.data.since)} and {absolute(query.data.until)}.</p>
        {query.data.truncated && <p className="muted">Only the latest 100 events are included.</p>}
        {!items.length && <p>No recorded events in the last 24 hours.</p>}
        {[...items].reverse().map(item => <details className="review-card" key={item.event_id}>
          <summary>{item.alert ? "Would alert" : "Suppressed"} · {title(item.severity)} · {item.node_id} · {absolute(item.timestamp)}</summary>
          <p>{title(item.sensor)} · {title(item.status)} · Event #{item.event_id}</p>
          {item.alert && <pre style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>{item.alert}</pre>}
          <Link to={`/events?node_id=${encodeURIComponent(item.node_id)}&sensor=${encodeURIComponent(item.sensor)}`}>View related activity</Link>
        </details>)}
      </>}
    </State>
  </Panel>;
}

export function NotificationsPage() {
  const [severity, setSeverity] = useState("warning");
  const [cooldown, setCooldown] = useState("60");
  const [rate, setRate] = useState("20");
  const [params, setParams] = useState("");
  const [run, setRun] = useState(0);
  const [showDelivery, setShowDelivery] = useState(false);
  function simulate(event: FormEvent) {
    event.preventDefault();
    setParams(new URLSearchParams({ severity, cooldown, rate }).toString());
    setRun(previous => previous + 1);
  }
  return <>
    <h1>Notification simulator</h1>
    <p>Replay recorded events through the Telegram alert rules to explore policy settings.</p>
    <NotificationTest />
    <button type="button" aria-expanded={showDelivery} onClick={() => setShowDelivery(!showDelivery)}>
      {showDelivery ? "Hide delivery history" : "View delivery history"}
    </button>
    {showDelivery && <NotificationDelivery />}
    <Panel title="Policy settings">
      <form className="case-filters" onSubmit={simulate}>
        <label>Minimum severity<select value={severity} onChange={event => setSeverity(event.target.value)}>
          <option value="info">Info</option><option value="warning">Warning</option><option value="critical">Critical</option>
        </select></label>
        <label>Cooldown in seconds<input type="number" min="0" max="86400" step="1" required value={cooldown} onChange={event => setCooldown(event.target.value)} /></label>
        <label>Maximum alerts per minute<input type="number" min="1" max="120" step="1" required value={rate} onChange={event => setRate(event.target.value)} /></label>
        <button className="primary">Run simulation</button>
      </form>
      <p className="muted">The simulation starts with an empty policy and uses event timestamps. Live alerts depend on arrival order and current policy state. No messages are sent and settings are not changed.</p>
    </Panel>
    {params && <Results key={run} params={params} />}
  </>;
}
