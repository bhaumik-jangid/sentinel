import { api } from "./api.js";
import { Badge, ErrorBanner } from "./Badge.jsx";
import { duration, fmtTime } from "./format.js";
import { usePolling } from "./usePolling.js";

function Stat({ label, value, sub, tone }) {
  return (
    <div className={`card stat ${tone || ""}`}>
      <div className="value">{value}</div>
      <div className="label">{label}</div>
      {sub ? <div className="sub">{sub}</div> : null}
    </div>
  );
}

export function OverviewView({ overview }) {
  const h = overview.health;
  const unhealthy = h.unhealthy + h.recovering;
  return (
    <>
      <div className="stats">
        <Stat label="Applications" value={overview.applications} />
        <Stat label="Server containers" value={overview.servers} sub={h.pending + h.unknown ? `${h.pending} pending, ${h.unknown} unknown` : ""} />
        <Stat label="Healthy servers" value={h.healthy} tone="good" />
        <Stat label="Unhealthy servers" value={unhealthy} tone={unhealthy ? "bad" : ""} sub={h.recovering ? `${h.recovering} recovering` : ""} />
        <Stat label="Active incidents" value={overview.active_incidents.length} tone={overview.active_incidents.length ? "bad" : ""} />
      </div>

      <h2>Active incidents</h2>
      {overview.active_incidents.length === 0 ? (
        <p className="muted">None.</p>
      ) : (
        <ul className="plain">
          {overview.active_incidents.map((i) => (
            <li key={i.id}>
              <Badge value={i.result} /> <strong>{i.app_name}</strong> / {i.server_name}, detected {fmtTime(i.detected_at)}
            </li>
          ))}
        </ul>
      )}

      <h2>Recent recovery events</h2>
      {overview.recent_recoveries.length === 0 ? (
        <p className="muted">None yet.</p>
      ) : (
        <ul className="plain">
          {overview.recent_recoveries.map((i) => (
            <li key={i.id}>
              <Badge value={i.result} /> <strong>{i.app_name}</strong> / {i.server_name}, back after {duration(i.detected_at, i.resolved_at)} ({fmtTime(i.resolved_at)})
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

export default function Overview() {
  const { data, error } = usePolling(api.overview);
  return (
    <section>
      <ErrorBanner error={error && `Cannot reach the API: ${error}`} />
      {data ? <OverviewView overview={data} /> : !error && <p className="muted">Loading…</p>}
    </section>
  );
}
