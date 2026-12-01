# Sentinel: Requirements (Phase 1)

## Functional
| ID | Requirement | Priority |
|---|---|---|
| F1 | Create an app from a name, server count and environment | Must |
| F2 | Each app gets its own Docker network and N web containers | Must |
| F3 | Ansible configures Nginx and deploys the app files | Must |
| F4 | HAProxy balances traffic across healthy servers per app | Must |
| F5 | Nagios monitors container, Nginx, HTTP, CPU, RAM, disk | Must |
| F6 | On HARD CRITICAL, an event handler runs an Ansible restart | Must |
| F7 | Failed recovery is logged, server stays unhealthy, HAProxy drops it | Must |
| F8 | Scale an app up or down without touching other apps | Must |
| F9 | Delete an app: containers, network, Nagios and HAProxy entries | Must |
| F10 | Dashboard: overview, apps, servers, incidents | Must |
| F11 | Deployment and incident history persisted in SQLite | Must |
| F12 | Auth, AWS deploy | Optional, not planned |

## Non-functional
- Runs on one Linux host with Docker. No cloud.
- Every Docker element is prefixed `sent-`.
- One app failing or being removed never affects another.
- App name is validated before it reaches Terraform, Ansible or a shell.
- Every automation run writes a log file linked from the DB.

## Out of scope
Kubernetes, container replacement on crash, Docker host recovery, Ansible Tower/AWX, multi-host, user management.

## Acceptance (demo script)
1. Deploy `my-store` (3), `portfolio` (2), `blog` (2). Seven containers, three networks, all `sent-` prefixed.
2. Each app answers through its HAProxy port.
3. Stop Nginx in `sent-my-store-web-02`. Nagios goes HARD CRITICAL, Ansible restarts it, incident shows as recovered.
4. Make recovery impossible. Incident shows failed, HAProxy stops routing to that server.
5. Scale `my-store` 3 to 5. `portfolio` and `blog` containers keep the same IDs.
6. Delete `blog`. Its containers, network and monitoring entries are gone.

## Phase exit criteria
| Phase | Done when |
|---|---|
| 2 | `terraform apply` creates network and N `sent-` containers from the image |
| 3 | One playbook run makes every container serve the app on port 80 |
| 4 | Demo step 3 and 4 pass |
| 5 | Demo steps 2, 5, 6 pass via the Flask API |
| 6 | Demo runs end to end from the dashboard |
| 7 | Demo script passes from a clean clone; docs complete |
