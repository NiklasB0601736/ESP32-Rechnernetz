"""Generate class diagrams from the MicroPython firmware source with pyreverse."""

from __future__ import annotations

import shutil
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "firmware"
OUTPUT = ROOT / "docs" / "diagrams"
OUTPUT.mkdir(parents=True, exist_ok=True)
pyreverse = shutil.which("pyreverse")
if pyreverse is None:
    candidate = Path(sys.executable).with_name("pyreverse")
    if candidate.exists():
        pyreverse = str(candidate)
if pyreverse is None:
    raise SystemExit("pyreverse not found; run `uv sync --group diagrams` first")

for file_format in ("puml", "mmd"):
    subprocess.run(
        [
            pyreverse,
            "-o",
            file_format,
            "-p",
            "esp_firmware",
            "--all-associated",
            "-d",
            str(OUTPUT),
            str(SOURCE),
        ],
        check=True,
        cwd=ROOT,
    )


def normalize_plantuml_aliases(path: Path) -> None:
    """PlantUML aliases are identifiers; pyreverse emits dotted aliases."""
    contents = path.read_text()
    contents = re.sub(
        r"(@startuml[^\n]*\n)",
        r"\1!pragma layout smetana\n",
        contents,
        count=1,
    )
    contents = re.sub(
        r"(?<= as )([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+)",
        lambda match: match.group(1).replace(".", "_"),
        contents,
    )
    lines = []
    for line in contents.splitlines():
        quoted = line.split('"')
        for index in range(0, len(quoted), 2):
            quoted[index] = re.sub(
                r"\bfirmware(?:\.[A-Za-z_]\w*)+",
                lambda match: match.group(0).replace(".", "_"),
                quoted[index],
            )
        lines.append('"'.join(quoted))
    path.write_text("\n".join(lines) + "\n")


# pyreverse finds the classes but does not infer these injected runtime
# relationships from the untyped MicroPython constructor arguments.
puml_path = OUTPUT / "classes_esp_firmware.puml"
puml = puml_path.read_text()
puml = puml.replace(
    "@enduml",
    "firmware.node.EspNode *-- firmware.app.LedBlinker : application\n"
    "firmware.node.EspNode *-- firmware.link_quality.LinkQualityProbe : application\n"
    "firmware.node.EspNode *-- firmware.serial_commands.SerialCommands : application\n"
    "firmware.app.LedBlinker *-- firmware.led.Led : led\n"
    "firmware.serial_commands.SerialCommands *-- firmware.link_quality.LinkQualityProbe : probe\n"
    "firmware.link_quality.LinkQualityProbe *-- firmware.espnow_link.EspNowLink : link\n@enduml",
)
puml_path.write_text(puml)

mermaid_path = OUTPUT / "classes_esp_firmware.mmd"
mermaid = mermaid_path.read_text()
mermaid += "\n  EspNode *-- LedBlinker : application\n"
mermaid += "  LedBlinker *-- Led : led\n"
mermaid += "  EspNode *-- LinkQualityProbe : application\n"
mermaid += "  EspNode *-- SerialCommands : application\n"
mermaid += "  SerialCommands *-- LinkQualityProbe : probe\n"
mermaid += "  LinkQualityProbe *-- EspNowLink : link\n"
mermaid_path.write_text(mermaid)

normalize_plantuml_aliases(OUTPUT / "packages_esp_firmware.puml")
normalize_plantuml_aliases(puml_path)

print(f"Generated PlantUML and Mermaid diagrams in {OUTPUT}")
