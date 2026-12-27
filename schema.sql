CREATE TABLE IF NOT EXISTS views (slug TEXT PRIMARY KEY, readers INTEGER NOT NULL DEFAULT 0);

-- one row per visit to a post, for later analysis; never returned by the API
CREATE TABLE IF NOT EXISTS visits (
  id INTEGER PRIMARY KEY,
  at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,  -- UTC
  slug TEXT NOT NULL,
  new_reader INTEGER NOT NULL,
  ip TEXT, country TEXT, region TEXT, city TEXT, timezone TEXT, network TEXT,
  user_agent TEXT, language TEXT, referrer TEXT
);
CREATE INDEX IF NOT EXISTS visits_slug_at ON visits (slug, at);
