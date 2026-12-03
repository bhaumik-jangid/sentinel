# Sentinel

Multi-application infrastructure automation and self-healing platform.
Terraform provisions, Ansible configures, Nagios monitors, a handler repairs.

## Layout
- `terraform/`  Docker networks + containers
- `ansible/`    inventory, roles, playbooks
- `docker/`     `sent-webserver` image (Ubuntu + SSH + Nginx)
- `nagios/`     monitoring config + event handler
- `haproxy/`    load balancer config
- `backend/`    Flask API + SQLite
- `frontend/`   React + Vite dashboard
- `scripts/`    build-image.sh, per-phase checks
- `docs/`       notes, synopsis

## Naming rule
Every Docker element starts with `sent-`:
- images: `sent-webserver`, `sent-nagios`, `sent-haproxy`
- networks: `sent-<app>-network`
- containers: `sent-<app>-web-01`, `sent-nagios`, `sent-haproxy`
- volumes: `sent-<name>-data`
- labels: `sent.app=<app>`

## Git workflow
One commit per phase on `main`, tagged `phase-N`.
`git log --oneline` and `git tag` show progress.

| Tag | Phase |
|---|---|
| phase-0 | Repo setup |
| phase-1 | Requirements and design |
| phase-2 | Docker + Terraform |
| phase-3 | Ansible |
| phase-4 | Nagios + recovery |
| phase-5 | HAProxy + Flask |
| phase-6 | React dashboard |
| phase-7 | Testing + docs |

## Running it
Needs Docker, Terraform (1.4+), Ansible, and Flask (`sudo apt install python3-flask`).

```bash
scripts/build-image.sh        # sent-webserver image + SSH key
scripts/nagios-up.sh          # monitoring, UI at http://127.0.0.1:8080/nagios4/
scripts/haproxy-up.sh         # load balancer, stats at http://127.0.0.1:8404/
python3 backend/app.py        # API on 127.0.0.1:5000

curl -X POST localhost:5000/api/apps -H 'Content-Type: application/json' \
     -d '{"name":"my-store","server_count":3,"environment":"development"}'
curl localhost:8001/          # first app is served on 8001
```

Per-phase checks: `scripts/check-phase2.sh` to `check-phase4.sh`, `scripts/check-phase5.py`.
Backend tests: `cd backend && python3 -m unittest -v`.
