# Demo script (all from the dashboard)

## Start
```bash
scripts/build-image.sh
scripts/nagios-up.sh
scripts/haproxy-up.sh
(cd frontend && npm install && npm run build)
python3 backend/app.py          # then open http://127.0.0.1:5000
```
For development with hot reload: run `npm run dev` in `frontend/` and open http://localhost:5173 (it proxies `/api` to Flask).

## 1. Deploy three applications
Applications tab, "Create application": `my-store` with 3 servers, `portfolio` with 2, `blog` with 2.
The preview shows the containers and network before you deploy. Each app goes `deploying`, then `running`.
Select an app to see its servers; health shows `pending` for about a minute, then `healthy`.
Overview should read: 3 applications, 7 server containers.

## 2. Traffic is balanced
Select an app, open **Load balancing** and press **Send 12 requests**: the bars show how many each of that app's servers answered.
(A browser alone can look stuck on one server because of caching. The app link `:800x` also works; use a private window or `curl`.)

## 3. Automatic recovery
```bash
docker exec sent-my-store-web-02 service nginx stop
```
Within about a minute the server shows `unhealthy`, then `recovering`, then `healthy` again.
The Incidents tab shows a `recovered` incident with how long it took; Overview lists it under recent recovery events.

## 4. Failed recovery
```bash
docker exec sent-my-store-web-01 sh -c 'service nginx stop && chmod 000 /usr/sbin/nginx'
```
The incident ends `failed`, the server stays `unhealthy`, and Overview shows 1 active incident.
HAProxy stops sending it traffic: refresh the app page and web-01 never appears (stats: http://127.0.0.1:8404/).
Fix it by hand to continue: `docker exec sent-my-store-web-01 sh -c 'chmod 755 /usr/sbin/nginx && service nginx start'`.
The server turns healthy and the active incident clears; the failed incident stays in the history.

## 5. Scale one app
Set `my-store` to 5 and press Scale. `portfolio` and `blog` are untouched (their deployments list shows nothing new).

## 6. Remove one app
Delete `blog`. Its containers, network, monitoring and load balancer entries are removed; the other apps keep running.

## Clean up
Delete the remaining apps in the dashboard, then `docker rm -f sent-nagios sent-haproxy`.
