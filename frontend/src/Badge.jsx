const TONE = {
  good: ["healthy", "running", "succeeded", "recovered", "OK", "configured"],
  bad: ["unhealthy", "failed", "CRITICAL"],
  warn: ["recovering", "deploying", "scaling", "deleting", "pending", "queued", "running…", "WARNING", "PENDING"],
};

export function Badge({ value }) {
  const tone = Object.keys(TONE).find((t) => TONE[t].includes(value)) || "muted";
  return <span className={`badge ${tone}`}>{value ?? "–"}</span>;
}

export function ErrorBanner({ error }) {
  return error ? <p className="error">{error}</p> : null;
}
