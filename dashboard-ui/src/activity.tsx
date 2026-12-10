import { useState } from "react";
import { Link } from "react-router-dom";
import { absolute, title } from "./api/helpers";
import { Panel, State } from "./components";
import { useQuery } from "./hooks";
import "./activity.css";

type Analysis = {
  since: string; until: string; total: number;
  severity: { severity: string; count: number }[];
  devices: { node_id: string; count: number }[];
  sensors: { sensor: string; count: number }[];
  trend: { bucket: string; count: number }[];
};

function timeline(since: string, until: string, key?: string, value?: string) {
  const params = new URLSearchParams({ since, until });
  if (key && value) params.set(key, value);
  return "/events?" + params.toString();
}

export function ActivityPage() {
  const [range, setRange] = useState("24h");
  const query = useQuery<Analysis>("/activity-analysis?range=" + range);
  const data = query.data;
  const maximum = Math.max(1, ...(data?.trend.map(point => point.count) ?? []));
  return <>
    <div className="review-heading"><div><h1>Activity analysis</h1><p>Explore recorded activity by time, severity, device and sensor.</p></div>
      <label>Time range <select value={range} onChange={event => setRange(event.target.value)}>
        <option value="24h">Last 24 hours</option><option value="7d">Last 7 days</option><option value="30d">Last 30 days</option>
      </select></label>
    </div>
    <State loading={!data && query.loading} error={query.error} hasData={!!data} retry={query.reload}>
      {data && <>
        <p className="muted">{absolute(data.since)} to {absolute(data.until)}</p>
        <Panel title="Activity over time" aside={<Link to={timeline(data.since, data.until)}>{data.total} events</Link>}>
          {!data.total && <p>No recorded activity in this range.</p>}
          <div className="activity-trend">
            {data.trend.map(point => <div className="activity-bar-row" key={point.bucket}>
              <span>{point.bucket.replace("T", " ").replace(":00Z", ":00 UTC")}</span>
              <span className="activity-track"><span style={{ width: `${point.count / maximum * 100}%` }} /></span>
              <strong>{point.count}</strong>
            </div>)}
          </div>
          {data.total > 0 && <p className="muted">Times shown in UTC. Intervals without events are omitted.</p>}
        </Panel>
        <div className="activity-grid">
          <Panel title="Severity">
            {data.severity.map(item => <Link className="case-row" key={item.severity} to={timeline(data.since, data.until, "severity", item.severity)}>
              <strong>{title(item.severity)}</strong><span>{item.count}</span>
            </Link>)}
            {!data.severity.length && <p>No events.</p>}
          </Panel>
          <Panel title="Devices">
            {data.devices.map(item => <Link className="case-row" key={item.node_id} to={timeline(data.since, data.until, "node_id", item.node_id)}>
              <strong>{item.node_id}</strong><span>{item.count}</span>
            </Link>)}
            {!data.devices.length && <p>No events.</p>}
            {data.devices.length === 20 && <p className="muted">Showing the top 20 devices.</p>}
          </Panel>
          <Panel title="Sensors">
            {data.sensors.map(item => <Link className="case-row" key={item.sensor} to={timeline(data.since, data.until, "sensor", item.sensor)}>
              <strong>{title(item.sensor)}</strong><span>{item.count}</span>
            </Link>)}
            {!data.sensors.length && <p>No events.</p>}
            {data.sensors.length === 20 && <p className="muted">Showing the top 20 sensors.</p>}
          </Panel>
        </div>
      </>}
    </State>
  </>;
}
