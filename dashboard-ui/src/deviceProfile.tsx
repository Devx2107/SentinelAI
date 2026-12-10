import { useState, type FormEvent } from "react";
import { api } from "./api/client";
import { Panel, State } from "./components";
import { useQuery } from "./hooks";

type Profile = { display_name: string; location: string; notes: string; revision: number; updated_at: string | null };

function ProfileForm({ nodeId, profile, saved }: { nodeId: string; profile: Profile; saved: () => void }) {
  const [name, setName] = useState(profile.display_name);
  const [location, setLocation] = useState(profile.location);
  const [notes, setNotes] = useState(profile.notes);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function save(event: FormEvent) {
    event.preventDefault();
    setBusy(true); setError("");
    try {
      await api(`/devices/${encodeURIComponent(nodeId)}/profile`, {
        method: "PATCH", body: JSON.stringify({ display_name: name, location, notes, revision: profile.revision }),
      });
      saved();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return <form className="case-form" onSubmit={save}>
    <label>Display name<input maxLength={80} value={name} onChange={event => setName(event.target.value)} /></label>
    <label>Location<input maxLength={80} value={location} onChange={event => setLocation(event.target.value)} /></label>
    <label>Device notes<textarea maxLength={1000} rows={3} value={notes} onChange={event => setNotes(event.target.value)} /></label>
    {error && <p className="inline-error" role="alert">{error}</p>}
    <button className="primary" disabled={busy || (name === profile.display_name && location === profile.location && notes === profile.notes)}>
      {busy ? "Saving…" : "Save device profile"}
    </button>
  </form>;
}

export function DeviceProfile({ nodeId }: { nodeId: string }) {
  const query = useQuery<Profile>(`/devices/${encodeURIComponent(nodeId)}/profile`);
  return <Panel title="Device profile">
    <p className="muted">Names, locations and notes are shared on this hub.</p>
    <State loading={!query.data && query.loading} error={query.error} hasData={!!query.data} retry={query.reload}>
      {query.data && <ProfileForm key={query.data.revision} nodeId={nodeId} profile={query.data} saved={query.reload} />}
    </State>
  </Panel>;
}
