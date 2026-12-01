> Public edition note: any references below to complete raw caches describe the original private submission only. Contact-bearing API responses are excluded from this public repository.

> Historical delivery record, preserved for provenance. This describes the original submission package, including the complete replay database and generated outputs. The GitHub edition instead ships a compact seed and regenerates outputs; use the current README for startup.

# COMP5339 Assignment 2 - Group 06

## Files

```text
code/          Python code and run_project.ipynb
inputs/        A1 chargers, eligible DC stations and AEMO prices
outputs/       Datasets, database and new run results
evidence/      Dashboard screenshots
config/        Docker, MQTT and SQL files
start.sh       Startup script
requirements.txt
README.md
```

## Run

Use Python 3.13 and Docker Desktop. Start Docker Desktop and run commands from this folder. Choose one startup method.

### Notebook

```bash
./start.sh notebook
```

Open `code/run_project.ipynb` and run cells in order. Stop before the final `project.stop()` cell to inspect the live dashboard; **Run All** also executes that final stop cell. It generates data, starts MQTT and the dashboard, sends the selected replay window and lists output files. The dashboard appears inside the notebook. Click **Open dashboard** to open it in a browser tab. Run the final `project.stop()` cell to stop the services.

### Script

```bash
./start.sh --short
```

The script creates a Python environment on its first run and starts the project with six complete demonstration sessions; use the window options below to choose times. Open http://127.0.0.1:8765. Press Ctrl+C to stop.

### Replay time window

Generation always produces the complete dataset. Set `REPLAY_START` and `REPLAY_END` in the notebook (default `09:00` and `09:15`), or run:

```bash
./start.sh --replay-start 09:00 --replay-end 12:00
```

Times use source UTC+10, not the browser's current timezone. `HH:MM` uses the first generated source date (2026-09-01). For explicit dates or a window crossing midnight, use `2026-09-01T23:00` and `2026-09-02T01:00`.

Sessions starting at or after the start and before the end are selected across all stations. Every selected session retains its complete start, meters and end, including events after the window cutoff. Sessions already active before the start are not selected. The latest known price at the start is included for each station, followed by price changes through the window and any selected session's extended lifecycle. These are original generated events with unchanged timestamps and IDs.

The selected stream is saved as `outputs/runs/<timestamp>/dataset/window_replay.jsonl`; its counts and bounds are recorded in the run summary. The full CSVs and `events.jsonl` remain intact. Selection occurs before publishing, not as a browser-side filter. A several-hour window across 427 stations can take a substantial time at the unchanged minimum 0.1-second publish interval; the estimated minimum duration is printed. Change the settings and start a new run for another window.

`project.replay(replay_start=REPLAY_START, replay_end=REPLAY_END)` uses the chosen window. `project.replay(short=True)` / `--short` retains the six-session demo; `project.replay()` with no options replays all events. Do not combine `--short` with window options.

### Docker

```bash
docker compose -f config/compose.yaml up --build
```

Open http://127.0.0.1:8765. Press Ctrl+C to stop. To stop the broker after any startup method:

```bash
docker compose -f config/compose.yaml down
```

## Data and settings

- `inputs/cleaned_ev_chargers.csv` contains 1,958 A1 records. The project uses all 427 eligible existing DC stations: 277 urban and 150 regional, with 1,622 connectors. Eligibility requires valid coordinates, positive power and positive integer connector counts; no operator filter or sampling cap is used. `inputs/stations.csv` lists them.
- `inputs/aemo_cache/` contains September 2026 AEMO NSW1 prices.
- Generation uses 1 September 2026, seed 5339, 2.7 sessions per connector per day for both site types, and one-minute meter readings. Sessions starting on that day are retained through their complete end, including those ending after midnight. The supplied generator uses an ARENA / Energeia session model.
- Source time is UTC+10. Event timestamps use UTC. Station IDs match A1 `chargers.record_id`.
- Events are sorted by time. At the same time, the order is price, start, meter, end. Only price changes are published.
- MQTT uses QoS 1 and a delay of at least 0.1 seconds. The full generated stream has 136,991 messages and takes at least 3.8 hours to replay. `--short` uses initial prices for all stations plus the first three complete sessions at each of the first two urban stations (sorted by A1 ID): 614 messages, about one minute without inspection pauses. The six sessions span 09:13-14:49 source time. Use `./start.sh` or `project.replay()` only when a full replay is desired.
- The map uses online tiles, Leaflet and Chart.js. Package installation and Docker builds also need internet access.
- Defaults are in the code. Optional environment variables are `MQTT_HOST`, `MQTT_PORT`, `MQTT_TOPIC`, `MQTT_USERNAME`, `MQTT_PASSWORD`, `DASHBOARD_HOST` and `DASHBOARD_PORT`.

## Outputs

`outputs/dataset/` contains station, price, session and meter CSV files, the full `events.jsonl`, and a short `session_replay.jsonl`. The complete data comprise 427 stations, 10,248 hourly prices, 4,041 sessions and 122,931 meter rows. Only changed prices become full-stream events: 5,978 updates; 4,270 unchanged hourly rows remain in the CSV.

`outputs/database/comp5339_assignment2.duckdb` contains the A1 data and A2 events. `config/schema.sql` defines the full schema; `config/migrations/001_events.sql` adds the A2 tables. The full schema uses the DuckDB spatial extension.

Each new run writes its dataset, `charging.duckdb`, MQTT logs and `summary.json` to `outputs/runs/<timestamp>/`.

The included `outputs/dataset/` is the complete generated dataset. The canonical database contains the complete, independently validated MQTT replay: 136,991 accepted events (5,978 prices, 4,041 starts, 122,931 meters and 4,041 ends), 4,041 completed sessions and 102,512.451 kWh. Its event IDs exactly match `outputs/dataset/events.jsonl`. The isolated full replay published, received and accepted all 136,991 messages with no subscriber errors, rejected or duplicate receipts; its shortest publisher interval was 0.100028 seconds. `evidence/full_replay_validation.json` records the reconciliation and log hashes. Full raw publisher and subscriber logs are retained outside this submission package in the local audit directory.

The earlier `outputs/runs/20261103_validation/` database and logs remain a separate six-session browser demonstration: 614 accepted events, six completed sessions and 177.544 kWh. The subscriber was restarted once during popup correction; its on-screen counters describe the current process only, while combined logs and receipts cover all 614 messages. This saved replay was paced and paused for browser inspection on local MQTT port 18884 and dashboard port 8766; normal defaults remain 1883 and 8765. Run commands from this folder; the folder's name does not affect relative paths.

The physical database design keeps raw delivery receipts separate from typed price, session and meter tables, with primary and foreign keys linking A2 events to A1 chargers. This avoids extracting JSON for each dashboard query while preserving the raw audit trail. On the completed 136,991-event database, 15 warm runs of a 39-reading meter-history query took a median 0.353 ms from `meter_readings`, versus 44.007 ms when extracting the same readings from receipt JSON. The station usage aggregation over 122,931 meter readings took a median 2.071 ms. A maintained summary table could reduce that further, but would add state-update complexity for duplicate and out-of-order events; the measured current query is small relative to the 1.5-second dashboard refresh.

The dashboard shows prices, occupancy, session curves and past usage. Each station popup includes its own completed-session count, cumulative metered energy and an active-session selector with a live curve. Idle stations show "No active charging session"; completed curves remain available in the separate panel. Station filtering precedes the recent-session limit; popup active sessions are queried without that limit. Prices are AUD/kWh. Total energy is the sum of each session's highest meter reading. Price averages use the received updates. Missing plug types appear as `Unknown`.

`evidence/` contains browser-verified screenshots, the historical short-run `validation_summary.json` and the later `full_replay_validation.json`. Two stations were clicked; start, meter and end transitions, selection persistence, popup close/reopen and chart instance cleanup were checked. CSV reproducibility, A1/schema preservation and the full MQTT replay were checked. Prolonged load testing beyond the completed full replay and a Docker rebuild were not repeated. The original script/notebook/Docker entry points and requirements are retained; Docker defaults to full replay unless its command is overridden with `python code/pipeline.py --short`.
