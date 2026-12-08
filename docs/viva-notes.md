# Viva notes

## One sentence
Sentinel turns "name + server count" into isolated, configured, load-balanced and monitored web servers, and repairs a failed web server on its own.

## Who does what
| Tool | Job | Not its job |
|---|---|---|
| Terraform | create/destroy the Docker network and containers | configuring anything inside them |
| Ansible | configure over SSH: Nginx, app files, health probe; re-apply a server's configuration to repair it | creating containers |
| Nagios | decide a server is unhealthy (retries, then HARD CRITICAL) | fixing it |
| Event handler | run the recovery playbook, record the incident | deciding health |
| HAProxy | spread traffic, drop servers that fail health checks | monitoring history |
| Flask | order the work, store history, serve the dashboard | doing the work itself (it runs the scripts) |

## Ansible syllabus map (Unit VI)
| Topic | Where |
|---|---|
| Introduction, how it works, architecture | control node = the host (and `sent-nagios` for recovery); managed nodes = `sent-<app>-web-NN` over SSH; agentless |
| Installation | `sudo apt install ansible` |
| Basic inventory | `scripts/gen-inventory.py` writes `ansible/inventory/<app>.ini`: one group per app, with vars |
| Roles | `ansible/roles/nginx`, `app`, `probe` |
| Command-line usage | `ansible -i inventory/my-store.ini all -m ping`; `ansible-playbook -i inventory/my-store.ini site.yml -l sent-my-store-web-02` |
| Playbooks | `ansible/site.yml` (configure), `ansible/recover.yml` (repair) |
| Handlers | `roles/nginx/handlers/main.yml`: restart Nginx when its config changes |
| Variables | role `defaults/`, inventory vars `app_name`, `app_env`, `nginx_http_port` |
| Facts | `setup` in `site.yml`; the page shows the OS from `ansible_facts` |
| Environment variables | play-level `environment:` (`DEBIAN_FRONTEND`); `/etc/sent-app.env` written by the `app` role |
| Prompts | `vars_prompt: welcome_message` (skipped when passed with `-e`) |
| Tags | `install`, `config`, `deploy`, `monitoring`; `always` on the pre-tasks |
| Blocks | `block`/`rescue` in the `nginx` and `app` roles |
| Vagrant, AWS | not implemented (optional in the project doc) |

## Two flows to be able to draw
**Deploy:** validate, allocate id, Terraform workspace + apply, inventory generated from Terraform output, Ansible, Nagios
registered, HAProxy backend added, HTTP check through HAProxy, status saved.
**Recovery:** Nginx stops, Nagios retries (about a minute), HARD CRITICAL, handler runs `recover.yml`, port 80 checked, result written
to `logs/recovery.jsonl`, Flask ingests it, Incidents tab shows `recovered` or `failed`; HAProxy has already stopped sending traffic.

## Likely questions
- **Why containers, not VMs?** Lightweight, start in seconds, still isolated processes, filesystem and network. They share the host kernel, so CPU/RAM/disk figures are the host's view.
- **Why a workspace per app?** Separate Terraform state, so changing one app cannot touch another. Because workspaces share a directory, jobs run one at a time.
- **Why does Ansible need SSH in the container?** The project follows Ansible's agentless SSH model, so the image carries sshd and an `ansible` user with key login only.
- **What if recovery fails?** The incident is recorded `failed`, the service stays CRITICAL, HAProxy keeps the server out, and it shows as an active incident until the server is healthy again.
- **Why Nagios Core and not Nagios XI?** Core is the open-source Nagios engine (XI is a commercial product built on it, adding a GUI and wizards). Core is free, configured purely from files, and runs in a container, so Sentinel can register and remove servers automatically.
- **What does the repair do exactly?** It re-runs the same Ansible roles as a deployment against that one server, so a stopped Nginx is started and a missing configuration, website files or Nginx package are put back.
- **What if the container itself crashes?** Out of scope: Sentinel records a failed incident but does not replace it.
- **Why not POST incidents to the API?** The Nagios container would need to reach the API. Flask reads the log file instead, so the API stays on loopback.
- **Security?** No authentication, loopback only, no HTTPS; app names are validated because they end up in container names and file paths; SSH is key-only.
- **What would you add next?** Container replacement as a second recovery path, authentication, per-container resource limits so metrics are per server, notifications, AWS deployment.
