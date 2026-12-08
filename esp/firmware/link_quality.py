"""Repeatable measurements over a single ESP-NOW link."""

import time
import protocol


class LinkQualityProbe:
    def __init__(self, node_id, peer_id, link, role):
        if role not in ("sender", "receiver"):
            raise ValueError("role must be sender or receiver")
        self.node_id = node_id
        self.peer_id = peer_id
        self.link = link
        self.role = role

    def start(self):
        self.link.start()

    def _send(self, message):
        self.link.send(protocol.encode(message))

    def _receive(self, timeout):
        mac, data, rssi = self.link.receive(timeout)
        if mac != self.link.peer_mac or not data:
            return None, None
        return protocol.decode(data), rssi

    def _exchange(self, message, expected, timeout_ms=400, attempts=3):
        for _ in range(attempts):
            self._send(message)
            start = time.ticks_ms()
            while time.ticks_diff(time.ticks_ms(), start) < timeout_ms:
                reply, _ = self._receive(50)
                if reply and reply.get("t") == expected and reply.get("id") == message["id"]:
                    return reply
        return None

    def measure(self, command):
        if self.role != "sender":
            raise ValueError("This node is not configured as sender")
        run = command["run_id"]
        count = command.get("packet_count", 100)
        size = command.get("packet_bytes", 96)
        interval = command.get("interval_ms", 10)
        rtt_count = command.get("rtt_count", 5)
        if not isinstance(run, str) or not 1 <= len(run) <= 48:
            raise ValueError("run_id must contain 1 to 48 characters")
        if not all(isinstance(value, int) for value in (count, size, interval, rtt_count)):
            raise ValueError("Measurement parameters must be integers")
        if not 1 <= count <= 10000 or not 64 <= size <= 250 or not 1 <= interval <= 1000 or not 1 <= rtt_count <= 100:
            raise ValueError("Measurement parameters outside allowed range")
        peer_id = command.get("peer_id")
        peer_mac = command.get("peer_mac")
        if (peer_id is None) != (peer_mac is None):
            raise ValueError("peer_id and peer_mac must be provided together")
        if peer_id is not None:
            if not isinstance(peer_id, str) or not 1 <= len(peer_id) <= 24 or not isinstance(peer_mac, str):
                raise ValueError("Invalid measurement peer")
            self.link.select_peer(peer_mac)
            self.peer_id = peer_id
        result = {"v": 1, "type": "measurement", "run_id": run,
                  "source_id": self.node_id, "destination_id": self.peer_id,
                  "channel": self.link.channel, "tx_power_dbm": self.link.tx_power_dbm,
                  "packet_count": count, "packet_bytes": size, "interval_ms": interval,
                  "rtt_requested": rtt_count, "sent": 0, "received": None,
                  "status": "start_timeout"}
        start = {"v": 1, "t": "start", "id": run, "count": count, "size": size}
        data_template = {"v": 1, "t": "data", "id": run, "n": count - 1, "p": ""}
        if size - len(protocol.encode(data_template)) < 0:
            raise ValueError("packet_bytes too small for run_id and packet header")
        if not self._exchange(start, "ready"):
            return result
        rtts = []
        for seq in range(rtt_count):
            ping = {"v": 1, "t": "ping", "id": run, "n": seq}
            t0 = time.ticks_ms()
            self._send(ping)
            while time.ticks_diff(time.ticks_ms(), t0) < 300:
                reply, _ = self._receive(30)
                if reply and reply.get("t") == "pong" and reply.get("id") == run and reply.get("n") == seq:
                    rtts.append(time.ticks_diff(time.ticks_ms(), t0))
                    break
        result["rtt_received"] = len(rtts)
        result["rtt_min_ms"] = min(rtts) if rtts else None
        result["rtt_avg_ms"] = sum(rtts) / len(rtts) if rtts else None
        result["rtt_max_ms"] = max(rtts) if rtts else None
        for seq in range(count):
            packet = {"v": 1, "t": "data", "id": run, "n": seq, "p": ""}
            packet["p"] = "x" * (size - len(protocol.encode(packet)))
            self._send(packet)
            result["sent"] += 1
            time.sleep_ms(interval)
        report = self._exchange({"v": 1, "t": "finish", "id": run}, "report", 700)
        if report is None:
            result["status"] = "report_timeout"
            return result
        result.update({"status": "ok", "received": report["received"],
                       "lost": count - report["received"], "rssi_count": report["samples"],
                       "rssi_min_dbm": report["min"], "rssi_avg_dbm": report["avg"],
                       "rssi_max_dbm": report["max"], "receiver_duration_ms": report["duration_ms"],
                       "received_application_bytes": report["bytes"]})
        duration = report["duration_ms"]
        result["application_bytes_per_second"] = report["bytes"] * 1000 // duration if duration > 0 else None
        return result

    def run(self):
        self.start()
        if self.role != "receiver":
            raise ValueError("Sender requires the serial command interface")
        print("Receiver ready:", self.node_id)
        state = None
        cached = None
        while True:
            message, rssi = self._receive(200)
            if not message or not isinstance(message.get("id"), str):
                continue
            kind, run = message.get("t"), message["id"]
            if state and time.ticks_diff(time.ticks_ms(), state["last"]) > 30000:
                state = None
            if kind == "start":
                count, size = message.get("count"), message.get("size")
                if not isinstance(count, int) or not 1 <= count <= 10000 or not isinstance(size, int) or not 64 <= size <= 250:
                    continue
                if state is None or state["id"] != run:
                    state = {"id": run, "count": count, "size": size, "seen": bytearray((count + 7) // 8),
                             "received": 0, "bytes": 0, "samples": 0, "sum": 0,
                             "min": None, "max": None, "first": None, "last": time.ticks_ms()}
                    cached = None
                self._send({"v": 1, "t": "ready", "id": run})
            elif kind == "finish" and cached and cached["id"] == run:
                self._send(cached)
            elif state and state["id"] == run:
                state["last"] = time.ticks_ms()
                if kind == "ping":
                    self._send({"v": 1, "t": "pong", "id": run, "n": message.get("n")})
                elif kind == "data":
                    seq = message.get("n")
                    if not isinstance(seq, int) or not 0 <= seq < state["count"]:
                        continue
                    i, mask = seq >> 3, 1 << (seq & 7)
                    if state["seen"][i] & mask:
                        continue
                    state["seen"][i] |= mask
                    state["received"] += 1
                    state["bytes"] += len(protocol.encode(message))
                    if state["first"] is None:
                        state["first"] = time.ticks_ms()
                    if rssi is not None:
                        state["samples"] += 1
                        state["sum"] += rssi
                        state["min"] = rssi if state["min"] is None else min(state["min"], rssi)
                        state["max"] = rssi if state["max"] is None else max(state["max"], rssi)
                elif kind == "finish":
                    duration = time.ticks_diff(time.ticks_ms(), state["first"]) if state["first"] is not None else 0
                    samples = state["samples"]
                    cached = {"v": 1, "t": "report", "id": run, "received": state["received"],
                              "bytes": state["bytes"], "duration_ms": duration, "samples": samples,
                              "min": state["min"], "max": state["max"],
                              "avg": state["sum"] / samples if samples else None}
                    self._send(cached)
                    state = None
