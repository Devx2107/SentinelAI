import { useRef, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "./api/client";
import { absolute } from "./api/helpers";
import { Panel, State } from "./components";
import { DigestSnapshot, type Digest } from "./digest";
import { useQuery } from "./hooks";

type Summary = {
  id: number; title: string; author: string; created_at: string; period: string;
  acknowledged_at: string | null; acknowledged_by: string | null;
};
type Briefing = Summary & { notes: string; snapshot: Digest };
const archive = "/digest/handoffs";

function Publish() {
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const last = useRef({ payload: "", key: "" });

  async function publish(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const fields = Object.fromEntries(form.entries());
    const payload = JSON.stringify(fields);
    setBusy(true);
    setError("");
    try {
      if (last.current.payload !== payload) {
        const bytes = crypto.getRandomValues(new Uint8Array(16));
        last.current = { payload, key: Array.from(bytes, b => b.toString(16).padStart(2, "0")).join("") };
      }
      const result = await api<Briefing>("/handoffs", {
        method: "POST", body: JSON.stringify({ ...fields, request_id: last.current.key }),
      });
      navigate(archive + "/" + result.id, { replace: true });
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  }
  return <><Link to={archive}>Back to handoffs</Link><h1>New shift handoff</h1>
    <Panel title="Outgoing briefing">
      <form onSubmit={publish}><fieldset disabled={busy} className="case-form">
        <label>Briefing title<input name="title" required maxLength={120} /></label>
        <label>Prepared by<input name="author" required maxLength={80} /></label>
        <label>Activity period<select name="period" defaultValue="24h">
          <option value="24h">Last 24 hours</option><option value="7d">Last 7 days</option><option value="30d">Last 30 days</option>
        </select></label>
        <label>Notes for the next shift<textarea name="notes" rows={6} required maxLength={2000} /></label>
        <p>The hub captures activity and workload when you publish. Published notes and figures stay fixed.</p>
        {error && <p role="alert">{error}</p>}
        <button className="primary">{busy ? "Publishing…" : "Publish handoff"}</button>
      </fieldset></form>
    </Panel></>;
}

function Read({ id }: { id: string }) {
  const query = useQuery<Briefing>("/handoffs/" + id);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function acknowledge(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const reader = new FormData(event.currentTarget).get("reader");
    setBusy(true);
    setError("");
    try {
      await api<Briefing>("/handoffs/" + id + "/acknowledge", { method: "POST", body: JSON.stringify({ reader }) });
      query.reload();
    } catch (err) {
      setError((err as Error).message);
      query.reload();
    } finally { setBusy(false); }
  }
  const item = query.data;
  return <><Link to={archive}>Back to handoffs</Link>
    <State loading={!item && query.loading} error={query.error} hasData={!!item} retry={query.reload}>
      {item && <><h1>{item.title}</h1>
        <p>Prepared by {item.author} · {absolute(item.created_at)}</p>
        <Panel title="Shift notes"><p style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>{item.notes}</p></Panel>
        <Panel title="Receipt">
          {item.acknowledged_at ? <p role="status">Acknowledged by {item.acknowledged_by} · {absolute(item.acknowledged_at)}</p> :
            <form className="case-filters" onSubmit={acknowledge}>
              <label>Received by<input name="reader" required maxLength={80} /></label>
              <button disabled={busy || query.loading}>Acknowledge handoff</button>
            </form>}
          {error && <p role="alert">{error}</p>}
        </Panel>
        <h2>Workload at handoff</h2><DigestSnapshot data={item.snapshot} />
      </>}
    </State></>;
}

function Archive() {
  const [state, setState] = useState("all");
  const [cursors, setCursors] = useState<number[]>([]);
  const cursor = cursors.at(-1);
  const query = useQuery<{ items: Summary[]; next_cursor: number | null }>(
    "/handoffs?state=" + state + (cursor ? "&cursor=" + cursor : ""),
  );
  return <><Link to="/digest">Operations digest</Link>
    <div className="review-heading"><h1>Shift handoffs</h1><div className="review-actions">
      <button onClick={query.reload}>Refresh</button><Link to={archive + "/new"}>New handoff</Link>
    </div></div>
    <Panel title="Briefing archive"><label>Receipt status <select value={state} onChange={event => {
      setState(event.target.value); setCursors([]);
    }}><option value="all">All handoffs</option><option value="pending">Awaiting acknowledgment</option>
      <option value="acknowledged">Acknowledged</option></select></label>
      <State loading={query.loading} error={query.error} hasData={!!query.data} retry={query.reload}>
        {query.data && <>{!query.data.items.length && <p>No handoffs match this view.</p>}
          {query.data.items.map(item => <Link className="case-row" key={item.id} to={archive + "/" + item.id}>
            <strong>{item.title}</strong><span>{item.author} · {absolute(item.created_at)}</span>
            <small>{item.acknowledged_at ? "Acknowledged by " + item.acknowledged_by : "Awaiting acknowledgment"}</small>
          </Link>)}
          <div className="review-pagination"><button disabled={!cursor || query.loading}
            onClick={() => setCursors(previous => previous.slice(0, -1))}>Newer handoffs</button>
            <button disabled={!query.data.next_cursor || query.loading}
              onClick={() => setCursors([...cursors, query.data!.next_cursor!])}>Older handoffs</button></div>
        </>}
      </State>
    </Panel></>;
}

export function HandoffsPage() {
  const { id } = useParams();
  if (id === "new") return <Publish />;
  if (!id) return <Archive />;
  if (!/^[1-9]\d*$/.test(id) || !Number.isSafeInteger(Number(id))) {
    return <><p role="alert">Invalid handoff ID.</p><Link to={archive}>Back to handoffs</Link></>;
  }
  return <Read key={id} id={id} />;
}
