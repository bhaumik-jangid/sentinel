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
