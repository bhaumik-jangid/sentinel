import { useState } from "react";
import { api } from "./api.js";
import { Badge, ErrorBanner } from "./Badge.jsx";
import { DeploymentTable } from "./Incidents.jsx";
import { BUSY, fmtTime, nameError, serverNames } from "./format.js";
import { useConfig } from "./useConfig.js";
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
        <button disabled={busy} title="Run the idempotent deploy again: puts every server back to the configured state"
          onClick={() => run(() => api.redeploy(app.name))}>Reapply</button>{" "}
        <button className="danger" disabled={busy}
          onClick={() => window.confirm(`Delete ${app.name} and all its servers?`) && run(() => api.deleteApp(app.name))}>
          Delete
        </button>
      </td>
    </tr>
  );
}

const CHECK_ORDER = ["Nginx process", "HTTP", "CPU", "Memory", "Disk"];

// What Nagios knows about each check of one server, including its retry counter.
export function CheckTable({ checks }) {
  const names = [...CHECK_ORDER.filter((n) => n in checks), ...Object.keys(checks).filter((n) => !CHECK_ORDER.includes(n))];
  if (names.length === 0) return <p className="muted">Nagios has not reported on this server yet.</p>;
  return (
    <table className="inner">
      <thead>
        <tr><th>Check</th><th>State</th><th>Attempt</th><th>Nagios output</th><th>Last check</th><th>Next check</th></tr>
      </thead>
      <tbody>
        {names.map((n) => {
          const c = checks[n];
          return (
            <tr key={n}>
              <td>{n}</td>
              <td><Badge value={c.state} /> <span className="muted">{c.hard ? "HARD" : "SOFT"}</span></td>
              <td>{c.attempt}</td>
              <td>{c.output || "–"}</td>
              <td>{fmtTime(c.last_check)}</td>
              <td>{fmtTime(c.next_check)}</td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

export function ServerTable({ servers, nagiosUrl, initiallyOpen = [] }) {
  const [open, setOpen] = useState(() => new Set(initiallyOpen));
  if (servers.length === 0) return <p className="muted">No servers yet.</p>;
  const pct = (v) => (v == null ? "–" : `${v}%`);
  const toggle = (name) => setOpen((prev) => {
    const next = new Set(prev);
    next.has(name) ? next.delete(name) : next.add(name);
    return next;
  });
  return (
    <>
      <p className="muted">Click a server to see what Nagios sees: each check, its retry counter (SOFT until confirmed, then HARD) and its output.</p>
      <table>
        <thead>
          <tr><th>Container</th><th>IP</th><th>Health</th><th>Nginx</th><th>HTTP</th><th>CPU</th><th>RAM</th><th>Disk</th><th>Ansible</th></tr>
        </thead>
        <tbody>
          {servers.flatMap((s) => [
            <tr key={s.name} className="clickable" onClick={() => toggle(s.name)}>
              <td><span className="chev">{open.has(s.name) ? "▾" : "▸"}</span> {s.name}</td>
              <td>{s.ip || "–"}</td>
              <td><Badge value={s.health} /></td>
              <td><Badge value={s.services["Nginx process"]} /></td>
              <td><Badge value={s.services.HTTP} /></td>
              <td>{pct(s.metrics.cpu)}</td>
              <td>{pct(s.metrics.memory)}</td>
              <td>{pct(s.metrics.disk)}</td>
              <td><Badge value={s.config_status} /></td>
            </tr>,
            open.has(s.name) ? (
              <tr key={`${s.name}-detail`} className="detail">
                <td colSpan={9}>
                  <CheckTable checks={s.checks || {}} />
                  {nagiosUrl ? (
                    <p><a href={`${nagiosUrl}cgi-bin/extinfo.cgi?type=1&host=${encodeURIComponent(s.name)}`} target="_blank" rel="noreferrer">Open this server in Nagios ↗</a></p>
                  ) : null}
                </td>
              </tr>
            ) : null,
          ])}
        </tbody>
      </table>
    </>
  );
}

// Result of a load-balancing test: how many of the requests each server answered.
export function LoadBars({ result }) {
  const names = [...new Set([...result.expected, ...Object.keys(result.by_server)])];
  const max = Math.max(1, ...Object.values(result.by_server));
  return (
    <div>
      <p>{result.answered} of {result.requests} requests answered{result.failed ? `, ${result.failed} failed` : ""}.</p>
      {names.map((n) => {
        const count = result.by_server[n] || 0;
        return (
          <div className="bar-row" key={n}>
            <span className="bar-name">{n}</span>
            <span className="bar"><span className={count ? "fill" : "fill zero"} style={{ width: `${(count / max) * 100}%` }} /></span>
            <span className="bar-count">{count}</span>
          </div>
        );
      })}
      {result.silent.length > 0 ? (
        <p className="error">No answer from {result.silent.join(", ")}: not in the load balancer's rotation (unhealthy or down).</p>
      ) : (
        <p className="ok">Every server answered.</p>
      )}
    </div>
  );
}

function LoadTest({ name }) {
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function run() {
    setBusy(true);
    setError("");
    try {
      setResult(await api.probe(name, 12));
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="card">
      <p className="muted">
        A browser can look stuck on one server because it caches the page. This test sends 12 separate requests through the load balancer
        and counts which server answered each.
      </p>
      <button onClick={run} disabled={busy}>{busy ? "Testing…" : "Send 12 requests"}</button>
      <ErrorBanner error={error} />
      {result ? <LoadBars result={result} /> : null}
    </div>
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
  const links = useConfig();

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
          <h2>Load balancing of {current.name}</h2>
          {current.status === "running" ? <LoadTest name={current.name} /> : <p className="muted">Available once the application is running.</p>}
          <h2>Servers of {current.name}</h2>
          {servers.data ? <ServerTable servers={servers.data} nagiosUrl={links.nagios_ui} /> : <p className="muted">Loading…</p>}
          <h2>Deployments of {current.name}</h2>
          {deployments.data ? <DeploymentTable deployments={deployments.data} onLog={setLogId} /> : null}
          {logId ? <LogViewer id={logId} onClose={() => setLogId(null)} /> : null}
        </>
      ) : null}
    </section>
  );
}
