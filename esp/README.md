# ESP32 MicroPython

The ESP project separates host-side firmware installation from code that runs
on the boards. The current runtime has a blinking LED app and an experimental
one-hop ESP-NOW link-quality app.

## Setup and firmware

From `esp/`, find the serial port and install the official MicroPython image:

```sh
uv sync
uv run mpremote connect list
uv run python scripts/flash.py --download-only
uv run python scripts/flash.py --port /dev/cu.usbserial-XXXX
```

Flashing erases the board and is only needed to install or replace MicroPython.
To transfer the Python application modules, use the serial REPL uploader:

```sh
uv run python scripts/install_via_repl.py --port /dev/cu.usbserial-XXXX --run
```

The uploader copies every Python module in `firmware/` and installs `main.py`
last. It does not erase or reflash the board.

## Run a measurement series

The recorder issues one measurement command per round and writes every result
as a JSON line on the PC. The sender is connected to the PC by USB, and the
receiver needs power. Both nodes use MicroPython and the same Wi-Fi channel.

Configure and upload the firmware to each board in turn. Set `APP_MODE` to
`"link_quality"` and choose the following values in `firmware/main.py` for
these two known boards:

| Setting | Receiver | Sender |
|---|---|---|
| `NODE_ID` | `node-01` | `node-02` |
| `PEER_ID` | `node-02` | `node-01` |
| `PEER_MAC` | `10:52:1c:69:7d:a8` | `7c:9e:bd:f4:f5:d0` |
| `PROBE_ROLE` | `receiver` | `sender` |

Use the upload command above after each configuration change. Start the
receiver first, supply it with power, and connect the sender to the Mac. Run
from `esp/` with the actual sender port:

```sh
uv run python scripts/record_measurements.py --port /dev/cu.usbserial-XXXX --output measurements/versuch.jsonl --rounds 30 --period 2 --description "Abstand und Hand vor Antenne"
```

Each completed round is printed and appended immediately. Type a short note and
press Enter **between rounds** to save a marker. The pause between rounds is
specified by `--period` in seconds. Other options include `--count`, `--bytes`,
`--interval-ms` and `--rtt-count`. Press Ctrl-C to stop the series.

The file contains a series start, one measurement or error per round, markers,
and a series end or interruption. Each record gets a PC UTC timestamp and a
series ID. A round ID identifies the command and its radio messages. The file is
append-only and the `measurements/` directory is ignored by Git.

Each round first measures request/response RTT, then sends a batch without
per-packet application acknowledgements. The receiver reports distinct frames,
RSSI and application frame bytes. Throughput is the received frame bytes,
including the measurement header, divided by the receiver interval from first
frame to finish. It is an estimate for this paced measurement, not maximum link
capacity. A missing result report leaves the receive count unknown; a MAC-level
acknowledgement alone does not establish application delivery. RTT uses the
sender's local clock and includes both directions and processing time. Record
physical distance and obstacles in the description or markers.

The JSON command and result formats are version 1 for the experiment. They are
proposals for a future backend interface and still need agreement with the
backend team. The radio protocol also changed, so both boards must receive the
new Python modules before running a series.

### Hardware test log (2026-12-01)

Both boards ran MicroPython 1.29.0 (`ESP32_GENERIC`). The direct test ran on
channel 1 with run ID 1, 100 data packets of 64 bytes each, and a 10 ms pause
after each packet. Transmit power used the driver default. Distance, antenna
orientation and obstacles were unrecorded.

| Step | Observation |
|---|---|
| Single-board REPL check on `node-01` | The `espnow` import and initialization succeeded. The firmware reported a maximum ESP-NOW payload of 1,470 bytes. The local receive call returned after its timeout. |
| First sender run | `node-02` sent a batch and logged `LINK_PROBE_RESULT_TIMEOUT`. At that point, the receiver was still configured to send replies to the previous board's MAC address (`24:6f:28:9e:3e:94`). The timeout provides no application delivery count. |
| Receiver console after updating its peer address and resetting the sender | 100 of 100 distinct data packets arrived in 1,040 ms. The receiver took 100 RSSI samples. The driver recorded 101 received frames including the end marker and zero receive buffer drops. |
| Sender console after a separate restart | The result returned over ESP-NOW and reported 100 of 100 data packets received, zero missing packets, 6,153 B/s and RSSI from −28 to −25 dBm (reported average −27 dBm). |

Relevant serial lines from the two successful runs:

```text
LINK_PROBE_RECEIVED node=node-01 run=1 expected=100 received=100 rssi_samples=100 duration_ms=1040 driver_stats=(0, 0, 0, 101, 0)
LINK_PROBE_RESULT node=node-02 run=1 sent=100 received=100 lost_estimate=0 packet_bytes=64 receiver_duration_ms=1040 goodput_Bps=6153 rssi_min_dbm=-28 rssi_avg_dbm=-27 rssi_max_dbm=-25
```

The reported throughput includes the probe header: `100 × 64 B / 1.040 s`,
rounded down to 6,153 B/s by the firmware. It applies to this paced run. The
returned report confirms the reverse radio path for one control message.
Maximum throughput, RTT, obstacles, changes in transmit power and multi-hop
routing were outside these runs.

## Firmware structure

- `firmware/main.py` selects and composes the runtime application.
- `firmware/node.py` represents one physical ESP32 at runtime.
- `firmware/app.py` contains the LED blinking application.
- `firmware/led.py` wraps GPIO access.
- `firmware/espnow_link.py` initializes WLAN/ESP-NOW and handles one peer.
- `firmware/link_quality.py` handles measurement rounds and RSSI/RTT statistics.
- `firmware/protocol.py` defines versioned ESP-NOW messages.
- `firmware/serial_commands.py` accepts measurement commands from the PC.
- `scripts/record_measurements.py` starts rounds and saves JSON Lines on the PC.
- `scripts/flash.py` installs MicroPython; `scripts/install_via_repl.py`
  transfers application modules separately.

## Class diagrams

Regenerate the PlantUML and Mermaid diagrams after changing the firmware
structure:

```sh
uv sync --group diagrams
uv run python scripts/generate_diagrams.py
```

The generator derives classes from `firmware/` and adds composition relations
for objects injected by `main.py`.
