import { renderToStaticMarkup as html } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "./api.js";
import { AppPreview, CheckTable, LoadBars, ServerTable } from "./Applications.jsx";
import { duration, nameError, serverNames } from "./format.js";
import { DeploymentTable, IncidentTable } from "./Incidents.jsx";
import { OverviewView } from "./Overview.jsx";

afterEach(() => vi.unstubAllGlobals());

const overview = {
  applications: 2, servers: 5,
  health: { healthy: 3, unhealthy: 1, recovering: 1, pending: 0, unknown: 0 },
  active_incidents: [{ id: 7, app_name: "shop", server_name: "sent-shop-web-02", result: "failed", detected_at: "2026-01-01T10:00:00Z" }],
  recent_recoveries: [{ id: 6, app_name: "blog", server_name: "sent-blog-web-01", result: "recovered", detected_at: "2026-01-01T09:00:00Z", resolved_at: "2026-01-01T09:00:09Z" }],
};

describe("OverviewView", () => {
  it("shows the five headline numbers and treats recovering as unhealthy", () => {
    const out = html(<OverviewView overview={overview} />);
    expect(out).toContain("Applications");
    expect(out).toMatch(/<div class="value">5<\/div><div class="label">Server containers/);
    expect(out).toMatch(/<div class="value">3<\/div><div class="label">Healthy servers/);
    expect(out).toMatch(/<div class="value">2<\/div><div class="label">Unhealthy servers/); // 1 unhealthy + 1 recovering
    expect(out).toContain("1 recovering");
    expect(out).toMatch(/<div class="value">1<\/div><div class="label">Active incidents/);
  });
  it("lists the active incident and the recent recovery", () => {
    const out = html(<OverviewView overview={overview} />);
    expect(out).toContain("sent-shop-web-02");
    expect(out).toContain("badge bad");
    expect(out).toContain("back after 9s");
  });
  it("says so when there is nothing to show", () => {
    const out = html(<OverviewView overview={{ ...overview, active_incidents: [], recent_recoveries: [] }} />);
    expect(out).toContain("None.");
    expect(out).toContain("None yet.");
  });
});

describe("ServerTable", () => {
  const server = { name: "sent-shop-web-01", ip: "172.18.0.2", ssh_port: 2011, config_status: "configured", health: "healthy",
    services: { "Nginx process": "OK", HTTP: "OK", CPU: "OK" }, metrics: { cpu: 7, memory: 62, disk: null } };
  it("shows container, IP, statuses and metrics", () => {
    const out = html(<ServerTable servers={[server]} />);
    for (const text of ["sent-shop-web-01", "172.18.0.2", "7%", "62%", "configured"]) expect(out).toContain(text);
    expect(out).toContain("badge good");
    expect(out).toContain("–"); // missing disk metric
  });
  it("copes with a server Nagios has not reported yet", () => {
    const out = html(<ServerTable servers={[{ ...server, ip: null, health: "unknown", services: {}, metrics: {} }]} />);
    expect(out).toContain("badge muted");
  });
  it("shows a message with no servers", () => {
    expect(html(<ServerTable servers={[]} />)).toContain("No servers yet");
  });
});

describe("AppPreview", () => {
  it("lists the containers and network the deploy will create", () => {
    const out = html(<AppPreview name="my-store" count={3} env="production" />);
    expect(out).toContain("sent-my-store-network");
    expect(out).toContain("sent-my-store-web-01, sent-my-store-web-02, sent-my-store-web-03");
  });
  it("shows nothing derived from an invalid name", () => {
    expect(html(<AppPreview name="Bad Name" count={2} env="development" />)).not.toContain("sent-Bad");
  });
});

describe("incident and deployment tables", () => {
  it("shows result and how long recovery took", () => {
    const out = html(<IncidentTable incidents={[{ id: 1, app_name: "a1", server_name: "sent-a1-web-01", detected_at: "2026-01-01T10:00:00Z", resolved_at: "2026-01-01T10:01:05Z", recovery_action: "restart nginx", result: "recovered" }]} />);
    expect(out).toContain("restart nginx");
    expect(out).toContain("1m 5s");
    expect(out).toContain("badge good");
  });
  it("offers a log link only when a handler is given", () => {
    const d = [{ id: 3, app_name: "a1", action: "create", status: "failed", started_at: "2026-01-01T10:00:00Z", finished_at: null }];
    expect(html(<DeploymentTable deployments={d} onLog={() => {}} />)).toContain(">log<");
    expect(html(<DeploymentTable deployments={d} />)).not.toContain(">log<");
  });
});

describe("helpers", () => {
  it("validates names like the API does", () => {
    expect(nameError("my-store")).toBe("");
    expect(nameError("")).toBe("");
    for (const bad of ["A", "a", "1abc", "has space", "x".repeat(22), "default", "infra"]) expect(nameError(bad)).not.toBe("");
  });
  it("builds container names and durations", () => {
    expect(serverNames("shop", 2)).toEqual(["sent-shop-web-01", "sent-shop-web-02"]);
    expect(duration("2026-01-01T10:00:00Z", "2026-01-01T10:00:09Z")).toBe("9s");
    expect(duration("2026-01-01T10:00:00Z", null)).toBe("–");
  });
});

describe("api client", () => {
  it("sends scale requests as PATCH with the new count", async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, json: async () => ({ deployment_id: 1 }) });
    vi.stubGlobal("fetch", fetchMock);
    await api.scaleApp("shop", 4);
    const [url, opts] = fetchMock.mock.calls[0];
    expect(url).toBe("/api/apps/shop");
    expect(opts.method).toBe("PATCH");
    expect(JSON.parse(opts.body)).toEqual({ server_count: 4 });
  });
  it("turns an error response into an Error with the server's message", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false, status: 409, json: async () => ({ error: "application is scaling; wait for it to finish" }) }));
    await expect(api.deleteApp("shop")).rejects.toThrow("application is scaling");
  });
});

describe("Nagios check details", () => {
  const checks = {
    Disk: { state: "OK", hard: true, attempt: "1/3", output: "OK - disk 60%", last_check: "2026-01-01T10:00:00Z", next_check: "2026-01-01T10:01:00Z" },
    "Nginx process": { state: "CRITICAL", hard: false, attempt: "2/3", output: "CRITICAL - nginx not running", last_check: "2026-01-01T10:00:00Z", next_check: "2026-01-01T10:00:15Z" },
  };
  it("shows state, SOFT/HARD, retry counter and Nagios's own output, important checks first", () => {
    const out = html(<CheckTable checks={checks} />);
    expect(out.indexOf("Nginx process")).toBeLessThan(out.indexOf("Disk"));
    expect(out).toContain("2/3");
    expect(out).toContain("SOFT");
    expect(out).toContain("HARD");
    expect(out).toContain("CRITICAL - nginx not running");
    expect(out).toContain("badge bad");
  });
  it("says so when Nagios has no data yet", () => {
    expect(html(<CheckTable checks={{}} />)).toContain("has not reported");
  });
  it("expands a server to its checks and links to its Nagios page", () => {
    const server = { name: "sent-shop-web-01", ip: "172.18.0.2", config_status: "configured", health: "unhealthy", services: {}, metrics: {}, checks };
    const closed = html(<ServerTable servers={[server]} nagiosUrl="http://127.0.0.1:8080/nagios4/" />);
    expect(closed).not.toContain("Nagios output");
    const open = html(<ServerTable servers={[server]} nagiosUrl="http://127.0.0.1:8080/nagios4/" initiallyOpen={["sent-shop-web-01"]} />);
    expect(open).toContain("Nagios output");
    expect(open).toContain("extinfo.cgi?type=1&amp;host=sent-shop-web-01");
  });
});

describe("LoadBars", () => {
  const base = { requests: 12, answered: 12, failed: 0, by_server: { a: 6, b: 6 }, expected: ["a", "b"], silent: [] };
  it("shows each server's share and confirms all answered", () => {
    const out = html(<LoadBars result={base} />);
    expect(out).toContain("12 of 12 requests answered");
    expect(out).toContain("Every server answered");
    expect(out).toContain("width:100%");
  });
  it("names servers that never answered", () => {
    const out = html(<LoadBars result={{ ...base, answered: 10, failed: 2, by_server: { a: 10 }, silent: ["b"] }} />);
    expect(out).toContain("2 failed");
    expect(out).toContain("No answer from b");
    expect(out).toContain("fill zero");
  });
});
