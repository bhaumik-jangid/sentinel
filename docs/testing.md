# Testing

## Running
```bash
scripts/check-all.sh --quick      # dashboard (28) + backend (18) tests: no Docker, Terraform or Ansible needed
scripts/check-all.sh              # all phase checks in order, then a summary in logs/check-report.txt
scripts/clean-clone-test.sh       # clones the committed repo to a temp dir and runs check-all there
```
Run `scripts/doctor.sh` first if something is missing.

## What each check proves
| Check | Time | Proves |
|---|---|---|
| `check-phase2.sh` | ~1 min | image builds; Terraform creates `sent-` networks and containers; SSH + sudo work; scaling one app leaves another's containers untouched |
| `check-phase3.sh` | ~1.5 min | one playbook run makes every container serve the app; a rerun changes nothing (idempotent); `--tags deploy`; `recover.yml` revives a stopped Nginx |
| `check-phase4.sh` | ~4 min | all 5 services per server turn OK in Nagios; a stopped Nginx is restarted automatically and logged `recovered`; an unrepairable one is logged `failed` and stays CRITICAL; the other server is untouched |
| `check-phase5.py` | ~5.5 min | through the API: 3 servers share traffic via HAProxy; a second app is isolated; scaling 3 to 5 leaves the other app's containers alone; deleting an app removes containers, network, Nagios, HAProxy and inventory entries |
| `check-phase6.sh` | ~10 s | dashboard tests, production build, backend tests |

Automated tests: `backend/test_api.py` (18: validation, port allocation, scaling locks, failed deploys, history kept after delete,
incident ingest, active-incident rules, dashboard serving, health summary) and `frontend/src/*.test.jsx` (19: views rendered from data,
and the whole app mounted against a stubbed API: polling, error banner, form validation, create, scale, refused delete).

Not automated: the dashboard in a real browser against real containers ([demo.md](demo.md) is the manual script) and anything
visual.

## Results
Every check passed on the author's machine while each phase was built. Latest full run, from a fresh clone of the committed repo
(about 12 minutes in total):

```
Sentinel checks, 2026-12-03T15:08:59Z, commit d3f03be (fresh clone: scripts/clean-clone-test.sh)
scripts/check-phase2.sh        PASS     49s
scripts/check-phase3.sh        PASS     80s
scripts/check-phase4.sh        PASS    253s
scripts/check-phase5.py        PASS    323s
scripts/check-phase6.sh        PASS      9s
ALL PASSED
```

To record a new run, execute `scripts/check-all.sh` and paste `logs/check-report.txt` here.

## Problems found while testing, and the fixes
| Phase | Problem | Cause | Fix |
|---|---|---|---|
| 3 | Page said "Deployed" instead of "Deployed by Sentinel" | `ansible -e key=value` cuts the value at the first space | pass extra vars as JSON |
| 3 | `--tags deploy` failed on the page template | fact gathering was skipped by the tag filter | tag the pre-tasks `always` |
| 4 | `sent-nagios` exited immediately | Nagios refuses to start with no hosts or services, and no app exists on first start | permanent `sent-nagios` heartbeat host and service |
| 4 | CPU, RAM and disk stayed UNKNOWN | `check_by_ssh` treats SSH's "Permanently added" warning as failure | `-o LogLevel=ERROR` |
| 4 | A recovery could fire in the middle of a deploy | Nagios checked servers before Ansible had installed Nginx | monitoring is paused during deploy/scale/destroy and registered after Ansible succeeds |
| 4 | Terraform could not delete a network | `sent-nagios` was still attached | `destroy.sh` removes monitoring and disconnects first |
| 4 | "Unrecoverable" test did not break anything | Nginx's init script exits silently once the binary is not executable, so the stop was skipped | stop Nginx first, then remove the execute bit |
| 5 | A late job could write servers onto a reused app id | job finished after its app row was removed | finish step checks id and name still match |
| 6 | Backend tests failed when HAProxy was running locally | deploy verification really called HAProxy | tests no longer touch Docker |
| 6 | A failed incident stayed "active" after a manual fix | nothing logged the manual repair | a failed incident is active only while its server is not healthy |
| 7 | A deploy sat in the Nginx install step for minutes and blocked every later job | each container downloaded package lists and Nginx from the internet (four at once on a slow link, or with no access at all), and nothing limited how long a job could run | the image now ships the package lists and Nginx packages so installs need no internet, the Ansible install retries, and a job that exceeds `SENT_JOB_TIMEOUT` (600 s) is stopped and marked failed |
| 7 | First deploy on a fresh clone would fail | `deploy.sh` never ran `terraform init` (only the checks did) | `deploy.sh` initialises when `.terraform` is missing |
