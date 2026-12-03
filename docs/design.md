# Sentinel: Design (Phase 1)

## Decisions
| # | Decision |
|---|---|
| D1 | Provider is local Docker. Terraform owns network and containers; Ansible owns everything inside them. |
| D2 | Ansible reaches containers over SSH. Image `sent-webserver` = Ubuntu + openssh + `ansible` user with key auth. Nginx is installed by Ansible, not baked into the image. |
| D3 | Flask and Ansible deploy runs execute on the host. Inventory uses `127.0.0.1` plus a published SSH port. |
| D4 | `sent-nagios` and `sent-haproxy` are containers attached to every app network. Nagios has ansible-core and uses a second inventory with container names on port 22. |
| D5 | Terraform state is one workspace per app, so scaling or deleting one app cannot touch another. |
| D6 | Flask shells out to `terraform`, `ansible-playbook`, `docker` with argument lists, never a shell string. |
| D7 | SQLite is the source of truth for app and port allocation. Terraform and inventories are generated from it. |
| D8 | HAProxy gives each app its own host port; no host-header routing. |

## Naming
| Thing | Pattern | Example |
|---|---|---|
| Image | `sent-webserver`, `sent-nagios`, `sent-haproxy` | |
| Network | `sent-<app>-network` | `sent-my-store-network` |
| Web container | `sent-<app>-web-<NN>` | `sent-my-store-web-02` |
| Infra container | `sent-nagios`, `sent-haproxy` | |
| Label | `sent.app=<app>` | |
| App name rule | `^[a-z][a-z0-9-]{1,20}$` | |

## Ports (host side, allocated from `app.id`)
- SSH: `2000 + app.id*10 + n` (n = server number 1 to 9)
- HAProxy app port: `8000 + app.id`
- Server count limit: 1 to 5.
- Nagios UI: 8080. HAProxy stats: 8404. Flask: 5000. Vite: 5173.

## Data model (SQLite)
```
applications(id PK, name UNIQUE, server_count, environment, status, created_at)
servers(id PK, app_id FK, name UNIQUE, ssh_port, ip, status, config_status)
deployments(id PK, app_id FK, action, status, log_path, started_at, finished_at)
incidents(id PK, app_id FK, server_id FK, detected_at, resolved_at, recovery_action, result)
```
- `applications.status`: `deploying | running | scaling | deleting | failed`
- `servers.status`: `healthy | unhealthy | recovering | down`
- `deployments.action`: `create | scale | delete`
- `incidents.result`: `pending | recovered | failed`

## API
| Method | Path | Purpose |
|---|---|---|
| GET | `/api/overview` | totals, health counts, active incidents, recent recoveries |
| GET | `/api/apps` | list |
| POST | `/api/apps` | `{name, server_count, environment}` creates and deploys |
| GET | `/api/apps/<name>` | detail |
| PATCH | `/api/apps/<name>` | `{server_count}` scales |
| DELETE | `/api/apps/<name>` | teardown |
| GET | `/api/apps/<name>/servers` | servers with status and metrics |
| GET | `/api/incidents` | history |

Deploy, scale and delete run in a background thread and return `202` with a deployment id. The dashboard polls.

## Deploy flow (POST /api/apps)
1. Validate name and count, insert app row (`deploying`), allocate ports.
2. `terraform workspace select -or-create <app>`, then `apply -var app_name -var server_count`.
3. Read container IPs and ports; write `ansible/inventory/<app>.ini` and `<app>.net.ini`.
4. `ansible-playbook site.yml -i <app>.ini` (roles: `nginx`, `app`).
5. Write Nagios host and service files for the app; reload Nagios.
6. Regenerate HAProxy config; connect `sent-haproxy` to the app network; reload.
7. HTTP check through the HAProxy port; set status `running` or `failed`.

Any step failing sets status `failed`, keeps the logs and does not auto-destroy.

Scale reruns steps 2 to 7. Delete reverses them (Nagios, HAProxy, `terraform destroy`, delete workspace, delete inventories).

## Recovery flow
1. Nagios: Nginx check fails, retries, HARD CRITICAL.
2. Event handler `nagios/handlers/recover.sh <server> <state> <state_type>` acts only on HARD CRITICAL.
3. Script records the incident (`pending`) and runs `recover.yml` with `-l <server>`; the playbook waits for port 80.
4. Script POSTs the result (`recovered` or `failed`).
5. On `failed`, Flask marks the server unhealthy; HAProxy health checks already stop traffic to it.

Recovery restarts Nginx only. A crashed container is out of scope.

## Repo contracts
- `terraform/`: one module; inputs `app_name`, `server_count`, `ssh_base_port`; outputs container name, IP, ssh port.
- `ansible/`: `site.yml`, `recover.yml`, roles `nginx` and `app`, tags `install`, `config`, `deploy`.
- `nagios/`: generated per-app files in `nagios/conf.d/`, ignored by git.
- `haproxy/`: `haproxy.cfg` generated from a template.
- `backend/`: `app.py`, `db.py`, `runner.py` (subprocess wrapper), `schema.sql`.

## Test plan (phase 7)
Run the demo script in `requirements.md`. Also confirm that after scaling or deleting one app, every other app's containers are unchanged.

## Phase 4 notes
- Nagios runs in `sent-nagios` (UI: http://127.0.0.1:8080/nagios4/, read-only, bound to loopback). Config is the packaged `nagios.cfg` plus `nagios/sent-base.cfg` and one generated `nagios/conf.d/<app>.cfg` per app.
- Five services per server: Nginx process, HTTP, CPU, Memory, Disk. Host check is TCP 22. Timing: check 30s, retry 15s, 3 attempts, so a failure turns HARD in about a minute.
- Process, CPU, memory and disk checks run `sent-probe` on the server over `check_by_ssh` (the Ansible `probe` role installs it). CPU, memory and disk are the host kernel's view, since containers share it.
- Only the Nginx service has an event handler. Nagios runs it once when the service enters HARD CRITICAL; if recovery fails the service stays CRITICAL and no further attempts are made.
- Incidents go to `logs/recovery.jsonl` (events `detected` and `finished`) and are POSTed to `$SENT_API_URL/api/incidents` when that is reachable. Phase 5 decides what the API does with them.
- Monitoring is paused (config removed, Nagios reloaded) while an app is deployed, scaled or destroyed, and registered again after Ansible succeeds. Otherwise containers coming and going would trigger recoveries.
- `scripts/destroy.sh <app>` is the teardown path; Nagios must be disconnected from an app network before Terraform can delete it.
- `nagios/sent-base.cfg` defines a permanent host `sent-nagios` with a `Heartbeat` service. Nagios refuses to start with no hosts or services, and no app exists on first start. Dashboard code should ignore this host.

## Phase 5 notes
- **HAProxy** runs as `sent-haproxy` on `sent-infra-network`, attached to every app network. Base settings are `haproxy/00-base.cfg`; each app adds a generated `haproxy/conf.d/<app>.cfg` with its own frontend port and backend. Ports 8001 to 8020 and the stats page (8404) are published on loopback only, so at most 20 apps.
- Backend servers are re-resolved through Docker DNS and health-checked with `GET /` every 5 seconds. A server that fails twice drops out until it passes twice again, which is how a failed recovery stops receiving traffic.
- During a scale, HAProxy keeps serving. Only Nagios monitoring is paused.
- **Flask** (`backend/`, `python3 backend/app.py`, 127.0.0.1:5000, no auth) runs `deploy.sh` / `destroy.sh` on one worker thread. One at a time, because Terraform keeps its current workspace in a shared directory. A deploy only counts as done after an HTTP request through HAProxy succeeds (skipped if `sent-haproxy` is not running).
- App names `default` (Terraform's own workspace) and `infra` (`sent-infra-network`) are reserved.
- Differences from the Phase 1 data model: `deployments` and `incidents` store `app_name` instead of a foreign key, so history survives deleting an app. Server health is not stored; it is read live from Nagios' JSON CGI. `servers.ip` is read from Docker on demand.
- Incidents are not POSTed. Flask reads `logs/recovery.jsonl` every 2 seconds, so the API never has to listen beyond loopback. Replaying the file is safe.
- Work still queued or running when Flask stops is marked failed on the next start; the app shows `failed` and can be retried (PATCH) or deleted.

## Phase 6 notes
- Dashboard: React 19 + Vite in `frontend/`, three tabs (Overview, Applications, Incidents), no router and no UI library. Every view polls the API every 3 seconds, keeps the last good data on a failed refresh, and shows an error banner when the API is unreachable.
- Components are split into presentational parts (props in, markup out, tested with static rendering) and thin polling wrappers. `src/App.test.jsx` mounts the whole app in a simulated browser against a stubbed API.
- Flask serves `frontend/dist` at `/`, so production is one URL (http://127.0.0.1:5000). In development `npm run dev` proxies `/api` to Flask.
- The create form mirrors the API's name rules and shows a deployment preview (containers and network) before submitting. Deployment logs open in the page and refresh while a deploy runs.
- A failed incident counts as active only while its server is not healthy, so fixing a server by hand clears it from Overview. The incident itself stays in the history.

## Phase 7 notes
- `scripts/doctor.sh` checks tools, versions and ports. `scripts/start.sh` runs it, then brings everything up. `scripts/check-all.sh` runs every check and writes a dated report. `scripts/clean-clone-test.sh` runs them all from a fresh clone of the committed repo.
- `deploy.sh` now runs `terraform init` when `terraform/.terraform` is missing, so the first deploy on a fresh clone works.
- A simulated clean clone (fresh repo from the tree, real `.gitignore`) showed that every needed file is tracked, no keys, state files, databases or generated configs are, and executable bits survive.
