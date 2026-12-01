# USYD CODE CITATION ACKNOWLEDGEMENT
# I declare that our team led the design and development of the DuckDB
# event-storage system, including event processing and historical analytics.
# OpenAI Codex assisted with implementation refinement, integration, and verification.
# The team reviewed, tested, and validated the final implementation.

"""Store events and query charging sessions."""
from __future__ import annotations

import hashlib
import json
import threading
import uuid
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path

import duckdb

HERE = Path(__file__).resolve().parent
DB = HERE.parent / "outputs" / "database" / "comp5339_assignment2.duckdb"
MIGRATION = HERE.parent / "config" / "migrations" / "001_events.sql"


def serialized(method):
    @wraps(method)
    def call(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)
    return call


def _timestamp(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)


class EventStore:
    def __init__(self, path=DB):
        self._lock = threading.RLock()
        self.connection = duckdb.connect(str(path))

    @serialized
    def close(self):
        self.connection.close()

    @serialized
    def migrate(self):
        c = self.connection
        c.execute("BEGIN")
        try:
            present = c.execute("SELECT count(*) FROM information_schema.tables WHERE table_name='a2_schema_migrations'").fetchone()[0]
            if not present or not c.execute("SELECT count(*) FROM a2_schema_migrations WHERE version=1").fetchone()[0]:
                c.execute(MIGRATION.read_text())
                c.execute("INSERT INTO a2_schema_migrations(version) VALUES (1)")
            c.execute("COMMIT")
        except Exception:
            c.execute("ROLLBACK")
            raise

    @serialized
    def ingest_raw(self, payload: bytes | str, received_at: datetime | None = None):
        """Store the received text and its processing outcome."""
        raw = payload.decode("utf-8", errors="replace") if isinstance(payload, bytes) else payload
        arrival = received_at or datetime.now(timezone.utc)
        event_key = hashlib.sha256(raw.encode()).hexdigest()
        try:
            message = json.loads(raw)
            if not isinstance(message, dict):
                raise ValueError("MQTT JSON must be an object")
            event_key = message.get("event_id") or event_key
            return self._ingest(message, raw, arrival)
        except (KeyError, ValueError, TypeError, AttributeError,
                duckdb.ConstraintException, duckdb.ConversionException) as exc:
            result = {"receipt_id": str(uuid.uuid4()), "event_key": event_key,
                      "status": "rejected", "reason": str(exc)}
            self.connection.execute("INSERT INTO event_receipts VALUES (?,?,?,?,?,?)",
                                    [result["receipt_id"], result["event_key"], arrival, raw, result["status"], result["reason"]])
            return result

    @serialized
    def ingest(self, message: dict, received_at: datetime | None = None):
        """Store a message and update its session."""
        raw = json.dumps(message, sort_keys=True, separators=(",", ":"), default=str)
        return self.ingest_raw(raw, received_at)

    def _ingest(self, message, raw, arrival):
        c = self.connection
        event_key = message["event_id"]
        receipt_id = str(uuid.uuid4())
        c.execute("BEGIN")
        try:
            try:
                kind = message["type"]
                station = message["station_id"]
                ts = _timestamp(message["ts"])
                session = connector = None
                price = energy = power = voltage = current = soc = None
                if kind != "price_update":
                    session = message["session_id"]
                    connector = str(message["connector_id"])
                if kind == "price_update":
                    price = float(message["price_per_kwh"])
                if kind == "meter":
                    energy = float(message["energy_kwh"])
                    power = float(message["power_kw"]) if "power_kw" in message else None
                    voltage = float(message["voltage_v"]) if "voltage_v" in message else None
                    current = float(message["current_a"]) if "current_a" in message else None
                    soc = float(message["soc_pct"]) if "soc_pct" in message else None
                if c.execute("SELECT 1 FROM event_facts WHERE event_key=?", [event_key]).fetchone():
                    status, reason = "duplicate", "Event already stored"
                else:
                    state = "pending" if kind in ("meter", "session_end") else "accepted"
                    c.execute("INSERT INTO event_facts VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                              [event_key, kind, station, ts, session, connector, price, energy, power,
                               voltage, current, soc, state])
                    if kind == "price_update":
                        c.execute("INSERT INTO price_updates VALUES (?,?,?,?)", [event_key, station, ts, price])
                    if kind == "session_start":
                        existing = c.execute("SELECT 1 FROM charging_sessions WHERE session_id=?", [session]).fetchone()
                        if existing:
                            c.execute("UPDATE event_facts SET state='conflict' WHERE event_key=?", [event_key])
                        else:
                            c.execute("INSERT INTO charging_sessions VALUES (?,?,?,?,?)",
                                      [session, station, connector, ts, event_key])
                    if session:
                        self._reconcile(session)
                    state = c.execute("SELECT state FROM event_facts WHERE event_key=?", [event_key]).fetchone()[0]
                    status, reason = ("rejected", "conflicting session identity or transition") if state == "conflict" else (state, None)
            except (KeyError, ValueError, TypeError) as exc:
                status, reason = "rejected", str(exc)
            c.execute("INSERT INTO event_receipts VALUES (?,?,?,?,?,?)",
                      [receipt_id, event_key, arrival, raw, status, reason])
            c.execute("COMMIT")
            return {"receipt_id": receipt_id, "event_key": event_key, "status": status, "reason": reason}
        except Exception:
            c.execute("ROLLBACK")
            raise

    def _reconcile(self, session_id):
        c = self.connection
        row = c.execute("SELECT s.station_id,s.connector_id,s.start_ts,e.end_ts FROM charging_sessions s LEFT JOIN session_ends e USING(session_id) WHERE s.session_id=?", [session_id]).fetchone()
        if not row:
            return
        station, connector, start, end = row
        facts = c.execute("SELECT event_key,event_type,station_id,connector_id,event_ts,energy_kwh,power_kw,voltage_v,current_a,soc_pct FROM event_facts WHERE session_id=? AND state='pending' ORDER BY event_ts,event_key", [session_id]).fetchall()
        for key, kind, fact_station, fact_connector, ts, energy, power, voltage, current, soc in facts:
            if fact_station != station or fact_connector != connector or ts < start or (end is not None and ts > end):
                c.execute("UPDATE event_facts SET state='conflict' WHERE event_key=?", [key])
            elif kind == "session_end":
                if end is not None:
                    c.execute("UPDATE event_facts SET state='conflict' WHERE event_key=?", [key])
                else:
                    c.execute("INSERT INTO session_ends VALUES (?,?,?)", [key, session_id, ts])
                    c.execute("UPDATE event_facts SET state='accepted' WHERE event_key=?", [key])
                    late = c.execute("SELECT event_key FROM meter_readings WHERE session_id=? AND event_ts>?", [session_id, ts]).fetchall()
                    for (late_key,) in late:
                        c.execute("DELETE FROM meter_readings WHERE event_key=?", [late_key])
                        c.execute("UPDATE event_facts SET state='conflict' WHERE event_key=?", [late_key])
                    end = ts
            elif kind == "meter":
                c.execute("INSERT INTO meter_readings VALUES (?,?,?,?,?,?,?,?)", [key, session_id, ts, energy, power, voltage, current, soc])
                c.execute("UPDATE event_facts SET state='accepted' WHERE event_key=?", [key])

    @serialized
    def active_sessions(self, station_id=None):
        return self.connection.execute("SELECT * FROM active_sessions WHERE (? IS NULL OR station_id=?) ORDER BY start_ts", [station_id, station_id]).fetchall()

    @serialized
    def meter_history(self, session_id):
        return self.connection.execute("SELECT event_ts,energy_kwh,power_kw,voltage_v,current_a,soc_pct FROM meter_readings WHERE session_id=? ORDER BY event_ts,event_key", [session_id]).fetchall()

    @serialized
    def current_prices(self):
        return self.connection.execute("SELECT * FROM current_prices ORDER BY station_id").fetchall()

    @serialized
    def usage_statistics(self, station_id=None):
        return self.connection.execute("""SELECT s.station_id, count(*) AS sessions_started,
            count(e.end_ts) AS sessions_completed, sum(m.last_kwh) AS metered_kwh
            FROM charging_sessions s LEFT JOIN (
              SELECT session_id,max(energy_kwh) AS last_kwh FROM meter_readings GROUP BY session_id
            ) m USING(session_id) LEFT JOIN session_ends e USING(session_id)
            WHERE (? IS NULL OR s.station_id=?) GROUP BY s.station_id ORDER BY s.station_id""",
            [station_id, station_id]).fetchall()

    @serialized
    def pricing_statistics(self, station_id=None):
        return self.connection.execute("SELECT station_id,count(*) AS updates, min(price_per_kwh), avg(price_per_kwh), max(price_per_kwh) FROM price_updates WHERE (? IS NULL OR station_id=?) GROUP BY station_id ORDER BY station_id", [station_id,station_id]).fetchall()
