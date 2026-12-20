#!/usr/bin/env python3
"""Apply and verify modeling lamp control fixes for Jinbei HD-601 and MSN III firmware."""

import os
import struct
import subprocess
import tempfile
from disasm_tool import make_elf

SRC_DIR = "/Users/piotrpelczar/Downloads/jinbei "
OUT_DIR = "/Users/piotrpelczar/.gemini/antigravity/scratch/jinbei-fw-fix/patched"

PATCHES = [
    {
        "name": "HD-601",
        "src": os.path.join(SRC_DIR, "HD-601-V.40-20200103.bin"),
        "dst": os.path.join(OUT_DIR, "HD-601-V.40-20200103_modlamp_fix.bin"),
        "edits": [
            # 0x1c868: bne 0x1c8c4 (d12c) -> nop (bf00) — bypass [0x1fffc041] == 1 gate
            (0x0c868, b"\x2c\xd1", b"\x00\xbf"),
            # 0x1c8a4: cbnz r0, 0x1c8c0 (b960) -> nop (bf00) — bypass [0x1fffc065] == 0 gate on ON
            (0x0c8a4, b"\x60\xb9", b"\x00\xbf"),
        ],
        "verify_range": (0x1c860, 0x1c8c6),
    },
    {
        "name": "MSNIII400",
        "src": os.path.join(SRC_DIR, "MSNIII/MSNIII400_v41_20200102Jinbei.bin"),
        "dst": os.path.join(OUT_DIR, "MSNIII400_v41_20200102Jinbei_modlamp_fix.bin"),
        "edits": [
            # 0x19fba: bne 0x1a018 (d12d) -> nop (bf00) — bypass [0x1a2c4] == 1 gate
            (0x09fba, b"\x2d\xd1", b"\x00\xbf"),
            # 0x19ff2: cbnz r0, 0x1a014 (b978) -> nop (bf00) — bypass [0x1a2b0] == 0 gate on ON
            (0x09ff2, b"\x78\xb9", b"\x00\xbf"),
        ],
        "verify_range": (0x19fb2, 0x1a018),
    },
    {
        "name": "MSNIII600",
        "src": os.path.join(SRC_DIR, "MSNIII/MSNIII600_v41_20200102Jinbei.bin"),
        "dst": os.path.join(OUT_DIR, "MSNIII600_v41_20200102Jinbei_modlamp_fix.bin"),
        "edits": [
            (0x09fba, b"\x2d\xd1", b"\x00\xbf"),
            (0x09ff2, b"\x78\xb9", b"\x00\xbf"),
        ],
        "verify_range": (0x19fb2, 0x1a018),
    },
    {
        "name": "MSNIII800",
        "src": os.path.join(SRC_DIR, "MSNIII/MSNIII800_v41_20200102Jinbei.bin"),
        "dst": os.path.join(OUT_DIR, "MSNIII800_v41_20200102Jinbei_modlamp_fix.bin"),
        "edits": [
            (0x09fba, b"\x2d\xd1", b"\x00\xbf"),
            (0x09ff2, b"\x78\xb9", b"\x00\xbf"),
        ],
        "verify_range": (0x19fb2, 0x1a018),
    },
]


def disasm_range(data: bytes, start: int, stop: int) -> str:
    elf = make_elf(data, 0x10000)
    with tempfile.NamedTemporaryFile(suffix=".elf", delete=False) as tf:
        tf.write(elf)
        p = tf.name
    try:
        res = subprocess.run(
            ["objdump", "-d", "--triple=thumbv7m-none-eabi", f"--start-address={hex(start)}", f"--stop-address={hex(stop)}", p],
            capture_output=True, text=True, check=True,
        )
        return res.stdout
    finally:
        os.unlink(p)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    for item in PATCHES:
        orig = open(item["src"], "rb").read()
        patched = bytearray(orig)
        for off, expected, repl in item["edits"]:
            actual = bytes(patched[off : off + len(expected)])
            assert actual == expected, f"{item['name']} @ {hex(off)}: expected {expected.hex()}, got {actual.hex()}"
            patched[off : off + len(repl)] = repl

        patched_bytes = bytes(patched)
        assert len(patched_bytes) == len(orig)
        assert struct.unpack("<I", patched_bytes[0x20:0x24])[0] == 0x11223344

        with open(item["dst"], "wb") as f:
            f.write(patched_bytes)

        diffs = [i for i in range(len(orig)) if orig[i] != patched_bytes[i]]
        print(f"=== {item['name']} ===")
        print(f"  Output: {item['dst']} ({len(patched_bytes)} bytes)")
        print(f"  Changed offsets ({len(diffs)} bytes): {[hex(x) for x in diffs]}")
        s, e = item["verify_range"]
        print(disasm_range(patched_bytes, s, e))


if __name__ == "__main__":
    main()
