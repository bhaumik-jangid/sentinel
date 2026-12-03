-- id doubles as the port slot: SSH ports 2000 + id*10 + n, HAProxy port 8000 + id (so id is 1..20).
CREATE TABLE IF NOT EXISTS applications (
  id           INTEGER PRIMARY KEY,
  name         TEXT NOT NULL UNIQUE,
  server_count INTEGER NOT NULL,
  environment  TEXT NOT NULL,
  status       TEXT NOT NULL,   -- deploying | running | scaling | deleting | failed
  created_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS servers (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  app_id        INTEGER NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
  name          TEXT NOT NULL UNIQUE,
  ssh_port      INTEGER NOT NULL,
  config_status TEXT NOT NULL   -- configured
);

-- History tables keep the app name, not a foreign key, so history outlives the app.
CREATE TABLE IF NOT EXISTS deployments (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  app_name    TEXT NOT NULL,
  action      TEXT NOT NULL,    -- create | scale | delete
  status      TEXT NOT NULL,    -- queued | running | succeeded | failed
  log_path    TEXT,
  started_at  TEXT NOT NULL,
  finished_at TEXT
);

CREATE TABLE IF NOT EXISTS incidents (
  id              INTEGER PRIMARY KEY AUTOINCREMENT,
  app_name        TEXT NOT NULL,
  server_name     TEXT NOT NULL,
  detected_at     TEXT NOT NULL,
  resolved_at     TEXT,
  recovery_action TEXT,
  result          TEXT NOT NULL DEFAULT 'pending',   -- pending | recovered | failed
  log             TEXT,
  UNIQUE (server_name, detected_at)
);
