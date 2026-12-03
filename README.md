# Sentinel

Multi-application infrastructure automation and self-healing platform. Enter an application name and a server
count in the dashboard; Sentinel creates isolated Docker web servers, configures them, load-balances them,
monitors them and restarts Nginx automatically when it fails.

```
 Browser ──► Flask API + React dashboard (:5000) ──► SQLite (apps, servers, deployments, incidents)
                       │ runs one job at a time
                       ▼
              scripts/deploy.sh · scripts/destroy.sh
   Terraform ─► Docker network + containers  sent-<app>-network, sent-<app>-web-01..05
   Ansible   ─► over SSH: Nginx, app files, health probe          (roles: nginx, app, probe)
   Nagios    ─► sent-nagios: checks every server; UI on :8080
   HAProxy   ─► sent-haproxy: one port per app (8001-8020); stats on :8404

 Nginx dies ─► Nagios HARD CRITICAL ─► nagios/handlers/recover.sh ─► Ansible recover.yml
            ─► logs/recovery.jsonl ─► Flask ─► Incidents tab
```

Terraform creates, Ansible configures, Nagios monitors, the handler repairs. Each tool has one job.

## Quick start
Requirements: Docker (your user in the `docker` group), Terraform 1.4+, Ansible, Python 3 with Flask
(`sudo apt install python3-flask`), Node.js 20.19+ (`sudo apt install nodejs npm`), git, curl.

```bash
scripts/doctor.sh      # checks all of the above and the ports
scripts/start.sh       # builds images, starts Nagios and HAProxy, builds the dashboard, runs the API
```
Open http://127.0.0.1:5000. Step-by-step demo: [docs/demo.md](docs/demo.md).

## Using it
Dashboard tabs: **Overview** (totals, health, active incidents, recent recoveries), **Applications** (create,
scale, delete, per-server health, deployment logs), **Incidents** (recovery history, deployment history).

The same operations over the API (no authentication, loopback only):

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/apps` | `{"name","server_count","environment"}`: create and deploy (202) |
| GET | `/api/apps`, `/api/apps/<name>` | list, detail |
| PATCH | `/api/apps/<name>` | `{"server_count"}`: scale (1 to 5) |
| DELETE | `/api/apps/<name>` | tear down |
| GET | `/api/apps/<name>/servers` | containers with IP, health, Nginx/HTTP status, CPU/RAM/disk |
| GET | `/api/overview`, `/api/incidents`, `/api/deployments` | dashboard data |
| GET | `/api/deployments/<id>/log` | log of one deploy/scale/delete |

```bash
curl -X POST localhost:5000/api/apps -H 'Content-Type: application/json' \
     -d '{"name":"my-store","server_count":3,"environment":"development"}'
curl localhost:8001/        # the first app is served on 8001, the second on 8002, ...
```
Names: 2 to 21 characters, lowercase letters, digits, hyphens, starting with a letter (`default` and `infra` are reserved).

## Layout
| Path | Contents |
|---|---|
| `terraform/` | one module: network + N containers per app (workspace per app) |
| `ansible/` | `site.yml`, `recover.yml`, roles `nginx` `app` `probe`, generated `inventory/` |
| `docker/` | images: `sent-webserver` (Ubuntu + SSH), `sent-nagios`, `sent-haproxy` |
| `nagios/` | `sent-base.cfg`, event handler `handlers/recover.sh`, generated `conf.d/` |
| `haproxy/` | `00-base.cfg`, generated `conf.d/` |
| `backend/` | Flask API, SQLite, job runner, Nagios client (12 tests) |
| `frontend/` | React + Vite dashboard (19 tests) |
| `scripts/` | deploy/destroy, generators, start/doctor, one check per phase |
| `docs/` | requirements, design, demo, testing, viva notes |

Every Docker element is prefixed `sent-` (images, networks, containers; label `sent.app=<app>`).
Generated files (`conf.d/*`, `ansible/inventory/*`, `logs/`, `.keys/`, state) are git-ignored.

## Tests
```bash
scripts/check-all.sh --quick     # dashboard + backend tests, no Docker needed (about 1 minute)
scripts/check-all.sh             # everything, about 12 minutes; writes logs/check-report.txt
scripts/clean-clone-test.sh      # the full suite from a fresh clone of the committed repo
```
Details and the problems found along the way: [docs/testing.md](docs/testing.md).

## Limits (by design)
- Recovery restarts Nginx only. A crashed container or Docker host is not replaced.
- Containers share the host kernel, so CPU, RAM and disk figures are the host's view.
- One machine, local Docker, no authentication, no HTTPS. At most 5 servers per app and 20 apps.
- Deploy, scale and delete run one at a time.

## Troubleshooting
| Symptom | What to do |
|---|---|
| `permission denied` from docker | add your user to the `docker` group, log in again |
| a port is in use | `scripts/doctor.sh` names it; an old API on 5000 is the usual cause |
| app shows `failed` | Applications tab, select it, open the deployment log; fix, then PATCH again or delete |
| leftovers after an aborted run | `scripts/destroy.sh <app>` (e.g. `check-a`) |
| servers stay `pending` | normal for about a minute after a deploy |
| Nagios container exited | `docker logs sent-nagios`; validate with `docker exec sent-nagios nagios4 -v /etc/nagios4/nagios.cfg` |

## Phases
Git tags `phase-0` to `phase-7`: repo setup, requirements and design, Docker and Terraform, Ansible,
Nagios and recovery, HAProxy and Flask, React dashboard, testing and documentation.
