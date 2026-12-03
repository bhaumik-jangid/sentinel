import { api } from "./api.js";
import { Badge, ErrorBanner } from "./Badge.jsx";
import { duration, fmtTime } from "./format.js";
import { usePolling } from "./usePolling.js";

export function IncidentTable({ incidents }) {
  if (incidents.length === 0) return <p className="muted">No incidents recorded.</p>;
  return (
    <table>
      <thead>
        <tr><th>Detected</th><th>Application</th><th>Server</th><th>Recovery action</th><th>Result</th><th>Took</th></tr>
      </thead>
      <tbody>
        {incidents.map((i) => (
          <tr key={i.id}>
            <td>{fmtTime(i.detected_at)}</td>
            <td>{i.app_name}</td>
            <td>{i.server_name}</td>
            <td>{i.recovery_action || "–"}</td>
            <td><Badge value={i.result} /></td>
            <td>{duration(i.detected_at, i.resolved_at)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function DeploymentTable({ deployments, onLog }) {
  if (deployments.length === 0) return <p className="muted">No deployments yet.</p>;
  return (
    <table>
      <thead>
        <tr><th>Started</th><th>Application</th><th>Action</th><th>Status</th><th>Took</th><th></th></tr>
      </thead>
      <tbody>
        {deployments.map((d) => (
          <tr key={d.id}>
            <td>{fmtTime(d.started_at)}</td>
            <td>{d.app_name}</td>
            <td>{d.action}</td>
            <td><Badge value={d.status} /></td>
            <td>{duration(d.started_at, d.finished_at)}</td>
            <td>{onLog ? <button className="link" onClick={() => onLog(d.id)}>log</button> : null}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export default function Incidents() {
  const incidents = usePolling(api.incidents);
  const deployments = usePolling(() => api.deployments());
  return (
    <section>
      <ErrorBanner error={incidents.error && `Cannot reach the API: ${incidents.error}`} />
      <h2>Incidents and recovery</h2>
      {incidents.data && <IncidentTable incidents={incidents.data} />}
      <h2>Deployment history</h2>
      {deployments.data && <DeploymentTable deployments={deployments.data} />}
    </section>
  );
}
