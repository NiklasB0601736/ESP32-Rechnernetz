"""Download and flash the official MicroPython ESP32_GENERIC firmware."""

from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
import urllib.request
from pathlib import Path

MICROPYTHON_VERSION = "1.29.0"
BOARD_VARIANT = "ESP32_GENERIC"
FIRMWARE_NAME = f"{BOARD_VARIANT}-20260824-v{MICROPYTHON_VERSION}.bin"
FIRMWARE_URL = (
    "https://micropython.org/resources/firmware/"
    f"{BOARD_VARIANT}-20260824-v{MICROPYTHON_VERSION}.bin"
)
ROOT = Path(__file__).resolve().parents[1]
FIRMWARE_DIR = ROOT / "firmware"
FIRMWARE_PATH = FIRMWARE_DIR / FIRMWARE_NAME


def download_firmware() -> None:
    FIRMWARE_DIR.mkdir(parents=True, exist_ok=True)
    if not FIRMWARE_PATH.exists():
        print(f"Downloading {FIRMWARE_URL}")
        request = urllib.request.Request(
            FIRMWARE_URL, headers={"User-Agent": "esp32-rechnernetz-setup"}
        )
        with urllib.request.urlopen(request, timeout=60) as response:
            data = response.read()
        if not data.startswith(b"\xe9"):
            raise RuntimeError("Downloaded file does not look like an ESP image")
        FIRMWARE_PATH.write_bytes(data)
    else:
        data = FIRMWARE_PATH.read_bytes()

    print(f"Firmware: {FIRMWARE_PATH}")
    print(f"SHA-256:  {hashlib.sha256(data).hexdigest()}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", help="Serial port, e.g. /dev/cu.usbserial-XXXX")
    parser.add_argument(
        "--download-only",
        action="store_true",
        help="Download and verify firmware without touching a device",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Skip the erase/flash confirmation prompt",
    )
    args = parser.parse_args()

    try:
        download_firmware()
    except Exception as exc:
        print(f"Firmware preparation failed: {exc}", file=sys.stderr)
        return 1

    if args.download_only:
        return 0
    if not args.port:
        parser.error("--port is required unless --download-only is used")

    print(f"\nTarget port: {args.port}")
    print(f"Target image: {FIRMWARE_PATH}")
    print("WARNING: flashing erases the complete ESP32 flash contents.")
    if not args.yes:
        confirmation = input("Type FLASH to erase and install MicroPython: ")
        if confirmation != "FLASH":
            print("Cancelled; the board was not changed.")
            return 1

    command = [
        sys.executable,
        "-m",
        "esptool",
        "--port",
        args.port,
        "--baud",
        "460800",
        "erase-flash",
    ]
    subprocess.run(command, check=True)
    subprocess.run(
        [
            sys.executable,
            "-m",
            "esptool",
            "--port",
            args.port,
            "--baud",
            "460800",
            "write-flash",
            "0x1000",
            str(FIRMWARE_PATH),
        ],
        check=True,
    )
    print("MicroPython flashed. Upload the application separately with mpremote or install_via_repl.py.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
