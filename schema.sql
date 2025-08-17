-- Tables are created automatically by the app, but you can run this if you prefer.
CREATE TABLE IF NOT EXISTS interactions (
  id SERIAL PRIMARY KEY,
  session_id VARCHAR(64) NOT NULL,
  ts TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  action TEXT NOT NULL,
  payload JSON
);

CREATE TABLE IF NOT EXISTS queries (
  id SERIAL PRIMARY KEY,
  session_id VARCHAR(64) NOT NULL,
  query TEXT NOT NULL,
  source TEXT NOT NULL,
  n_results INTEGER NOT NULL,
  ts TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
