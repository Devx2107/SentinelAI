import { useEffect, useRef, useState } from "react";
import { api } from "./api/client";
import { absolute } from "./api/helpers";
import { Panel, State } from "./components";
import { useQuery } from "./hooks";

type TestResult = { id: string; status: string; reason: string; created_at: string; updated_at: string };
type Tests = { mode: string; available: boolean; items: TestResult[] };
const labels: Record<string, string> = {
  queued: "Queued, awaiting an outcome", delivered: "Accepted by Telegram", failed: "Delivery failed", dropped: "Removed from sender queue",
};

export function NotificationTest() {
  const query = useQuery<Tests>("/notifications/tests");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const pending = useRef<string | null>(null);
  const hasQueued = !!query.data?.items.some(item => item.status === "queued");
  useEffect(() => {
    if (!hasQueued) return;
    const start = Date.now();
    const timer = setInterval(() => {
      if (Date.now() - start >= 60000) clearInterval(timer);
      else query.reload();
    }, 5000);
    return () => clearInterval(timer);
  }, [hasQueued, query.reload]);
  function requestId() {
    let id = pending.current;
    try { id = id || sessionStorage.getItem("sentinel-notification-test"); } catch { /* storage is optional */ }
    if (!id) id = Array.from(crypto.getRandomValues(new Uint8Array(16)), byte => byte.toString(16).padStart(2, "0")).join("");
    pending.current = id;
    try { sessionStorage.setItem("sentinel-notification-test", id); } catch { /* keep the ID in memory */ }
    return id;
  }
  async function send() {
    if (!window.confirm("Send a test message to the configured Telegram destination?")) return;
    setBusy(true); setError("");
    try {
      await api<TestResult>("/notifications/tests", { method: "POST", body: JSON.stringify({ request_id: requestId(), confirm: true }) });
      pending.current = null;
      try { sessionStorage.removeItem("sentinel-notification-test"); } catch { /* storage is optional */ }
      query.reload();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return <Panel title="Test notification" aside={<button onClick={query.reload} disabled={busy}>Refresh</button>}>
    <p>Send a fixed test message to the configured Telegram destination and check its outcome.</p>
    <State loading={!query.data && query.loading} error={query.error} hasData={!!query.data} retry={query.reload}>
      {query.data && <>
        {!query.data.available && <p>Test delivery is available when the live Telegram sender is configured.</p>}
        <button className="primary" type="button" disabled={!query.data.available || busy || query.loading} onClick={send}>
          {busy ? "Queueing…" : "Send test notification"}
        </button>
        <p className="muted">Telegram acceptance does not confirm that the recipient read the message. Queued tests may remain unresolved after a restart.</p>
        {!query.data.items.length && <p>No test notifications recorded.</p>}
        {query.data.items.map(item => <div className="case-event" key={item.id}>
          <div className="case-event-text"><strong>{labels[item.status] || "Unknown outcome"}</strong>
            <small>{absolute(item.created_at)}{item.reason ? ` · ${item.reason.replaceAll("_", " ")}` : ""}</small></div>
        </div>)}
      </>}
    </State>
    {error && <p className="inline-error" role="alert">{error}</p>}
  </Panel>;
}
