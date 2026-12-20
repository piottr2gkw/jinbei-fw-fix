#!/usr/bin/env python3
"""Helper to wrap raw ARM Thumb firmware binaries in minimal ELF and disassemble with objdump."""

import os
import struct
import subprocess
import tempfile

SRC_DIR = "/Users/piotrpelczar/Downloads/jinbei "
WORK_DIR = "/Users/piotrpelczar/.gemini/antigravity/scratch/jinbei-fw-fix"

TARGETS = {
    "TR-Q6S": {
        "path": os.path.join(SRC_DIR, "TR-Q6S.bin"),
        "base": 0x00010000,
        "triple": "thumbv7m-none-eabi",
    },
    "HD-601": {
        "path": os.path.join(SRC_DIR, "HD-601-V.40-20200103.bin"),
        "base": 0x00010000,
        "triple": "thumbv7m-none-eabi",
    },
    "MSNIII400": {
        "path": os.path.join(SRC_DIR, "MSNIII/MSNIII400_v41_20200102Jinbei.bin"),
        "base": 0x00010000,
        "triple": "thumbv7m-none-eabi",
    },
    "TRQ7IIIS": {
        "path": os.path.join(SRC_DIR, "TRQ7IIIS_V102_20260401.bin"),
        "base": 0x08010000,
        "triple": "thumbv7em-none-eabi",
    },
}


def make_elf(data: bytes, base_addr: int, entry: int = 0) -> bytes:
    shstrtab = b"\x00.text\x00.shstrtab\x00"
    text_off = 52
    shstr_off = text_off + len(data)
    sh_off = (shstr_off + len(shstrtab) + 3) & ~3
    pad = b"\x00" * (sh_off - (shstr_off + len(shstrtab)))
    ehdr = struct.pack(
        "<16sHHIIIIIHHHHHH",
        b"\x7fELF\x01\x01\x01" + b"\x00" * 9,
        2, 40, 1, entry or base_addr, 0, sh_off, 0x05000000, 52, 0, 0, 40, 3, 2,
    )
    sh0 = struct.pack("<10I", 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
    sh1 = struct.pack("<10I", 1, 1, 6, base_addr, text_off, len(data), 0, 0, 2, 0)
    sh2 = struct.pack("<10I", 7, 3, 0, 0, shstr_off, len(shstrtab), 0, 0, 1, 0)
    return ehdr + data + shstrtab + pad + sh0 + sh1 + sh2


def disasm_binary(bin_path: str, base_addr: int, triple: str, out_asm: str, start_addr=None, stop_addr=None):
    with open(bin_path, "rb") as f:
        data = f.read()
    elf = make_elf(data, base_addr)
    with tempfile.NamedTemporaryFile(suffix=".elf", delete=False) as tf:
        tf.write(elf)
        elf_path = tf.name
    try:
        cmd = ["objdump", "-d", f"--triple={triple}"]
        if start_addr is not None:
            cmd.append(f"--start-address={hex(start_addr)}")
        if stop_addr is not None:
            cmd.append(f"--stop-address={hex(stop_addr)}")
        cmd.append(elf_path)
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        with open(out_asm, "w") as out:
            out.write(res.stdout)
    finally:
        os.unlink(elf_path)


def main():
    disasm_dir = os.path.join(WORK_DIR, "disasm")
    os.makedirs(disasm_dir, exist_ok=True)
    for name, cfg in TARGETS.items():
        out_asm = os.path.join(disasm_dir, f"{name}.asm")
        print(f"Disassembling {name} -> {out_asm}...")
        disasm_binary(cfg["path"], cfg["base"], cfg["triple"], out_asm)
        lines = sum(1 for _ in open(out_asm))
        print(f"  done ({lines} lines)")


if __name__ == "__main__":
    main()
