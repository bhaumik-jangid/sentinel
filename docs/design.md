# Sentinel design (phase 1)

## Requirements (must have)
1. Create / list / scale / delete multiple independent apps (name + server count).
2. Each app: own Docker network, own containers, own inventory, own monitoring entries.
3. Terraform provisions, Ansible configures (Nginx + static site), HAProxy balances, Nagios monitors.
4. Nginx failure -> Nagios HARD CRITICAL -> event handler -> Ansible restart -> result logged.
5. Dashboard: apps, servers, incidents.

Out of scope: auth, AWS, Kubernetes, container replacement, AWX.

## Naming
All Docker elements use `sent-` (see README). Ansible groups use underscores: `sent_<app>`.

## Decisions
| Topic | Decision |
|---|---|
| SSH access | Each web container maps SSH to a unique host port in 2200-2999; Ansible connects to 127.0.0.1:<port> |
| Port allocation | Flask picks the next free port from SQLite, passes it to Terraform |
| Terraform state | One state file per app: `-state=terraform/state/<app>.tfstate` (gitignored) |
| Inventory | Flask writes `ansible/inventory/<app>.ini` after `terraform apply` (gitignored) |
| HAProxy routing | One `sent-haproxy` on host port 8080, routes by Host header `<app>.localhost` |
| Cross-network access | `sent-haproxy` and `sent-nagios` are attached to every app network (`docker network connect`) |
| Nagios config | Flask generates `nagios/conf.d/<app>.cfg` and reloads Nagios; deleted with the app |
| Recovery | Nagios event handler `nagios/handlers/recover.sh` runs `ansible-playbook recover.yml -l <host>`, then POSTs the result to Flask |

## Deploy pipeline (Flask)
validate -> allocate ports -> terraform apply -> write inventory -> ansible-playbook site.yml
-> write Nagios cfg + reload -> write HAProxy backend + reload -> HTTP check -> status=running.
Any step fails -> status=failed, error stored, nothing else is rolled back automatically.
Delete = reverse: remove Nagios cfg, HAProxy backend, terraform destroy, delete rows.
Scale = same pipeline with a new count; Terraform adds or removes the highest-numbered containers.

## SQLite schema
```sql
CREATE TABLE apps(
  id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL,
  server_count INTEGER NOT NULL, env TEXT NOT NULL DEFAULT "development",
  status TEXT NOT NULL, error TEXT, created_at TEXT NOT NULL);
CREATE TABLE servers(
  id INTEGER PRIMARY KEY, app_id INTEGER NOT NULL REFERENCES apps(id) ON DELETE CASCADE,
  name TEXT UNIQUE NOT NULL, ssh_port INTEGER UNIQUE NOT NULL, ip TEXT, status TEXT NOT NULL);
CREATE TABLE incidents(
  id INTEGER PRIMARY KEY, server_id INTEGER NOT NULL REFERENCES servers(id) ON DELETE CASCADE,
  detected_at TEXT NOT NULL, action TEXT NOT NULL, result TEXT, resolved_at TEXT);
```
Status values: apps = deploying|running|failed|deleting; servers = healthy|unhealthy.
App name rule: `^[a-z][a-z0-9-]{1,30}$` (it ends up in container, network and file names).

## API
| Method | Path | Purpose |
|---|---|---|
| POST | /api/apps | create + deploy {name, server_count, env} |
| GET | /api/apps | list |
| PATCH | /api/apps/<name> | scale {server_count} |
| DELETE | /api/apps/<name> | remove app and infra |
| GET | /api/apps/<name>/servers | servers of one app |
| GET | /api/incidents | incident history |
| POST | /api/incidents | called by the recovery handler |

## Repo map by phase
- 2: `docker/webserver/Dockerfile`, `terraform/main.tf`
- 3: `ansible/roles/{nginx,app}`, `playbooks/{site,recover}.yml`
- 4: `nagios/` (image, templates, handler)
- 5: `haproxy/`, `backend/`
- 6: `frontend/`
- 7: tests, final docs
