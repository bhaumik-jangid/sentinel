// Thin wrapper over the Sentinel API. Errors carry the server's message (e.g. "application is scaling...").
async function request(method, path, body) {
  const res = await fetch(path, {
    method,
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
  return data;
}

export const api = {
  config: () => request("GET", "/api/config"),
  overview: () => request("GET", "/api/overview"),
  apps: () => request("GET", "/api/apps"),
  servers: (name) => request("GET", `/api/apps/${name}/servers`),
  createApp: (body) => request("POST", "/api/apps", body),
  scaleApp: (name, count) => request("PATCH", `/api/apps/${name}`, { server_count: count }),
  deleteApp: (name) => request("DELETE", `/api/apps/${name}`),
  redeploy: (name) => request("POST", `/api/apps/${name}/redeploy`),
  probe: (name, requests = 12) => request("POST", `/api/apps/${name}/probe`, { requests }),
  incidents: () => request("GET", "/api/incidents"),
  deployments: (app) => request("GET", `/api/deployments${app ? `?app=${encodeURIComponent(app)}` : ""}`),
  deploymentLog: async (id) => {
    const res = await fetch(`/api/deployments/${id}/log`);
    return res.ok ? res.text() : "(no log)";
  },
};
