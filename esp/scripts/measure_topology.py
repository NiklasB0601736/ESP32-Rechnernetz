"""Measure each configured receiver in order using the USB sender."""

import argparse
import datetime
import json
from pathlib import Path
import time
import uuid

import serial


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', required=True)
    parser.add_argument('--topology', type=Path, default=Path(__file__).resolve().parents[1] / 'topologies/star_1_sender_3_receivers.json')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--rounds', type=int, default=10)
    parser.add_argument('--pause', type=float, default=2)
    args = parser.parse_args()
    if args.rounds < 1 or args.pause < 0:
        parser.error('Ungültige Anzahl oder Pause')
    topology = json.loads(args.topology.read_text())
    nodes = {node['id']: node for node in topology['nodes']}
    sender = [node for node in nodes.values() if node['role'] == 'sender']
    if len(sender) != 1:
        parser.error('Topologie benötigt genau einen Sender')
    sender = sender[0]
    peers = [nodes[link['destination']] for link in topology['links'] if link['source'] == sender['id']]
    if not peers or any(not node.get('mac') or node['role'] != 'receiver' for node in peers):
        parser.error('Empfänger oder MAC-Adresse fehlt')
    series = uuid.uuid4().hex[:12]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    port = serial.Serial(port=None, baudrate=115200, timeout=.2, write_timeout=2)
    port.dtr = port.rts = False
    port.port = args.port
    with args.output.open('a', encoding='utf-8') as output, port:
        def save(data):
            record = dict(data, series_id=series, recorded_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
            output.write(json.dumps(record, ensure_ascii=False) + '\n')
            output.flush()
            print(json.dumps(record, ensure_ascii=False), flush=True)
        # Reset to obtain and validate the sender's current identity.
        port.rts = True
        time.sleep(.15)
        port.rts = False
        ready = None
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            try:
                message = json.loads(port.readline())
                if isinstance(message, dict) and message.get('type') == 'ready':
                    ready = message
                    break
            except (ValueError, UnicodeDecodeError):
                pass
        if not ready or ready.get('node_id') != sender['id']:
            raise RuntimeError('Erwarteter Sender nicht bereit: ' + repr(ready))
        save({'type': 'series_start', 'sender': sender['id'], 'targets': [p['id'] for p in peers],
              'rounds_per_target': args.rounds, 'pause_seconds': args.pause})
        for peer in peers:
            save({'type': 'target_start', 'source_id': sender['id'], 'destination_id': peer['id']})
            for index in range(1, args.rounds + 1):
                run_id = f'{series}-{peer["id"]}-{index}'
                request = {'v': 1, 'type': 'measure', 'run_id': run_id, 'peer_id': peer['id'],
                           'peer_mac': peer['mac'], 'packet_count': 100, 'packet_bytes': 96,
                           'interval_ms': 10, 'rtt_count': 5}
                port.write((json.dumps(request) + '\n').encode())
                deadline = time.monotonic() + 15
                response = None
                while time.monotonic() < deadline:
                    try:
                        message = json.loads(port.readline())
                    except (ValueError, UnicodeDecodeError):
                        continue
                    if isinstance(message, dict) and message.get('run_id') == run_id and message.get('type') in ('measurement', 'error'):
                        response = message
                        break
                save(response or {'type': 'measurement', 'status': 'serial_timeout', 'run_id': run_id,
                                  'source_id': sender['id'], 'destination_id': peer['id'], 'received': None})
                if index < args.rounds:
                    time.sleep(args.pause)
        save({'type': 'series_end'})


if __name__ == '__main__':
    main()
