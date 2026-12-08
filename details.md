SENTINEL - COMPLETE PROJECT DETAILS
===================================

HOW TO USE THIS DOCUMENT
------------------------
This file is a plain-text, self-contained description of the project "Sentinel". It is written so it can be pasted
into any AI assistant (or given to a person) to produce documentation, a project report, a synopsis, a presentation,
a viva preparation sheet, a README, or similar material. Everything stated here is true of the finished project.
When writing from this file: do not invent features, numbers or technologies that are not listed here, and respect the
section "FACTS THAT MUST NOT BE MISSTATED" near the end. Sections are numbered so a request can say "use sections 4 to 6".


1. PROJECT IDENTITY
===================
Name: Sentinel
Full title: Sentinel - Multi-Application Infrastructure Automation and Self-Healing Platform
Author: Bhaumik Jangid
Type: final-year B.Tech Computer Science project (full-stack development major, DevOps minor); the work is DevOps-centred.
Domain: DevOps, infrastructure automation, configuration management, monitoring, self-healing systems.
Source: a git repository with one commit per development phase, tagged phase-0 to phase-7.
Planned duration in the synopsis: 7 weeks, one phase per week (phases 1 to 7); phase 0 is repository setup.
Status: complete. All planned "must have" features are implemented and verified by automated checks.


2. SUMMARY
==========
Sentinel is a lightweight DevOps automation platform. A user opens a web dashboard, types an application name,
chooses how many web servers (1 to 5) and an environment, and clicks Deploy. Sentinel then, without further input:
creates an isolated Docker network and that many Docker containers for the application, configures every container
with Ansible (installs and configures Nginx and deploys the application page), registers the servers with Nagios for
monitoring, puts them behind HAProxy for load balancing, and verifies that the application answers. Afterwards it
keeps watching the servers. If Nginx stops on a server, Nagios detects it, an event handler runs an Ansible recovery
playbook that repairs the server (it restarts Nginx and puts back whatever is missing), and the incident and its result are recorded and shown on the dashboard. If recovery
fails, the incident is recorded as failed, the server stays marked unhealthy and HAProxy keeps traffic away from it.

Several applications can exist at the same time. Each has its own network, containers, inventory, monitoring entries,
load-balancer port and history, so deploying, scaling or deleting one never affects another.

The deployed "application" is deliberately simple: a static HTML page served by Nginx that shows the application name,
a welcome message, the name of the server that answered, the environment and the operating system. The project is about
infrastructure automation, not about building a complicated web application.

One-sentence pitch: "Name and server count in, isolated, configured, load-balanced, monitored and self-healing web
servers out."


3. PROBLEM STATEMENT, OBJECTIVES AND SCOPE
==========================================
Problem statement
  Managing several applications and their server environments by hand needs repetitive configuration, separate
  monitoring for each environment, and manual reaction to failures. This causes configuration inconsistencies, human
  error and slow responses, and gets harder as the number of servers grows. Sentinel integrates provisioning,
  configuration management, monitoring, load balancing and first-line recovery in one platform, which reduces repetitive
  manual work, improves consistency and allows faster detection and recovery from common service failures.

Objectives (from the project synopsis)
  - Automate the deployment of multiple web applications using Docker containers.
  - Provision and manage infrastructure dynamically using Terraform.
  - Configure web servers and deploy applications using Ansible playbooks and roles.
  - Monitor server and application availability using Nagios.
  - Implement automated service recovery when failures are detected.
  - Distribute application traffic across healthy servers using HAProxy.
  - Provide a centralized dashboard for managing applications, monitoring infrastructure and viewing recovery history.

Scope (in)
  - A local infrastructure automation platform on one Linux machine running Docker.
  - Multiple independent Nginx-based applications, each with its own Docker network and containers.
  - Create, deploy, view servers, monitor, scale (1 to 5 servers) and delete applications from a dashboard.
  - Automated recovery that repairs a failed web server by re-applying its configuration (restarting Nginx, restoring its configuration
    and website files, reinstalling Nginx if it is missing).

Scope (out, deliberately not built)
  - Kubernetes, multi-host or cloud deployment (AWS was an optional extension and is not implemented).
  - Replacing a crashed container or recovering a failed Docker host.
  - Ansible Tower/AWX, custom Ansible plugins, complex dynamic-inventory integrations.
  - User accounts, authentication, HTTPS.
  - Vagrant (an alternative VM-based Ansible setup; not required for the Docker design).


4. TECHNOLOGY STACK AND WHY EACH WAS CHOSEN
===========================================
Each technology has exactly one responsibility. "Do not make three tools perform the same job" was a design rule.

  Docker: provides the web servers as lightweight, isolated containers on the local machine. Containers are not virtual
    machines; they share the host kernel but have isolated processes, filesystems and networks.
  Terraform: creates and destroys the Docker network and containers for each application (infrastructure lifecycle).
    It does not configure anything inside the containers. Uses the kreuzwerker/docker provider (version 3.x) and one
    Terraform workspace per application so each application has separate state.
  Ansible: configures the containers over SSH (agentless): installs and configures Nginx, deploys the application files,
    installs a health probe, and performs recovery. Uses roles, handlers, tags, facts, variables, prompts, blocks and
    environment variables.
  Nagios Core 4.4.6 (the open-source Nagios engine; the commercial Nagios XI is a separate product built on top of it and is not used): monitors every server and decides when it is unhealthy (retries, then HARD CRITICAL). It does not fix
    anything itself; it triggers the event handler.
  HAProxy (official haproxy:lts image): distributes traffic across an application's servers and removes servers that fail
    health checks.
  Nginx: the web server inside each container (Ubuntu 24.04 package, version 1.24).
  Python Flask: the backend API; it orders and runs automation jobs, stores history and serves the built dashboard.
  SQLite: stores applications, servers, deployments and incidents.
  React 19 with Vite 7: the management dashboard (control and visualization only, not the automation engine).
  Shell scripts: the glue (deploy, destroy, start, checks).
  Python scripts: generators for Ansible inventories, Nagios configuration and HAProxy configuration.
  Test tools: Python unittest for the backend, Vitest with jsdom and Testing Library for the dashboard.

Author's development environment (what the project was built and verified on)
  Ubuntu Linux with Docker, Terraform 1.16.1, ansible-core 2.20.1, Python 3.14, Flask 3.1.3, Node.js 24.11.0 with npm 11.6.1,
  Vite 7.3.8, Vitest 3.2.7. Container base image: Ubuntu 24.04. Nagios Core 4.4.6 runs inside its container.
  Minimum versions the tooling checks for: Terraform 1.4, Node.js 20.19.


5. ARCHITECTURE
===============
5.1 Four layers
  User interface layer: the React dashboard.
  Orchestration layer: the Flask API with SQLite and a single background worker that runs the automation scripts.
  Infrastructure layer: Terraform and Docker (networks and server containers).
  Configuration and operations layer: Ansible, Nagios and HAProxy.

5.2 What runs where
  On the host machine: the Flask API (port 5000, serves the dashboard too), Terraform, Ansible, the scripts, SQLite, logs.
  In Docker containers:
    - sent-<app>-web-01 ... 05 : the application's web servers (one network per application)
    - sent-nagios              : Nagios Core, its web UI, Ansible (for recovery) and the event handler
    - sent-haproxy             : the load balancer
  Docker networks:
    - sent-<app>-network       : one per application, holding only that application's web servers
    - sent-infra-network       : where sent-nagios and sent-haproxy live
    sent-nagios and sent-haproxy are additionally attached to every application network so they can reach the servers by
    container name (Docker's built-in DNS).

5.3 Control flow (how the pieces connect)
  Browser -> Flask API -> (one job at a time) deploy.sh / destroy.sh -> Terraform -> Docker network and containers ->
  generated Ansible inventory -> Ansible playbook over SSH -> Nginx and app configured -> Nagios registration ->
  HAProxy backend -> HTTP check through HAProxy -> status saved.
  Monitoring and recovery: Nagios checks servers -> on HARD CRITICAL of the Nginx service, event handler recover.sh ->
  Ansible recover.yml re-applies the server's configuration -> result written to logs/recovery.jsonl -> Flask reads the file -> incident shown.

5.4 The boundary rule
  "Terraform creates infrastructure, Ansible configures it, Nagios monitors it, and the recovery handler coordinates repair."
  HAProxy routes traffic. Flask only orders and records work.

5.5 Naming convention (every Docker element starts with sent-)
  Images: sent-webserver, sent-nagios, sent-haproxy
  Application network: sent-<app>-network          example: sent-my-store-network
  Web container: sent-<app>-web-<NN>               example: sent-my-store-web-02
  Infrastructure containers: sent-nagios, sent-haproxy; infrastructure network: sent-infra-network
  Label on application networks and containers: sent.app=<app>
  Application name rule: 2 to 21 characters, lowercase letters, digits and hyphens, starting with a letter.
  Reserved names: default (Terraform's own workspace) and infra (would collide with sent-infra-network).

5.6 Ports
  5000            dashboard and API (loopback only)
  8001 to 8020    one HAProxy port per application; the application's slot number n (1 to 20) gives port 8000 + n
  8404            HAProxy statistics page
  8080            Nagios web UI, at /nagios4/ (read-only, loopback only)
  2000 + n*10 + k SSH to server k (1 to 9) of the application in slot n, published on 127.0.0.1 only, used by Ansible
  5173            Vite development server (development only)
  Inside the networks: Nginx listens on 80 and sshd on 22 in every web container.

5.7 Concurrency model
  Terraform keeps its "current workspace" in a shared working directory, so two runs at once could use the wrong state.
  Therefore all deploy, scale and delete jobs run one at a time on a single worker thread inside the Flask process.
  Each application can be in only one operation at a time; a second request returns HTTP 409.


6. DETAILED WORKFLOWS
=====================
6.1 Create (deploy) an application
  1. POST /api/apps with name, server_count (1 to 5) and environment (development or production). The API validates the
     name against the rule, rejects reserved names, checks uniqueness, and allocates the smallest free slot number 1 to 20.
  2. A row is stored with status "deploying" and a deployment record is queued; the API answers 202 immediately.
  3. The worker runs scripts/deploy.sh. It first removes the application from Nagios (pausing monitoring).
  4. Terraform (workspace named after the application) creates the network sent-<app>-network and the containers.
  5. scripts/gen-inventory.py writes two Ansible inventories from Terraform's output: one for the host (127.0.0.1 plus the
     published SSH port) and one for Nagios (container names, port 22).
  6. ansible-playbook site.yml configures every server: waits for SSH, gathers facts, installs Nginx, removes the default
     site, writes the Nginx site configuration, starts Nginx, deploys the application page, writes an environment file and
     installs the health probe.
  7. Nagios registration: scripts/gen-nagios.py writes the application's host group, hosts and five services; sent-nagios is
     attached to the application network; the configuration is validated and Nagios is reloaded.
  8. HAProxy registration: scripts/gen-haproxy.py writes the application's frontend and backend; sent-haproxy is attached to
     the network; the configuration is validated and HAProxy is reloaded.
  9. The worker checks that an HTTP request through the application's HAProxy port returns 200 (skipped if HAProxy is not
     running). The server rows are stored and the status becomes "running". Any failure sets the status to "failed" and
     keeps the log.
  The Nginx packages and package lists are shipped inside the sent-webserver image, so installing Nginx needs no internet access
  inside the containers. The duration depends mainly on the number of servers.

6.2 Scale an application (PATCH /api/apps/<name> with server_count)
  The same deploy script runs again with the new count. Terraform adds or removes containers (existing containers are not
  recreated), Ansible configures the new ones (existing ones report no changes), and Nagios and HAProxy are updated.
  HAProxy keeps serving during a scale-up; only Nagios monitoring is paused for that application.
  Other applications are not touched: their containers keep the same container IDs (verified by an automated check).

6.3 Delete an application (DELETE /api/apps/<name>)
  scripts/destroy.sh removes the application from Nagios and HAProxy first (and disconnects those containers from the
  application's network, which Terraform requires), then runs terraform destroy, deletes the Terraform workspace and the
  generated inventories. The application row is deleted; deployment and incident history is kept.

6.4 Monitoring
  Nagios checks each server on these services:
    Nginx process : over SSH, runs the probe "sent-probe proc nginx" on the server. Check every 30 seconds.
    HTTP          : check_http on port 80. Check every 30 seconds.
    CPU           : probe, load average per core as a percentage; warning 80, critical 100. Check every minute.
    Memory        : probe, memory used percentage; warning 90, critical 95. Check every minute.
    Disk          : probe, root filesystem used percentage; warning 90, critical 95. Check every minute.
  The host (container) check is a TCP connection to the SSH port (container availability).
  Failure timing: a failed check is retried every 15 seconds; three failed attempts make the state HARD, so a failure is
  confirmed about one minute after it starts.
  Notifications are disabled. A permanent host "sent-nagios" with a "Heartbeat" service exists because Nagios refuses to
  start when no hosts or services are defined, and no application exists on first start.

6.5 Load balancing
  Each application gets a frontend on its own port (8000 + slot) and a backend with round-robin balancing. Servers are
  health-checked with HTTP GET / every 5 seconds; two failures remove a server from rotation and two successes bring it
  back. Server names are re-resolved through Docker's DNS, so a restarted container's new address is picked up.
  Each Nginx response carries an X-Sent-Server header and each page shows its server name, which makes the balancing visible.

6.6 Self-healing (automatic recovery)
  1. Nginx stops on a server (for example web-02).
  2. Nagios's Nginx process check fails, retries, and after three attempts reports HARD CRITICAL.
  3. HAProxy has already removed that server from rotation after its own failed health checks.
  4. Nagios calls the event handler nagios/handlers/recover.sh on every soft failure and state change, but the handler acts only on
     HARD CRITICAL, which happens once per failure; it exits immediately for any other state and validates its arguments first.
  5. The handler writes a "detected" event, then runs "ansible-playbook recover.yml -l <that server>" using the
     container-name inventory. The playbook re-applies the server's configuration (restoring whatever is missing and starting Nginx) and waits for port 80.
  6. The handler writes a "finished" event with result recovered or failed and the name of the Ansible log file.
  7. Flask reads logs/recovery.jsonl every 2 seconds and stores incidents; the dashboard shows them.
  8. Nagios's next check returns OK and the server shows healthy again; HAProxy puts it back in rotation.
  The repair playbook uses the same roles as a normal deployment, so it puts back whatever is missing: Nginx's package and program
  (reinstalled from packages kept in the image, so no internet is needed), the site configuration and the website files, and then starts
  Nginx. It was tested by breaking Nginx six ways (stopped, killed, configuration corrupted, website files deleted, uninstalled, program
  deleted) and checking that the site answered again after each repair.
  Scope: the event handler is attached to the Nginx process check. A fault that leaves Nginx running but broken (for example deleted
  website files) is seen by the HTTP check and HAProxy stops using that server, but the automatic repair is not triggered by the HTTP
  check; the Reapply button in the dashboard (POST /api/apps/<name>/redeploy) repairs it. The recorded action label is "restart nginx".
  Measured in a real run with the earlier restart-only repair: the Ansible restart took about 3 seconds; a failed recovery took about 17 seconds (15 of them
  waiting for port 80 that never opened).
  If recovery fails: the incident is "failed", the service stays CRITICAL, no further attempts are made (the handler acts
  only on entering HARD CRITICAL), HAProxy keeps the server out, and the incident counts as active on the dashboard
  until the server is healthy again (for example after a manual fix). The failed incident stays in the history.
  Important limitation: this repairs a service-level failure (Nginx). It does not replace a crashed container or repair
  the Docker host; such a case shows up as a failed incident.

6.7 Restarts of the platform
  Every job has a time limit (SENT_JOB_TIMEOUT, default 600 seconds). A job that exceeds it has its whole process group stopped
  (terminate first so Terraform can release its state lock, then kill), is logged as timed out and marked failed, so one hung job
  cannot block the single worker. The application can then be deleted or scaled again.
  If the Flask process stops while a job is queued or running, the job and its application are marked failed at the next
  start; the application can be scaled again (retry) or deleted. Web containers have no restart policy and no init system,
  so they do not come back by themselves after a host reboot.


7. DATA MODEL
=============
SQLite database file backend/sentinel.db (created automatically, not committed to git).
  applications: id (1 to 20, also the port slot), name (unique), server_count, environment, status, created_at.
    status values: deploying, running, scaling, deleting, failed.
  servers: id, app_id (links to applications, deleted with it), name (unique, example sent-my-store-web-01), ssh_port,
    config_status (configured).
  deployments: id, app_name, action (create, scale, delete), status (queued, running, succeeded, failed), log_path,
    started_at, finished_at. Keeps app_name instead of a link so history survives deleting the application.
  incidents: id, app_name, server_name, detected_at, resolved_at, recovery_action, result (pending, recovered, failed), log;
    unique on (server_name, detected_at). Also survives deleting the application.
Server health is not stored. It is read live from Nagios' JSON interface:
    unhealthy  : the Nginx process or HTTP service is CRITICAL
    recovering : as unhealthy, and a recovery incident is pending
    pending    : first checks not finished yet (about a minute after a deploy)
    healthy    : those services are OK
    unknown    : Nagios is unreachable or does not list the server
Active incident rule: an incident is active if it is pending, or if it failed and its server is not currently healthy and
  no later recovery succeeded.
Recovery event log (logs/recovery.jsonl), one JSON object per line, for example:
  {"event":"detected","app":"my-store","server":"sent-my-store-web-02","at":"2026-12-03T15:01:45Z","action":"restart nginx","result":"pending"}
  {"event":"finished","app":"my-store","server":"sent-my-store-web-02","at":"2026-12-03T15:01:48Z","action":"restart nginx","result":"recovered","log":"recover-sent-my-store-web-02-1796310105.log","detected_at":"2026-12-03T15:01:45Z"}
Reading the file (instead of letting the Nagios container call the API) keeps the API on loopback; replaying the file after a
restart is safe because ingestion is idempotent.


8. API (HTTP, JSON, no authentication, loopback only)
=====================================================
  GET    /                              the built dashboard (or a message saying it is not built)
  GET    /api/apps                      list applications (name, server_count, environment, status, http_port, created_at, last deployment)
  POST   /api/apps                      create and deploy; body: name, server_count (1 to 5), environment; returns 202 with deployment id
  GET    /api/apps/<name>               one application
  PATCH  /api/apps/<name>               scale; body: server_count; returns 202
  DELETE /api/apps/<name>               tear down; returns 202
  POST   /api/apps/<name>/redeploy      re-run the idempotent deploy for the application; returns 202
  POST   /api/apps/<name>/probe         body: requests (1 to 50, default 12); sends separate requests through the application's HAProxy
                                        port and returns how many each server answered and which expected servers never answered
  GET    /api/config                    links to the Nagios UI and the HAProxy statistics page
  GET    /api/apps/<name>/servers       servers with ip, health, per-service status, a "checks" object (for every Nagios check: state,
                                        whether it is HARD, retry counter such as 2/3, Nagios output, last and next check time),
                                        cpu/memory/disk percentages, config status
  GET    /api/overview                  totals, health counts, active incidents, recent recoveries
  GET    /api/incidents                 up to 100 newest incidents (optional ?app=<name>)
  GET    /api/deployments               up to 100 newest deployments (optional ?app=<name>)
  GET    /api/deployments/<id>/log      plain-text log of one deployment
  Errors are JSON {"error": "..."}: 400 invalid input, 404 not found, 409 conflict (duplicate name, application busy, 20-application limit).
  That is 10 API paths and 13 method-and-path combinations.


9. COMPONENT DETAILS
====================
9.1 Terraform (terraform/)
  main.tf: provider kreuzwerker/docker ~> 3.0, Terraform >= 1.4. Resource docker_network "app" named sent-<app>-network with
    label sent.app. Resource docker_container "web", count = server_count, named sent-<app>-web-NN, image sent-webserver:latest,
    attached to the network, SSH port 22 published on 127.0.0.1 at ssh_base_port + server number, label sent.app.
  variables.tf: app_name (validated by the name rule), server_count (1 to 5, default 2), ssh_base_port.
  outputs.tf: "servers", a list of name, ip and ssh_port for every container (used to generate inventories and configs).

9.2 Docker images (docker/)
  sent-webserver: Ubuntu 24.04 with openssh-server, sudo and python3, plus the package lists and the downloaded (not installed)
    Nginx packages so Ansible can install Nginx without internet access; user "ansible" with passwordless sudo and key-only SSH
    login (password login and root login disabled); runs sshd. Nginx is not in the image; Ansible installs it. The public key
    is generated by scripts/build-image.sh into .keys/ (never committed) and copied into the image.
  sent-nagios: Ubuntu 24.04 with Nagios Core 4, the monitoring plugins, Apache (for the web UI), ansible-core, an SSH client
    and curl. Uses the packaged Nagios configuration but loads only Sentinel's objects. Its entrypoint copies the SSH key with
    correct ownership, starts Apache and runs Nagios as the main process so a reload signal works. Event handler timeout 120 s.
  sent-haproxy: the official haproxy:lts image, started with Sentinel's base configuration and the generated per-application files.

9.3 Ansible (ansible/)
  ansible.cfg: roles path, host key checking off, retry files off, pipelining on.
  site.yml: hosts all (the inventory file selects the application); become; environment DEBIAN_FRONTEND=noninteractive;
    vars_prompt welcome_message (skipped when passed with -e); pre-tasks wait_for_connection (60 s) and fact gathering, both
    tagged always; roles nginx, app, probe.
  recover.yml: re-applies the nginx, app and probe roles (the same as site.yml, without the prompt) and waits for port 80; used with
    -l <server>. This restores a missing package, program, configuration or website files as well as restarting Nginx.
  Role nginx: install the package (from the packages shipped in the image, without recommended extras, retried up to 3 times) inside a
    block with a rescue that fails with a clear message; reinstall it if the program file is missing; remove the default site;
    template /etc/nginx/conf.d/sent-app.conf (listen 80, root /var/www/sent-app, X-Sent-Server header, Cache-Control no-store so
    browsers never cache the page); start Nginx;
    handler "restart nginx" when configuration changes. Tags install and config.
  Role app: create the web root; template the default page (application name, welcome message, server name, environment, OS
    from facts) or copy a custom directory if app_src_dir is defined; write /etc/sent-app.env with APP_NAME and APP_ENV.
    Block with rescue. Tag deploy.
  Role probe: installs /usr/local/bin/sent-probe, a small shell script with modes proc, cpu, mem and disk that follows the Nagios
    plugin exit-code convention. Tag monitoring.
  Inventory: generated per application by scripts/gen-inventory.py: one group per application (hyphens become underscores)
    with variables app_name, app_env, ansible_user, key file and SSH options. Two files per application: <app>.ini for the host
    and <app>.net.ini for the Nagios container.
  Syllabus (Unit VI) coverage: introduction and architecture (agentless, control node, managed nodes over SSH); installation;
    basic inventory; roles; command-line usage (ansible -m ping, ansible-playbook -l and --tags); playbooks; handlers;
    environment variables; variables; facts; prompts; tags; blocks. Not implemented: Ansible with Vagrant, AWS deployment.
  Idempotency: running site.yml a second time reports zero changes (verified by an automated check).

9.4 Nagios (nagios/)
  sent-base.cfg: time period, a contact (nagiosadmin, the user the web UI expects) with notifications disabled, the commands
    (SSH-port check, HTTP check, probe over SSH, recovery handler, heartbeat), host and service templates with the timings in
    section 6.4, and the permanent sent-nagios heartbeat host.
  conf.d/<app>.cfg (generated): a host group sent-<app>, one host per server carrying a custom variable naming its application,
    and the five services; the Nginx process service has the event handler attached.
  handlers/recover.sh: the event handler described in section 6.6.
  Reloading: scripts validate the configuration with nagios4 -v and only then reload; an invalid configuration is never loaded.

9.5 HAProxy (haproxy/)
  00-base.cfg: global and default settings, a resolver using Docker's DNS (127.0.0.11), and a statistics listener on 8404.
  conf.d/<app>.cfg (generated): frontend sent-<app>-in on the application's port; backend sent-<app>-web with round-robin,
    HTTP health checks and one server line per container.

9.6 Backend (backend/)
  app.py: the Flask application and all routes, input validation, health and overview assembly, serving of the dashboard.
  jobs.py: the single worker thread and queue, with a per-job time limit; runs the scripts, writes deployment logs, verifies through HAProxy, stores results;
    marks interrupted work as failed at startup; guards against writing onto a removed or re-used application.
  db.py: small SQLite helper (one short-lived connection per call). schema.sql: the four tables.
  nagios.py: reads Nagios's JSON status interface and turns it into server health and metrics.
  infra.py: asks Docker whether a container is running and for container addresses; degrades to safe defaults without Docker.
  incidents.py: ingests logs/recovery.jsonl into the incidents table.
  test_api.py: 18 automated tests using stub scripts instead of Terraform and Docker.

9.7 Dashboard (frontend/)
  React 19 and Vite 7, no router and no UI library. Three tabs.
  Overview: five headline numbers (applications, server containers, healthy servers, unhealthy servers, active incidents), active
    incidents and recent recovery events.
  A header with links to the Nagios UI and the HAProxy statistics page.
  Applications: create form with live validation and a deployment preview (the containers and network that will be created);
    table of applications with status, environment, a scale control, the HAProxy link, last deployment and delete; selecting an
    application shows its servers (container, IP, health, Nginx and HTTP status, CPU, RAM, disk, Ansible status), its
    deployments and a live deployment log viewer.
  Incidents: every incident with detection time, application, server, action, result and duration; full deployment history.
  Every view polls the API every 3 seconds, keeps the last good data when a refresh fails and shows an error banner when the API
  is unreachable. Flask serves the built dashboard at /, so production is one URL; in development "npm run dev" proxies /api.
  Source files: App, Overview, Applications, Incidents, Badge (status badges and error banner), api (API client), usePolling
  (polling hook), format (helpers), main, styles, plus two test files (28 tests), and useConfig (links to Nagios and HAProxy).

9.8 Scripts (scripts/)
  start.sh            check prerequisites, build image, start Nagios and HAProxy, build dashboard if needed, run the API
  doctor.sh           check tools, versions and ports
  build-image.sh      create the SSH key (once) and build sent-webserver
  nagios-up.sh        build and start sent-nagios
  haproxy-up.sh       build and start sent-haproxy
  deploy.sh           the deploy and scale pipeline (Terraform, inventory, Ansible, Nagios, HAProxy)
  destroy.sh          the teardown pipeline
  gen-inventory.py, gen-nagios.py, gen-haproxy.py   generators from Terraform's output
  nagios-app.sh, haproxy-app.sh                      add or remove one application in Nagios or HAProxy
  nagios-reload.sh, haproxy-reload.sh                validate then reload
  nagios-state.sh     read one service's state from Nagios
  check-phase2.sh to check-phase6.sh (phase 5's check is the Python script check-phase5.py), check-all.sh, clean-clone-test.sh
                      the verification suite (section 11)


10. REPOSITORY STRUCTURE (every tracked file)
=============================================
  README.md, details.md, .gitignore
  terraform/        main.tf, variables.tf, outputs.tf, .terraform.lock.hcl
  ansible/          ansible.cfg, site.yml, recover.yml
    roles/nginx/    tasks/main.yml, handlers/main.yml, defaults/main.yml, templates/sent-app.conf.j2
    roles/app/      tasks/main.yml, defaults/main.yml, templates/index.html.j2
    roles/probe/    tasks/main.yml, files/sent-probe
    inventory/      (empty placeholder; generated files are git-ignored)
  docker/           webserver/Dockerfile, nagios/Dockerfile, nagios/entrypoint.sh, haproxy/Dockerfile
  nagios/           sent-base.cfg, handlers/recover.sh, conf.d/ (placeholder; generated files ignored)
  haproxy/          00-base.cfg, conf.d/ (placeholder; generated files ignored)
  backend/          app.py, db.py, jobs.py, nagios.py, infra.py, incidents.py, schema.sql, requirements.txt, test_api.py
  frontend/         package.json, package-lock.json, vite.config.js, index.html, src/ (12 source and test files)
  scripts/          the 22 scripts listed in section 9.8 (shell and Python)
  docs/             requirements.md, design.md, demo.md, testing.md, viva-notes.md
Git-ignored (created at run time, never committed): .keys/ (SSH key pair), docker/webserver/authorized_keys, Terraform state and
.terraform/, ansible/inventory/*, nagios/conf.d/*, haproxy/conf.d/*, logs/, *.db, node_modules/, frontend/dist/.
Size: roughly 85 tracked files; about 1,050 lines of Python, 520 of shell, 650 of JavaScript/JSX, 50 of CSS, 70 of Terraform,
130 of Ansible YAML and 250 of configuration, templates, Dockerfiles and SQL.


11. TESTING AND VERIFICATION
============================
Automated unit and integration tests
  Backend, 18 tests (Python unittest, stub scripts, no Docker needed, about 4.5 seconds): input validation, creation and server
  listing, duplicate and unknown names, port-slot allocation and reuse after delete, scaling and the busy-application lock, failed
  deployments, history kept after deletion, incident ingestion (idempotent, partial lines ignored, older formats), active-incident
  rules (including clearing after a manual fix), dashboard serving, health summarising. The tests are independent of the machine's
  Docker state.
  Dashboard, 28 tests (Vitest): 19 render the views from data (overview numbers, server table, Nagios check details, load-balancing
  bars, deployment preview, incident and deployment tables, helpers, API client behaviour); 9 mount the whole app in a simulated
  browser against a stubbed API (loading, error banner, selecting an application, form validation and posting, scaling, a refused
  delete, header links, expanding a server to its Nagios checks, the load-balancing test, reapplying configuration).
End-to-end checks (they create real containers; each cleans up after itself)
  Phase 2 (49 s): the image builds, Terraform creates sent- networks and containers, SSH and sudo work, scaling one application leaves
    another's containers untouched.
  Phase 3 (80 s): one playbook run makes every server serve the application, a rerun changes nothing, a tagged run works, recover.yml
    revives a stopped Nginx.
  Phase 4 (253 s): all five services per server turn OK in Nagios, a stopped Nginx is restarted automatically and logged as recovered,
    an unrepairable Nginx is logged as failed and stays CRITICAL, the other server is untouched.
  Phase 5 (323 s): through the API, three servers share traffic via HAProxy, a second application is isolated, scaling 3 to 5 leaves
    the other application's containers unchanged, deleting an application removes its containers, network, Nagios, HAProxy and
    inventory entries.
  Phase 6 (9 s): dashboard tests, production build, backend tests.
  Full run from a fresh clone of the committed repository (scripts/clean-clone-test.sh): all five passed, about 12 minutes in total.
  The dashboard demo in a real browser is a manual script (docs/demo.md); it is not automated.

Problems found during testing and how they were fixed
  - Phase 3: a welcome message with spaces was cut to its first word because Ansible's key=value extra variables split on spaces; fixed by passing JSON.
  - Phase 3: a tagged run (--tags deploy) failed because fact gathering was skipped; fixed by tagging the pre-tasks always.
  - Phase 4: Nagios exited at startup with "no hosts defined" because no application existed yet; fixed with a permanent heartbeat host.
  - Phase 4: CPU, memory and disk checks stayed UNKNOWN because the SSH check plugin treats SSH's host-key warning as a failure; fixed with LogLevel=ERROR.
  - Phase 4: monitoring a server before Ansible finished would trigger a recovery during deployment; fixed by pausing monitoring during changes and registering after Ansible succeeds.
  - Phase 4: Terraform could not delete a network that sent-nagios was still attached to; fixed by disconnecting first in destroy.sh.
  - Phase 4: the "unrecoverable" test did nothing because Nginx's init script exits silently when the binary is not executable; fixed by stopping Nginx before removing the permission.
  - Phase 5: a job finishing late could write servers onto a re-used application slot; fixed with an identity check.
  - Phase 6: backend tests failed when HAProxy happened to be running locally; fixed by isolating tests from Docker.
  - Phase 6: a failed incident stayed "active" after a manual repair; fixed so it is active only while the server is not healthy.
  - Phase 7: a deploy sat in the Nginx install step for minutes because each container downloaded packages from the internet and nothing limited a job's run time; fixed by shipping the packages in the image, retrying the install, and adding a job time limit.
  - Phase 7: the first deploy on a fresh clone would fail because terraform init was never run outside the checks; fixed in deploy.sh.


12. SECURITY CONSIDERATIONS
===========================
  - Application names are validated (strict pattern, reserved names) before reaching Terraform, Ansible, file paths, container names or shell commands; the handler and generators validate again.
  - SSH into containers is key-only; password and root login are disabled; the private key lives in .keys/ and is git-ignored.
  - The API, the Nagios UI, HAProxy ports and SSH ports are published on 127.0.0.1 only.
  - There is no authentication or HTTPS: the platform is intended for one trusted local machine.
  - Scripts are run with argument lists, never built from user input as shell strings.
  - The recovery handler can only run the repair playbook against one named server per event.


13. LIMITATIONS AND FUTURE WORK
===============================
Limitations (by design)
  - Recovery re-applies a server's configuration (restarts Nginx, restores its configuration and website files, reinstalls Nginx);
    crashed containers, lost SSH access and Docker host failures are not repaired (they are recorded as failed incidents).
  - The automatic repair is triggered by the Nginx process check only; the HTTP check removes a broken server from load balancing,
    and the Reapply button repairs it.
  - Containers share the host kernel, so CPU, memory and disk percentages are the host's view, not per-container values.
  - One machine, local Docker only; no authentication; no HTTPS.
  - At most 5 servers per application and 20 applications; deploy, scale and delete run one at a time.
  - Web containers have no restart policy and no init system.
  - Nagios notifications are off; its UI is read-only.
  - Ansible with Vagrant and AWS deployment (optional in the original plan) are not implemented.
Future work
  - Container replacement as a second recovery path.
  - Authentication and HTTPS.
  - Per-container resource limits so CPU and memory are per server.
  - Notifications from Nagios (email or chat).
  - A cloud deployment target (for example AWS) and multi-host support.


14. DEVELOPMENT PROCESS (git tags phase-0 to phase-7, matching the synopsis timeline)
=====================================================================================
  Phase 0  Repository skeleton, naming rule (sent- prefix), git workflow of one commit per phase.
  Phase 1  (week 1) Requirements, design decisions, ports, data model, API, flows.
  Phase 2  (week 2) sent-webserver image and the Terraform module.
  Phase 3  (week 3) Ansible roles, playbooks, inventory generator, deploy script.
  Phase 4  (week 4) Nagios image and configuration, health probe, event handler and automatic recovery.
  Phase 5  (week 5) HAProxy and the Flask backend with SQLite, job runner, incident ingestion.
  Phase 6  (week 6) React dashboard, served by Flask.
  Phase 7  (week 7) Testing, clean-clone verification, tooling (doctor, start, check-all) and documentation.
Method: each phase ended with an automated exit check that had to pass before the next phase started.


15. DEMONSTRATION SCRIPT (about 10 minutes)
===========================================
  Start: scripts/start.sh, open http://127.0.0.1:5000.
  1. Deploy three applications from the dashboard: my-store (3 servers), portfolio (2), blog (2). Show the preview, the statuses, the servers filling in. Overview shows 3 applications and 7 containers.
  2. Open the application's Load balancing panel and press Send 12 requests: the bars show how many requests each of the
     application's servers answered. (A browser alone can look stuck on one server because of caching.)
  3. Stop Nginx on a server (docker exec sent-my-store-web-02 service nginx stop): it turns unhealthy, then recovering, then healthy; the Incidents tab shows a recovered incident with its duration.
  4. Make recovery impossible on another server (stop Nginx and remove the execute permission of /usr/sbin/nginx): the incident ends failed, the server stays unhealthy, HAProxy stops sending it traffic, Overview shows one active incident.
  5. Scale my-store from 3 to 5: the other applications are untouched.
  6. Delete blog: its containers, network, monitoring and load-balancer entries disappear; the others keep running.


16. KEY POINTS FOR REPORTS AND PRESENTATIONS
============================================
Main messages
  - Four tools, four clear jobs: Terraform creates, Ansible configures, Nagios monitors, a handler repairs, HAProxy routes.
  - Isolation: every application has its own network, containers, inventory, monitoring and port; operations on one never touch another.
  - Self-healing with honest failure handling: automatic repair, recorded outcome, traffic kept away from a server that could not be fixed.
  - Everything is automated and verified: a one-command start, five end-to-end checks, 46 automated tests, and a clean-clone run.
Numbers worth quoting
  7 weeks, 8 phases (0 to 7), 4 database tables, 10 API paths, 3 dashboard tabs, 5 monitored services per server, 1 to 5 servers per
  application, up to 20 applications, failure confirmed in about 1 minute, Ansible restart about 3 seconds (earlier restart-only repair), 18 backend tests,
  28 dashboard tests, full verification about 12 minutes, roughly 2,700 lines of code and configuration.
Suggested structures
  Report chapters: Introduction; Problem statement and objectives; Literature or tool survey (Docker, Terraform, Ansible, Nagios,
  HAProxy); System analysis and requirements; System design (architecture, data model, API, flows); Implementation (per component);
  Testing and results; Problems faced and solutions; Conclusion, limitations and future work.
  Presentation (about 12 slides): title; problem; objectives; architecture diagram; technology and roles; deployment flow;
  self-healing flow; dashboard; testing; demo; limitations and future work; conclusion.
Diagram ideas (all derivable from sections 5 and 6): layered architecture; deployment pipeline; self-healing sequence; per-application
  isolation (networks and containers); data model.


17. FACTS THAT MUST NOT BE MISSTATED
====================================
  - The servers are Docker containers, not virtual machines.
  - Recovery repairs a server by re-applying its configuration; it does not replace crashed containers or fix lost SSH access.
  - There is no authentication and no HTTPS; everything listens on loopback.
  - AWS deployment, Kubernetes and Ansible with Vagrant are not implemented.
  - CPU, memory and disk figures are host-wide because containers share the kernel.
  - The deployed application is a simple static page served by Nginx.
  - Nagios is Nagios Core 4.4.6, the open-source Nagios engine; Nagios XI (commercial) is not used. Notifications are disabled.
  - Maximum 5 servers per application and 20 applications.
  - The dashboard's real-browser demo is manual; the automated tests cover the API, infrastructure behaviour and dashboard components.


18. GLOSSARY
============
  Container: an isolated process environment sharing the host kernel (Docker).
  Terraform workspace: a separate state within one Terraform configuration; Sentinel uses one per application.
  Inventory: the list of servers Ansible manages; Sentinel generates one per application.
  Role, handler, tag, fact, block, prompt: standard Ansible features, all used here (see section 9.3).
  Idempotent: running the same configuration again changes nothing.
  SOFT and HARD state: Nagios reports a problem as SOFT while retrying and as HARD once the retry limit is reached.
  Event handler: a command Nagios runs when a service changes state; here it triggers recovery.
  Health check: a periodic test a monitor or load balancer uses to decide whether a server is usable.
  Round-robin: sending each request to the next server in turn.
  Slot: the application's number 1 to 20, which determines its HAProxy and SSH ports.
  Nagios Core and Nagios XI: Nagios Core is the open-source Nagios monitoring engine and is what Sentinel runs. Nagios XI is a separate
  commercial product built on top of Core, adding a configuration GUI and wizards; it is not used in this project.
