# Sentinel – Phase 1: Requirements and Design

## Scope (must have)
Multi-app deploy, dynamic containers (Terraform), Ansible roles/handlers/playbooks,
Nagios monitoring, Nagios-triggered Ansible recovery, HAProxy, scale up/down, dashboard.
Out: Kubernetes, auth, AWS (optional later).

## Decisions
| Topic | Decision |
|---|---|
| Docker prefix | everything `sent-` (see README) |
| Where Ansible runs | on the host, via published SSH ports on 127.0.0.1 |
| Where Nagios/HAProxy run | containers `sent-nagios`, `sent-haproxy`, attached to every app network by Terraform |
| Image | `sent-webserver`: Ubuntu + sshd + ansible user (key auth). Nginx installed by Ansible, not baked in |
| State | Terraform workspace per app (`terraform/` + `-state` per app dir); SQLite for history only |
| Recovery | Nagios HARD CRITICAL -> event handler -> `ansible-playbook recover.yml --limit <host>`; Nginx restart only |

## Port scheme (no collisions)
Each app gets an integer `app_id` (1..99) from SQLite. Server index `n` (1..99).
- SSH:  `2000 + app_id*100 + n`   e.g. app 2, server 3 -> 2203
- HTTP: `8000 + app_id*100 + n`   (for direct checks; users go through HAProxy)
Limit: 99 apps x 99 servers. shortcut: fixed ranges, replace if you ever need more.

## Naming examples (app `my-store`, 3 servers)
network `sent-my-store-network`; containers `sent-my-store-web-01..03`; label `sent.app=my-store`.
App name rule: `^[a-z][a-z0-9-]{1,30}$` (validated in Flask; it ends up in shell, Terraform and file paths).

## SQLite schema
```sql
apps(id INTEGER PRIMARY KEY, name TEXT UNIQUE, server_count INT, env TEXT, status TEXT, created_at TEXT);
servers(id INTEGER PRIMARY KEY, app_id INT REFERENCES apps(id), name TEXT, ssh_port INT, http_port INT, status TEXT);
incidents(id INTEGER PRIMARY KEY, server_id INT REFERENCES servers(id), detected_at TEXT, action TEXT, result TEXT, resolved_at TEXT);
```

## Flask API
| Method | Path | Does |
|---|---|---|
| GET | /api/apps | list apps |
| POST | /api/apps | create + deploy {name, server_count, env} |
| GET | /api/apps/<name> | app + servers |
| PATCH | /api/apps/<name> | scale {server_count} |
| DELETE | /api/apps/<name> | destroy all infra |
| GET | /api/incidents | incident history |
| POST | /api/incidents | called by recovery script to log an event |

## Deploy sequence (POST /api/apps)
validate -> allocate app_id -> terraform apply -> write inventory -> ansible-playbook site.yml
-> register in Nagios -> update HAProxy -> verify HTTP 200 -> save status.
Any step fails -> status=failed, keep logs, do not auto-destroy.

## Test plan (phase 7)
Deploy 2 apps, scale one, kill nginx in one container and confirm recovery, delete one and confirm the other is untouched.
