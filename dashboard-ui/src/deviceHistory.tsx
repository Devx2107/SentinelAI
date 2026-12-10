import { useState } from "react";
import { absolute, title } from "./api/helpers";
import { Panel, State } from "./components";
import { useQuery } from "./hooks";

type Entry = { id: number; previous_status: string | null; status: string; recorded_at: string };

export function DeviceHistory({ nodeId }: { nodeId: string }) {
  const [cursors, setCursors] = useState<number[]>([]);
  const cursor = cursors.at(-1);
  const query = useQuery<{ items: Entry[]; next_cursor: number | null }>(
    `/devices/${encodeURIComponent(nodeId)}/status-history${cursor ? "?cursor=" + cursor : ""}`,
  );
  return <Panel title="Reported status history" aside={<button onClick={query.reload}>Refresh</button>}>
    <p className="muted">Status changes are recorded after this feature is installed. Stale status is calculated from the latest heartbeat.</p>
    <State loading={!query.data && query.loading} error={query.error} hasData={!!query.data} retry={query.reload}>
      {query.data?.items.length === 0 && <p>No status changes recorded yet.</p>}
      {query.data?.items.map(entry => <div className="case-event" key={entry.id}>
        <strong>{entry.previous_status ? `${title(entry.previous_status)} → ${title(entry.status)}` : `First recorded: ${title(entry.status)}`}</strong>
        <span>{absolute(entry.recorded_at)}</span>
      </div>)}
      <div className="review-pagination">
        <button disabled={!cursor || query.loading} onClick={() => setCursors(previous => previous.slice(0, -1))}>Newer status changes</button>
        <button disabled={!query.data?.next_cursor || query.loading} onClick={() => setCursors(previous => [...previous, query.data!.next_cursor!])}>Older status changes</button>
      </div>
    </State>
  </Panel>;
}
