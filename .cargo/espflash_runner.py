#!/usr/bin/env python3
"""Flash the ESP-IDF image with the binaries built beside its ELF."""

from pathlib import Path
import shutil
import subprocess
import sys


def main() -> int:
    if len(sys.argv) < 2:
        raise SystemExit("Cargo must pass the ESP-IDF ELF path to the runner")

    elf = Path(sys.argv[1])
    if not elf.is_absolute():
        elf = Path.cwd() / elf
    elf = elf.resolve()

    profile_dir = elf.parent
    bootloader = profile_dir / "bootloader.bin"
    partition_table = profile_dir / "partition-table.bin"
    for path in (elf, bootloader, partition_table):
        if not path.is_file():
            raise SystemExit(f"Required ESP-IDF build artifact is missing: {path}")

    header = bootloader.read_bytes()
    if len(header) < 4 or header[0] != 0xE9 or header[3] >> 4 != 3:
        raise SystemExit(f"Bootloader header does not declare 8 MB flash: {bootloader}")

    espflash = shutil.which("espflash")
    if espflash is None:
        raise SystemExit("espflash is not installed or is missing from PATH")

    command = [
        espflash,
        "flash",
        "--monitor",
        "--flash-size",
        "8mb",
        "--bootloader",
        str(bootloader),
        "--partition-table",
        str(partition_table),
        "--partition-table-offset",
        "0xc000",
        "--target-app-partition",
        "ota_0",
        str(elf),
        *sys.argv[2:],
    ]
    return subprocess.run(command, check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())
