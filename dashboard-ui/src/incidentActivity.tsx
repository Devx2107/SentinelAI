import { useState } from "react";
import { absolute, title } from "./api/helpers";
import { Panel, State } from "./components";
import { useQuery } from "./hooks";

type Entry = { id: number; kind: string; created_at: string; details: {
  revision?: number; state?: string; event_count?: number; priority?: string; category?: string;
  description?: string; completed?: boolean; due_at?: string | null;
  name?: string; task_count?: number;
} };

function describe(entry: Entry) {
  const data = entry.details;
  switch (entry.kind) {
    case "case_created": return `Case created · ${title(data.state || "")} · ${data.event_count} events`;
    case "case_updated": return `Case updated · revision ${data.revision} · ${title(data.state || "")} · ${data.event_count} events`;
    case "classification_updated": return `Classification changed · ${title(data.priority || "")}${data.category ? " · " + data.category : ""}`;
    case "task_created": return `Task added · ${data.description}`;
    case "task_status_updated": return `Task ${data.completed ? "completed" : "reopened"} · ${data.description}`;
    case "task_due_updated": return `Due date ${data.due_at ? "set to " + absolute(data.due_at) : "cleared"} · ${data.description}`;
    case "playbook_applied": return `Playbook applied · ${data.name} · ${data.task_count} tasks`;
    default: return "Case activity";
  }
}

export function IncidentActivity({ incidentId }: { incidentId: number }) {
  const [cursors, setCursors] = useState<number[]>([]);
  const cursor = cursors.at(-1);
  const query = useQuery<{ items: Entry[]; next_cursor: number | null }>(
    `/incidents/${incidentId}/activity${cursor ? "?cursor=" + cursor : ""}`,
  );
  return <Panel title="Activity timeline" aside={<button onClick={query.reload}>Refresh</button>}>
    <p className="muted">Records begin after this feature is installed. Changes use shared credentials.</p>
    <State loading={!query.data && query.loading} error={query.error} hasData={!!query.data} retry={query.reload}>
      {query.data?.items.length === 0 && <p>No recorded changes yet.</p>}
      {query.data?.items.map(entry => <div className="case-event" key={entry.id}>
        <div className="case-event-text"><strong>{describe(entry)}</strong><small>{absolute(entry.created_at)}</small></div>
      </div>)}
      <div className="review-pagination">
        <button disabled={!cursor || query.loading} onClick={() => setCursors(previous => previous.slice(0, -1))}>Newer activity</button>
        <button disabled={!query.data?.next_cursor || query.loading} onClick={() => setCursors(previous => [...previous, query.data!.next_cursor!])}>Older activity</button>
      </div>
    </State>
  </Panel>;
}
