# USYD CODE CITATION ACKNOWLEDGEMENT
# I declare that our team was responsible for the data-preparation workflow,
# including A1 station selection, generator configuration, and event-stream preparation.
# OpenAI Codex provided assistance with integration and refinement.
# The team reviewed the resulting code and validated the generated data.

"""Select stations and build the event stream."""
from pathlib import Path
from datetime import datetime, timezone, timedelta
from collections import Counter
import csv
import hashlib
import json
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]

def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))

def write_json(path, value):
    with path.open("x", encoding="utf-8") as file:
        json.dump(value, file, ensure_ascii=False, indent=2)

def prepare(run):
    RUN = EVENT_DIR = OUTPUT = Path(run)
    INPUT = ROOT / "inputs"
    RUN_ID = RUN.parent.name
    SOURCE_TIMEZONE = timezone(timedelta(hours=10))
    RUN.mkdir(parents=True, exist_ok=True)
    stations_a1 = read_csv(INPUT / "cleaned_ev_chargers.csv")
    urban_regions = {"Newcastle and Lake Macquarie", "Illawarra", "Central Coast"}
    candidates = []
    for row in stations_a1:
        if (row["is_dc"] != "True"
                or row["development_status"] != "existing"):
            continue
        if not all(row[key] for key in ("latitude", "longitude", "power_kw", "number_of_plugs_clean")):
            continue
        lat, lon = float(row["latitude"]), float(row["longitude"])
        power, plugs = float(row["power_kw"]), float(row["number_of_plugs_clean"])
        if not (-90 <= lat <= 90 and -180 <= lon <= 180 and power > 0
                and plugs > 0 and plugs.is_integer()):
            continue
        region = row["SA4_NAME26"]
        site_type = "urban" if region.startswith("Sydney -") or region in urban_regions else "regional"
        candidates.append({
            "station_id": row["record_id"], "name": row["site_name"] or row["address"],
            "lat": lat, "lon": lon, "site_type": site_type,
            "connectors": int(plugs), "max_kw": power,
        })

    stations = []
    for site_type in ("urban", "regional"):
        group = sorted((s for s in candidates if s["site_type"] == site_type),
                       key=lambda s: s["station_id"])
        stations.extend(group)
    station_file = RUN / "stations_input.csv"
    with station_file.open("x", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(stations[0]))
        writer.writeheader()
        writer.writerows(stations)
    print("A1 records:", len(stations_a1))
    print("Selected stations:", dict(Counter(s["site_type"] for s in stations)))

    shutil.copytree(INPUT / "aemo_cache", RUN / "aemo_cache")
    subprocess.run([sys.executable, str(ROOT / "code/generate_dataset.py"),
        "--stations", str(station_file), "--start", "2026-09-01", "--days", "1",
        "--sessions-per-connector-day", "2.7", "2.7",
        "--seed", "5339", "--region", "NSW1", "--meter-every", "1", "--out", str(RUN)], check=True)
    prices = read_csv(RUN / "prices_hourly.csv")
    sessions = read_csv(RUN / "sessions.csv")
    meters = read_csv(RUN / "session_metering.csv")


    def utc_ts(value):
        return datetime.fromisoformat(value).replace(tzinfo=SOURCE_TIMEZONE).astimezone(
            timezone.utc).isoformat().replace("+00:00", "Z")


    def session_id(value):
        return f"{RUN_ID}:{value}"


    def make_event(kind, ts, station_id, **fields):
        event = {"type": kind, "ts": utc_ts(ts), "station_id": station_id, **fields}
        content = json.dumps(event, sort_keys=True, separators=(",", ":"))
        event["event_id"] = hashlib.sha256(content.encode("utf-8")).hexdigest()
        return event


    events = []
    last_price = {}
    for row in sorted(prices, key=lambda r: (r["station_id"], r["ts"])):
        station = row["station_id"]
        price = float(row["price_per_kwh"])
        if last_price.get(station) != price:
            events.append(make_event("price_update", row["ts"], station, price_per_kwh=price))
            last_price[station] = price

    for row in sessions:
        fields = {"session_id": session_id(row["session_id"]), "connector_id": row["connector_id"]}
        events.append(make_event("session_start", row["start_ts"], row["station_id"], **fields))
        events.append(make_event("session_end", row["end_ts"], row["station_id"], **fields))

    for row in meters:
        values = {key: float(row[key]) for key in
                  ("energy_kwh", "power_kw", "voltage_v", "current_a", "soc_pct")}
        events.append(make_event("meter", row["ts"], row["station_id"],
                                 session_id=session_id(row["session_id"]),
                                 connector_id=row["connector_id"], **values))

    priority = {"price_update": 0, "session_start": 1, "meter": 2, "session_end": 3}
    events.sort(key=lambda e: (e["ts"], priority[e["type"]], e["station_id"],
                               e.get("session_id", ""), e["event_id"]))
    EVENT_FILE = EVENT_DIR / "events.jsonl"


    def write_events(path, records):
        with path.open("x", encoding="utf-8") as file:
            for event in records:
                file.write(json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n")


    write_events(EVENT_FILE, events)
    print("Event counts:", dict(Counter(e["type"] for e in events)))
    print("UTC range:", events[0]["ts"], "to", events[-1]["ts"])
    print("Event stream:", EVENT_FILE)

    # Short demonstration: first three complete sessions at two urban stations.
    demo_stations = [s["station_id"] for s in stations if s["site_type"] == "urban"][:2]
    demo_ids = {session_id(row["session_id"]) for station in demo_stations
                for row in sorted((r for r in sessions if r["station_id"] == station),
                                  key=lambda r: r["start_ts"])[:3]}
    first_prices = {}
    for event in events:
        if event["type"] == "price_update":
            first_prices.setdefault(event["station_id"], event["event_id"])
    price_ids = set(first_prices.values())
    fixture = [e for e in events if e.get("session_id") in demo_ids
               or e["event_id"] in price_ids]
    FIXTURE_FILE = EVENT_DIR / "session_replay.jsonl"
    write_events(FIXTURE_FILE, fixture)
    summary = {
        "run_id": RUN_ID,
        "generation": {"start": "2026-09-01", "days": 1, "seed": 5339,
                       "sessions_per_connector_day": [2.7, 2.7], "meter_every_minutes": 1},
        "stations": len(stations), "hourly_prices": len(prices), "sessions": len(sessions),
        "meter_rows": len(meters), "event_counts": dict(Counter(e["type"] for e in events)),
        "unchanged_prices_removed": len(prices) - sum(e["type"] == "price_update" for e in events),
        "fixture_counts": dict(Counter(e["type"] for e in fixture)),
    }
    write_json(OUTPUT / "summary.json", summary)
    print(json.dumps(summary, indent=2))


    return EVENT_FILE
