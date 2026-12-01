"""Record repeated ESP-NOW measurements to a JSON Lines file."""

import argparse
import datetime
import json
import select
import sys
import time
import uuid
from pathlib import Path

import serial


def timestamp():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--description", default="")
    parser.add_argument("--rounds", type=int, default=30)
    parser.add_argument("--period", type=float, default=2.0, help="Delay in seconds between rounds")
    parser.add_argument("--count", type=int, default=100)
    parser.add_argument("--bytes", type=int, default=96)
    parser.add_argument("--interval-ms", type=int, default=10)
    parser.add_argument("--rtt-count", type=int, default=5)
    args = parser.parse_args()
    if args.rounds < 1 or args.period < 0 or not 1 <= args.count <= 10000 or not 64 <= args.bytes <= 250 or not 1 <= args.interval_ms <= 1000 or not 1 <= args.rtt_count <= 100:
        parser.error("Invalid measurement parameters")
    series = uuid.uuid4().hex[:12]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    port = serial.Serial(port=None, baudrate=115200, timeout=0.1, write_timeout=2)
    port.dtr = False
    port.rts = False
    port.port = args.port
    with args.output.open("a", encoding="utf-8") as output, port:
        def save(record):
            record.update({"recorded_at_utc": timestamp(), "series_id": series})
            output.write(json.dumps(record, ensure_ascii=False) + "\n")
            output.flush()
            print(json.dumps(record, ensure_ascii=False), flush=True)

        save({"type": "series_start", "description": args.description, "rounds": args.rounds,
              "period_seconds": args.period, "packet_count": args.count, "packet_bytes": args.bytes,
              "interval_ms": args.interval_ms, "rtt_count": args.rtt_count})
        print("Type a note and press Enter between rounds to mark an event.", file=sys.stderr)
        # Opening a serial port can reset some boards. Allow MicroPython to start.
        time.sleep(2)
        input_open = True
        try:
            for index in range(1, args.rounds + 1):
                run_id = f"{series}-{index}"
                command = {"v": 1, "type": "measure", "run_id": run_id,
                           "packet_count": args.count, "packet_bytes": args.bytes,
                           "interval_ms": args.interval_ms, "rtt_count": args.rtt_count}
                port.write((json.dumps(command) + "\n").encode())
                deadline = time.monotonic() + 8 + args.count * args.interval_ms / 1000 + args.rtt_count * 0.3
                response = None
                while time.monotonic() < deadline:
                    line = port.readline()
                    if not line:
                        continue
                    try:
                        candidate = json.loads(line)
                    except (ValueError, UnicodeError):
                        continue
                    if isinstance(candidate, dict) and candidate.get("run_id") == run_id and candidate.get("type") in ("measurement", "error"):
                        response = candidate
                        break
                save(response or {"type": "measurement", "run_id": run_id, "status": "serial_timeout", "received": None})
                if index < args.rounds:
                    end = time.monotonic() + args.period
                    while time.monotonic() < end:
                        timeout = min(0.1, max(0, end - time.monotonic()))
                        ready, _, _ = select.select([sys.stdin] if input_open else [], [], [], timeout)
                        if ready:
                            line = sys.stdin.readline()
                            if not line:
                                input_open = False
                                continue
                            note = line.strip()
                            if note:
                                save({"type": "marker", "text": note})
        except KeyboardInterrupt:
            save({"type": "series_interrupted"})
            return
        save({"type": "series_end"})


if __name__ == "__main__":
    main()
