"""Line-oriented measurement commands for the USB-connected node."""

import json
import sys


class SerialCommands:
    def __init__(self, probe):
        self.probe = probe

    def run(self):
        self.probe.start()
        print(json.dumps({"v": 1, "type": "ready", "node_id": self.probe.node_id}))
        while True:
            line = sys.stdin.readline()
            if not line:
                continue
            run_id = None
            try:
                command = json.loads(line)
                if not isinstance(command, dict):
                    raise ValueError("command must be an object")
                run_id = command.get("run_id")
                if command.get("v") != 1 or command.get("type") != "measure":
                    raise ValueError("unsupported command")
                result = self.probe.measure(command)
            except (ValueError, KeyError, TypeError, OSError) as exc:
                result = {"v": 1, "type": "error", "run_id": run_id, "message": str(exc)}
            print(json.dumps(result))
