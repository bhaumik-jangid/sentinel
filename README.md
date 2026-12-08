<div align="center">

# 🛡️ Sentinel

**Multi-application infrastructure automation and self-healing platform**

Type an application name and a server count. Sentinel builds isolated Docker web servers, configures them,
load-balances them, watches their health, and repairs a failed web server on its own.

![Docker](https://img.shields.io/badge/Docker-containers-2496ED?logo=docker&logoColor=white)
![Terraform](https://img.shields.io/badge/Terraform-provisioning-844FBA?logo=terraform&logoColor=white)
![Ansible](https://img.shields.io/badge/Ansible-configuration-EE0000?logo=ansible&logoColor=white)
![Nagios](https://img.shields.io/badge/Nagios_Core-monitoring-1B3A57)
![HAProxy](https://img.shields.io/badge/HAProxy-load_balancing-2B6CB0)
![Nginx](https://img.shields.io/badge/Nginx-web_server-009639?logo=nginx&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-API-000000?logo=flask&logoColor=white)
![React](https://img.shields.io/badge/React_+_Vite-dashboard-61DAFB?logo=react&logoColor=black)
![SQLite](https://img.shields.io/badge/SQLite-history-003B57?logo=sqlite&logoColor=white)

</div>

---

## Contents
[Why Sentinel](#why-sentinel) · [Features](#features) · [Architecture](#architecture) · [Getting started](#getting-started) ·
[Using Sentinel](#using-sentinel) · [Self-healing](#self-healing-in-detail) · [Project structure](#project-structure) ·
[Conventions](#conventions) · [Configuration](#configuration) · [Testing](#testing) · [Limitations](#limitations-and-roadmap) ·
[Troubleshooting](#troubleshooting) · [Documentation](#documentation)

## Why Sentinel
Running several applications by hand means repeating the same server setup, watching each one separately, and
reacting to failures late. Sentinel puts provisioning, configuration, monitoring, load balancing and first-line
recovery behind one dashboard, and keeps each application's infrastructure fully isolated from the others.

Each tool has exactly one job, so every part is easy to reason about and to replace:

| Tool | Job | Not its job |
|---|---|---|
| **Terraform** | create and destroy the Docker network and containers | configuring what runs inside |
| **Ansible** | configure over SSH: Nginx, application files, health probe; re-apply a server's configuration to repair it | creating containers |
| **Nagios Core** | decide that a server is unhealthy (retries, then HARD CRITICAL) | fixing it |
| **Event handler** | run the recovery playbook and record the incident | deciding health |
| **HAProxy** | spread traffic, stop sending it to servers that fail health checks | history |
| **Flask + SQLite** | order the work, store deployments and incidents, serve the dashboard | doing the work (it runs the scripts) |
| **React + Vite** | the control and visualization interface | automation |

**About Nagios.** Sentinel uses **Nagios Core**, the open-source Nagios monitoring engine (version 4.4), running in the `sent-nagios` container with its web UI at http://127.0.0.1:8080/nagios4/. *Nagios XI* is a separate commercial product built on top of Core that adds a configuration GUI and wizards. Core was chosen because it is free, can be configured entirely from files, and runs in a container, which is what lets Sentinel register and remove servers automatically.

## Features
- **Multi-application.** Deploy, scale and delete applications independently. Each gets its own Docker network, containers, inventory, monitoring entries, load-balancer port and history.
- **One-click deployments.** Name, 1 to 5 web servers, environment. The dashboard previews the containers and network before you deploy.
- **Idempotent configuration.** Ansible roles, handlers, tags, facts and blocks. A second run changes nothing.
- **Load balancing.** One HAProxy port per application, round-robin, health-checked every 5 seconds.
- **Monitoring.** Per server: Nginx process, HTTP, CPU, memory, disk, plus a container reachability check.
- **Self-healing.** A failed Nginx is detected and the server is repaired by Ansible, in about a minute, with no human involved: Nginx is restarted, and its configuration, website files or package are put back if they are missing. The outcome is logged.
- **Honest failure handling.** If recovery fails, the incident is recorded, the server stays marked unhealthy and HAProxy keeps traffic away from it.
- **Safe scaling and teardown.** Changing one application never recreates another's containers; deleting removes containers, network, monitoring and load-balancer entries.
- **Live dashboard.** Overview, applications with per-server health and metrics, incident and deployment history, deployment logs, links to the Nagios and HAProxy UIs.
- **See what Nagios sees.** Click a server to see each check, its retry counter (SOFT until confirmed, then HARD), Nagios's own output and the last and next check times.
- **Load-balancing test.** One button sends 12 separate requests through the load balancer and shows how many each server answered, and which servers are not in rotation.
- **Tested.** 18 backend tests, 28 dashboard tests, and five end-to-end checks that run against real containers.

## Architecture

```mermaid
flowchart TB
  user([User]) --> dash["React dashboard<br/>served by Flask on :5000"]
  dash --> api["Flask API"]
  api --> db[("SQLite<br/>apps, servers, deployments, incidents")]
  api -->|"one job at a time"| scripts["deploy.sh / destroy.sh"]

  subgraph host["Docker host"]
    scripts -->|"1 create"| tf["Terraform"]
    tf --> net["sent-APP-network<br/>sent-APP-web-01 to 05"]
    scripts -->|"2 configure over SSH"| ans["Ansible"]
    ans --> net
    scripts -->|"3 register"| nag["sent-nagios<br/>Nagios Core"]
    scripts -->|"4 route"| hap["sent-haproxy<br/>HAProxy"]
    nag -->|"checks every 30 s"| net
    hap -->|"balances"| net
  end

  nag -->|"HARD CRITICAL"| rec["recover.sh runs Ansible"]
  rec -->|"re-apply configuration"| net
  rec -->|"logs/recovery.jsonl"| api
```

### Deploying an application

```mermaid
flowchart LR
  A["POST /api/apps"] --> B["validate and<br/>allocate port slot"]
  B --> C["terraform apply"]
  C --> D["generate Ansible<br/>inventory"]
  D --> E["ansible-playbook<br/>site.yml"]
  E --> F["register in<br/>Nagios"]
  F --> G["add HAProxy<br/>backend"]
  G --> H["HTTP check<br/>through HAProxy"]
  H --> I(["status: running"])
```

Monitoring is paused while an application is being changed and registered again once Ansible succeeds, so
containers coming and going are never mistaken for failures. HAProxy keeps serving throughout a scale-up.

### Self-healing

```mermaid
sequenceDiagram
  autonumber
  participant W as web server
  participant N as Nagios
  participant R as recover.sh
  participant A as Ansible
  participant F as Flask
  participant P as HAProxy
  W->>W: Nginx stops
  N->>W: SSH probe asks if nginx is running
  W-->>N: CRITICAL (soft 1, soft 2)
  P->>W: HTTP health check fails, server leaves rotation
  N->>N: HARD CRITICAL on the 3rd attempt
  N->>R: event handler, once
  R->>A: recover.yml limited to that server
  A->>W: re-apply configuration, start Nginx, wait for port 80
  R->>R: append detected and finished events to recovery.jsonl
  F->>R: reads the log and stores the incident
  N->>W: next check is OK
  P->>W: health check passes, traffic resumes
```

## Getting started

### Requirements
| Need | Version | Install (Ubuntu) |
|---|---|---|
| Docker | running daemon, your user in the `docker` group | [docs.docker.com/engine/install](https://docs.docker.com/engine/install/) |
| Terraform | 1.4 or newer | [developer.hashicorp.com/terraform/install](https://developer.hashicorp.com/terraform/install) |
| Ansible | any current `ansible-core` | `sudo apt install ansible` |
| Python | 3 with Flask | `sudo apt install python3-flask` |
| Node.js | 20.19+ or 22+ | `sudo apt install nodejs npm` |
| git, curl | | `sudo apt install git curl` |

### Run it
```bash
git clone <your-repository-url> sentinel && cd sentinel
scripts/doctor.sh      # verifies every requirement and the ports
scripts/start.sh       # builds the images, starts Nagios and HAProxy, builds the dashboard, runs the API
```
Open **http://127.0.0.1:5000**. The first start downloads base images and takes a few minutes.
Ctrl-C stops the API; Nagios and HAProxy keep running until you remove them (`docker rm -f sent-nagios sent-haproxy`).

### Your first application
1. Applications tab → name `my-store`, 3 servers, development → **Deploy**.
2. Wait for the status to become `running`, then select the application to see its servers.
3. Health shows `pending` for about a minute, then `healthy`.
4. Open `http://127.0.0.1:8001/` and refresh: the **Server** line changes between the three servers.
5. Break something and watch it heal: `docker exec sent-my-store-web-02 service nginx stop`

The full guided demo, including a failed recovery, is in [docs/demo.md](docs/demo.md).

## Using Sentinel

### Dashboard
| Tab | What it shows |
|---|---|
| **Overview** | application and container totals, healthy and unhealthy servers, active incidents, recent recoveries |
| **Applications** | create form with live preview; per application: status, scale, delete, HAProxy link, servers (container, IP, Nginx and HTTP status, CPU, RAM, disk, Ansible status), deployment history and live logs |
| **Incidents** | every recovery with detection time, action, result and duration; full deployment history |

Everything refreshes every 3 seconds and shows a banner if the API is unreachable.

### API
No authentication; it listens on loopback only.

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/apps` | `{"name","server_count","environment"}` creates and deploys (returns 202) |
| `GET` | `/api/apps`, `/api/apps/<name>` | list and detail, including HAProxy port and last deployment |
| `PATCH` | `/api/apps/<name>` | `{"server_count": 1..5}` scales |
| `DELETE` | `/api/apps/<name>` | tears the application down |
| `POST` | `/api/apps/<name>/redeploy` | re-runs the idempotent deploy: puts every server back to the configured state |
| `POST` | `/api/apps/<name>/probe` | `{"requests": 1..50}` sends separate requests through HAProxy and reports which server answered each |
| `GET` | `/api/config` | links to the Nagios and HAProxy UIs |
| `GET` | `/api/apps/<name>/servers` | containers with IP, health, per-service status and CPU/RAM/disk percentages |
| `GET` | `/api/overview` | dashboard totals |
| `GET` | `/api/incidents`, `/api/deployments` | history (optional `?app=<name>`) |
| `GET` | `/api/deployments/<id>/log` | plain-text log of one deploy, scale or delete |

```bash
curl -X POST localhost:5000/api/apps -H 'Content-Type: application/json' \
     -d '{"name":"my-store","server_count":3,"environment":"development"}'
curl -X PATCH localhost:5000/api/apps/my-store -H 'Content-Type: application/json' -d '{"server_count":5}'
curl localhost:8001/              # served through HAProxy
curl -X DELETE localhost:5000/api/apps/my-store
```
Names are 2 to 21 characters: lowercase letters, digits and hyphens, starting with a letter. `default` and `infra` are reserved.

### Ansible by hand
Every deployment writes `ansible/inventory/<app>.ini`, so you can use Ansible directly:
```bash
cd ansible
ansible -i inventory/my-store.ini all -m ping
ansible-playbook -i inventory/my-store.ini site.yml --tags deploy -e '{"welcome_message":"Hello"}'
ansible-playbook -i inventory/my-store.ini recover.yml -l sent-my-store-web-02
```
Tags: `install`, `config`, `deploy`, `monitoring`.

## Self-healing in detail
| Stage | Behaviour |
|---|---|
| Detection | the **Nginx process** check runs every 30 s over SSH; on failure it retries every 15 s |
| Decision | after 3 failed attempts the state is **HARD CRITICAL**, about a minute after the failure |
| Action | the event handler `nagios/handlers/recover.sh` acts once per HARD entry and runs `recover.yml` for that server only, which re-applies its whole configuration (the same roles as a deployment) |
| Verification | the playbook ends by waiting for port 80; the next Nagios check confirms |
| Record | `detected` and `finished` events go to `logs/recovery.jsonl`; Flask ingests them into the incidents table |
| If it fails | result `failed`; the service stays CRITICAL; HAProxy keeps the server out; it counts as an active incident until the server is healthy again |

Per server Nagios also watches HTTP, CPU (load per core, warn 80%, critical 100%), memory (90/95%), disk (90/95%) and
TCP reachability of the container's SSH port. Notifications are off; the Nagios UI at http://127.0.0.1:8080/nagios4/ is read-only.

## Project structure
```
sentinel/
├── terraform/        one module: network + N containers per application (a workspace per app)
├── ansible/
│   ├── site.yml      configure servers        recover.yml   repair a server
│   ├── roles/        nginx · app · probe
│   └── inventory/    generated per application
├── docker/           images: sent-webserver (Ubuntu + SSH), sent-nagios, sent-haproxy
├── nagios/           sent-base.cfg, handlers/recover.sh, generated conf.d/
├── haproxy/          00-base.cfg, generated conf.d/
├── backend/          Flask API, SQLite, job runner, Nagios client, incident ingest, tests
├── frontend/         React + Vite dashboard and tests
├── scripts/          start, doctor, deploy, destroy, generators, one check per phase
└── docs/             requirements, design, demo, testing
```
[details.md](details.md) describes every file.

## Conventions
Every Docker element is prefixed `sent-`, so Sentinel's objects are never confused with anything else on the machine.

| Thing | Pattern | Example |
|---|---|---|
| Images | `sent-webserver`, `sent-nagios`, `sent-haproxy` | |
| Network | `sent-<app>-network` | `sent-my-store-network` |
| Web container | `sent-<app>-web-<NN>` | `sent-my-store-web-02` |
| Infrastructure | `sent-nagios`, `sent-haproxy`, `sent-infra-network` | |
| Label | `sent.app=<app>` | |

| Port | Use |
|---|---|
| 5000 | dashboard and API |
| 8001 to 8020 | one HAProxy port per application (the first application gets 8001) |
| 8404 | HAProxy statistics |
| 8080 | Nagios web UI (`/nagios4/`) |
| 2000 + id×10 + n | SSH to each server, loopback only, used by Ansible |
| 5173 | Vite dev server (`npm run dev` in `frontend/`) |

## Configuration
Defaults work out of the box. Overrides:

| Variable | Default | Meaning |
|---|---|---|
| `SENT_DB` | `backend/sentinel.db` | SQLite file |
| `SENT_ROOT` | repository root | where scripts and logs live |
| `SENT_JOB_TIMEOUT` | `600` | seconds before a deploy, scale or delete is stopped and marked failed |
| `SENT_NAGIOS_URL` | `http://127.0.0.1:8080/nagios4/cgi-bin/statusjson.cgi` | where the API reads health |
| `SENT_DIST` | `frontend/dist` | built dashboard |
| `WELCOME` | `Deployed by Sentinel` | message on each application's page (`scripts/deploy.sh`) |

Generated and local files are git-ignored: `.keys/` (the SSH key pair, created on first image build), Terraform state,
`ansible/inventory/*`, `nagios/conf.d/*`, `haproxy/conf.d/*`, `logs/`, `*.db`.

## Testing
| Command | What it runs | Time |
|---|---|---|
| `scripts/check-all.sh --quick` | 28 dashboard tests, production build, 18 backend tests (no Docker needed) | about 1 min |
| `scripts/check-all.sh` | everything below, with a dated report in `logs/check-report.txt` | about 12 min |
| `scripts/clean-clone-test.sh` | the full suite from a fresh clone of the committed repository | about 12 min |

The five end-to-end checks create real containers and prove: isolated networks and containers (phase 2), idempotent
configuration and manual recovery (3), Nagios detection with automatic recovery and recorded failure (4), deployment,
load balancing, scaling isolation and clean deletion through the API (5), and the dashboard build (6).
Results and the problems found along the way: [docs/testing.md](docs/testing.md).

## Limitations and roadmap
**By design**
- Recovery re-applies a server's configuration (restarts Nginx, restores its configuration and website files, reinstalls Nginx if missing). A crashed container, lost SSH access or a Docker host failure is not repaired; it is recorded as a failed incident.
- The automatic repair is triggered by the Nginx process check. A fault that leaves Nginx running but broken (for example deleted website files) is seen by the HTTP check and HAProxy stops using that server, but you repair it with the **Reapply** button.
- Containers are not virtual machines: they share the host kernel, so CPU, RAM and disk figures are the host's view.
- One machine with local Docker; no authentication and no HTTPS; the API listens on loopback.
- At most 5 servers per application and 20 applications. Deploy, scale and delete run one at a time.
- Web containers have no restart policy and no init system.
- Nginx's packages ship inside the `sent-webserver` image, so the image must be rebuilt (`scripts/build-image.sh`) to pick up newer Nginx versions.

**Ideas for next**
- container replacement as a second recovery path
- authentication and HTTPS
- per-container resource limits, so CPU and memory are per server
- notifications (email or chat) from Nagios
- cloud deployment target (for example AWS)

## Troubleshooting
| Symptom | What to do |
|---|---|
| `permission denied` from Docker | add your user to the `docker` group and log in again |
| a port is in use | `scripts/doctor.sh` names it; an old API on 5000 is the usual cause |
| application shows `failed` | open it in Applications, read its deployment log, fix the cause, then scale again or delete it |
| leftovers after an aborted run | `scripts/destroy.sh <app>` |
| servers stay `pending` | normal for about a minute after a deploy |
| the app link in the browser always shows one server | use **Send 12 requests** under *Load balancing* in the dashboard, or `for i in $(seq 12); do curl -s localhost:8001 \| grep Server; done`; HAProxy's stats page (`:8404`) shows which servers are up. Re-apply configuration (the **Reapply** button) so Nginx sends a no-cache header |
| a deploy seems stuck | open its log in the dashboard; after 10 minutes (`SENT_JOB_TIMEOUT`) it is stopped and marked `failed`, then delete it and retry |
| `sent-nagios` exited | `docker logs sent-nagios`; validate with `docker exec sent-nagios nagios4 -v /etc/nagios4/nagios.cfg` |
| dashboard says "not built" | `cd frontend && npm install && npm run build` |

## Documentation
| File | Contents |
|---|---|
| [details.md](details.md) | complete plain-text description of the project: purpose, architecture, every component and file, data, flows, tests, limits |
| [docs/requirements.md](docs/requirements.md) | functional requirements, scope, acceptance script |
| [docs/design.md](docs/design.md) | design decisions, naming, ports, data model, API, flows |
| [docs/demo.md](docs/demo.md) | step-by-step demonstration |
| [docs/testing.md](docs/testing.md) | what each check proves, results, problems found and fixed |

---
<div align="center">Built by <b>Bhaumik Jangid</b> · final-year B.Tech Computer Science · DevOps</div>
