# USYD CODE CITATION ACKNOWLEDGEMENT
# I declare that our team led the development of the MQTT replay publisher,
# including event publishing, timing control, and logging functionality.
# OpenAI Codex assisted with integration, debugging, and refinement.
# The team reviewed and validated the final implementation.

"""Publish time-ordered events with QoS 1 and at least 0.1 seconds between messages."""
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import paho.mqtt.client as mqtt


def publish(events, log_path, progress=print):
    lines = Path(events).read_text().splitlines()
    topic = os.environ.get('MQTT_TOPIC', 'COMP5339/Group06/charger/events')
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    if os.environ.get('MQTT_USERNAME'):
        client.username_pw_set(os.environ['MQTT_USERNAME'], os.environ.get('MQTT_PASSWORD'))
    client.connect(os.environ.get('MQTT_HOST', '127.0.0.1'), int(os.environ.get('MQTT_PORT', '1883')), 60)
    client.loop_start()
    previous = None
    try:
        with Path(log_path).open('x') as log:
            for count, line in enumerate(lines, 1):
                event = json.loads(line)
                if previous is not None:
                    time.sleep(max(0, 0.1 - (time.monotonic() - previous)))
                sent = time.monotonic()
                info = client.publish(topic, line, qos=1, retain=False)
                info.wait_for_publish(timeout=10)
                if not info.is_published():
                    raise TimeoutError(f'MQTT publish timed out: {event["event_id"]}')
                log.write(json.dumps({'event_id': event['event_id'], 'sent_at': datetime.now(timezone.utc).isoformat(),
                                     'interval_seconds': None if previous is None else sent - previous}) + '\n')
                log.flush()
                previous = sent
                if count == 1 or count % 100 == 0 or count == len(lines):
                    progress(f'Published {count}/{len(lines)} ({count / len(lines):.0%})')
    finally:
        client.disconnect()
        client.loop_stop()
    return len(lines)
