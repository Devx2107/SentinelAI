import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api } from "./api/client";
import { absolute } from "./api/helpers";
import type { Device } from "./api/types";
import { Panel, Pill, State } from "./components";
import { useQuery } from "./hooks";

type Member = Device & { display_name: string; location: string };
type Group = { id: number; name: string; description: string; archived: boolean; revision: number; updated_at: string; devices: Member[] };

function GroupForm({ item, close }: { item: Group | null; close: (saved: boolean) => void }) {
  const fleet = useQuery<{ devices: Member[] }>("/fleet-health");
  const [name, setName] = useState(item?.name ?? "");
  const [description, setDescription] = useState(item?.description ?? "");
  const [archived, setArchived] = useState(item?.archived ?? false);
  const [selected, setSelected] = useState(item?.devices.map(device => device.node_id) ?? []);
  const [search, setSearch] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const initial = item?.devices.map(device => device.node_id) ?? [];
  const dirty = name !== (item?.name ?? "") || description !== (item?.description ?? "") || archived !== (item?.archived ?? false)
    || [...selected].sort().join("\u0000") !== [...initial].sort().join("\u0000");
  async function save(event: FormEvent) {
    event.preventDefault();
    setBusy(true); setError("");
    try {
      await api(item ? `/device-groups/${item.id}` : "/device-groups", {
        method: item ? "PATCH" : "POST",
        body: JSON.stringify({ name, description, archived, node_ids: selected, ...(item ? { revision: item.revision } : {}) }),
      });
      close(true);
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  }
  const devices = (fleet.data?.devices ?? []).filter(device =>
    [device.node_id, device.display_name, device.location].some(value => value.toLowerCase().includes(search.trim().toLowerCase())));
  return <Panel title={item ? "Edit device group" : "New device group"}>
    <form className="case-form" onSubmit={save}>
      <label>Group name<input required maxLength={80} value={name} onChange={event => setName(event.target.value)} /></label>
      <label>Description<textarea rows={3} maxLength={500} value={description} onChange={event => setDescription(event.target.value)} /></label>
      <label><input type="checkbox" checked={archived} onChange={event => setArchived(event.target.checked)} /> Archived</label>
      <label>Find devices<input value={search} onChange={event => setSearch(event.target.value)} /></label>
      <p>{selected.length}/100 devices selected</p>
      <State loading={!fleet.data && fleet.loading} error={fleet.error} hasData={!!fleet.data} retry={fleet.reload}>
        {fleet.data && !devices.length && <p>No matching devices.</p>}
        {devices.map(device => <label className="case-event" key={device.node_id}>
          <input type="checkbox" checked={selected.includes(device.node_id)}
            disabled={busy || (!selected.includes(device.node_id) && selected.length >= 100)}
            onChange={event => setSelected(previous => event.target.checked
              ? [...previous, device.node_id] : previous.filter(node => node !== device.node_id))} />
          <span>{device.display_name || device.node_id} · {device.node_id}{device.location ? ` · ${device.location}` : ""}</span>
          <Pill value={device.effective_status} />
        </label>)}
      </State>
      {error && <p className="inline-error" role="alert">{error}</p>}
      <div className="review-actions">
        <button className="primary" disabled={busy || !name.trim() || !fleet.data || fleet.loading}>Save group</button>
        <button type="button" disabled={busy} onClick={() => { if (!dirty || window.confirm("Discard unsaved group changes?")) close(false); }}>Cancel</button>
      </div>
    </form>
  </Panel>;
}

export function DeviceGroupsPage() {
  const query = useQuery<{ generated_at: string; groups: Group[] }>("/device-groups");
  const [editing, setEditing] = useState<Group | null | undefined>(undefined);
  const [archived, setArchived] = useState(false);
  const [notice, setNotice] = useState("");
  if (editing !== undefined) return <GroupForm item={editing} close={saved => {
    setEditing(undefined); setNotice(saved ? "Group saved." : ""); query.reload();
  }} />;
  const groups = query.data?.groups.filter(group => group.archived === archived) ?? [];
  return <>
    <Link to="/devices">← Devices</Link>
    <div className="review-heading"><div><h1>Device groups</h1><p>Organize devices by area or purpose.</p></div>
      <div className="review-actions"><button onClick={query.reload}>Refresh</button>
        <button className="primary" onClick={() => setEditing(null)} disabled={(query.data?.groups.length ?? 0) >= 50}>New group</button></div>
    </div>
    {query.data && <p className="muted">Snapshot {absolute(query.data.generated_at)} · {query.data.groups.length}/50 groups</p>}
    {notice && <p role="status">{notice}</p>}
    <div className="review-tabs"><button aria-pressed={!archived} onClick={() => setArchived(false)}>Active</button>
      <button aria-pressed={archived} onClick={() => setArchived(true)}>Archived</button></div>
    <State loading={!query.data && query.loading} error={query.error} hasData={!!query.data} retry={query.reload}>
      {query.data && !groups.length && <p>No groups in this view.</p>}
      {groups.map(group => <Panel title={group.name} key={group.id} aside={<button onClick={() => setEditing(group)}>Edit group</button>}>
        {group.description && <p>{group.description}</p>}
        <p>{group.devices.length} devices · {group.devices.filter(device => device.effective_status === "online").length} online · {group.devices.filter(device => device.effective_status === "stale").length} stale · {group.devices.filter(device => device.effective_status === "offline").length} offline</p>
        {!group.devices.length && <p>No devices in this group.</p>}
        {group.devices.map(device => <Link className="case-row" key={device.node_id} to={"/devices/" + encodeURIComponent(device.node_id)}>
          <strong>{device.display_name || device.node_id}</strong><span>{device.location || device.node_id}</span><Pill value={device.effective_status} />
        </Link>)}
      </Panel>)}
    </State>
  </>;
}
