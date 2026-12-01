"""Serial adapter for the existing two-ESP measurement firmware."""

from collections import OrderedDict, deque
from datetime import datetime, timezone
import json
from pathlib import Path
import threading
import time
import uuid


class HardwareService:
    """Expose real measurements using the existing node/link state vocabulary."""

    def __init__(self, port, output, serial_factory=None):
        if serial_factory is None:
            try:
                import serial
            except ImportError as exc:
                raise RuntimeError('Hardwarebetrieb benötigt pyserial (uv run aus esp/)') from exc
            serial_factory = serial.Serial
        self.port_name = port
        self.output = Path(output)
        self.serial_factory = serial_factory
        self.lock = threading.RLock()
        self.stopped = threading.Event()
        self.thread = None
        self.port = None
        self.run_id = uuid.uuid4().hex[:12]
        self.revision = 0
        self.running = False
        self.connected = False
        self.error = None
        self.history = deque(maxlen=120)
        self.responses = OrderedDict()
        self.last = None
        self.received_at = None
        self.started_at = time.monotonic()
        self.round_number = 0

    def start(self):
        self.output.parent.mkdir(parents=True, exist_ok=True)
        # Avoid asserting DTR/RTS before opening the device.
        self.port = self.serial_factory(port=None, baudrate=115200, timeout=.2, write_timeout=2)
        self.port.dtr = False
        self.port.rts = False
        self.port.port = self.port_name
        self.port.open()
        # Restart the attached node so its ready message is observable.
        self.port.rts = True
        time.sleep(.15)
        self.port.rts = False
        self.thread = threading.Thread(target=self._run, daemon=True, name='esp-serial')
        self.thread.start()

    def close(self):
        self.stopped.set()
        if self.thread:
            self.thread.join(timeout=3)
        if self.port:
            self.port.close()

    def _record(self, data):
        record = dict(data, recorded_at_utc=datetime.now(timezone.utc).isoformat())
        with self.output.open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(record, ensure_ascii=False, allow_nan=False) + '\n')
            stream.flush()

    def _run(self):
        # The ESP may reboot as the serial port opens. Wait for its ready event.
        pending = None
        deadline = 0
        next_round = 0
        buffer = bytearray()
        try:
            while not self.stopped.is_set():
                now = time.monotonic()
                with self.lock:
                    running, connected = self.running, self.connected
                if connected and running and pending is None and now >= next_round:
                    self.round_number += 1
                    pending = f'{self.run_id}-{self.round_number}'
                    request = {'v': 1, 'type': 'measure', 'run_id': pending,
                               'packet_count': 100, 'packet_bytes': 96, 'interval_ms': 10, 'rtt_count': 5}
                    self.port.write((json.dumps(request) + '\n').encode())
                    deadline = now + 15
                if pending and now >= deadline:
                    self._accept({'type': 'measurement', 'run_id': pending, 'status': 'serial_timeout',
                                  'source_id': 'node-02', 'destination_id': 'node-01', 'sent': None, 'received': None})
                    pending, next_round = None, now + 2
                chunk = self.port.read(512)
                if not chunk:
                    continue
                buffer.extend(chunk)
                if len(buffer) > 16384:
                    buffer.clear()
                    continue
                while b'\n' in buffer:
                    raw, _, rest = buffer.partition(b'\n')
                    buffer = bytearray(rest)
                    try:
                        message = json.loads(raw)
                    except (ValueError, UnicodeDecodeError):
                        continue
                    if not isinstance(message, dict):
                        continue
                    if message.get('type') == 'ready' and message.get('node_id') == 'node-02':
                        with self.lock:
                            self.connected = True
                            self.error = None
                            self.revision += 1
                    elif pending and message.get('run_id') == pending and message.get('type') in ('measurement', 'error'):
                        self._accept(message)
                        pending, next_round = None, time.monotonic() + 2
        except (OSError, ValueError) as exc:
            with self.lock:
                self.connected = False
                self.error = str(exc)
                self.revision += 1

    def _accept(self, result):
        self._record(dict(result, simulated=False, series_id=self.run_id))
        with self.lock:
            self.last = result
            self.received_at = time.monotonic()
            self.history.append(dict(result, time=round(self.received_at-self.started_at, 2)))
            self.revision += 1

    def command(self, data):
        if not isinstance(data, dict):
            raise ValueError('JSON-Objekt erwartet')
        request_id = data.get('request_id')
        if not isinstance(request_id, str) or not 1 <= len(request_id) <= 100:
            raise ValueError('request_id fehlt oder ist ungültig')
        signature = json.dumps(data, sort_keys=True, allow_nan=False)
        with self.lock:
            if request_id in self.responses:
                previous, response = self.responses[request_id]
                if signature != previous:
                    raise ValueError('request_id bereits für anderen Befehl verwendet')
                return response
            if data.get('type') != 'set_running' or not isinstance(data.get('running'), bool):
                raise ValueError('Im Hardwarebetrieb wird nur set_running unterstützt')
            if data['running'] and not self.connected:
                raise ValueError('Sender ist noch nicht bereit')
            self.running = data['running']
            self.revision += 1
            response = {'accepted': True, 'request_id': request_id, 'revision': self.revision}
            self.responses[request_id] = signature, response
            while len(self.responses) > 256:
                self.responses.popitem(last=False)
            return response

    def snapshot(self):
        with self.lock:
            last = dict(self.last) if self.last else {}
            age = time.monotonic() - self.received_at if self.received_at is not None else None
            valid = last.get('status') == 'ok'
            sent, received = last.get('sent'), last.get('received')
            delivery = 100 * received / sent if valid and sent and received is not None else None
            # ESP node-02 transmits to node-01; RSSI belongs to node-01.
            nodes = [
                {'id': 0, 'name': 'node-02', 'connected': self.connected, 'measurements': [
                    {'neighbor_id': 1, 'rx_rssi_dbm': None, 'rtt_ms': last.get('rtt_avg_ms'),
                     'tx_frames': sent, 'rx_unique': received, 'delivery_pct': delivery}]},
                {'id': 1, 'name': 'node-01', 'connected': None, 'measurements': [
                    {'neighbor_id': 0, 'rx_rssi_dbm': last.get('rssi_avg_dbm') if valid else None,
                     'rtt_ms': None, 'tx_frames': None, 'rx_unique': None, 'delivery_pct': None}]},
            ]
            return {'schema_version': 1, 'simulated': False, 'run_id': self.run_id,
                    'revision': self.revision, 'paused': not self.running, 'connected': self.connected,
                    'error': self.error, 'report_age': round(age, 2) if age is not None else None,
                    'nodes': nodes, 'links': [{'a': 0, 'b': 1, 'rssi_ab': last.get('rssi_avg_dbm') if valid else None,
                                               'rssi_ba': None}],
                    'history': list(self.history), 'latest': last or None}
