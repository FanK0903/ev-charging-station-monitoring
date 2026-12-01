# USYD CODE CITATION ACKNOWLEDGEMENT
# I declare that our team led the development of the project startup,
# replay orchestration, and verification workflow.
# OpenAI Codex provided assistance with integration and refinement.
# The team reviewed, tested, and validated the final implementation.

"""Run the EV charging project."""
import argparse
import atexit
import json
import os
import shutil
import socket
import subprocess
import threading
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

import duckdb
from dashboard import Application, create_server
from prepare_data import prepare
from publisher import publish

ROOT = Path(__file__).resolve().parents[1]


def select_replay_window(source, output, start, end):
    """Select session starts in [start, end), retaining complete lifecycles."""
    events = [json.loads(line) for line in Path(source).read_text().splitlines()]
    source_zone = timezone(timedelta(hours=10))
    def event_time(event):
        return datetime.fromisoformat(event['ts'].replace('Z', '+00:00'))
    day = min(event_time(e) for e in events).astimezone(source_zone).date()
    def boundary(value):
        value = value if 'T' in value else f'{day.isoformat()}T{value}'
        return datetime.fromisoformat(value).replace(tzinfo=source_zone)
    lower, upper = boundary(start), boundary(end)
    if upper <= lower:
        raise ValueError('Replay end must be later than start (UTC+10).')
    session_ids = {e['session_id'] for e in events
                   if e['type'] == 'session_start' and lower <= event_time(e) < upper}
    session_events = [e for e in events if e.get('session_id') in session_ids]
    price_end = max([upper] + [event_time(e) for e in session_events])
    initial_prices = {}
    for event in events:
        if event['type'] == 'price_update' and event_time(event) <= lower:
            initial_prices[event['station_id']] = event['event_id']
    initial_ids = set(initial_prices.values())
    selected = [e for e in events if e.get('session_id') in session_ids
                or e['event_id'] in initial_ids
                or (e['type'] == 'price_update' and lower <= event_time(e) < price_end)]
    with Path(output).open('x') as file:
        for event in selected:
            file.write(json.dumps(event, separators=(',', ':')) + '\n')
    info = {'start': lower.isoformat(), 'end': upper.isoformat(),
            'sessions': len(session_ids), 'events': len(selected),
            'selection': 'Session starts in [start, end); complete lifecycles retained.'}
    print('Replay window:', info, flush=True)
    print(f'Minimum publishing time: {len(selected) * 0.1 / 60:.1f} minutes', flush=True)
    return info


class Project:
    def __init__(self):
        self.run = ROOT / 'outputs' / 'runs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        self.run.mkdir(parents=True)
        self.events = None
        self.app = self.server = self.thread = None
        self.port = int(os.environ.get('DASHBOARD_PORT', '8765'))
        self.url = f'http://127.0.0.1:{self.port}'
        atexit.register(self.stop)
        print('Run directory:', self.run, flush=True)

    def prepare(self):
        print('[1/5] Selecting A1 stations and generating datasets', flush=True)
        self.events = prepare(self.run / 'dataset')
        return self.events

    def broker(self):
        print('[2/5] Connecting to MQTT broker', flush=True)
        host = os.environ.get('MQTT_HOST', '127.0.0.1')
        port = int(os.environ.get('MQTT_PORT', '1883'))
        def ready():
            try:
                with socket.create_connection((host, port), timeout=1): return True
            except OSError: return False
        if not ready():
            if host in ('localhost', '127.0.0.1') and port == 1883:
                subprocess.run(['docker', 'compose', '-f', str(ROOT / 'config/compose.yaml'), 'up', '-d', 'broker'], check=True)
            deadline = time.monotonic() + 30
            while not ready():
                if time.monotonic() > deadline: raise TimeoutError('MQTT broker did not start')
                time.sleep(.25)
        print(f'MQTT ready: {host}:{port}', flush=True)

    def start(self):
        print('[3/5] Preparing DuckDB, subscriber and dashboard', flush=True)
        db = self.run / 'charging.duckdb'
        shutil.copy2(ROOT / 'outputs/database/comp5339_assignment2.duckdb', db)
        # Keep A1 data and clear the event tables.
        with duckdb.connect(str(db)) as c:
            for table in ['meter_readings', 'session_ends', 'price_updates', 'charging_sessions', 'event_facts', 'event_receipts']:
                c.execute(f'DELETE FROM {table}')
        try:
            self.app = Application(db, self.run / 'subscriber.jsonl')
            self.server = create_server(self.app, self.port, os.environ.get('DASHBOARD_HOST', '127.0.0.1'))
            self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
            self.thread.start()
            self.app.start()
            deadline = time.monotonic() + 20
            while not self.app.subscribed:
                if time.monotonic() > deadline: raise TimeoutError('MQTT subscription not acknowledged')
                time.sleep(.1)
        except BaseException:
            self.stop()
            raise
        print('Subscribed. Dashboard:', self.url, flush=True)
        return self.url

    def replay(self, short=False, replay_start=None, replay_end=None):
        print('[4/5] Publishing events and storing incoming messages', flush=True)
        source = self.events.with_name('session_replay.jsonl') if short else self.events
        window = None
        if replay_start is not None or replay_end is not None:
            if short or replay_start is None or replay_end is None:
                raise ValueError('Provide both replay times and do not combine them with short=True.')
            source = self.run / 'dataset' / 'window_replay.jsonl'
            window = select_replay_window(self.events, source, replay_start, replay_end)
        try:
            sent = publish(source, self.run / 'publisher.jsonl', progress=lambda value: print(value, flush=True))
            deadline = time.monotonic() + 60
            while True:
                with self.app.lock:
                    processed = self.app.store.connection.execute('SELECT count(*) FROM event_facts').fetchone()[0]
                if processed >= sent: break
                if time.monotonic() > deadline: raise TimeoutError('Subscriber timed out')
                time.sleep(.25)
            state = self.app.state()
            print('[5/5] Completed:', state['usage'], flush=True)
            result = {'published': sent, 'stored_events': sum(state['fact_counts'].values()), 'fact_counts': state['fact_counts'],
                      'fact_states': state['fact_states'], 'delivery_counts': state['delivery_counts'], 'usage': state['usage']}
            if window is not None:
                result['replay_window'] = window
            with (self.run / 'summary.json').open('x') as file: json.dump(result, file, indent=2)
            return result
        except BaseException:
            self.stop()
            raise

    def stop(self):
        if self.server:
            if self.thread and self.thread.is_alive(): self.server.shutdown()
            self.server.server_close()
            self.server = None
        if self.app:
            self.app.stop()
            self.app = None
        if self.thread:
            self.thread.join(timeout=5)
            self.thread = None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--short', action='store_true', help='Replay the six-session demonstration')
    parser.add_argument('--replay-start', help='Replay start in UTC+10: HH:MM or YYYY-MM-DDTHH:MM')
    parser.add_argument('--replay-end', help='Exclusive session-start cutoff in UTC+10')
    parser.add_argument('--check', action='store_true', help='Exit after replay')
    args = parser.parse_args()
    project = Project()
    try:
        project.prepare()
        project.broker()
        project.start()
        project.replay(short=args.short, replay_start=args.replay_start, replay_end=args.replay_end)
        if not args.check:
            print('Dashboard remains available. Press Ctrl+C to stop.', flush=True)
            while True: time.sleep(1)
    except KeyboardInterrupt:
        print('Stopped.', flush=True)
    finally: project.stop()


if __name__ == '__main__': main()
