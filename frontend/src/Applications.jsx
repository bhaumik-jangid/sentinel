import { useState } from "react";
import { api } from "./api.js";
import { Badge, ErrorBanner } from "./Badge.jsx";
import { DeploymentTable } from "./Incidents.jsx";
import { BUSY, nameError, serverNames } from "./format.js";
import { usePolling } from "./usePolling.js";

export function AppPreview({ name, count, env }) {
  const valid = name && !nameError(name);
  return (
    <div className="card preview">
      <h3>Deployment preview</h3>
      <dl>
        <dt>Application</dt><dd>{name || "–"}</dd>
        <dt>Web servers</dt><dd>{count}</dd>
        <dt>Environment</dt><dd>{env}</dd>
        <dt>Network</dt><dd>{valid ? `sent-${name}-network` : "–"}</dd>
        <dt>Containers</dt><dd>{valid ? serverNames(name, count).join(", ") : "–"}</dd>
      </dl>
    </div>
  );
}

function CreateForm({ onCreated }) {
  const [name, setName] = useState("");
  const [count, setCount] = useState(2);
  const [env, setEnv] = useState("development");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const problem = nameError(name);

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api.createApp({ name, server_count: count, environment: env });
      onCreated(name);
      setName("");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="create">
      <form className="card" onSubmit={submit}>
        <h3>Create application</h3>
        <label>Application name
          <input value={name} onChange={(e) => setName(e.target.value)} placeholder="my-store" autoComplete="off" />
        </label>
        {problem ? <p className="hint bad">{problem}</p> : null}
        <label>Number of web servers
          <select value={count} onChange={(e) => setCount(Number(e.target.value))}>
            {[1, 2, 3, 4, 5].map((n) => <option key={n} value={n}>{n}</option>)}
          </select>
        </label>
        <label>Environment
          <select value={env} onChange={(e) => setEnv(e.target.value)}>
            <option value="development">development</option>
            <option value="production">production</option>
          </select>
        </label>
        <button type="submit" disabled={busy || !name || !!problem}>{busy ? "Submitting…" : "Deploy"}</button>
        <ErrorBanner error={error} />
      </form>
      <AppPreview name={name} count={count} env={env} />
    </div>
  );
}

function AppRow({ app, selected, onSelect, onChanged, onError }) {
  const [count, setCount] = useState(app.server_count);
  const busy = BUSY.includes(app.status);
  const run = (action) => action().then(onChanged).catch((e) => onError(e.message));
  const last = app.last_deployment;

  return (
    <tr className={selected ? "selected" : ""}>
      <td><button className="link" onClick={() => onSelect(app.name)}>{app.name}</button></td>
      <td><Badge value={app.status} /></td>
      <td>{app.environment}</td>
      <td>
        <input className="count" type="number" min="1" max="5" value={count} disabled={busy}
          onChange={(e) => setCount(Number(e.target.value))} />
        <button disabled={busy || count === app.server_count} onClick={() => run(() => api.scaleApp(app.name, count))}>Scale</button>
      </td>
      <td><a href={`http://127.0.0.1:${app.http_port}/`} target="_blank" rel="noreferrer">:{app.http_port}</a></td>
      <td>{last ? <>{last.action} <Badge value={last.status} /></> : "–"}</td>
      <td>
        <button className="danger" disabled={busy}
          onClick={() => window.confirm(`Delete ${app.name} and all its servers?`) && run(() => api.deleteApp(app.name))}>
          Delete
        </button>
      </td>
    </tr>
  );
}

export function ServerTable({ servers }) {
  if (servers.length === 0) return <p className="muted">No servers yet.</p>;
  const pct = (v) => (v == null ? "–" : `${v}%`);
  return (
    <table>
      <thead>
        <tr><th>Container</th><th>IP</th><th>Health</th><th>Nginx</th><th>HTTP</th><th>CPU</th><th>RAM</th><th>Disk</th><th>Ansible</th></tr>
      </thead>
      <tbody>
        {servers.map((s) => (
          <tr key={s.name}>
            <td>{s.name}</td>
            <td>{s.ip || "–"}</td>
            <td><Badge value={s.health} /></td>
            <td><Badge value={s.services["Nginx process"]} /></td>
            <td><Badge value={s.services.HTTP} /></td>
            <td>{pct(s.metrics.cpu)}</td>
            <td>{pct(s.metrics.memory)}</td>
            <td>{pct(s.metrics.disk)}</td>
            <td><Badge value={s.config_status} /></td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function LogViewer({ id, onClose }) {
  const { data } = usePolling(() => api.deploymentLog(id), 3000, String(id));
  return (
    <div className="card">
      <div className="row"><h3>Deployment {id} log</h3><button className="link" onClick={onClose}>close</button></div>
      <pre>{data ?? "Loading…"}</pre>
    </div>
  );
}

export default function Applications() {
  const [selected, setSelected] = useState(null);
  const [logId, setLogId] = useState(null);
  const [message, setMessage] = useState("");
  const apps = usePolling(api.apps);
  const servers = usePolling(() => (selected ? api.servers(selected) : Promise.resolve([])), 3000, selected || "");
  const deployments = usePolling(() => (selected ? api.deployments(selected) : Promise.resolve([])), 3000, selected || "");
  const current = apps.data?.find((a) => a.name === selected);

  const refreshAll = () => {
    setMessage("");
    apps.refresh();
    servers.refresh();
    deployments.refresh();
  };

  return (
    <section>
      <ErrorBanner error={apps.error && `Cannot reach the API: ${apps.error}`} />
      <CreateForm onCreated={(name) => { setSelected(name); refreshAll(); }} />

      <h2>Applications</h2>
      <ErrorBanner error={message} />
      {apps.data && apps.data.length === 0 ? <p className="muted">No applications yet. Create one above.</p> : null}
      {apps.data && apps.data.length > 0 ? (
        <table>
          <thead>
            <tr><th>Name</th><th>Status</th><th>Environment</th><th>Servers</th><th>HAProxy</th><th>Last deployment</th><th></th></tr>
          </thead>
          <tbody>
            {apps.data.map((a) => (
              <AppRow key={a.name} app={a} selected={a.name === selected} onSelect={(n) => { setSelected(n); setLogId(null); }}
                onChanged={refreshAll} onError={setMessage} />
            ))}
          </tbody>
        </table>
      ) : null}

      {current ? (
        <>
          <h2>Servers of {current.name}</h2>
          {servers.data ? <ServerTable servers={servers.data} /> : <p className="muted">Loading…</p>}
          <h2>Deployments of {current.name}</h2>
          {deployments.data ? <DeploymentTable deployments={deployments.data} onLog={setLogId} /> : null}
          {logId ? <LogViewer id={logId} onClose={() => setLogId(null)} /> : null}
        </>
      ) : null}
    </section>
  );
}
