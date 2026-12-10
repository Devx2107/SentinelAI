import { useState } from "react";
import { absolute } from "./api/helpers";
import { Panel, State } from "./components";
import { useQuery } from "./hooks";

type Entry = { id: number; status: string; reason: string; recorded_at: string };
const reasons: Record<string, string> = {
  accepted: "Telegram accepted the message", queue_full: "Sender queue was full",
  rejected: "Telegram rejected the message", retries_exhausted: "Delivery retries exhausted",
  interrupted: "Delivery interrupted during shutdown", invalid_token: "Bot token rejected",
  initialization_failed: "Sender could not initialize", worker_error: "Sender stopped unexpectedly",
};

export function NotificationDelivery() {
  const [cursors, setCursors] = useState<number[]>([]);
  const cursor = cursors.at(-1);
  const query = useQuery<{ mode: string; items: Entry[]; next_cursor: number | null }>(
    `/notifications/delivery${cursor ? "?cursor=" + cursor : ""}`,
  );
  return <Panel title="Delivery history" aside={<button onClick={query.reload}>Refresh</button>}>
    <p className="muted">Up to 1,000 recent outcomes are kept. Telegram acceptance does not confirm that a recipient read the message.</p>
    <State loading={!query.data && query.loading} error={query.error} hasData={!!query.data} retry={query.reload}>
      {query.data?.mode === "demo" && <p>Demo mode has no live Telegram sender.</p>}
      {query.data?.items.length === 0 && <p>No delivery outcomes recorded yet.</p>}
      {query.data?.items.map(entry => <div className="case-event" key={entry.id}>
        <div className="case-event-text"><strong>{reasons[entry.reason] || "Notification outcome"}</strong>
          <small>{entry.status} · {absolute(entry.recorded_at)}</small></div>
      </div>)}
      <div className="review-pagination">
        <button disabled={!cursor || query.loading} onClick={() => setCursors(previous => previous.slice(0, -1))}>Newer outcomes</button>
        <button disabled={!query.data?.next_cursor || query.loading} onClick={() => setCursors(previous => [...previous, query.data!.next_cursor!])}>Older outcomes</button>
      </div>
    </State>
  </Panel>;
}
