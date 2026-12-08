// @vitest-environment jsdom
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import App from "./App.jsx";

const overview = {
  applications: 1, servers: 2, health: { healthy: 2, unhealthy: 0, recovering: 0, pending: 0, unknown: 0 },
  active_incidents: [], recent_recoveries: [],
};
const shop = { name: "shop", server_count: 2, environment: "development", status: "running", http_port: 8001,
  created_at: "2026-01-01T10:00:00Z", last_deployment: { id: 1, action: "create", status: "succeeded" } };
const servers = [1, 2].map((n) => ({ name: `sent-shop-web-0${n}`, ip: `172.18.0.${n + 1}`, ssh_port: 2010 + n, config_status: "configured",
  health: "healthy", services: { "Nginx process": "OK", HTTP: "OK" }, metrics: { cpu: 5, memory: 40, disk: 60 },
  checks: { "Nginx process": { state: "OK", hard: true, attempt: "1/3", output: "OK - nginx running", last_check: "2026-01-01T10:00:00Z", next_check: "2026-01-01T10:00:30Z" } } }));

let calls;
beforeEach(() => {
  calls = [];
  vi.stubGlobal("window", Object.assign(window, { confirm: vi.fn(() => true) }));
  vi.stubGlobal("fetch", vi.fn(async (url, opts = {}) => {
    const method = opts.method || "GET";
    calls.push({ url, method, body: opts.body ? JSON.parse(opts.body) : null });
    const ok = (data, status = 200) => ({ ok: status < 400, status, json: async () => data, text: async () => "" });
    if (url === "/api/overview") return ok(overview);
    if (url === "/api/config") return ok({ nagios_ui: "http://127.0.0.1:8080/nagios4/", haproxy_stats: "http://127.0.0.1:8404/" });
    if (url === "/api/apps/shop/probe") return ok({ requests: 12, answered: 8, failed: 4, by_server: { "sent-shop-web-01": 8 }, expected: ["sent-shop-web-01", "sent-shop-web-02"], silent: ["sent-shop-web-02"] });
    if (url === "/api/apps/shop/redeploy") return ok({ deployment_id: 4, app: shop }, 202);
    if (url === "/api/apps" && method === "GET") return ok([shop]);
    if (url === "/api/apps" && method === "POST") return ok({ deployment_id: 2, app: shop }, 202);
    if (url === "/api/apps/shop/servers") return ok(servers);
    if (url.startsWith("/api/deployments")) return ok([{ id: 1, app_name: "shop", action: "create", status: "succeeded", started_at: "2026-01-01T10:00:00Z", finished_at: "2026-01-01T10:01:00Z" }]);
    if (url === "/api/incidents") return ok([]);
    if (url === "/api/apps/shop" && method === "PATCH") return ok({ deployment_id: 3, app: shop }, 202);
    if (url === "/api/apps/shop" && method === "DELETE") return ok({ error: "application is scaling; wait for it to finish" }, 409);
    return ok({ error: "not found" }, 404);
  }));
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

it("loads the overview from the API", async () => {
  render(<App />);
  expect(await screen.findByText("Healthy servers")).toBeTruthy();
  expect(calls.some((c) => c.url === "/api/overview")).toBe(true);
});

it("shows an error banner when the API is unreachable", async () => {
  fetch.mockRejectedValue(new Error("Failed to fetch"));
  render(<App />);
  expect(await screen.findByText(/Cannot reach the API: Failed to fetch/)).toBeTruthy();
});

it("lists applications and shows a selected app's servers", async () => {
  const user = userEvent.setup();
  render(<App />);
  await user.click(screen.getByRole("button", { name: "Applications" }));
  await user.click(await screen.findByRole("button", { name: "shop" }));
  expect(await screen.findByText("Servers of shop")).toBeTruthy();
  expect(await screen.findByText("172.18.0.2")).toBeTruthy();
  expect(screen.getByText("sent-shop-web-02")).toBeTruthy();
});

it("validates the name, previews the deployment and posts the form", async () => {
  const user = userEvent.setup();
  render(<App />);
  await user.click(screen.getByRole("button", { name: "Applications" }));
  const deploy = await screen.findByRole("button", { name: "Deploy" });
  expect(deploy.disabled).toBe(true);

  await user.type(screen.getByPlaceholderText("my-store"), "Bad Name");
  expect(screen.getByText(/lowercase letters, digits, hyphens/)).toBeTruthy();
  expect(deploy.disabled).toBe(true);

  await user.clear(screen.getByPlaceholderText("my-store"));
  await user.type(screen.getByPlaceholderText("my-store"), "my-store");
  await user.selectOptions(screen.getByLabelText(/Number of web servers/), "3");
  expect(screen.getByText(/sent-my-store-web-01, sent-my-store-web-02, sent-my-store-web-03/)).toBeTruthy();

  await user.click(deploy);
  await waitFor(() => expect(calls.find((c) => c.method === "POST")).toBeTruthy());
  expect(calls.find((c) => c.method === "POST").body).toEqual({ name: "my-store", server_count: 3, environment: "development" });
});

it("scales an application and reports a refused delete", async () => {
  const user = userEvent.setup();
  render(<App />);
  await user.click(screen.getByRole("button", { name: "Applications" }));
  const row = (await screen.findByRole("button", { name: "shop" })).closest("tr");
  const scale = within(row).getByRole("button", { name: "Scale" });
  expect(scale.disabled).toBe(true); // count unchanged

  await user.clear(within(row).getByRole("spinbutton"));
  await user.type(within(row).getByRole("spinbutton"), "4");
  await user.click(scale);
  await waitFor(() => expect(calls.find((c) => c.method === "PATCH")).toBeTruthy());
  expect(calls.find((c) => c.method === "PATCH").body).toEqual({ server_count: 4 });

  await user.click(within(row).getByRole("button", { name: "Delete" }));
  expect(await screen.findByText(/application is scaling/)).toBeTruthy();
});

it("links to Nagios and HAProxy from every page", async () => {
  render(<App />);
  const nagios = await screen.findByRole("link", { name: /Nagios/ });
  await waitFor(() => expect(nagios.getAttribute("href")).toBe("http://127.0.0.1:8080/nagios4/"));
  expect(screen.getByRole("link", { name: /HAProxy/ }).getAttribute("href")).toBe("http://127.0.0.1:8404/");
});

it("expands a server to show what Nagios sees", async () => {
  const user = userEvent.setup();
  render(<App />);
  await user.click(screen.getByRole("button", { name: "Applications" }));
  await user.click(await screen.findByRole("button", { name: "shop" }));
  await user.click(await screen.findByText("sent-shop-web-01"));
  expect(await screen.findByText("OK - nginx running")).toBeTruthy();
  expect(screen.getByText("Open this server in Nagios ↗").getAttribute("href")).toContain("host=sent-shop-web-01");
});

it("tests load balancing and names the server that is not in rotation", async () => {
  const user = userEvent.setup();
  render(<App />);
  await user.click(screen.getByRole("button", { name: "Applications" }));
  await user.click(await screen.findByRole("button", { name: "shop" }));
  await user.click(await screen.findByRole("button", { name: "Send 12 requests" }));
  expect(await screen.findByText(/8 of 12 requests answered, 4 failed/)).toBeTruthy();
  expect(screen.getByText(/No answer from sent-shop-web-02/)).toBeTruthy();
  expect(calls.find((c) => c.url === "/api/apps/shop/probe").body).toEqual({ requests: 12 });
});

it("reapplies an application's configuration", async () => {
  const user = userEvent.setup();
  render(<App />);
  await user.click(screen.getByRole("button", { name: "Applications" }));
  const row = (await screen.findByRole("button", { name: "shop" })).closest("tr");
  await user.click(within(row).getByRole("button", { name: "Reapply" }));
  await waitFor(() => expect(calls.find((c) => c.url === "/api/apps/shop/redeploy")).toBeTruthy());
});
