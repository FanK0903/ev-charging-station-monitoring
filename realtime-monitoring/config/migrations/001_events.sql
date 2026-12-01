CREATE TABLE IF NOT EXISTS a2_schema_migrations (
  version INTEGER PRIMARY KEY, applied_at TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
);

CREATE TABLE IF NOT EXISTS event_receipts (
  receipt_id VARCHAR PRIMARY KEY,
  event_key VARCHAR NOT NULL,
  received_at TIMESTAMPTZ NOT NULL,
  raw_json VARCHAR NOT NULL,
  status VARCHAR NOT NULL CHECK (status IN ('accepted','pending','duplicate','rejected')),
  reason VARCHAR
);

CREATE TABLE IF NOT EXISTS event_facts (
  event_key VARCHAR PRIMARY KEY,
  event_type VARCHAR NOT NULL CHECK (event_type IN ('price_update','session_start','meter','session_end')),
  station_id VARCHAR NOT NULL REFERENCES chargers(record_id),
  event_ts TIMESTAMPTZ NOT NULL,
  session_id VARCHAR,
  connector_id VARCHAR,
  price_per_kwh DOUBLE,
  energy_kwh DOUBLE,
  power_kw DOUBLE,
  voltage_v DOUBLE,
  current_a DOUBLE,
  soc_pct DOUBLE,
  state VARCHAR NOT NULL CHECK (state IN ('accepted','pending','conflict')),
  CHECK (price_per_kwh IS NULL OR price_per_kwh >= 0),
  CHECK (energy_kwh IS NULL OR energy_kwh >= 0),
  CHECK (power_kw IS NULL OR power_kw >= 0),
  CHECK (soc_pct IS NULL OR (soc_pct >= 0 AND soc_pct <= 100))
);

CREATE TABLE IF NOT EXISTS price_updates (
  event_key VARCHAR PRIMARY KEY REFERENCES event_facts(event_key),
  station_id VARCHAR NOT NULL REFERENCES chargers(record_id),
  event_ts TIMESTAMPTZ NOT NULL,
  price_per_kwh DOUBLE NOT NULL CHECK (price_per_kwh >= 0)
);

CREATE TABLE IF NOT EXISTS charging_sessions (
  session_id VARCHAR PRIMARY KEY,
  station_id VARCHAR NOT NULL REFERENCES chargers(record_id),
  connector_id VARCHAR NOT NULL,
  start_ts TIMESTAMPTZ NOT NULL,
  start_event_key VARCHAR NOT NULL UNIQUE REFERENCES event_facts(event_key)
);

CREATE TABLE IF NOT EXISTS session_ends (
  event_key VARCHAR PRIMARY KEY REFERENCES event_facts(event_key),
  session_id VARCHAR NOT NULL UNIQUE REFERENCES charging_sessions(session_id),
  end_ts TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS meter_readings (
  event_key VARCHAR PRIMARY KEY REFERENCES event_facts(event_key),
  session_id VARCHAR NOT NULL REFERENCES charging_sessions(session_id),
  event_ts TIMESTAMPTZ NOT NULL,
  energy_kwh DOUBLE NOT NULL CHECK (energy_kwh >= 0),
  power_kw DOUBLE,
  voltage_v DOUBLE,
  current_a DOUBLE,
  soc_pct DOUBLE CHECK (soc_pct IS NULL OR (soc_pct >= 0 AND soc_pct <= 100))
);

CREATE VIEW current_prices AS
SELECT station_id, price_per_kwh, event_ts FROM price_updates
QUALIFY row_number() OVER (PARTITION BY station_id ORDER BY event_ts DESC, event_key DESC) = 1;

CREATE VIEW active_sessions AS
SELECT s.session_id, s.station_id, s.connector_id, s.start_ts
FROM charging_sessions s LEFT JOIN session_ends e USING(session_id)
WHERE e.session_id IS NULL;
