"""Install main.py via the friendly MicroPython REPL when mpremote fails."""

from __future__ import annotations

import argparse
import base64
import time
from pathlib import Path

import serial


def read_until_prompt(port: serial.Serial, timeout: float = 8.0) -> bytes:
    data = bytearray()
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        chunk = port.read(256)
        if chunk:
            data.extend(chunk)
            if b">>> " in data:
                return bytes(data)
    raise TimeoutError(f"No MicroPython >>> prompt received; got {bytes(data)!r}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True, help="Serial device path")
    parser.add_argument(
        "--run", action="store_true", help="Soft reset after installing main.py"
    )
    args = parser.parse_args()

    firmware_dir = Path(__file__).resolve().parents[1] / "firmware"
    source_paths = sorted(path for path in firmware_dir.glob("*.py") if path.name != "__init__.py")
    source_paths.sort(key=lambda path: path.name == "main.py")  # Install entry point last.

    with serial.Serial(args.port, 115200, timeout=0.15, write_timeout=3) as port:
        port.dtr = False
        port.rts = False
        time.sleep(1.5)
        port.reset_input_buffer()
        port.write(b"\x03\x03")  # Interrupt user code and return to friendly REPL.
        prompt = read_until_prompt(port)
        print(prompt.decode("utf-8", errors="replace"), end="")

        for source_path in source_paths:
            encoded = base64.b64encode(source_path.read_bytes()).decode("ascii")
            device_path = source_path.name
            command = (
                "import ubinascii; "
                f"f=open('{device_path}','wb'); "
                f"f.write(ubinascii.a2b_base64('{encoded}')); "
                "f.close()\r"
            )
            port.write(command.encode("ascii"))
            response = read_until_prompt(port)
            if b"Traceback" in response or b"Error" in response:
                print(response.decode("utf-8", errors="replace"), end="")
                raise RuntimeError(f"MicroPython failed to save {device_path}")
            print(f"Installed {device_path} ({len(source_path.read_bytes())} bytes).")

        if args.run:
            port.write(b"\x04")  # Ctrl-D performs a soft reset and runs main.py.
            time.sleep(1.5)
            print(port.read(4096).decode("utf-8", errors="replace"), end="")
            print("Soft reset requested; main.py should now be running.")


if __name__ == "__main__":
    main()
