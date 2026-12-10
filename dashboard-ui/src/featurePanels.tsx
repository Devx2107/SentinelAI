import { useState, useEffect, useRef, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api, authHeaders } from "./api/client";
import {
  addView,
  cleanQuery,
  parseViews,
  VIEW_KEY,
  type SavedView,
} from "./api/savedViews";
import type { Insights } from "./api/types";
import { useQuery } from "./hooks";
import { Icon, Modal, Panel, Pill, State } from "./components";
import { absolute } from "./api/helpers";
import { validateContract } from "./api/contracts";

type RetentionPreview = {
  before: string; events: number; reviews: number; incident_links: number; incidents: number;
  severity: { info: number; warning: number; critical: number };
  invalid_timestamps: number; oldest: string | null; newest: string | null;
  fingerprint: string;
};

function RetentionResult({ cutoff }: { cutoff: string }) {
  const q = useQuery<RetentionPreview>("/retention/preview?before=" + encodeURIComponent(cutoff));
  const [confirming, setConfirming] = useState(false);
  const [confirmation, setConfirmation] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState("");
  async function remove(event: FormEvent) {
    event.preventDefault();
    if (!q.data) return;
    setBusy(true); setError(""); setResult("");
    try {
      const response = await api<{ deleted_events: number }>("/retention/purge", {
        method: "POST", body: JSON.stringify({ before: q.data.before, fingerprint: q.data.fingerprint, confirmation }),
      });
      setResult(`Deleted ${response.deleted_events} events.`);
      setConfirming(false); setConfirmation("");
      q.reload();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return <State loading={!q.data && q.loading} error={q.error} hasData={!!q.data} retry={q.reload}>
    {q.data && <div className="backup-message">
      <p><strong>{q.data.events}</strong> events before {absolute(q.data.before)}</p>
      <p>{q.data.severity.info} informational · {q.data.severity.warning} warning · {q.data.severity.critical} critical</p>
      <p>{q.data.reviews} review records · {q.data.incident_links} event links in {q.data.incidents} incidents</p>
      {q.data.oldest && q.data.newest && <p>Range {absolute(q.data.oldest)} to {absolute(q.data.newest)}</p>}
      {q.data.invalid_timestamps > 0 && <p>{q.data.invalid_timestamps} events have unreadable timestamps and are excluded.</p>}
      {result && <p role="status">{result}</p>}
      {!confirming && <button type="button" disabled={!q.data.events || q.loading || busy} onClick={() => setConfirming(true)}>Prepare deletion</button>}
      {confirming && <form onSubmit={remove}>
        <p>This permanently deletes {q.data.events} events, {q.data.reviews} review records and {q.data.incident_links} links to incidents. Case history can still reference removed event IDs.</p>
        <p>Download a database backup before deleting if you need a recovery copy.</p>
        <label>Type DELETE to confirm<input value={confirmation} onChange={event => setConfirmation(event.target.value)} disabled={busy} /></label>
        <div className="review-actions">
          <button type="submit" disabled={confirmation !== "DELETE" || busy || q.loading}>Delete records</button>
          <button type="button" disabled={busy} onClick={() => { setConfirming(false); setConfirmation(""); setError(""); }}>Cancel</button>
          <button type="button" disabled={busy || q.loading} onClick={() => { setConfirming(false); setConfirmation(""); setError(""); q.reload(); }}>Refresh preview</button>
        </div>
      </form>}
      {error && <p className="inline-error" role="alert">{error}</p>}
    </div>}
  </State>;
}

export function RetentionPanel() {
  const [before, setBefore] = useState("");
  const [cutoff, setCutoff] = useState("");
  const [error, setError] = useState("");
  function preview(event: FormEvent) {
    event.preventDefault();
    const date = new Date(before);
    if (!before || !Number.isFinite(date.getTime())) {
      setError("Choose a valid date and time.");
      return;
    }
    setError("");
    setCutoff(date.toISOString());
  }
  return <Panel title="Data retention preview">
    <div className="backup-panel"><div><p>See how many recorded events and investigation links are older than a date.</p>
      <form className="case-filters" onSubmit={preview}>
        <label>Before<input type="datetime-local" required value={before} onChange={event => setBefore(event.target.value)} /></label>
        <button>Preview records</button>
      </form>
      {error && <p className="inline-error" role="alert">{error}</p>}
    </div></div>
    {cutoff && <RetentionResult key={cutoff} cutoff={cutoff} />}
  </Panel>;
}

export function InsightsPanel({ revision }: { revision: number }) {
  const q = useQuery<Insights>("/insights", revision);
  const comparison = q.data?.comparison;
  return (
    <Panel
      title="Security insights"
      aside={<span className="muted">Signals to follow up</span>}
    >
      <State
        loading={!q.data && q.loading}
        error={q.error}
        hasData={!!q.data}
        retry={q.reload}
      >
        {q.data && (
          <>
            <div className="insight-metrics">
              <div>
                <strong>
                  {q.data.recent.warnings_1h + q.data.recent.critical_1h}
                </strong>
                <span>Warnings & critical · last hour</span>
              </div>
              <div>
                <strong>{comparison!.current.toLocaleString()}</strong>
                <span>
                  Events · last 24 hours{" "}
                  <b>
                    {comparison!.percent_change === null
                      ? "No previous baseline"
                      : `${comparison!.percent_change > 0 ? "+" : ""}${comparison!.percent_change}% vs previous 24h`}
                  </b>
                </span>
              </div>
              <div>
                <strong>{q.data.recent.cards_denied_1h}</strong>
                <span>Denied card scans · last hour</span>
              </div>
            </div>
            <div className="insight-alerts">
              {q.data.alerts.length ? (
                q.data.alerts.map((alert) => (
                  <Link
                    key={alert.id}
                    to={alert.href}
                    className="insight-alert"
                  >
                    <span className="insight-alert-copy">
                      <strong>{alert.title}</strong>
                      <small>{alert.detail}</small>
                    </span>
                    <Pill value={alert.severity} />
                    <Icon name="arrow" size={16} />
                  </Link>
                ))
              ) : (
                <div className="insight-clear">
                  <Icon name="shield" />
                  <span>
                    No recent warning events or device connection issues were
                    found.
                  </span>
                </div>
              )}
            </div>
            {!!q.data.top_devices.length && (
              <div className="insight-nodes">
                <span>Most active · 24h</span>
                {q.data.top_devices.map((node) => (
                  <Link
                    key={node.node_id}
                    to={"/events?node_id=" + encodeURIComponent(node.node_id)}
                  >
                    {node.node_id}
                    <strong>{node.events}</strong>
                  </Link>
                ))}
              </div>
            )}
          </>
        )}
      </State>
    </Panel>
  );
}

export function EventViews({
  query,
  onApply,
}: {
  query: string;
  onApply: (query: string) => void;
}) {
  const [views, setViews] = useState<SavedView[]>(() => {
    try {
      return parseViews(localStorage.getItem(VIEW_KEY));
    } catch {
      return [];
    }
  });
  const [selected, setSelected] = useState(""),
    [open, setOpen] = useState(false),
    [name, setName] = useState(""),
    [error, setError] = useState("");
  useEffect(() => {
    const view = views.find((v) => v.name === selected);
    if (view && view.query !== cleanQuery(query)) setSelected("");
  }, [query]);
  function persist(next: SavedView[]) {
    try {
      localStorage.setItem(VIEW_KEY, JSON.stringify(next));
      setViews(next);
      setError("");
      return true;
    } catch {
      setError(
        "This browser cannot save views. Enable local storage or use the URL to keep your filters.",
      );
      return false;
    }
  }
  function save(e: FormEvent) {
    e.preventDefault();
    try {
      const next = addView(views, name, query);
      if (persist(next)) {
        setOpen(false);
        setSelected(name.trim());
        setName("");
      }
    } catch (e) {
      setError((e as Error).message);
    }
  }
  function preset(kind: "hour" | "day" | "denied") {
    const params = new URLSearchParams();
    params.set(
      "since",
      new Date(
        Date.now() - (kind === "day" ? 86400000 : 3600000),
      ).toISOString(),
    );
    if (kind === "denied") {
      params.set("sensor", "rfid_auth");
      params.set("status", "card_denied");
    } else if (kind === "hour") params.set("severity", "warning,critical");
    setSelected("");
    onApply(params.toString());
  }
  return (
    <>
      <div className="event-views">
        <div className="preset-buttons">
          <button onClick={() => preset("hour")}>Recent warnings</button>
          <button onClick={() => preset("denied")}>Denied access</button>
          <button onClick={() => preset("day")}>Last 24 hours</button>
        </div>
        <div className="saved-view-controls">
          <select
            aria-label="Saved event views"
            value={selected}
            onChange={(e) => {
              setSelected(e.target.value);
              const v = views.find((v) => v.name === e.target.value);
              if (v) onApply(v.query);
            }}
          >
            <option value="">Saved views ({views.length}/10)</option>
            {views.map((v) => (
              <option key={v.name} value={v.name}>
                {v.name}
              </option>
            ))}
          </select>
          <button
            onClick={() => {
              setError("");
              setOpen(true);
            }}
          >
            Save view
          </button>
          {selected && (
            <button
              aria-label={"Remove saved view " + selected}
              onClick={() => {
                if (persist(views.filter((v) => v.name !== selected)))
                  setSelected("");
              }}
            >
              Remove
            </button>
          )}
        </div>
      </div>
      {error && !open && (
        <p role="alert" className="inline-error">
          {error}
        </p>
      )}
      {open && (
        <Modal title="Save event view" onClose={() => setOpen(false)}>
          <form onSubmit={save}>
            <label>
              View name
              <input
                autoFocus
                required
                maxLength={40}
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g. Front door warnings"
              />
            </label>
            <p className="muted">
              Saves these filters in this browser. Date filters are stored as
              the selected dates. Credentials are never saved.
            </p>
            {error && (
              <p role="alert" className="inline-error">
                {error}
              </p>
            )}
            <footer>
              <button type="button" onClick={() => setOpen(false)}>
                Cancel
              </button>
              <button className="primary" disabled={!name.trim()}>
                Save filters
              </button>
            </footer>
          </form>
        </Modal>
      )}
    </>
  );
}

export function BackupPanel({ mode }: { mode: "demo" | "live" }) {
  const [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [saved, setSaved] = useState("");
  const active = useRef<AbortController | null>(null);
  useEffect(() => () => active.current?.abort(), []);
  async function download() {
    setBusy(true);
    setError("");
    setSaved("");
    const controller = new AbortController();
    active.current = controller;
    try {
      const response = await fetch("/api/v1/backup", {
        headers: authHeaders(),
        signal: controller.signal,
      });
      if (!response.ok) {
        if (response.status === 401)
          window.dispatchEvent(new Event("sentinel-unauthorized"));
        const failure = await response.json();
        throw new Error(
          failure.error?.message || "Backup failed. Retry shortly.",
        );
      }
      const blob = await response.blob();
      const filename =
        response.headers
          .get("Content-Disposition")
          ?.match(/filename="([A-Za-z0-9_.-]+)"/)?.[1] ||
        "sentinelai-backup.sqlite3";
      const url = URL.createObjectURL(blob),
        link = document.createElement("a");
      link.href = url;
      link.download = filename;
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      setSaved(filename);
    } catch (e) {
      if (!controller.signal.aborted) setError((e as Error).message);
    } finally {
      if (!controller.signal.aborted) setBusy(false);
    }
  }
  return (
    <Panel
      title="Database backup"
      aside={<span className="muted">Keep a recovery copy</span>}
    >
      <div className="backup-panel">
        <div>
          <strong>
            {mode === "demo"
              ? "Download a demo snapshot"
              : "Back up your hub data"}
          </strong>
          <p>
            Includes recorded events, device records, and trusted cards. The
            snapshot is consistent while the hub keeps running.
          </p>
          <small>
            {mode === "demo"
              ? "This contains synthetic demo data."
              : "Store the file privately; it includes card identifiers and notes."}
          </small>
        </div>
        <button className="primary" disabled={busy} onClick={download}>
          <Icon name="download" size={17} />
          {busy ? "Preparing snapshot…" : "Download backup"}
        </button>
      </div>
      {error && (
        <p className="inline-error backup-message" role="alert">
          {error}
        </p>
      )}
      {saved && (
        <p className="backup-message" role="status">
          Download started: {saved}
        </p>
      )}
      <BackupInspection />
    </Panel>
  );
}

type BackupInspectionResult = {
  integrity: string; compatible: boolean; missing_or_incompatible: string[];
  counts: Record<string, number>; size_bytes: number;
};

function BackupInspection() {
  const [file, setFile] = useState<File | null>(null);
  const [result, setResult] = useState<BackupInspectionResult | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const active = useRef<AbortController | null>(null);
  useEffect(() => () => active.current?.abort(), []);
  async function inspect(event: FormEvent) {
    event.preventDefault();
    if (!file) return;
    setError(""); setResult(null);
    if (file.size > 19 * 1024 * 1024) {
      setError("Choose a backup no larger than 19 MiB.");
      return;
    }
    setBusy(true);
    const controller = new AbortController();
    active.current = controller;
    try {
      const form = new FormData();
      form.append("file", file);
      const response = await fetch("/api/v1/backup/inspect", { method: "POST", headers: authHeaders(), body: form, signal: controller.signal });
      if (response.status === 401) window.dispatchEvent(new Event("sentinel-unauthorized"));
      const data = await response.json();
      if (!response.ok) throw new Error(data?.error?.message || "Could not inspect backup.");
      if (!validateContract(data, "backupInspection")) throw new Error("The hub returned an unexpected inspection response.");
      setResult(data as BackupInspectionResult);
    } catch (err) {
      if (!controller.signal.aborted) setError((err as Error).message || "Could not inspect backup.");
    } finally {
      if (!controller.signal.aborted) setBusy(false);
    }
  }
  return <div className="backup-message">
    <h3>Inspect a backup</h3>
    <p>Run a SQLite quick check and check required core table columns in a backup up to 19 MiB.</p>
    <form className="case-filters" onSubmit={inspect}>
      <label>Backup file<input type="file" accept=".sqlite3,.sqlite,.db" disabled={busy}
        onChange={event => { setFile(event.target.files?.[0] ?? null); setResult(null); setError(""); }} /></label>
      <button disabled={!file || busy}>{busy ? "Inspecting…" : "Inspect backup"}</button>
    </form>
    {error && <p role="alert" className="inline-error">{error}</p>}
    {result && <div role="status">
      <p>SQLite quick check passed · {(result.size_bytes / 1024).toFixed(1)} KiB</p>
      <p>{result.compatible ? "Required core table columns are present." : `Missing or incompatible core tables: ${result.missing_or_incompatible.join(", ")}.`}</p>
      {Object.entries(result.counts).map(([name, count]) => <p key={name}>{name}: {count}</p>)}
    </div>}
  </div>;
}
