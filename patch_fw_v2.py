#!/usr/bin/env python3
"""
Build custom firmware for Jinbei HD-601 and MSN III (400/600/800):
  1. Fix TR-Q7III modeling lamp ON/OFF in TTL-ALL mode (bypass gating checks).
  2. Add precise modeling lamp power control (1..100%) from TR-Q7III rx_buf[12]
     with detailed percentage display on the flash LCD ("1%".."99%", "100").
  3. Add Freeze mode t0.5 Easter egg: at power 5.4 (idx=44) display "t0.5:1/piotrek".
"""

import os
import struct
import subprocess
import tempfile
from disasm_tool import make_elf

SRC_DIR = "/Users/piotrpelczar/Downloads/jinbei "
OUT_DIR = "/Users/piotrpelczar/.gemini/antigravity/scratch/jinbei-fw-fix/patched"

# ---------------------------------------------------------------------------
# 1. Custom 12x24 1bpp glyphs (0x80='p', 0x81='i', 0x82='o', 0x83='r', 0x84='k', 0x85='%')
# ---------------------------------------------------------------------------

CUSTOM_GLYPHS_ART = {
    0x80: [  # 'p'
        "............",
        "............",
        "............",
        "............",
        "............",
        "............",
        "............",
        "............",
        "............",
        "............",
        ".##.#####...",
        ".###....##..",
        ".##......##.",
        ".##......##.",
        ".##......##.",
        ".##......##.",
        ".##......##.",
        ".##......##.",
        ".###....##..",
        ".##.#####...",
        ".##.........",
        ".##.........",
        ".##.........",
        "............",
    ],
    0x81: [  # 'i'
        "............",
        "............",
        "............",
        "............",
        "............",
        ".....##.....",
        ".....##.....",
        "............",
        "............",
        "............",
        "...####.....",
        ".....##.....",
        ".....##.....",
        ".....##.....",
        ".....##.....",
        ".....##.....",
        ".....##.....",
        ".....##.....",
        ".....##.....",
        ".....##.....",
        "..########..",
        "............",
        "............",
        "............",
    ],
    0x82: [  # 'o'
        "............",
        "............",
        "............",
        "............",
        "............",
        "............",
        "............",
        "............",
        "............",
        "............",
        "...######...",
        "..##....##..",
        ".##......##.",
        ".##......##.",
        ".##......##.",
        ".##......##.",
        ".##......##.",
        ".##......##.",
        ".##......##.",
        "..##....##..",
        "...######...",
        "............",
        "............",
        "............",
    ],
    0x83: [  # 'r'
        "............",
        "............",
        "............",
        "............",
        "............",
        "............",
        "............",
        "............",
        "............",
        "............",
        ".##..####...",
        ".###....##..",
        ".##......##.",
        ".##.........",
        ".##.........",
        ".##.........",
        ".##.........",
        ".##.........",
        ".##.........",
        ".##.........",
        ".##.........",
        "............",
        "............",
        "............",
    ],
    0x84: [  # 'k'
        "............",
        "............",
        "............",
        "............",
        "............",
        ".##.........",
        ".##.........",
        ".##.........",
        ".##.........",
        ".##.........",
        ".##.....##..",
        ".##....##...",
        ".##...##....",
        ".##..##.....",
        ".#####......",
        ".#####......",
        ".##..##.....",
        ".##...##....",
        ".##....##...",
        ".##.....##..",
        ".##......##.",
        "............",
        "............",
        "............",
    ],
    0x85: [  # '%'
        "............",
        "............",
        "............",
        "............",
        "............",
        "..###....#..",
        ".##.##..##..",
        ".##.##.##...",
        ".##.##.##...",
        "..###.##....",
        "......##....",
        ".....##.....",
        "....##......",
        "....##......",
        "...##.......",
        "...##..###..",
        "..##..##.##.",
        "..##..##.##.",
        ".##...##.##.",
        ".##....###..",
        "............",
        "............",
        "............",
        "............",
    ],
    0x86: [  # 'S'
        "............",
        "............",
        "............",
        "............",
        "............",
        "..#######...",
        ".##.....##..",
        ".##.........",
        ".##.........",
        "..#####.....",
        ".......##...",
        "........##..",
        "........##..",
        ".##.....##..",
        "..#######...",
        "............",
        "............",
        "............",
        "............",
        "............",
        "............",
        "............",
        "............",
        "............",
    ],
    0x87: [  # 'T'
        "............",
        "............",
        "............",
        "............",
        "............",
        ".#########..",
        ".....##.....",
        ".....##.....",
        ".....##.....",
        ".....##.....",
        ".....##.....",
        ".....##.....",
        ".....##.....",
        ".....##.....",
        ".....##.....",
        "............",
        "............",
        "............",
        "............",
        "............",
        "............",
        "............",
        "............",
        "............",
    ],
    0x88: [  # 'R'
        "............",
        "............",
        "............",
        "............",
        "............",
        ".#######....",
        ".##....##...",
        ".##....##...",
        ".##....##...",
        ".#######....",
        ".##..##.....",
        ".##...##....",
        ".##....##...",
        ".##.....##..",
        ".##.....##..",
        "............",
        "............",
        "............",
        "............",
        "............",
        "............",
        "............",
        "............",
        "............",
    ],
    0x89: [  # 'O'
        "............",
        "............",
        "............",
        "............",
        "............",
        "..#######...",
        ".##.....##..",
        ".##.....##..",
        ".##.....##..",
        ".##.....##..",
        ".##.....##..",
        ".##.....##..",
        ".##.....##..",
        ".##.....##..",
        "..#######...",
        "............",
        "............",
        "............",
        "............",
        "............",
        "............",
        "............",
        "............",
        "............",
    ],
    0x8a: [  # 'B'
        "............",
        "............",
        "............",
        "............",
        "............",
        ".#######....",
        ".##....##...",
        ".##....##...",
        ".##....##...",
        ".#######....",
        ".##....##...",
        ".##.....##..",
        ".##.....##..",
        ".##....##...",
        ".#######....",
        "............",
        "............",
        "............",
        "............",
        "............",
        "............",
        "............",
        "............",
        "............",
    ],
}


def encode_glyph(rows: list[str]) -> bytes:
    assert len(rows) == 24 and all(len(r) == 12 for r in rows)
    bm = bytearray(36)
    for col in range(12):
        for b_idx, row_start in ((2, 23), (1, 15), (0, 7)):
            val = 0
            for bit in range(8):
                if rows[row_start - bit][col] == "#":
                    val |= 0x80 >> bit
            bm[col * 3 + b_idx] = val
    return bytes(bm)


def build_glyph_blob() -> bytes:
    blob = bytearray()
    for gid in range(0x80, 0x8B):
        blob.extend(encode_glyph(CUSTOM_GLYPHS_ART[gid]))
    return bytes(blob)


def build_text_icon_78x40(text: str) -> bytes:
    letters = {
        " ": [
            "...",
            "...",
            "...",
            "...",
            "...",
            "...",
            "...",
            "...",
            "...",
            "...",
            "...",
        ],
        "J": [
            "....######",
            "......##..",
            "......##..",
            "......##..",
            "......##..",
            "......##..",
            "......##..",
            "......##..",
            "##....##..",
            "##....##..",
            ".######...",
        ],
        "I": [
            ".######.",
            "...##...",
            "...##...",
            "...##...",
            "...##...",
            "...##...",
            "...##...",
            "...##...",
            "...##...",
            "...##...",
            ".######.",
        ],
        "N": [
            "##......##",
            "###.....##",
            "####....##",
            "##.##...##",
            "##..##..##",
            "##...##.##",
            "##....####",
            "##.....###",
            "##......##",
            "##......##",
            "##......##",
        ],
        "B": [
            "#######...",
            "##....##..",
            "##.....##.",
            "##....##..",
            "#######...",
            "#######...",
            "##....##..",
            "##.....##.",
            "##.....##.",
            "##....##..",
            "#######...",
        ],
        "E": [
            "########",
            "##......",
            "##......",
            "##......",
            "######..",
            "##......",
            "##......",
            "##......",
            "##......",
            "##......",
            "########",
        ],
        "P": [
            "#######..",
            "##....##.",
            "##....##.",
            "##....##.",
            "#######..",
            "##.......",
            "##.......",
            "##.......",
            "##.......",
            "##.......",
            "##.......",
        ],
        "W": [
            "##.....##",
            "##.....##",
            "##.....##",
            "##..#..##",
            "##.###.##",
            "##.###.##",
            ".###.###.",
            ".###.###.",
            ".##...##.",
            ".##...##.",
            ".##...##.",
        ],
        "M": [
            "##.....##",
            "###...###",
            "####.####",
            "##.###.##",
            "##..#..##",
            "##.....##",
            "##.....##",
            "##.....##",
            "##.....##",
            "##.....##",
            "##.....##",
        ],
        "O": [
            ".######..",
            "##....##.",
            "##....##.",
            "##....##.",
            "##....##.",
            "##....##.",
            "##....##.",
            "##....##.",
            "##....##.",
            "##....##.",
            ".######..",
        ],
        "R": [
            "#######..",
            "##....##.",
            "##....##.",
            "##....##.",
            "#######..",
            "##..##...",
            "##...##..",
            "##....##.",
            "##....##.",
            "##....##.",
            "##....##.",
        ],
        "G": [
            ".######..",
            "##....##.",
            "##.......",
            "##.......",
            "##.......",
            "##..####.",
            "##....##.",
            "##....##.",
            "##....##.",
            "##....##.",
            ".######..",
        ],
        "0": [
            ".######.",
            "##....##",
            "##...###",
            "##..#.##",
            "##.#..##",
            "###...##",
            "##....##",
            "##....##",
            "##....##",
            "##....##",
            ".######.",
        ],
        "%": [
            ".##...#.",
            "#..#.##.",
            "#..#.#..",
            ".##.##..",
            "...##...",
            "...#....",
            "..##....",
            ".##.##..",
            ".#.#..#.",
            "##.#..#.",
            "#...##..",
        ],
        "1": [
            "...##..",
            "..###..",
            ".####..",
            "...##..",
            "...##..",
            "...##..",
            "...##..",
            "...##..",
            "...##..",
            "...##..",
            ".######",
        ],
        "9": [
            ".######.",
            "##....##",
            "##....##",
            "##....##",
            ".#######",
            "......##",
            "......##",
            "......##",
            "##....##",
            "##....##",
            ".######.",
        ],
        "S": [
            ".######.",
            "##....##",
            "##......",
            "##......",
            ".######.",
            "......##",
            "......##",
            "......##",
            "##....##",
            "##....##",
            ".######.",
        ],
        "T": [
            "########",
            "...##...",
            "...##...",
            "...##...",
            "...##...",
            "...##...",
            "...##...",
            "...##...",
            "...##...",
            "...##...",
            "...##...",
        ],
        "X": [
            "##....##",
            "##....##",
            ".##..##.",
            "..####..",
            "...##...",
            "...##...",
            "..####..",
            ".##..##.",
            "##....##",
            "##....##",
            "##....##",
        ],
        "C": [
            ".######.",
            "##....##",
            "##......",
            "##......",
            "##......",
            "##......",
            "##......",
            "##......",
            "##......",
            "##....##",
            ".######.",
        ],
        "H": [
            "##....##",
            "##....##",
            "##....##",
            "##....##",
            "########",
            "##....##",
            "##....##",
            "##....##",
            "##....##",
            "##....##",
            "##....##",
        ],
        "A": [
            "...##...",
            "..####..",
            ".##..##.",
            "##....##",
            "##....##",
            "########",
            "##....##",
            "##....##",
            "##....##",
            "##....##",
            "##....##",
        ],
    }
    total_w = sum(len(letters[ch][0]) for ch in text) + 2 * (len(text) - 1)
    assert total_w <= 76, f"Text {text!r} too wide: {total_w}"
    x = (78 - total_w) // 2
    grid = [["." for _ in range(78)] for _ in range(40)]
    for ch in text:
        art = letters[ch]
        w = len(art[0])
        for r in range(11):
            for c in range(w):
                if art[r][c] == "#":
                    grid[9 + r * 2][x + c] = "#"
                    grid[9 + r * 2 + 1][x + c] = "#"
        x += w + 2

    bm = bytearray(78 * 5)
    for col in range(78):
        for b_idx, row_start in ((4, 39), (3, 31), (2, 23), (1, 15), (0, 7)):
            val = 0
            for bit in range(8):
                if grid[row_start - bit][col] == "#":
                    val |= 0x80 >> bit
            bm[col * 5 + b_idx] = val
    return bytes(bm)


# ---------------------------------------------------------------------------
# 2. Thumb-2 assembly helpers (clang + llvm-objcopy / ELF .text extraction)
# ---------------------------------------------------------------------------

def assemble_thumb(asm_src: str, base_addr: int) -> tuple[bytes, dict[str, int]]:
    """Assemble Thumb-2 source with clang -c and extract .text + symbols directly from ELF32."""
    with tempfile.TemporaryDirectory() as td:
        s_path = os.path.join(td, "stub.s")
        o_path = os.path.join(td, "stub.o")
        with open(s_path, "w") as f:
            f.write(asm_src)

        subprocess.run(
            ["clang", "-x", "assembler", "-target", "thumbv7m-none-eabi", "-c", s_path, "-o", o_path],
            check=True,
        )
        elf = open(o_path, "rb").read()

    # Parse 32-bit little-endian ELF section headers
    assert elf[:4] == b"\x7fELF" and elf[4] == 1 and elf[5] == 1
    e_shoff = struct.unpack_from("<I", elf, 32)[0]
    e_shentsize, e_shnum, e_shstrndx = struct.unpack_from("<HHH", elf, 46)

    sections = []
    for idx in range(e_shnum):
        off = e_shoff + idx * e_shentsize
        sh = struct.unpack_from("<10I", elf, off)
        sections.append(sh)

    shstr_off = sections[e_shstrndx][4]
    def sec_name(sh_name):
        end = elf.index(b"\x00", shstr_off + sh_name)
        return elf[shstr_off + sh_name : end].decode("ascii")

    text_bytes = None
    symtab_sec = None
    strtab_sec = None
    for sh in sections:
        name = sec_name(sh[0])
        if name == ".text":
            text_bytes = elf[sh[4] : sh[4] + sh[5]]
        elif name == ".symtab":
            symtab_sec = sh
        elif name == ".strtab":
            strtab_sec = sh
        elif name == ".rel.text":
            assert sh[5] == 0, f"Unexpected relocations in .rel.text ({sh[5]} bytes)"

    assert text_bytes is not None and symtab_sec is not None and strtab_sec is not None
    str_off = strtab_sec[4]
    syms = {}
    for off in range(symtab_sec[4], symtab_sec[4] + symtab_sec[5], symtab_sec[9]):
        st_name, st_value, st_size, st_info, st_other, st_shndx = struct.unpack_from("<IIIBBH", elf, off)
        if st_name != 0 and st_shndx != 0:
            end = elf.index(b"\x00", str_off + st_name)
            sname = elf[str_off + st_name : end].decode("ascii")
            if not sname.startswith("$"):
                syms[sname] = base_addr + (st_value & ~1)
    return text_bytes, syms


def encode_bl(src_addr: int, dst_addr: int) -> bytes:
    """Encode 32-bit Thumb-2 BL instruction."""
    offset = dst_addr - (src_addr + 4)
    assert -16777216 <= offset <= 16777214 and (offset & 1) == 0, f"BL out of range: {hex(src_addr)} -> {hex(dst_addr)}"
    s = (offset >> 24) & 1
    i1 = (offset >> 23) & 1
    i2 = (offset >> 22) & 1
    j1 = (~(i1 ^ s)) & 1
    j2 = (~(i2 ^ s)) & 1
    imm10 = (offset >> 12) & 0x3FF
    imm11 = (offset >> 1) & 0x7FF
    hw1 = 0xF000 | (s << 10) | imm10
    hw2 = 0xD000 | (j1 << 13) | (j2 << 11) | imm11
    return struct.pack("<HH", hw1, hw2)


def encode_b_w(src_addr: int, dst_addr: int) -> bytes:
    """Encode 32-bit Thumb-2 unconditional B.W instruction."""
    offset = dst_addr - (src_addr + 4)
    assert -16777216 <= offset <= 16777214 and (offset & 1) == 0, f"B.W out of range: {hex(src_addr)} -> {hex(dst_addr)}"
    s = (offset >> 24) & 1
    i1 = (offset >> 23) & 1
    i2 = (offset >> 22) & 1
    j1 = (~(i1 ^ s)) & 1
    j2 = (~(i2 ^ s)) & 1
    imm10 = (offset >> 12) & 0x3FF
    imm11 = (offset >> 1) & 0x7FF
    hw1 = 0xF000 | (s << 10) | imm10
    hw2 = 0x9000 | (j1 << 13) | (j2 << 11) | imm11
    return struct.pack("<HH", hw1, hw2)


def encode_beq_w(src_addr: int, dst_addr: int) -> bytes:
    """Encode 32-bit Thumb-2 BEQ.W instruction (T3 encoding)."""
    offset = dst_addr - (src_addr + 4)
    assert -1048576 <= offset <= 1048574 and (offset & 1) == 0, f"BEQ.W out of range: {hex(src_addr)} -> {hex(dst_addr)}"
    s = (offset >> 20) & 1
    j2 = (offset >> 19) & 1
    j1 = (offset >> 18) & 1
    imm6 = (offset >> 12) & 0x3F
    imm11 = (offset >> 1) & 0x7FF
    cond = 0x0  # EQ
    hw1 = 0xF000 | (s << 10) | (cond << 6) | imm6
    hw2 = 0x8000 | (j1 << 13) | (j2 << 11) | imm11
    return struct.pack("<HH", hw1, hw2)


# ---------------------------------------------------------------------------
# 3. HD-601 Assembly Cave (placed at 0x19a50, after 0x19a4e: bx lr)
# ---------------------------------------------------------------------------

HD_CAVE_ADDR = 0x19A50
HD_CAVE_MAX = 0x1A634 - HD_CAVE_ADDR

HD_ASM = r"""
.syntax unified
.thumb

.equ HD_DRAW_GLYPH,   0x16402 + 1
.equ HD_DRAW_BTN_ICON, 0x16854 + 1
.equ HD_SET_PWM,      0x13610 + 1
.equ HD_DRAW_MOD_LVL, 0x1709c + 1
.equ HD_FIRE_FLASH,   0x12b6e + 1
.equ HD_DRAW_T05,     0x17650 + 1
.equ HD_DELAY_MS,     0x103ae + 1
.equ HD_GLYPH_TBL,    0x1fffc278
.equ HD_ICON_TBL,     0x1fffc1c4
.equ HD_PWR_IDX,      0x1fffc072
.equ HD_T05_TBL,      0x00024b8e
.equ HD_RX_BUF,       0x1fffc910
.equ HD_MOD_ON,       0x1fffc028
.equ HD_MOD_MODE,     0x1fffc029
.equ HD_UI_PAGE,      0x1fffc077
.equ HD_MOD_EDIT,     0x1fffc078
.equ HD_MOD_LVL,      0x1fffc07b
.equ HD_REDRAW_FLAGS, 0x1fffc348
.equ HD_RF_CHANGED,   0x1fffc046
.equ HD_MOD_PCT,      0x1fffc049   @ unused 1-byte BSS from disabled old proto
.equ HD_STROBO_CNT,   0x1fffc04a   @ unused 1-byte BSS from disabled old proto
.equ HD_STROBO_HZ,    0x1fffc048   @ unused 1-byte BSS from disabled old proto
.equ HD_LAST_RF_MOD,  0x1fffc057   @ unused 1-byte BSS
.equ HD_LAST_RF_PCT,  0x1fffc058   @ unused 1-byte BSS
.equ HD_STROBO_DRAWN, 0x1fffc05a   @ unused 1-byte BSS
.equ HD_MOD_PWM_MODE, 0x1fffc05b   @ unused 1-byte BSS (0=PWM 0%, 1=PWM ORG)
.equ HD_STOP_MODE,    0x1fffc05d   @ unused 1-byte BSS (0=9 STOP, 1=10 STOP, 2=10 EXT)
.equ HD_EXT_FIRE,     0x1fffc05f   @ unused 1-byte BSS (bit7=ext active, bits6:0=saved_pwr_idx)
.equ HD_ICON_CAVE,    0x0001b0a4

.text
.global hd_glyph_lookup
.global hd_icon_lookup
.global hd_t05_hook
.global hd_t05_clear_hook
.global hd_rf_mod_dispatch
.global hd_set_mod_pwm_hook
.global hd_local_knob_hook
.global hd_draw_mod_level
.global hd_strobo_b0_hook
.global hd_strobo_fire_hook
.global hd_draw_pwm_mode_btn
.global hd_btn4_page1_hook

@ Called from 0x164d2 inside 0x16402; sp+0x2c holds glyph_id, returns bitmap ptr in r0.
@ Preserves sp; lr is scratch at 0x164d2.
.thumb_func
hd_glyph_lookup:
    ldr   r0, [sp, #0x2c]
    cmp   r0, #0x80
    bhs   1f
    ldr   r1, =HD_GLYPH_TBL
    ldr.w r0, [r1, r0, lsl #2]
    bx    lr
1:
    subs  r0, r0, #0x80
    movs  r1, #36
    muls  r0, r1, r0
    adr   r1, custom_glyph_bitmaps
    adds  r0, r1, r0
    bx    lr

@ Called from 0x1691c inside 0x16854; sp+0x2c holds icon_id, returns bitmap ptr in r0.
.thumb_func
hd_icon_lookup:
    ldr   r0, [sp, #0x2c]
    cmp   r0, #0x2a
    beq   1f
    cmp   r0, #0x80
    beq   2f
    cmp   r0, #0x81
    beq   3f
    cmp   r0, #0x82
    blo   4f
    cmp   r0, #0x85
    bhi   4f
    subs  r0, r0, #0x82
    movw  r1, #390
    muls  r0, r1, r0
    ldr   r1, =HD_ICON_CAVE
    adds  r0, r1, r0
    bx    lr
4:
    ldr   r1, =HD_ICON_TBL
    ldr.w r0, [r1, r0, lsl #2]
    bx    lr
1:
    adr   r0, custom_glyph_bitmaps
    add.w r0, r0, #396
    bx    lr
2:
    adr   r0, custom_glyph_bitmaps
    movw  r1, #786
    adds  r0, r0, r1
    bx    lr
3:
    adr   r0, custom_glyph_bitmaps
    movw  r1, #1176
    adds  r0, r0, r1
    bx    lr

@ Draws "STROBO" (yellow) at x=0x52.., y=0xae. Clobbers r0-r3, r12.
.thumb_func
.Lhd_draw_strobo:
    push  {r4, r5, r6, lr}
    sub   sp, #8
    adr   r4, strobo_str
    movs  r5, #0x52
    movs  r6, #6
1:
    ldrb  r0, [r4], #1
    str   r0, [sp]
    mov   r0, r5
    movs  r1, #0xae
    movw  r2, #0xffe0
    movs  r3, #0
    ldr   r12, =HD_DRAW_GLYPH
    blx   r12
    adds  r5, r5, #12
    subs  r6, r6, #1
    bne   1b
    add   sp, #8
    pop   {r4, r5, r6, pc}

@ Blanks the 7 digit columns x = 0x9e + 11*n (n=0..6), y=0xae. Clobbers r0-r3, r12.
.thumb_func
.Lhd_blank_digits:
    push  {r4, r5, lr}
    sub   sp, #8
    movs  r4, #0x9e
    movs  r5, #7
1:
    movs  r0, #0x11
    str   r0, [sp]
    mov   r0, r4
    movs  r1, #0xae
    movw  r2, #0xff80
    movs  r3, #0
    ldr   r12, =HD_DRAW_GLYPH
    blx   r12
    adds  r4, r4, #11
    subs  r5, r5, #1
    bne   1b
    add   sp, #8
    pop   {r4, r5, pc}

@ Called from 0x176d8 inside t0.5 draw (0x17650). Draws the value itself and always returns 0
@ (so the original digit code is skipped).
.thumb_func
hd_t05_hook:
    push  {r4, r5, lr}
    ldr   r0, =HD_STROBO_CNT
    ldrb  r0, [r0]
    cbz   r0, 1f
    bl    .Lhd_blank_digits
    bl    .Lhd_draw_strobo
    b     8f
1:
    ldr   r0, =HD_PWR_IDX
    ldrsb r4, [r0]
    cmp   r4, #44
    bne   2f
    @ Draw "piotrek" at x = 0x9e.. step 11, y = 0xae
    sub   sp, #8
    adr   r4, piotrek_str
    movs  r5, #0x9e
3:
    ldrb  r0, [r4], #1
    cmp   r0, #0
    beq   4f
    str   r0, [sp]
    mov   r0, r5
    movs  r1, #0xae
    movw  r2, #0xffff
    movs  r3, #0
    ldr   r12, =HD_DRAW_GLYPH
    blx   r12
    adds  r5, r5, #11
    b     3b
4:
    add   sp, #8
    b     8f
2:
    bl    .Lhd_blank_digits
    ldr   r0, =HD_STOP_MODE
    ldrb  r0, [r0]
    cmp   r0, #0
    beq   5f
    cmp   r0, #2
    bne   6f
    cmp   r4, #10
    bhs   6f
    ldr   r1, =HD_CAVE2_EXT_T05
    ldrh.w r0, [r1, r4, lsl #1]
    b     7f
6:
    subs  r4, r4, #10
    bpl   5f
    movs  r4, #0
5:
    cmp   r4, #80
    ble   9f
    movs  r4, #80
9:
    ldr   r1, =HD_T05_TBL
    ldrh.w r0, [r1, r4, lsl #1]
7:
    ldr   r12, =HD_CAVE2_T05_DIGITS
    blx   r12
8:
    movs  r0, #0
    pop   {r4, r5, pc}

@ Called from 0x17a56 (replacing bl 0x16402 for 0xca) when not in Freeze mode.
@ Stack has [sp]=0x11, r0=0xca, r1=0xae, r2=0xff80, r3=0.
.thumb_func
hd_t05_clear_hook:
    push  {lr}
    sub   sp, #8
    ldr   r12, [sp, #12]   @ original [sp] (0x11)
    str   r12, [sp]
    ldr   r12, =HD_DRAW_GLYPH
    blx   r12
    movs  r0, #0x11
    str   r0, [sp]
    movs  r0, #0xd5
    movs  r1, #0xae
    movw  r2, #0xff80
    movs  r3, #0
    ldr   r12, =HD_DRAW_GLYPH
    blx   r12
    movs  r0, #0x11
    str   r0, [sp]
    movs  r0, #0xe0
    movs  r1, #0xae
    movw  r2, #0xff80
    movs  r3, #0
    ldr   r12, =HD_DRAW_GLYPH
    blx   r12
    add   sp, #8
    ldr   r0, =HD_STROBO_CNT
    ldrb  r0, [r0]
    cbz   r0, 1f
    bl    .Lhd_draw_strobo
1:
    pop   {pc}

@ Called from 0x1c8de in TTL-ALL RF handler; edge-triggered on (rx_buf[1]&0x0c, pct).
.thumb_func
hd_rf_mod_dispatch:
    ldr   r12, =HD_RX_BUF
    ldrb  r0, [r12, #1]
    and   r0, r0, #0x0c
    movs  r2, #0
    cmp   r0, #0x0c
    bne   1f
    ldrb  r2, [r12, #12]
    cmp   r2, #0
    beq   2f
    cmp   r2, #100
    bls   1f
2:
    movs  r2, #100
1:
    orr   r3, r0, #0x80
    ldr   r1, =HD_LAST_RF_MOD
    ldrb  r12, [r1]
    cmp   r12, r3
    bne   3f
    ldr   r12, =HD_LAST_RF_PCT
    ldrb  r12, [r12]
    cmp   r12, r2
    bne   3f
    bx    lr
3:
    strb  r3, [r1]
    ldr   r1, =HD_LAST_RF_PCT
    strb  r2, [r1]
    ldr   r1, =HD_REDRAW_FLAGS
    ldr   r3, [r1]
    orr   r3, r3, #0x08
    str   r3, [r1]
    movs  r3, #1
    ldr   r1, =HD_RF_CHANGED
    strb  r3, [r1]
    cmp   r0, #0x00
    beq   4f
    cmp   r0, #0x0c
    beq   5f
    @ 0x04 or 0x08 -> PROP
    movs  r0, #0
    ldr   r1, =HD_MOD_PCT
    strb  r0, [r1]
    ldr   r1, =HD_MOD_EDIT
    strb  r0, [r1]
    movs  r0, #1
    ldr   r1, =HD_MOD_ON
    strb  r0, [r1]
    ldr   r1, =HD_MOD_MODE
    strb  r0, [r1]
    bx    lr
4:
    @ 0x00 -> OFF
    movs  r0, #0
    ldr   r1, =HD_MOD_ON
    strb  r0, [r1]
    bx    lr
5:
    @ 0x0c -> FREE (1..100%)
    ldr   r1, =HD_MOD_PCT
    strb  r2, [r1]
    movs  r3, #1
    ldr   r1, =HD_MOD_ON
    strb  r3, [r1]
    movs  r3, #0
    ldr   r1, =HD_MOD_EDIT
    strb  r3, [r1]
    movs  r3, #2
    ldr   r1, =HD_MOD_MODE
    strb  r3, [r1]
    subs  r0, r2, #1
    lsls  r0, r0, #3
    movs  r1, #99
    udiv  r0, r0, r1
    ldr   r1, =HD_MOD_LVL
    strb  r0, [r1]
    bx    lr

@ Called from 0x1c582 (replacing ldr r0,[pc,#0xf8]; ldrb r0,[r0,#1]).
@ Parses 0xB0 STROBO global state (rx_buf[7]&0x80, rx_buf[4]=N, rx_buf[5]=Hz); on state change
@ redraws the t0.5 line (0x17650), whose hooks draw the STROBO badge. Returns r0 = rx_buf[1].
.thumb_func
hd_strobo_b0_hook:
    push  {r4, lr}
    ldr   r2, =HD_RX_BUF
    ldrb  r0, [r2, #7]
    tst   r0, #0x80
    beq   1f
    ldrb  r0, [r2, #4]
    cmp   r0, #1
    bhs   2f
    movs  r0, #1
2:
    cmp   r0, #100
    bls   3f
    movs  r0, #100
3:
    ldr   r1, =HD_STROBO_CNT
    strb  r0, [r1]
    ldrb  r0, [r2, #5]
    cmp   r0, #1
    bhs   4f
    movs  r0, #1
4:
    cmp   r0, #100
    bls   5f
    movs  r0, #100
5:
    ldr   r1, =HD_STROBO_HZ
    strb  r0, [r1]
    movs  r4, #1
    b     6f
1:
    movs  r4, #0
    ldr   r1, =HD_STROBO_CNT
    strb  r4, [r1]
6:
    ldr   r1, =HD_STROBO_DRAWN
    ldrb  r0, [r1]
    cmp   r0, r4
    beq   7f
    strb  r4, [r1]
    ldr   r12, =HD_DRAW_T05
    blx   r12
7:
    ldr   r2, =HD_RX_BUF
    ldrb  r0, [r2, #1]
    pop   {r4, pc}

@ Called from 0x1c526 (replacing bl 0x12b6e) on trigger packet.
.thumb_func
hd_strobo_fire_hook:
    ldr   r0, =HD_STROBO_CNT
    ldrb  r0, [r0]
    cmp   r0, #1
    bhi   1f
    ldr   r12, =HD_FIRE_FLASH
    bx    r12
1:
    push  {r4, r5, lr}
    mov   r4, r0
    ldr   r0, =HD_STROBO_HZ
    ldrb  r1, [r0]
    cmp   r1, #1
    bhs   2f
    movs  r1, #1
2:
    movw  r0, #1000
    udiv  r5, r0, r1
    cmp   r5, #10
    bhs   3f
    movs  r5, #10
3:
    ldr   r12, =HD_FIRE_FLASH
    blx   r12
    subs  r4, r4, #1
    beq   4f
    mov   r0, r5
    ldr   r12, =HD_DELAY_MS
    blx   r12
    b     3b
4:
    pop   {r4, r5, pc}

@ Called from 0x186d0, 0x18734, 0x23d6a (replacing bl 0x13610); r0=0x1194, r1=default_duty.
@ True 1%..100% active-low PWM (period=4500): duty = 4500 - pct*45 (min 1 at 100%).
.thumb_func
hd_set_mod_pwm_hook:
.Lhd_set_mod_pwm:
    ldr   r2, =HD_MOD_PCT
    ldrb  r2, [r2]
    cmp   r2, #1
    blo   1f
    cmp   r2, #100
    bls   2f
1:
    ldr   r2, =HD_MOD_LVL
    ldrb  r2, [r2]
    cmp   r2, #8
    blo   3f
    movs  r2, #100
    b     2f
3:
    adds  r2, r2, #1
    movs  r3, #10
    muls  r2, r3, r2
2:
    ldr   r3, =HD_MOD_PWM_MODE
    ldrb  r3, [r3]
    cbnz  r3, 6f
    cmp   r2, #100
    blo   4f
    movs  r1, #1
    b     5f
4:
    movs  r3, #45
    muls  r2, r3, r2
    movw  r1, #4500
    subs  r1, r1, r2
    b     5f
6:
    @ PWM ORG: duty = 2200 - ((pct - 1) * 2199) / 99
    subs  r2, r2, #1
    movw  r3, #2199
    mul   r2, r2, r3
    movs  r3, #99
    udiv  r2, r2, r3
    movw  r1, #2200
    subs  r1, r1, r2
5:
    ldr   r12, =HD_SET_PWM
    bx    r12

@ Called from 0x17362 in Menu Page 1 draw (replacing bl 0x16854).
.thumb_func
hd_draw_pwm_mode_btn:
    ldr   r12, =HD_MOD_PWM_MODE
    ldrb  r12, [r12]
    cmp   r12, #0
    ite   eq
    moveq r12, #0x80
    movne r12, #0x81
    str   r12, [sp]
    ldr   r12, =HD_DRAW_BTN_ICON
    bx    r12

@ Jumped to from 0x238cc when Button 4 pressed on Menu Page 1.
.thumb_func
hd_btn4_page1_hook:
    sub   sp, #8
    ldr   r1, =HD_MOD_PWM_MODE
    ldrb  r0, [r1]
    eor   r0, r0, #1
    strb  r0, [r1]
    cmp   r0, #0
    ite   eq
    moveq r0, #0x80
    movne r0, #0x81
    str   r0, [sp]
    movs  r0, #0xf0
    movs  r1, #0xc8
    movs  r2, #0
    movw  r3, #0xffff
    ldr   r12, =HD_DRAW_BTN_ICON
    blx   r12
    add   sp, #8
    ldr   r0, =HD_MOD_ON
    ldrb  r0, [r0]
    cmp   r0, #1
    bne   1f
    ldr   r0, =HD_MOD_MODE
    ldrb  r0, [r0]
    cmp   r0, #2
    bne   1f
    movw  r0, #0x1194
    bl    .Lhd_set_mod_pwm
1:
    ldr   r12, =HD_CAVE2_EE_SAVE_CFG
    blx   r12
    ldr   r12, =0x23945
    bx    r12

@ Called from 0x23d50 (replacing bl 0x1709c) when local knob adjusts mod_level.
.thumb_func
hd_local_knob_hook:
    movs  r3, #0
    ldr   r12, =HD_MOD_PCT
    strb  r3, [r12]
    ldr   r12, =HD_DRAW_MOD_LVL
    bx    r12

@ Jumped to from 0x1709c: hd_draw_mod_level(r0=level_0_8, r1=fg, r2=bg)
.thumb_func
hd_draw_mod_level:
    push  {r4, r5, r6, r7, r8, lr}
    mov   r5, r1           @ fg
    mov   r6, r2           @ bg
    ldr   r3, =HD_MOD_PCT
    ldrb  r4, [r3]
    cmp   r4, #1
    blo   1f
    cmp   r4, #100
    bls   2f
1:
    @ Fallback from 0..8 -> (level+1)*10 .. 100 at level==8
    adds  r4, r0, #1
    movs  r3, #10
    muls  r4, r3, r4
    cmp   r4, #90
    blo   2f
    movs  r4, #100
2:
    sub   sp, #8
    cmp   r4, #100
    blo   3f
    @ "100"
    movs  r7, #1
    movs  r8, #0
    movs  r4, #0
    b     4f
3:
    cmp   r4, #10
    blo   3f
    @ "XY%"
    movs  r3, #10
    udiv  r7, r4, r3
    mls   r8, r3, r7, r4
    movs  r4, #0x85
    b     4f
3:
    @ " X%"
    movs  r7, #0x11
    mov   r8, r4
    movs  r4, #0x85
4:
    @ Slot 0: x = 0x11a, y = 0xd2
    str   r7, [sp]
    movw  r0, #0x11a
    movs  r1, #0xd2
    mov   r2, r5
    mov   r3, r6
    ldr   r12, =HD_DRAW_GLYPH
    blx   r12
    @ Slot 1: x = 0x126, y = 0xd2
    str   r8, [sp]
    movw  r0, #0x126
    movs  r1, #0xd2
    mov   r2, r5
    mov   r3, r6
    ldr   r12, =HD_DRAW_GLYPH
    blx   r12
    @ Slot 2: x = 0x132, y = 0xd2
    str   r4, [sp]
    movw  r0, #0x132
    movs  r1, #0xd2
    mov   r2, r5
    mov   r3, r6
    ldr   r12, =HD_DRAW_GLYPH
    blx   r12
    add   sp, #8
    pop   {r4, r5, r6, r7, r8, pc}

.align 2
piotrek_str:
    .byte 0x80, 0x81, 0x82, 0x16, 0x83, 0x19, 0x84, 0x00
strobo_str:
    .byte 0x86, 0x87, 0x88, 0x89, 0x8a, 0x89

.ltorg
.align 2
custom_glyph_bitmaps:
"""


HD_CAVE2_ADDR = 0x1AA3C
HD_CAVE2_MAX = 0x1B0A0 - HD_CAVE2_ADDR
HD_ICON_CAVE_ADDR = 0x1B0A4
HD_ICON_CAVE_MAX = 0x1BA00 - HD_ICON_CAVE_ADDR

HD_ASM2 = r"""
.syntax unified
.thumb

.equ HD_DRAW_SMALL,    0x16cae + 1
.equ HD_DRAW_BTN_ICON, 0x16854 + 1
.equ HD_DRAW_BIG_DIG,  0x16e2c + 1
.equ HD_DRAW_CH,       0x17cf4 + 1
.equ HD_RF_READ,       0x14a16 + 1
.equ HD_RF_WRITE,      0x14a38 + 1
.equ HD_RF_INIT,       0x155a6 + 1
.equ HD_DELAY_MS,      0x103ae + 1
.equ HD_PRE_FIRE,      0x15b1a + 1
.equ HD_POST_FIRE,     0x1467a + 1
.equ HD_PWR_IDX,       0x1fffc072
.equ HD_UI_PAGE,       0x1fffc077
.equ HD_CH_VAR,        0x1fffc07d
.equ HD_STOP_MODE,     0x1fffc05d
.equ HD_EXT_FIRE,      0x1fffc05f
.equ HD_RX_BUF,        0x1fffc910
.equ HD_STROBO_CNT,    0x1fffc04a
.equ HD_TEMP_PWR,      0x1fffc076
.equ HD_GROUP,         0x1fffc065
.equ HD_DRAW_GLYPH,    0x16402 + 1
.equ HD_DRAW_BIG_PWR,  0x17a5c + 1
.equ HD_MOD_PWM_MODE,  0x1fffc05b
.equ HD_EEPROM_READ,   0x148fc + 1
.equ HD_EEPROM_WRITE,  0x1496e + 1
.equ HD_LOAD_SETTINGS, 0x13d58 + 1
.equ HD_CH_TBL,        0x0001fbb2
.equ HD_ORIG_FRZ_TBL,  0x00024ad8
.equ HD_ORIG_TON_TBL,  0x00024a36
.equ HD_ORIG_CNT_TBL,  0x00024994
.equ HD_ORIG_PROP_TBL, 0x00024cd2

.text
.global hd_ext_t05
.global hd_draw_stop_mode_btn
.global hd_page_draw_check
.global hd_btn4_check_extra
.global hd_rf_pwr_decode
.global hd_t05_digits
.global hd_clamp_pwr_local
.global hd_draw_big_pwr_hook
.global hd_prop_idx_hook
.global hd_fire_enter
.global hd_fire_exit
.global hd_ext_freeze_load
.global hd_ext_norm_ton_load
.global hd_ext_norm_cnt_load
.global hd_ee_load_hook
.global hd_ee_save_cfg

.thumb_func
hd_draw_stop_mode_btn:
    ldr   r12, =HD_STOP_MODE
    ldrb  r12, [r12]
    cmp   r12, #2
    bls   1f
    movs  r12, #0
1:
    adds  r12, r12, #0x82
    str   r12, [sp]
    ldr   r12, =HD_DRAW_BTN_ICON
    bx    r12

@ Replaces mov r5, r0; cmp r5, #5; bhs 0x1723a at 0x1713c..0x17142.
.thumb_func
hd_page_draw_check:
    mov   r5, r0
    cmp   r5, #5
    bne   1f
    push  {lr}
    sub   sp, #8
    movs  r0, #0x08
    str   r0, [sp]
    movs  r0, #0x03
    movs  r1, #0xc8
    movw  r2, #0xffff
    movs  r3, #0xff
    ldr   r12, =HD_DRAW_BTN_ICON
    blx   r12
    movs  r0, #0x1e
    str   r0, [sp]
    movs  r0, #0x52
    movs  r1, #0xc8
    movs  r2, #0
    movw  r3, #0xffff
    ldr   r12, =HD_DRAW_BTN_ICON
    blx   r12
    movs  r0, #0x1e
    str   r0, [sp]
    movs  r0, #0xa1
    movs  r1, #0xc8
    movs  r2, #0
    movw  r3, #0xffff
    ldr   r12, =HD_DRAW_BTN_ICON
    blx   r12
    movs  r0, #0x85
    str   r0, [sp]
    movs  r0, #0xf0
    movs  r1, #0xc8
    movs  r2, #0
    movw  r3, #0xffff
    ldr   r12, =HD_DRAW_BTN_ICON
    blx   r12
    add   sp, #8
    movs  r5, #5
    cmp   r5, #5
    pop   {pc}
1:
    cmp   r5, #5
    bx    lr

@ Replaces ldr r0, [0x23870]; ldrb r0, [r0]; cmp r0, #5; bhs 0x23754 at 0x2365c..0x23664.
.thumb_func
hd_btn4_check_extra:
    ldr   r0, =HD_UI_PAGE
    ldrb  r0, [r0]
    cmp   r0, #4
    beq   .Lhd_toggle_stop
    cmp   r0, #5
    beq   .Lhd_ch_scan
    bx    lr

.Lhd_toggle_stop:
    push  {lr}
    sub   sp, #8
    ldr   r1, =HD_STOP_MODE
    ldrb  r0, [r1]
    adds  r0, r0, #1
    cmp   r0, #3
    blo   1f
    movs  r0, #0
1:
    strb  r0, [r1]
    cmp   r0, #0
    bne   2f
    ldr   r2, =HD_PWR_IDX
    movs  r1, #5
7:
    ldrsb r3, [r2]
    cmp   r3, #80
    ble   8f
    movs  r3, #80
    strb  r3, [r2]
8:
    adds  r2, r2, #1
    subs  r1, r1, #1
    bne   7b
2:
    adds  r0, r0, #0x82
    str   r0, [sp]
    movs  r0, #0xf0
    movs  r1, #0xc8
    movs  r2, #0
    movw  r3, #0xffff
    ldr   r12, =HD_DRAW_BTN_ICON
    blx   r12
    add   sp, #8
    ldr   r0, =HD_GROUP
    ldrb  r0, [r0]
    ldr   r1, =HD_PWR_IDX
    ldrb  r1, [r1, r0]
    movw  r2, #0xffff
    ldr   r12, =HD_DRAW_BIG_PWR
    blx   r12
    bl    .Lhd_ee_save_cfg
    movs  r0, #99
    pop   {pc}

.Lhd_ch_scan:
    push  {r4, r5, r6, r7, r8, r9, lr}
    ldr   r0, =HD_CH_VAR
    ldrb  r4, [r0]         @ start/cur_ch (0..31)
    and   r4, r4, #31
    mov   r5, r4           @ best_ch
    movs  r6, #255         @ best_score
    movs  r7, #0           @ offset 0..31
.Lhd_scan_ch_loop:
    adds  r0, r4, r7
    and   r8, r0, #31      @ candidate ch
    ldr   r1, =HD_CH_TBL
    ldrb  r1, [r1, r8]
    movs  r0, #0x25        @ W_REGISTER RF_CH (0x20 | 0x05)
    ldr   r12, =HD_RF_WRITE
    blx   r12
    movs  r9, #0           @ score = 0
    movs  r0, #8           @ 8 samples
    push  {r0}
.Lhd_scan_samp_loop:
    movs  r0, #1
    ldr   r12, =HD_DELAY_MS
    blx   r12
    movs  r0, #0x09        @ R_REGISTER RPD
    ldr   r12, =HD_RF_READ
    blx   r12
    and   r0, r0, #1
    add   r9, r9, r0
    ldr   r0, [sp]
    subs  r0, r0, #1
    str   r0, [sp]
    bne   .Lhd_scan_samp_loop
    add   sp, #4
    cmp   r9, r6
    bhs   1f
    mov   r6, r9
    mov   r5, r8
    cmp   r6, #0
    beq   .Lhd_scan_done
1:
    adds  r7, r7, #1
    cmp   r7, #32
    blo   .Lhd_scan_ch_loop
.Lhd_scan_done:
    ldr   r0, =HD_CH_VAR
    strb  r5, [r0]
    ldr   r12, =HD_RF_INIT
    blx   r12
    mov   r0, r5
    movs  r1, #0
    movw  r2, #0xffff
    ldr   r12, =HD_DRAW_CH
    blx   r12
    movs  r0, #99
    pop   {r4, r5, r6, r7, r8, r9, pc}

@ Called from 0x1c96a (replaces 8 bytes; followed by b.w 0x1c994). Decodes TR-Q7III power byte:
@   9 STOP : rx[4] = 10..90 (1.0..9.0)  -> idx = rx[4]-10 (0..80)
@   10 STOP/10 EXT : rx[4] = 0..90 (1.0..10.0) -> idx = rx[4] (0..90)
@ STROBO group-mode packets use rx[9] directly as idx. Result stored in temp power (0x1fffc076).
.thumb_func
hd_rf_pwr_decode:
    ldr   r1, =HD_RX_BUF
    ldr   r2, =HD_STOP_MODE
    ldrb  r2, [r2]
    ldr   r3, =HD_STROBO_CNT
    ldrb  r3, [r3]
    cbz   r3, 1f
    ldrb  r0, [r1, #1]
    and   r0, r0, #3
    cmp   r0, #3
    bne   1f
    ldrb  r0, [r1, #9]
    b     3f
1:
    ldrb  r0, [r1, #4]
    cmp   r2, #0
    bne   2f
    cmp   r0, #10
    blo   9f
    cmp   r0, #100
    bhi   9f
    subs  r0, r0, #10
    b     3f
2:
    cmp   r0, #100
    bhi   9f
3:
    cmp   r2, #0
    ite   eq
    moveq r3, #80
    movne r3, #90
    cmp   r0, r3
    bls   4f
    mov   r0, r3
4:
    ldr   r3, =HD_TEMP_PWR
    strb  r0, [r3]
9:
    bx    lr

@ r0 = t05 value (up to 99999). Draws digits at x = 0x9e, step 11, y = 0xae, white on black.
.thumb_func
hd_t05_digits:
    push  {r4, r5, r6, r7, lr}
    sub   sp, #12
    mov   r4, r0
    movw  r5, #10000
    movs  r6, #0x9e
    movs  r7, #0
1:
    udiv  r0, r4, r5
    mls   r4, r0, r5, r4
    cbnz  r0, 2f
    cbnz  r7, 2f
    cmp   r5, #1
    bne   3f
2:
    movs  r7, #1
    str   r0, [sp]
    mov   r0, r6
    movs  r1, #0xae
    movw  r2, #0xffff
    movs  r3, #0
    ldr   r12, =HD_DRAW_GLYPH
    blx   r12
    adds  r6, r6, #11
3:
    movs  r0, #10
    udiv  r5, r5, r0
    cmp   r5, #0
    bne   1b
    add   sp, #12
    pop   {r4, r5, r6, r7, pc}

@ Replaces 0x136c2..0x136d0 (local knob UP clamp).
.thumb_func
hd_clamp_pwr_local:
    ldr   r2, =HD_STOP_MODE
    ldrb  r2, [r2]
    cmp   r2, #0
    ite   eq
    moveq r2, #80
    movne r2, #90
    cmp   r0, r2
    ble   1f
    ldr   r0, =HD_PWR_IDX
    strb  r2, [r0]
1:
    bx    lr

@ Replaces 0x17bb6..0x17bc6; r4 = pwr_idx (0..90), r7 = fg.
.thumb_func
hd_draw_big_pwr_hook:
    push  {r5, r6, lr}
    sub   sp, #8
    cmp   r4, #90
    bne   1f
    @ "10" (blank dot)
    movs  r0, #0x00
    str   r0, [sp]
    movs  r0, #0x7e
    movs  r1, #0x88
    mov   r2, r7
    movs  r3, #0
    ldr   r12, =HD_DRAW_SMALL
    blx   r12
    movs  r5, #1
    movs  r6, #0
    b     2f
1:
    movs  r0, #0x07
    str   r0, [sp]
    movs  r0, #0x7e
    movs  r1, #0x88
    mov   r2, r7
    movs  r3, #0
    ldr   r12, =HD_DRAW_SMALL
    blx   r12
    adds  r0, r4, #10
    movs  r1, #10
    sdiv  r5, r0, r1
    mls   r6, r1, r5, r0
2:
    str   r5, [sp]
    movs  r0, #0x38
    movs  r1, #0x3c
    mov   r2, r7
    movs  r3, #0
    ldr   r12, =HD_DRAW_BIG_DIG
    blx   r12
    str   r6, [sp]
    movs  r0, #0xa8
    movs  r1, #0x3c
    mov   r2, r7
    movs  r3, #0
    ldr   r12, =HD_DRAW_BIG_DIG
    blx   r12
    add   sp, #8
    pop   {r5, r6, pc}

@ Replaces ldr r2, [orig_prop_tbl]; ldrh r1, [r2, r0, lsl #1] at 0x1865a and 0x136e0.
.thumb_func
hd_prop_idx_hook:
    ldr   r2, =HD_STOP_MODE
    ldrb  r2, [r2]
    cbz   r2, 1f
    subs  r0, r0, #10
    bpl   1f
    movs  r0, #0
1:
    cmp   r0, #80
    ble   2f
    movs  r0, #80
2:
    ldr   r2, =HD_ORIG_PROP_TBL
    ldrh.w r1, [r2, r0, lsl #1]
    bx    lr

@ Replaces bl 0x15b1a at 0x12b70 (fire_flash entry).
.thumb_func
hd_fire_enter:
    push  {lr}
    ldr   r12, =HD_PRE_FIRE
    blx   r12
    ldr   r1, =HD_STOP_MODE
    ldrb  r1, [r1]
    cbz   r1, 9f
    ldr   r2, =HD_PWR_IDX
    ldrb  r0, [r2]
    and   r0, r0, #0x7f
    cmp   r1, #2
    bne   1f
    cmp   r0, #10
    bhs   1f
    orr   r3, r0, #0x80
    ldr   r1, =HD_EXT_FIRE
    strb  r3, [r1]
    pop   {pc}
1:
    ldr   r1, =HD_EXT_FIRE
    strb  r0, [r1]
    subs  r0, r0, #10
    bpl   2f
    movs  r0, #0
2:
    cmp   r0, #80
    bls   3f
    movs  r0, #80
3:
    strb  r0, [r2]
9:
    pop   {pc}

@ Replaces bl 0x1467a at 0x131ee (fire_flash exit).
.thumb_func
hd_fire_exit:
    ldr   r1, =HD_EXT_FIRE
    ldrb  r2, [r1]
    cbz   r2, 1f
    and   r2, r2, #0x7f
    ldr   r3, =HD_PWR_IDX
    strb  r2, [r3]
    movs  r2, #0
    strb  r2, [r1]
1:
    ldr   r12, =HD_POST_FIRE
    bx    r12

@ Replaces ldr r2, [0x24ad8]; ldrh r0, [r2, r1, lsl #1] at 0x12f6c.
.thumb_func
hd_ext_freeze_load:
    ldr   r2, =HD_EXT_FIRE
    ldrb  r2, [r2]
    tst   r2, #0x80
    beq   1f
    adr   r2, hd_ext_freeze
    ldrh.w r0, [r2, r1, lsl #1]
    bx    lr
1:
    ldr   r2, =HD_ORIG_FRZ_TBL
    ldrh.w r0, [r2, r1, lsl #1]
    bx    lr

@ Replaces ldr r2, [0x24a36]; ldrh r0/r1, [r2, r1, lsl #1] at 0x13132 and 0x1314c.
.thumb_func
hd_ext_norm_ton_load:
    ldr   r2, =HD_EXT_FIRE
    ldrb  r2, [r2]
    tst   r2, #0x80
    beq   1f
    adr   r2, hd_ext_norm_ton
    ldrh.w r0, [r2, r1, lsl #1]
    mov   r1, r0
    bx    lr
1:
    ldr   r2, =HD_ORIG_TON_TBL
    ldrh.w r0, [r2, r1, lsl #1]
    mov   r1, r0
    bx    lr

@ Replaces ldr r1, [0x24994]; ldrh r0, [r1, r0, lsl #1] at 0x13168.
.thumb_func
hd_ext_norm_cnt_load:
    ldr   r1, =HD_EXT_FIRE
    ldrb  r1, [r1]
    tst   r1, #0x80
    beq   1f
    movs  r0, #2
    bx    lr
1:
    ldr   r1, =HD_ORIG_CNT_TBL
    ldrh.w r0, [r1, r0, lsl #1]
    bx    lr

@ Called from 0x14040 (replacing bl 0x13d58). Loads original settings, then custom cfg from EEPROM 0x80..0x82.
.thumb_func
hd_ee_load_hook:
    push  {r4, lr}
    ldr   r12, =HD_LOAD_SETTINGS
    blx   r12
    movs  r0, #0x80
    ldr   r12, =HD_EEPROM_READ
    blx   r12
    cmp   r0, #0x5a
    bne   1f
    movs  r0, #0x81
    ldr   r12, =HD_EEPROM_READ
    blx   r12
    cmp   r0, #2
    bls   2f
    movs  r0, #0
2:
    ldr   r1, =HD_STOP_MODE
    strb  r0, [r1]
    movs  r0, #0x82
    ldr   r12, =HD_EEPROM_READ
    blx   r12
    and   r0, r0, #1
    ldr   r1, =HD_MOD_PWM_MODE
    strb  r0, [r1]
1:
    pop   {r4, pc}

@ Persists STOP_MODE and MOD_PWM_MODE to EEPROM 0x80..0x82 (magic 0x5A).
.thumb_func
hd_ee_save_cfg:
.Lhd_ee_save_cfg:
    push  {r4, lr}
    movs  r0, #0x80
    movs  r1, #0x5a
    ldr   r12, =HD_EEPROM_WRITE
    blx   r12
    movs  r0, #0x81
    ldr   r1, =HD_STOP_MODE
    ldrb  r1, [r1]
    ldr   r12, =HD_EEPROM_WRITE
    blx   r12
    movs  r0, #0x82
    ldr   r1, =HD_MOD_PWM_MODE
    ldrb  r1, [r1]
    ldr   r12, =HD_EEPROM_WRITE
    blx   r12
    pop   {r4, pc}

.align 2
hd_ext_freeze:
    .hword 405, 410, 416, 421, 427, 432, 438, 443, 449, 454
hd_ext_norm_ton:
    .hword 140, 143, 146, 149, 152, 155, 158, 161, 164, 167
hd_ext_t05:
    .hword 22000, 21700, 21400, 21100, 20800, 20500, 20200, 19900, 19600, 19300

.ltorg
"""


# ---------------------------------------------------------------------------
# 4. MSN III 400/600/800 Assembly Cave (placed at 0x18aa0, after 0x18a9c: bx lr)
# ---------------------------------------------------------------------------

MSN_CAVE_ADDR = 0x18AA0
MSN_CAVE_MAX = 0x192DC - MSN_CAVE_ADDR

MSN_ASM = r"""
.syntax unified
.thumb

.equ MSN_DRAW_GLYPH,   0x15fc0 + 1
.equ MSN_DRAW_ICON,    0x16856 + 1
.equ MSN_DRAW_MOD_LVL, 0x16ca8 + 1
.equ MSN_SET_PWM,      0x10daa + 1
.equ MSN_FIRE_FLASH,   0x12ee6 + 1
.equ MSN_DRAW_T05,     0x17188 + 1
.equ MSN_DELAY_MS,     0x10b4e + 1
.equ MSN_GLYPH_TBL,    0x1fffc2bc
.equ MSN_ICON_TBL,     0x1fffc20c
.equ MSN_PWR_IDX,      0x1fffc040
.equ MSN_T05_TBL,      0x00032448
.equ MSN_RX_BUF,       0x1fffca98
.equ MSN_MOD_ON,       0x1fffc024
.equ MSN_MOD_MODE,     0x1fffc025
.equ MSN_MOD_LVL,      0x1fffc04a
.equ MSN_MOD_FLAG1,    0x1fffc0d6   @ [0x1a2d4]
.equ MSN_MENU_OPEN,    0x1fffc047   @ [0x1a2d8]
.equ MSN_MOD_FLAG2,    0x1fffc048   @ [0x1a2e0]
.equ MSN_GATE1,        0x1fffc3ac   @ [0x1a2e8]
.equ MSN_GATE2,        0x1fffc0af   @ [0x1a2c0]
.equ MSN_MOD_PCT,      0x1fffc076   @ unused 1-byte BSS from disabled old proto
.equ MSN_STROBO_CNT,   0x1fffc045   @ unused 1-byte BSS from disabled old proto
.equ MSN_STROBO_HZ,    0x1fffc067   @ unused 1-byte BSS from disabled old proto
.equ MSN_LAST_RF_MOD,  0x1fffc077   @ unused 1-byte BSS
.equ MSN_LAST_RF_PCT,  0x1fffc078   @ unused 1-byte BSS
.equ MSN_STROBO_DRAWN, 0x1fffc079   @ unused 1-byte BSS
.equ MSN_STOP_MODE,    0x1fffc06a   @ unused 1-byte BSS (0=9 STOP, 1=10 STOP, 2=10 EXT)
.equ MSN_EXT_FIRE,     0x1fffc06b   @ unused 1-byte BSS (bit7=ext active, bits6:0=saved_pwr)
.equ MSN_ICON_CAVE,    0x0001a8c8
.equ MSN_PWM_TBL,      0x00025e86

.text
.global msn_glyph_lookup
.global msn_icon_lookup
.global msn_t05_hook
.global msn_t05_clear_hook
.global msn_rf_mod_dispatch
.global msn_set_mod_pwm_hook
.global msn_local_knob_hook
.global msn_draw_mod_level
.global msn_strobo_b0_hook
.global msn_strobo_fire_hook

.thumb_func
msn_glyph_lookup:
    ldr   r0, [sp, #0x2c]
    cmp   r0, #0x80
    bhs   1f
    ldr   r1, =MSN_GLYPH_TBL
    ldr.w r0, [r1, r0, lsl #2]
    bx    lr
1:
    subs  r0, r0, #0x80
    movs  r1, #36
    muls  r0, r1, r0
    adr   r1, custom_glyph_bitmaps
    adds  r0, r1, r0
    bx    lr

@ Called from 0x164c2 inside 0x1640a; sp+0x2c holds icon_id, returns bitmap ptr in r0.
.thumb_func
msn_icon_lookup:
    ldr   r0, [sp, #0x2c]
    cmp   r0, #0x2a
    beq   1f
    cmp   r0, #0x80
    beq   2f
    cmp   r0, #0x81
    beq   2f
    cmp   r0, #0x82
    blo   3f
    cmp   r0, #0x85
    bhi   3f
    subs  r0, r0, #0x82
    movw  r1, #390
    muls  r0, r1, r0
    ldr   r1, =MSN_ICON_CAVE
    adds  r0, r1, r0
    bx    lr
3:
    ldr   r1, =MSN_ICON_TBL
    ldr.w r0, [r1, r0, lsl #2]
    bx    lr
1:
    adr   r0, custom_glyph_bitmaps
    add.w r0, r0, #396
    bx    lr
2:
    ldr   r12, =MSN_CAVE2_ICON_LOOKUP
    bx    r12

@ Draws "STROBO" (yellow) at x=0x52.., y=0xae. Clobbers r0-r3, r12.
.thumb_func
.Lmsn_draw_strobo:
    push  {r4, r5, r6, lr}
    sub   sp, #8
    adr   r4, strobo_str
    movs  r5, #0x52
    movs  r6, #6
1:
    ldrb  r0, [r4], #1
    str   r0, [sp]
    mov   r0, r5
    movs  r1, #0xb6
    movw  r2, #0xffe0
    movs  r3, #0
    ldr   r12, =MSN_DRAW_GLYPH
    blx   r12
    adds  r5, r5, #12
    subs  r6, r6, #1
    bne   1b
    add   sp, #8
    pop   {r4, r5, r6, pc}

@ Blanks the 7 digit columns x = 0x9e + 11*n (n=0..6), y=0xae. Clobbers r0-r3, r12.
.thumb_func
.Lmsn_blank_digits:
    push  {r4, r5, lr}
    sub   sp, #8
    movs  r4, #0x9e
    movs  r5, #7
1:
    movs  r0, #0x11
    str   r0, [sp]
    mov   r0, r4
    movs  r1, #0xb6
    movw  r2, #0xff80
    movs  r3, #0
    ldr   r12, =MSN_DRAW_GLYPH
    blx   r12
    adds  r4, r4, #11
    subs  r5, r5, #1
    bne   1b
    add   sp, #8
    pop   {r4, r5, pc}

@ Called from 0x17210 inside t0.5 draw (0x17188). Draws the value itself and always returns 0
@ (so the original digit code is skipped).
.thumb_func
msn_t05_hook:
    push  {r4, r5, lr}
    ldr   r0, =MSN_STROBO_CNT
    ldrb  r0, [r0]
    cbz   r0, 1f
    bl    .Lmsn_blank_digits
    bl    .Lmsn_draw_strobo
    b     8f
1:
    ldr   r0, =MSN_PWR_IDX
    ldrsb r4, [r0]
    cmp   r4, #44
    bne   2f
    @ Draw "piotrek" at x = 0x9e.. step 11, y = 0xae
    sub   sp, #8
    adr   r4, piotrek_str
    movs  r5, #0x9e
3:
    ldrb  r0, [r4], #1
    cmp   r0, #0
    beq   4f
    str   r0, [sp]
    mov   r0, r5
    movs  r1, #0xb6
    movw  r2, #0xffff
    movs  r3, #0
    ldr   r12, =MSN_DRAW_GLYPH
    blx   r12
    adds  r5, r5, #11
    b     3b
4:
    add   sp, #8
    b     8f
2:
    bl    .Lmsn_blank_digits
    ldr   r0, =MSN_STOP_MODE
    ldrb  r0, [r0]
    cmp   r0, #0
    beq   5f
    cmp   r0, #2
    bne   6f
    cmp   r4, #10
    bhs   6f
    ldr   r1, =MSN_CAVE3_EXT_T05
    ldrh.w r0, [r1, r4, lsl #1]
    b     7f
6:
    subs  r4, r4, #10
    bpl   5f
    movs  r4, #0
5:
    cmp   r4, #80
    ble   9f
    movs  r4, #80
9:
    ldr   r1, =MSN_T05_TBL
    ldrh.w r0, [r1, r4, lsl #1]
7:
    ldr   r12, =MSN_CAVE2_T05_DIGITS
    blx   r12
8:
    movs  r0, #0
    pop   {r4, r5, pc}

@ Called from 0x175a6 (replacing bl 0x15fc0 for 0xca) when not in Freeze mode.
@ Stack has [sp]=0x11, r0=0xca, r1=0xae, r2=0xff80, r3=0.
.thumb_func
msn_t05_clear_hook:
    push  {lr}
    sub   sp, #8
    ldr   r12, [sp, #12]   @ original [sp] (0x11)
    str   r12, [sp]
    ldr   r12, =MSN_DRAW_GLYPH
    blx   r12
    movs  r0, #0x11
    str   r0, [sp]
    movs  r0, #0xd5
    movs  r1, #0xb6
    movw  r2, #0xff80
    movs  r3, #0
    ldr   r12, =MSN_DRAW_GLYPH
    blx   r12
    movs  r0, #0x11
    str   r0, [sp]
    movs  r0, #0xe0
    movs  r1, #0xb6
    movw  r2, #0xff80
    movs  r3, #0
    ldr   r12, =MSN_DRAW_GLYPH
    blx   r12
    add   sp, #8
    ldr   r0, =MSN_STROBO_CNT
    ldrb  r0, [r0]
    cbz   r0, 1f
    bl    .Lmsn_draw_strobo
1:
    pop   {pc}

@ Called from 0x1a05e with r0 = rx_buf[1] & 0x0c (0x00=OFF, 0x04/0x08=PROP, 0x0c=FREE).
@ Edge-triggered on (rx_buf[1]&0x0c, pct). Preserves r4 (=1 if changed, else unchanged).
.thumb_func
msn_rf_mod_dispatch:
    push  {r5, r6, lr}
    sub   sp, #8
    movs  r5, #0
    cmp   r0, #0x0c
    bne   1f
    ldr   r1, =MSN_RX_BUF
    ldrb  r5, [r1, #12]
    cmp   r5, #0
    beq   2f
    cmp   r5, #100
    bls   1f
2:
    movs  r5, #100
1:
    orr   r6, r0, #0x80
    ldr   r1, =MSN_LAST_RF_MOD
    ldrb  r2, [r1]
    cmp   r2, r6
    bne   3f
    ldr   r2, =MSN_LAST_RF_PCT
    ldrb  r2, [r2]
    cmp   r2, r5
    beq   9f
3:
    strb  r6, [r1]
    ldr   r1, =MSN_LAST_RF_PCT
    strb  r5, [r1]
    cmp   r0, #0x00
    beq   .Lmsn_off
    cmp   r0, #0x04
    beq   .Lmsn_prop
    cmp   r0, #0x08
    beq   .Lmsn_prop
    cmp   r0, #0x0c
    bne   9f

    @ --- FREE (0x0c): r5 = rx_buf[12] (1..100), r6 = mode 1 ---
    movs  r6, #1
    b     .Lmsn_apply_pct

.Lmsn_off:
    ldr   r0, =MSN_MOD_ON
    ldrb  r0, [r0]
    cmp   r0, #0
    beq.w 9f
    movs  r4, #1
    ldr   r0, =MSN_MOD_FLAG1
    strb  r4, [r0]
    movs  r0, #0
    ldr   r1, =MSN_MOD_ON
    strb  r0, [r1]
    str   r0, [sp]
    movw  r0, #0x10a
    movs  r1, #0xa8
    movw  r2, #0xffff
    movs  r3, #0
    ldr   r12, =MSN_DRAW_ICON
    blx   r12
    ldr   r0, =MSN_MENU_OPEN
    ldrb  r0, [r0]
    cbnz  r0, 8f
    movs  r0, #9
    str   r0, [sp]
    movw  r0, #0x11a
    movs  r1, #0xca
    movs  r2, #0
    movw  r3, #0xffff
    ldr   r12, =MSN_DRAW_ICON
    blx   r12
8:
    movw  r0, #0x9e34
    movs  r1, #0
    ldr   r12, =MSN_SET_PWM
    blx   r12
    b     9f

.Lmsn_apply_pct:
    ldr   r0, =MSN_MOD_ON
    ldrb  r0, [r0]
    cmp   r0, #1
    bne   3f
    ldr   r0, =MSN_MOD_MODE
    ldrb  r0, [r0]
    cmp   r0, r6
    bne   3f
    ldr   r0, =MSN_MOD_PCT
    ldrb  r0, [r0]
    cmp   r0, r5
    beq   9f
3:
    movs  r4, #1
    ldr   r0, =MSN_MOD_PCT
    strb  r5, [r0]
    ldr   r0, =MSN_MOD_FLAG1
    strb  r4, [r0]
    ldr   r0, =MSN_MOD_ON
    strb  r4, [r0]
    ldr   r0, =MSN_MOD_MODE
    strb  r6, [r0]
    movs  r0, #0
    ldr   r1, =MSN_MOD_FLAG2
    strb  r0, [r1]
    @ mod_level = (pct - 1) * 80 / 99
    subs  r0, r5, #1
    movs  r1, #80
    muls  r0, r1, r0
    movs  r1, #99
    udiv  r0, r0, r1
    ldr   r1, =MSN_MOD_LVL
    strb  r0, [r1]
    @ Draw modeling icon (0x10a, 0xa8, 0xffff, 0, 5)
    movs  r0, #5
    str   r0, [sp]
    movw  r0, #0x10a
    movs  r1, #0xa8
    movw  r2, #0xffff
    movs  r3, #0
    ldr   r12, =MSN_DRAW_ICON
    blx   r12
    @ If menu not open, draw percentage
    ldr   r0, =MSN_MENU_OPEN
    ldrb  r0, [r0]
    cbnz  r0, 4f
    ldr   r0, =MSN_MOD_LVL
    ldrb  r0, [r0]
    movs  r1, #0
    movw  r2, #0xffff
    ldr   r12, =MSN_DRAW_MOD_LVL
    blx   r12
4:
    ldr   r0, =MSN_GATE1
    ldrb  r0, [r0]
    tst   r0, #1
    bne   9f
    ldr   r0, =MSN_GATE2
    ldrb  r0, [r0]
    cmp   r0, #0
    bne   9f
    @ PWM from pct in r5
    mov   r2, r5
    ldr   r12, =MSN_CAVE2_CALC_PWM
    blx   r12
    b     9f

.Lmsn_prop:
    @ --- PROP (0x04): mode = 2 ---
    ldr   r0, =MSN_MOD_ON
    ldrb  r0, [r0]
    cmp   r0, #1
    bne   5f
    ldr   r0, =MSN_MOD_MODE
    ldrb  r0, [r0]
    cmp   r0, #2
    beq   9f
5:
    movs  r4, #1
    movs  r0, #0
    ldr   r1, =MSN_MOD_PCT
    strb  r0, [r1]
    ldr   r1, =MSN_MOD_FLAG2
    strb  r0, [r1]
    ldr   r0, =MSN_MOD_FLAG1
    strb  r4, [r0]
    ldr   r0, =MSN_MOD_ON
    strb  r4, [r0]
    movs  r0, #2
    ldr   r1, =MSN_MOD_MODE
    strb  r0, [r1]
    @ Draw modeling icon (0x10a, 0xa8, 0xffff, 0, 5)
    movs  r0, #5
    str   r0, [sp]
    movw  r0, #0x10a
    movs  r1, #0xa8
    movw  r2, #0xffff
    movs  r3, #0
    ldr   r12, =MSN_DRAW_ICON
    blx   r12
    @ If menu not open, draw PROP icon (0x11a, 0xca, 0, 0xffff, 8)
    ldr   r0, =MSN_MENU_OPEN
    ldrb  r0, [r0]
    cbnz  r0, 6f
    movs  r0, #8
    str   r0, [sp]
    movw  r0, #0x11a
    movs  r1, #0xca
    movs  r2, #0
    movw  r3, #0xffff
    ldr   r12, =MSN_DRAW_ICON
    blx   r12
6:
    ldr   r0, =MSN_GATE1
    ldrb  r0, [r0]
    tst   r0, #1
    bne   9f
    ldr   r0, =MSN_GATE2
    ldrb  r0, [r0]
    cmp   r0, #0
    bne   9f
    ldr   r0, =MSN_PWR_IDX
    ldrsb r0, [r0]
    ldr   r1, =MSN_STOP_MODE
    ldrb  r1, [r1]
    cbz   r1, 7f
    subs  r0, r0, #10
    bpl   7f
    movs  r0, #0
7:
    cmp   r0, #80
    ble   8f
    movs  r0, #80
8:
    ldr   r2, =MSN_PWM_TBL
    ldrh.w r1, [r2, r0, lsl #1]
    movw  r0, #0x9e34
    ldr   r12, =MSN_SET_PWM
    blx   r12
9:
    add   sp, #8
    pop   {r5, r6, pc}

@ Called from 0x23d68, 0x240d8, 0x24d66 (replacing bl 0x10daa); r0=0x9e34, r1=default_duty.
@ True 1%..100% PWM (period=40500): duty = pct * 405.
.thumb_func
msn_set_mod_pwm_hook:
    ldr   r2, =MSN_MOD_PCT
    ldrb  r2, [r2]
    cmp   r2, #1
    blo   1f
    cmp   r2, #100
    bls   2f
1:
    ldr   r2, =MSN_MOD_LVL
    ldrb  r2, [r2]
    movs  r3, #99
    muls  r2, r3, r2
    movs  r3, #80
    udiv  r2, r2, r3
    adds  r2, r2, #1
2:
    ldr   r12, =MSN_CAVE2_CALC_PWM
    bx    r12

@ Called from 0x240c6 (replacing bl 0x16ca8) when local knob adjusts mod_level.
.thumb_func
msn_local_knob_hook:
    movs  r3, #0
    ldr   r12, =MSN_MOD_PCT
    strb  r3, [r12]
    ldr   r12, =MSN_DRAW_MOD_LVL
    bx    r12

@ Called from 0x19d5a (replacing ldr r0,[pc,#0x10c]; ldrb r0,[r0,#1]).
@ Parses 0xB0 STROBO global state (rx_buf[7]&0x80, rx_buf[4]=N, rx_buf[5]=Hz); on state change
@ redraws the t0.5 line (0x17650), whose hooks draw the STROBO badge. Returns r0 = rx_buf[1].
.thumb_func
msn_strobo_b0_hook:
    push  {r4, lr}
    ldr   r2, =MSN_RX_BUF
    ldrb  r0, [r2, #7]
    tst   r0, #0x80
    beq   1f
    ldrb  r0, [r2, #4]
    cmp   r0, #1
    bhs   2f
    movs  r0, #1
2:
    cmp   r0, #100
    bls   3f
    movs  r0, #100
3:
    ldr   r1, =MSN_STROBO_CNT
    strb  r0, [r1]
    ldrb  r0, [r2, #5]
    cmp   r0, #1
    bhs   4f
    movs  r0, #1
4:
    cmp   r0, #100
    bls   5f
    movs  r0, #100
5:
    ldr   r1, =MSN_STROBO_HZ
    strb  r0, [r1]
    movs  r4, #1
    b     6f
1:
    movs  r4, #0
    ldr   r1, =MSN_STROBO_CNT
    strb  r4, [r1]
6:
    ldr   r1, =MSN_STROBO_DRAWN
    ldrb  r0, [r1]
    cmp   r0, r4
    beq   7f
    strb  r4, [r1]
    ldr   r0, =MSN_MENU_OPEN
    ldrb  r0, [r0]
    cbnz  r0, 7f
    ldr   r12, =MSN_DRAW_T05
    blx   r12
7:
    ldr   r2, =MSN_RX_BUF
    ldrb  r0, [r2, #1]
    pop   {r4, pc}

@ Called from 0x19d0a (replacing bl 0x12ee6) on trigger packet.
.thumb_func
msn_strobo_fire_hook:
    ldr   r0, =MSN_STROBO_CNT
    ldrb  r0, [r0]
    cmp   r0, #1
    bhi   1f
    ldr   r12, =MSN_FIRE_FLASH
    bx    r12
1:
    push  {r4, r5, lr}
    mov   r4, r0
    ldr   r0, =MSN_STROBO_HZ
    ldrb  r1, [r0]
    cmp   r1, #1
    bhs   2f
    movs  r1, #1
2:
    movw  r0, #1000
    udiv  r5, r0, r1
    cmp   r5, #10
    bhs   3f
    movs  r5, #10
3:
    ldr   r12, =MSN_FIRE_FLASH
    blx   r12
    subs  r4, r4, #1
    beq   4f
    mov   r0, r5
    ldr   r12, =MSN_DELAY_MS
    blx   r12
    b     3b
4:
    pop   {r4, r5, pc}

@ Jumped to from 0x16ca8: msn_draw_mod_level(r0=level_0_80, r1=fg, r2=bg)
.thumb_func
msn_draw_mod_level:
    push  {r4, r5, r6, r7, r8, lr}
    mov   r5, r1           @ fg
    mov   r6, r2           @ bg
    ldr   r3, =MSN_MOD_PCT
    ldrb  r4, [r3]
    cmp   r4, #1
    blo   1f
    cmp   r4, #100
    bls   2f
1:
    @ Fallback from 0..80 -> 1 + (level * 99) / 80
    movs  r3, #99
    muls  r0, r3, r0
    movs  r3, #80
    udiv  r4, r0, r3
    adds  r4, r4, #1
2:
    sub   sp, #8
    cmp   r4, #100
    blo   3f
    movs  r7, #1
    movs  r8, #0
    movs  r4, #0
    b     4f
3:
    cmp   r4, #10
    blo   3f
    movs  r3, #10
    udiv  r7, r4, r3
    mls   r8, r3, r7, r4
    movs  r4, #0x85
    b     4f
3:
    movs  r7, #0x11
    mov   r8, r4
    movs  r4, #0x85
4:
    @ Slot 0: x = 0x11a, y = 0xda
    str   r7, [sp]
    movw  r0, #0x11a
    movs  r1, #0xda
    mov   r2, r5
    mov   r3, r6
    ldr   r12, =MSN_DRAW_GLYPH
    blx   r12
    @ Slot 1: x = 0x126, y = 0xda
    str   r8, [sp]
    movw  r0, #0x126
    movs  r1, #0xda
    mov   r2, r5
    mov   r3, r6
    ldr   r12, =MSN_DRAW_GLYPH
    blx   r12
    @ Slot 2: x = 0x132, y = 0xda
    str   r4, [sp]
    movw  r0, #0x132
    movs  r1, #0xda
    mov   r2, r5
    mov   r3, r6
    ldr   r12, =MSN_DRAW_GLYPH
    blx   r12
    add   sp, #8
    pop   {r4, r5, r6, r7, r8, pc}

.align 2
piotrek_str:
    .byte 0x80, 0x81, 0x82, 0x16, 0x83, 0x19, 0x84, 0x00
strobo_str:
    .byte 0x86, 0x87, 0x88, 0x89, 0x8a, 0x89

.ltorg
.align 2
custom_glyph_bitmaps:
"""


MSN_CAVE2_ADDR = 0x1A324
MSN_CAVE2_MAX = 0x1A8C4 - MSN_CAVE2_ADDR

MSN_ASM2 = r"""
.syntax unified
.thumb

.equ MSN_DRAW_BTN_ICON, 0x1640a + 1
.equ MSN_SET_PWM,       0x10daa + 1
.equ MSN_MOD_ON,        0x1fffc024
.equ MSN_MOD_MODE,      0x1fffc025
.equ MSN_MOD_LVL,       0x1fffc04a
.equ MSN_MOD_PCT,       0x1fffc076
.equ MSN_MOD_PWM_MODE,  0x1fffc069   @ unused 1-byte BSS (0=PWM 0%, 1=PWM ORG)
.equ MSN_STOP_MODE,     0x1fffc06a   @ unused 1-byte BSS
.equ MSN_CH_VAR,        0x1fffc037
.equ MSN_PWR_IDX,       0x1fffc040
.equ MSN_DRAW_SMALL,    0x16856 + 1
.equ MSN_DRAW_BIG_DIG,  0x169be + 1
.equ MSN_DRAW_CH,       0x17766 + 1
.equ MSN_RF_READ,       0x149ee + 1
.equ MSN_RF_WRITE,      0x14a10 + 1
.equ MSN_DELAY_MS,      0x10b4e + 1
.equ MSN_CH_TBL,        0x00026356
.equ MSN_RX_BUF,        0x1fffca98
.equ MSN_STROBO_CNT,    0x1fffc045
.equ MSN_TEMP_PWR,      0x1fffc044
.equ MSN_DRAW_GLYPH,    0x15fc0 + 1

.text
.global msn_pwm_icon_lookup
.global msn_calc_mod_pwm
.global msn_draw_pwm_mode_btn
.global msn_btn4_page2_hook
.global msn_ch_scan
.global msn_draw_big_pwr_hook
.global msn_rf_pwr_decode
.global msn_draw_chscan_btn
.global msn_t05_digits

.thumb_func
msn_pwm_icon_lookup:
    adr   r1, msn_pwm_icons
    cmp   r0, #0x80
    beq   1f
    add.w r1, r1, #390
1:
    mov   r0, r1
    bx    lr

@ Input: r2 = pct (1..100). Computes duty for PWM 0% or PWM ORG, sets r0=0x9e34, tail-calls MSN_SET_PWM.
.thumb_func
msn_calc_mod_pwm:
.Lmsn_calc_mod_pwm:
    ldr   r3, =MSN_MOD_PWM_MODE
    ldrb  r3, [r3]
    cbnz  r3, 1f
    movw  r3, #405
    mul   r1, r2, r3
    b     2f
1:
    @ PWM ORG: duty = 15300 + ((pct - 1) * 25200) / 99
    subs  r2, r2, #1
    movw  r3, #25200
    mul   r2, r2, r3
    movs  r3, #99
    udiv  r2, r2, r3
    movw  r3, #15300
    adds  r1, r3, r2
2:
    movw  r0, #0x9e34
    ldr   r12, =MSN_SET_PWM
    bx    r12

@ Called from 0x17000 in Menu Page 2 draw (replacing bl 0x1640a).
.thumb_func
msn_draw_pwm_mode_btn:
    ldr   r12, =MSN_MOD_PWM_MODE
    ldrb  r12, [r12]
    cmp   r12, #0
    ite   eq
    moveq r12, #0x80
    movne r12, #0x81
    str   r12, [sp]
    ldr   r12, =MSN_DRAW_BTN_ICON
    bx    r12

@ Called from 0x23afa when Button 4 pressed on Menu Page 2.
.thumb_func
msn_btn4_page2_hook:
    push  {lr}
    sub   sp, #8
    ldr   r1, =MSN_MOD_PWM_MODE
    ldrb  r0, [r1]
    eor   r0, r0, #1
    strb  r0, [r1]
    cmp   r0, #0
    ite   eq
    moveq r0, #0x80
    movne r0, #0x81
    str   r0, [sp]
    movs  r0, #0xf0
    movs  r1, #0xc8
    movs  r2, #0
    movw  r3, #0xffff
    ldr   r12, =MSN_DRAW_BTN_ICON
    blx   r12
    add   sp, #8
    ldr   r0, =MSN_MOD_ON
    ldrb  r0, [r0]
    cmp   r0, #1
    bne   9f
    ldr   r0, =MSN_MOD_MODE
    ldrb  r0, [r0]
    cmp   r0, #1
    bne   9f
    ldr   r3, =MSN_MOD_PCT
    ldrb  r2, [r3]
    cmp   r2, #1
    blo   1f
    cmp   r2, #100
    bls   2f
1:
    ldr   r2, =MSN_MOD_LVL
    ldrb  r2, [r2]
    movs  r3, #99
    muls  r2, r3, r2
    movs  r3, #80
    udiv  r2, r2, r3
    adds  r2, r2, #1
2:
    bl    .Lmsn_calc_mod_pwm
9:
    ldr   r12, =MSN_CAVE4_EE_SAVE_CFG
    blx   r12
    pop   {pc}

@ Called from 0x235fa when Button 3 pressed on Menu Page 3 (CH SCAN).
.thumb_func
msn_ch_scan:
    push  {r4, r5, r6, r7, r8, r9, lr}
    ldr   r0, =MSN_CH_VAR
    ldrb  r4, [r0]
    and   r4, r4, #31
    mov   r5, r4
    movs  r6, #255
    movs  r7, #0
1:
    adds  r0, r4, r7
    and   r8, r0, #31
    ldr   r1, =MSN_CH_TBL
    ldrb  r1, [r1, r8]
    movs  r0, #0x25
    ldr   r12, =MSN_RF_WRITE
    blx   r12
    movs  r9, #0
    movs  r0, #8
    push  {r0}
2:
    movs  r0, #1
    ldr   r12, =MSN_DELAY_MS
    blx   r12
    movs  r0, #0x09
    ldr   r12, =MSN_RF_READ
    blx   r12
    and   r0, r0, #1
    add   r9, r9, r0
    ldr   r0, [sp]
    subs  r0, r0, #1
    str   r0, [sp]
    bne   2b
    add   sp, #4
    cmp   r9, r6
    bhs   3f
    mov   r6, r9
    mov   r5, r8
    cmp   r6, #0
    beq   4f
3:
    adds  r7, r7, #1
    cmp   r7, #32
    blo   1b
4:
    ldr   r0, =MSN_CH_VAR
    strb  r5, [r0]
    ldr   r1, =MSN_CH_TBL
    ldrb  r1, [r1, r5]
    movs  r0, #0x25
    ldr   r12, =MSN_RF_WRITE
    blx   r12
    mov   r0, r5
    movw  r1, #0xffff
    movs  r2, #0
    ldr   r12, =MSN_DRAW_CH
    blx   r12
    pop   {r4, r5, r6, r7, r8, r9, pc}

@ Replaces 0x17620..0x1762c; r4 = pwr_idx (0..90), r6 = fg.
.thumb_func
msn_draw_big_pwr_hook:
    push  {r5, r7, lr}
    sub   sp, #8
    cmp   r4, #90
    bne   1f
    movs  r0, #0x00
    str   r0, [sp]
    movs  r0, #0x7e
    movs  r1, #0x88
    mov   r2, r6
    movs  r3, #0
    ldr   r12, =MSN_DRAW_SMALL
    blx   r12
    movs  r5, #1
    movs  r7, #0
    b     2f
1:
    movs  r0, #0x07
    str   r0, [sp]
    movs  r0, #0x7e
    movs  r1, #0x88
    mov   r2, r6
    movs  r3, #0
    ldr   r12, =MSN_DRAW_SMALL
    blx   r12
    adds  r0, r4, #10
    movs  r1, #10
    sdiv  r5, r0, r1
    mls   r7, r1, r5, r0
2:
    str   r5, [sp]
    movs  r0, #0x38
    movs  r1, #0x3c
    mov   r2, r6
    movs  r3, #0
    ldr   r12, =MSN_DRAW_BIG_DIG
    blx   r12
    str   r7, [sp]
    movs  r0, #0xa8
    movs  r1, #0x3c
    mov   r2, r6
    movs  r3, #0
    ldr   r12, =MSN_DRAW_BIG_DIG
    blx   r12
    add   sp, #8
    pop   {r5, r7, pc}

.thumb_func
msn_draw_chscan_btn:
    movs  r12, #0x85
    str   r12, [sp]
    ldr   r12, =MSN_DRAW_BTN_ICON
    bx    r12

@ Called from 0x1a184 (replaces 8 bytes; followed by b.w 0x1a1ae). Decodes TR-Q7III power byte:
@   9 STOP : rx[4] = 10..90 (1.0..9.0)  -> idx = rx[4]-10 (0..80)
@   10 STOP/10 EXT : rx[4] = 0..90 (1.0..10.0) -> idx = rx[4] (0..90)
@ STROBO group-mode packets use rx[9] directly as idx. Result stored in temp power (0x1fffc044).
.thumb_func
msn_rf_pwr_decode:
    ldr   r1, =MSN_RX_BUF
    ldr   r2, =MSN_STOP_MODE
    ldrb  r2, [r2]
    ldr   r3, =MSN_STROBO_CNT
    ldrb  r3, [r3]
    cbz   r3, 1f
    ldrb  r0, [r1, #1]
    and   r0, r0, #3
    cmp   r0, #3
    bne   1f
    ldrb  r0, [r1, #9]
    b     3f
1:
    ldrb  r0, [r1, #4]
    cmp   r2, #0
    bne   2f
    cmp   r0, #10
    blo   9f
    cmp   r0, #100
    bhi   9f
    subs  r0, r0, #10
    b     3f
2:
    cmp   r0, #100
    bhi   9f
3:
    cmp   r2, #0
    ite   eq
    moveq r3, #80
    movne r3, #90
    cmp   r0, r3
    bls   4f
    mov   r0, r3
4:
    ldr   r3, =MSN_TEMP_PWR
    strb  r0, [r3]
9:
    bx    lr

@ r0 = t05 value (up to 99999). Draws digits at x = 0x9e, step 11, y = 0xae, white on black.
.thumb_func
msn_t05_digits:
    push  {r4, r5, r6, r7, lr}
    sub   sp, #12
    mov   r4, r0
    movw  r5, #10000
    movs  r6, #0x9e
    movs  r7, #0
1:
    udiv  r0, r4, r5
    mls   r4, r0, r5, r4
    cbnz  r0, 2f
    cbnz  r7, 2f
    cmp   r5, #1
    bne   3f
2:
    movs  r7, #1
    str   r0, [sp]
    mov   r0, r6
    movs  r1, #0xb6
    movw  r2, #0xffff
    movs  r3, #0
    ldr   r12, =MSN_DRAW_GLYPH
    blx   r12
    adds  r6, r6, #11
3:
    movs  r0, #10
    udiv  r5, r5, r0
    cmp   r5, #0
    bne   1b
    add   sp, #12
    pop   {r4, r5, r6, r7, pc}

.ltorg
.align 2
msn_pwm_icons:
"""


MSN_ICON_CAVE_ADDR = 0x1A8C8
MSN_CAVE3_ADDR = 0x1AEE0
MSN_CAVE3_MAX = 0x1B0C0 - MSN_CAVE3_ADDR

MSN_ASM3_TEMPLATE = r"""
.syntax unified
.thumb

.equ MSN_DRAW_BTN_ICON, 0x1640a + 1
.equ MSN_PWR_IDX,       0x1fffc040
.equ MSN_STOP_MODE,     0x1fffc06a
.equ MSN_EXT_FIRE,      0x1fffc06b
.equ MSN_ORIG_FRZ_TBL,  0x000260f0
.equ MSN_ORIG_TON_TBL,  0x0002604c
.equ MSN_ORIG_CNT_TBL,  0x00025faa
.equ MSN_ORIG_PWM_TBL,  0x00025e86
.equ MSN_GROUP,         0x1fffc036
.equ MSN_DRAW_BIG_PWR,  0x175ac + 1

.text
.global msn_ext_t05
.global msn_draw_stop_mode_btn
.global msn_clamp_pwr_r0
.global msn_clamp_pwr_knob
.global msn_prop_idx_hook
.global msn_fire_enter
.global msn_fire_exit
.global msn_ext_freeze_load
.global msn_ext_norm_ton_load
.global msn_ext_norm_cnt_load

.thumb_func
msn_draw_stop_mode_btn:
    ldr   r12, =MSN_STOP_MODE
    ldrb  r12, [r12]
    cmp   r12, #2
    bls   1f
    movs  r12, #0
1:
    adds  r12, r12, #0x82
    str   r12, [sp]
    ldr   r12, =MSN_DRAW_BTN_ICON
    bx    r12

@ Replaces cmp r0, #0x50; ble +2; movs r0, #0x50 at 0x1a1a6 & 0x2409e.
.thumb_func
msn_clamp_pwr_r0:
    ldr   r2, =MSN_STOP_MODE
    ldrb  r2, [r2]
    cmp   r2, #0
    ite   eq
    moveq r2, #80
    movne r2, #90
    cmp   r0, r2
    ble   1f
    mov   r0, r2
1:
    bx    lr

@ Replaces cmp r0, #0x50; bge 0x2409a at 0x24078.
.thumb_func
msn_clamp_pwr_knob:
    ldr   r2, =MSN_STOP_MODE
    ldrb  r2, [r2]
    cmp   r2, #0
    ite   eq
    moveq r2, #80
    movne r2, #90
    cmp   r0, r2
    bx    lr

@ Replaces ldr r2, [0x25e86]; ldrh r1, [r2, r0, lsl #1] at 0x2375e.
.thumb_func
msn_prop_idx_hook:
    ldr   r2, =MSN_STOP_MODE
    ldrb  r2, [r2]
    cbz   r2, 1f
    subs  r0, r0, #10
    bpl   1f
    movs  r0, #0
1:
    cmp   r0, #80
    ble   2f
    movs  r0, #80
2:
    ldr   r2, =MSN_ORIG_PWM_TBL
    ldrh.w r1, [r2, r0, lsl #1]
    bx    lr

@ Jumped to from 0x12ee6 (fire_flash entry).
.thumb_func
msn_fire_enter:
    push  {r3, r4, r5, lr}
    ldr   r1, =MSN_STOP_MODE
    ldrb  r1, [r1]
    cbz   r1, 9f
    ldr   r2, =MSN_PWR_IDX
    ldrb  r0, [r2]
    and   r0, r0, #0x7f
    cmp   r1, #2
    bne   1f
    cmp   r0, #10
    bhs   1f
    orr   r3, r0, #0x80
    ldr   r1, =MSN_EXT_FIRE
    strb  r3, [r1]
    b     9f
1:
    ldr   r1, =MSN_EXT_FIRE
    strb  r0, [r1]
    subs  r0, r0, #10
    bpl   2f
    movs  r0, #0
2:
    cmp   r0, #80
    bls   3f
    movs  r0, #80
3:
    strb  r0, [r2]
9:
    ldr   r0, =0x1fffc053
    ldr   r12, =0x12eeb
    bx    r12

@ Jumped to from 0x13ac8 (fire_flash exit).
.thumb_func
msn_fire_exit:
    ldr   r1, =0x1fffc080
    strb  r0, [r1]
    ldr   r1, =MSN_EXT_FIRE
    ldrb  r2, [r1]
    cbz   r2, 1f
    and   r2, r2, #0x7f
    ldr   r3, =MSN_PWR_IDX
    strb  r2, [r3]
    movs  r2, #0
    strb  r2, [r1]
1:
    pop   {r3, r4, r5, pc}

@ Replaces ldr r2, [0x260f0]; ldr r0, [r2, r1, lsl #2] at 0x13402.
.thumb_func
msn_ext_freeze_load:
    ldr   r2, =MSN_EXT_FIRE
    ldrb  r2, [r2]
    tst   r2, #0x80
    beq   1f
    adr   r2, msn_ext_freeze
    ldr.w r0, [r2, r1, lsl #2]
    bx    lr
1:
    ldr   r2, =MSN_ORIG_FRZ_TBL
    ldr.w r0, [r2, r1, lsl #2]
    bx    lr

@ Replaces ldr r2, [0x2604c]; ldrh r0/r1, [r2, r1, lsl #1] at 0x1354e & 0x13568.
.thumb_func
msn_ext_norm_ton_load:
    ldr   r2, =MSN_EXT_FIRE
    ldrb  r2, [r2]
    tst   r2, #0x80
    beq   1f
    adr   r2, msn_ext_norm_ton
    ldrh.w r0, [r2, r1, lsl #1]
    mov   r1, r0
    bx    lr
1:
    ldr   r2, =MSN_ORIG_TON_TBL
    ldrh.w r0, [r2, r1, lsl #1]
    mov   r1, r0
    bx    lr

@ Replaces ldr r1, [0x25faa]; ldrh r0, [r1, r0, lsl #1] at 0x13584.
.thumb_func
msn_ext_norm_cnt_load:
    ldr   r1, =MSN_EXT_FIRE
    ldrb  r1, [r1]
    tst   r1, #0x80
    beq   1f
    movs  r0, #2
    bx    lr
1:
    ldr   r1, =MSN_ORIG_CNT_TBL
    ldrh.w r0, [r1, r0, lsl #1]
    bx    lr

.align 2
msn_ext_freeze:
    .word {EXT_FRZ}
msn_ext_norm_ton:
    .hword {EXT_TON}
msn_ext_t05:
    .hword 22000, 21700, 21400, 21100, 20800, 20500, 20200, 19900, 19600, 19300

.ltorg
"""


# ---------------------------------------------------------------------------


MSN_CAVE4_ADDR = 0x1B0C4
MSN_CAVE4_MAX = 0x1B4CC - MSN_CAVE4_ADDR

MSN_ASM4 = r"""
.syntax unified
.thumb

.equ MSN_DRAW_BTN_ICON, 0x1640a + 1
.equ MSN_DRAW_BIG_PWR,  0x175ac + 1
.equ MSN_PWR_IDX,       0x1fffc040
.equ MSN_GROUP,         0x1fffc036
.equ MSN_STOP_MODE,     0x1fffc06a
.equ MSN_MOD_PWM_MODE,  0x1fffc069
.equ MSN_EEPROM_READ,   0x148ce + 1
.equ MSN_EEPROM_WRITE,  0x14940 + 1
.equ MSN_LOAD_SETTINGS, 0x1192a + 1

.text
.global msn_ee_load_hook
.global msn_ee_save_cfg
.global msn_btn3_page2_hook

@ Called from 0x11b0a (replacing bl 0x1192a). Loads original settings, then custom cfg from EEPROM 0x80..0x82.
.thumb_func
msn_ee_load_hook:
    push  {r4, lr}
    ldr   r12, =MSN_LOAD_SETTINGS
    blx   r12
    movs  r0, #0x80
    ldr   r12, =MSN_EEPROM_READ
    blx   r12
    cmp   r0, #0x5a
    bne   1f
    movs  r0, #0x81
    ldr   r12, =MSN_EEPROM_READ
    blx   r12
    cmp   r0, #2
    bls   2f
    movs  r0, #0
2:
    ldr   r1, =MSN_STOP_MODE
    strb  r0, [r1]
    movs  r0, #0x82
    ldr   r12, =MSN_EEPROM_READ
    blx   r12
    and   r0, r0, #1
    ldr   r1, =MSN_MOD_PWM_MODE
    strb  r0, [r1]
1:
    pop   {r4, pc}

@ Persists STOP_MODE and MOD_PWM_MODE to EEPROM 0x80..0x82 (magic 0x5A).
.thumb_func
msn_ee_save_cfg:
.Lmsn_ee_save_cfg:
    push  {r4, lr}
    movs  r0, #0x80
    movs  r1, #0x5a
    ldr   r12, =MSN_EEPROM_WRITE
    blx   r12
    movs  r0, #0x81
    ldr   r1, =MSN_STOP_MODE
    ldrb  r1, [r1]
    ldr   r12, =MSN_EEPROM_WRITE
    blx   r12
    movs  r0, #0x82
    ldr   r1, =MSN_MOD_PWM_MODE
    ldrb  r1, [r1]
    ldr   r12, =MSN_EEPROM_WRITE
    blx   r12
    pop   {r4, pc}

@ Called from 0x2363c when Button 3 pressed on Menu Page 2.
.thumb_func
msn_btn3_page2_hook:
    push  {lr}
    sub   sp, #8
    ldr   r1, =MSN_STOP_MODE
    ldrb  r0, [r1]
    adds  r0, r0, #1
    cmp   r0, #3
    blo   1f
    movs  r0, #0
1:
    strb  r0, [r1]
    cmp   r0, #0
    bne   2f
    ldr   r2, =MSN_PWR_IDX
    movs  r1, #5
7:
    ldrsb r3, [r2]
    cmp   r3, #80
    ble   8f
    movs  r3, #80
    strb  r3, [r2]
8:
    adds  r2, r2, #1
    subs  r1, r1, #1
    bne   7b
2:
    adds  r0, r0, #0x82
    str   r0, [sp]
    movs  r0, #0xa1
    movs  r1, #0xc8
    movs  r2, #0
    movw  r3, #0xffff
    ldr   r12, =MSN_DRAW_BTN_ICON
    blx   r12
    add   sp, #8
    ldr   r0, =MSN_GROUP
    ldrb  r0, [r0]
    ldr   r1, =MSN_PWR_IDX
    ldrb  r1, [r1, r0]
    movw  r2, #0xffff
    ldr   r12, =MSN_DRAW_BIG_PWR
    blx   r12
    bl    .Lmsn_ee_save_cfg
    pop   {pc}

.ltorg
"""

# 5. Build, verify, and emit patched binaries
# ---------------------------------------------------------------------------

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


def apply_patch(data: bytearray, addr: int, expected: bytes | None, repl: bytes, label: str):
    off = addr - 0x10000
    if expected is not None:
        actual = bytes(data[off : off + len(expected)])
        assert actual == expected, f"{label} @ 0x{addr:x}: expected {expected.hex()}, got {actual.hex()}"
    assert len(repl) == (len(expected) if expected is not None else len(repl))
    data[off : off + len(repl)] = repl


def build_hd601(glyph_blob: bytes, jinbei_icon: bytes, pwm0_icon: bytes, pwmorg_icon: bytes, extra_icons: bytes):
    cave2_code, syms2 = assemble_thumb(HD_ASM2, HD_CAVE2_ADDR)
    assert len(cave2_code) <= HD_CAVE2_MAX, f"HD-601 cave2 overflow: {len(cave2_code)} > {HD_CAVE2_MAX}"
    print(f"HD-601 cave2 size: {len(cave2_code)} / {HD_CAVE2_MAX} bytes")
    assert len(extra_icons) <= HD_ICON_CAVE_MAX, f"HD-601 icon cave overflow: {len(extra_icons)} > {HD_ICON_CAVE_MAX}"

    hd_asm_with_syms2 = (
        f".equ HD_CAVE2_EXT_T05, 0x{syms2['hd_ext_t05']:x}\n"
        f".equ HD_CAVE2_T05_DIGITS, 0x{syms2['hd_t05_digits'] + 1:x}\n"
        f".equ HD_CAVE2_EE_SAVE_CFG, 0x{syms2['hd_ee_save_cfg'] + 1:x}\n"
        + HD_ASM
    )
    cave_code, syms = assemble_thumb(hd_asm_with_syms2, HD_CAVE_ADDR)
    cave_payload = cave_code + glyph_blob + jinbei_icon + pwm0_icon + pwmorg_icon
    assert len(cave_payload) <= HD_CAVE_MAX, f"HD-601 cave overflow: {len(cave_payload)} > {HD_CAVE_MAX}"
    print(f"HD-601 cave size: {len(cave_payload)} / {HD_CAVE_MAX} bytes")

    src = os.path.join(SRC_DIR, "HD-601-V.40-20200103.bin")
    dst = os.path.join(OUT_DIR, "HD-601-V.40-20200103_custom.bin")
    orig = open(src, "rb").read()
    buf = bytearray(orig)

    # 1. Previous modeling lamp ON/OFF fix in TTL-ALL
    apply_patch(buf, 0x1C868, b"\x2c\xd1", b"\x00\xbf", "HD-601 ON/OFF gate1")
    apply_patch(buf, 0x1C8A4, b"\x60\xb9", b"\x00\xbf", "HD-601 ON/OFF gate2")

    # 2. Disable old protocol handler and install cave
    apply_patch(buf, 0x19A4E, b"\x10\xb5", b"\x70\x47", "HD-601 disable old proto")
    buf[HD_CAVE_ADDR - 0x10000 : HD_CAVE_ADDR - 0x10000 + len(cave_payload)] = cave_payload

    # 3. Custom glyph lookup hook @ 0x164d2 (8 bytes) & JINBEI icon hook @ 0x1691c (8 bytes)
    hook_glyph = encode_bl(0x164D2, syms["hd_glyph_lookup"]) + b"\x00\xbf\x00\xbf"
    apply_patch(buf, 0x164D2, b"\xfe\x49\x0b\x98\x51\xf8\x20\x00", hook_glyph, "HD-601 glyph hook")
    hook_icon = encode_bl(0x1691C, syms["hd_icon_lookup"]) + b"\x00\xbf\x00\xbf"
    apply_patch(buf, 0x1691C, b"\xfe\x49\x0b\x98\x51\xf8\x20\x00", hook_icon, "HD-601 icon hook")

    # 4. t0.5 Easter egg hook @ 0x176d8 (12 bytes) + clear hook @ 0x17a56 (4 bytes)
    hook_t05 = encode_bl(0x176D8, syms["hd_t05_hook"]) + b"\x00\x28" + encode_beq_w(0x176DE, 0x17A5A) + b"\x00\xbf"
    apply_patch(buf, 0x176D8, b"\xc9\x48\x90\xf9\x00\x00\xc9\x49\x31\xf8\x10\x00", hook_t05, "HD-601 t05 hook")
    apply_patch(buf, 0x17A56, b"\xfe\xf7\xd4\xfc", encode_bl(0x17A56, syms["hd_t05_clear_hook"]), "HD-601 t05 clear")

    # 5. Modeling lamp RF mode dispatch (edge-triggered) @ 0x1c8de..0x1c964
    rf_disp = encode_bl(0x1C8DE, syms["hd_rf_mod_dispatch"]) + encode_b_w(0x1C8E2, 0x1C964)
    apply_patch(buf, 0x1C8DE, orig[0xC8DE:0xC8E6], rf_disp, "HD-601 RF mod dispatch")

    # 6. Modeling lamp PWM hooks @ 0x186d0, 0x18734, 0x23d6a & local knob hook @ 0x23d50
    apply_patch(buf, 0x186D0, b"\xfa\xf7\x9e\xff", encode_bl(0x186D0, syms["hd_set_mod_pwm_hook"]), "HD-601 PWM hook FREE")
    apply_patch(buf, 0x18734, b"\xfa\xf7\x6c\xff", encode_bl(0x18734, syms["hd_set_mod_pwm_hook"]), "HD-601 PWM hook FULL")
    apply_patch(buf, 0x23D6A, b"\xef\xf7\x51\xfc", encode_bl(0x23D6A, syms["hd_set_mod_pwm_hook"]), "HD-601 PWM hook knob")
    apply_patch(buf, 0x23D50, b"\xf3\xf7\xa4\xf9", encode_bl(0x23D50, syms["hd_local_knob_hook"]), "HD-601 knob hook")

    # 7. Modeling lamp LCD display hook @ 0x1709c (4 bytes)
    apply_patch(buf, 0x1709C, b"\x78\xb5\x04\x46", encode_b_w(0x1709C, syms["hd_draw_mod_level"]), "HD-601 mod display")

    # 8. Bump firmware version display V4.0 -> V4.2
    apply_patch(buf, 0x18176, b"\x28\x20", b"\x2a\x20", "HD-601 version V4.0->V4.2")

    # 9. Restrict wireless modes to OFF (0) and TTL-ALL/JINBEI (1)
    apply_patch(buf, 0x23672, b"\x07\x28", b"\x01\x28", "HD-601 wireless mode OFF/JINBEI only")

    # 10. TR-Q7III STROBO (Multi-flash) support
    apply_patch(buf, 0x1C582, b"\x3e\x48\x40\x78", encode_bl(0x1C582, syms["hd_strobo_b0_hook"]), "HD-601 STROBO B0 hook")
    apply_patch(buf, 0x1C7A2, b"\x02\x28\x30\xd1", b"\x03\x28\x30\xd8", "HD-601 STROBO grp mode 3")
    apply_patch(buf, 0x1C526, b"\xf6\xf7\x22\xfb", encode_bl(0x1C526, syms["hd_strobo_fire_hook"]), "HD-601 STROBO fire hook")

    # 11. Modeling lamp PWM range menu (Page 1, Slot 4: PWM 0% vs PWM ORG)
    apply_patch(buf, 0x17362, b"\xff\xf7\x77\xfa", encode_bl(0x17362, syms["hd_draw_pwm_mode_btn"]), "HD-601 PWM mode btn draw")
    apply_patch(buf, 0x2385A, b"\x38\xe0", b"\x73\xe0", "HD-601 Page 4 btn4 no-op")
    apply_patch(buf, 0x238CC, b"\x3a\xe0\x39\xe0", encode_b_w(0x238CC, syms["hd_btn4_page1_hook"]), "HD-601 Page 1 btn4 hook")

    # 12. Install HD_CAVE2 (0x1aa3c) + HD_ICON_CAVE (0x1b0a4), 9/10/10EXT stop mode, CH SCAN
    apply_patch(buf, 0x1AA38, b"\x10\xb5\x20\x48", b"\x70\x47\x00\xbf", "HD-601 disable mode4 proto")
    buf[HD_CAVE2_ADDR - 0x10000 : HD_CAVE2_ADDR - 0x10000 + len(cave2_code)] = cave2_code
    apply_patch(buf, 0x1B0A0, b"\x2d\xe9\xf0\x47", b"\x70\x47\x00\xbf", "HD-601 disable mode6 proto")
    buf[HD_ICON_CAVE_ADDR - 0x10000 : HD_ICON_CAVE_ADDR - 0x10000 + len(extra_icons)] = extra_icons

    apply_patch(buf, 0x1747E, b"\xff\xf7\xe9\xf9", encode_bl(0x1747E, syms2["hd_draw_stop_mode_btn"]), "HD-601 Page 4 stop mode btn")
    apply_patch(buf, 0x23208, b"\x04\x28", b"\x05\x28", "HD-601 MENU pages 0..5")
    apply_patch(buf, 0x1713C, b"\x05\x46\x05\x2d\x7b\xd2", encode_bl(0x1713C, syms2["hd_page_draw_check"]) + b"\x7b\xd2", "HD-601 Page 5 draw")
    apply_patch(buf, 0x2365C, b"\x84\x48\x00\x78\x05\x28\x77\xd2", encode_bl(0x2365C, syms2["hd_btn4_check_extra"]) + b"\x05\x28\x77\xd2", "HD-601 Page 4/5 btn4")

    apply_patch(buf, 0x1C96A, b"\x45\x48\x00\x79\x0a\x28\x10\xdb", encode_bl(0x1C96A, syms2["hd_rf_pwr_decode"]) + encode_b_w(0x1C96E, 0x1C994), "HD-601 RF pwr decode")
    apply_patch(buf, 0x137D0, b"\x6e\x4a\x32\xf8\x10\x10", encode_bl(0x137D0, syms2["hd_prop_idx_hook"]) + b"\x00\xbf", "HD-601 PROP idx hook3")
    apply_patch(buf, 0x14040, b"\xff\xf7\x8a\xfe", encode_bl(0x14040, syms2["hd_ee_load_hook"]), "HD-601 EEPROM load hook")
    apply_patch(buf, 0x136C2, orig[0x36C2:0x36D0], encode_bl(0x136C2, syms2["hd_clamp_pwr_local"]) + b"\x00\xbf" * 5, "HD-601 local pwr clamp")
    apply_patch(buf, 0x17BB6, orig[0x7BB6:0x7BC6], encode_bl(0x17BB6, syms2["hd_draw_big_pwr_hook"]) + encode_b_w(0x17BBA, 0x17C06) + b"\x00\xbf" * 4, "HD-601 big pwr 10 draw")
    apply_patch(buf, 0x1865A, b"\xbb\x4a\x32\xf8\x10\x10", encode_bl(0x1865A, syms2["hd_prop_idx_hook"]) + b"\x00\xbf", "HD-601 PROP idx hook1")
    apply_patch(buf, 0x136E0, orig[0x36E0:0x36E6], encode_bl(0x136E0, syms2["hd_prop_idx_hook"]) + b"\x00\xbf", "HD-601 PROP idx hook2")

    apply_patch(buf, 0x12B70, b"\x02\xf0\xd3\xff", encode_bl(0x12B70, syms2["hd_fire_enter"]), "HD-601 fire enter")
    apply_patch(buf, 0x131EE, b"\x01\xf0\x44\xfa", encode_bl(0x131EE, syms2["hd_fire_exit"]), "HD-601 fire exit")
    apply_patch(buf, 0x12F6C, b"\x66\x4a\x32\xf8\x11\x00", encode_bl(0x12F6C, syms2["hd_ext_freeze_load"]) + b"\x00\xbf", "HD-601 ext freeze")
    apply_patch(buf, 0x13132, b"\xfd\x4a\x32\xf8\x11\x00", encode_bl(0x13132, syms2["hd_ext_norm_ton_load"]) + b"\x00\xbf", "HD-601 ext norm Ton1")
    apply_patch(buf, 0x1314C, orig[0x314C:0x3152], encode_bl(0x1314C, syms2["hd_ext_norm_ton_load"]) + b"\x00\xbf", "HD-601 ext norm Ton2")
    apply_patch(buf, 0x13168, b"\xf1\x49\x31\xf8\x10\x00", encode_bl(0x13168, syms2["hd_ext_norm_cnt_load"]) + b"\x00\xbf", "HD-601 ext norm Cnt")

    out = bytes(buf)
    assert len(out) == len(orig)
    assert struct.unpack("<I", out[0x20:0x24])[0] == 0x11223344
    with open(dst, "wb") as f:
        f.write(out)
    print(f"Wrote {dst} ({len(out)} bytes)")
    return out, syms


def build_msn(glyph_blob: bytes, jinbei_icon: bytes, pwm0_icon: bytes, pwmorg_icon: bytes, extra_icons: bytes):
    cave4_code, syms4 = assemble_thumb(MSN_ASM4, MSN_CAVE4_ADDR)
    assert len(cave4_code) <= MSN_CAVE4_MAX, f"MSN cave4 overflow: {len(cave4_code)} > {MSN_CAVE4_MAX}"
    print(f"MSN III cave4 size: {len(cave4_code)} / {MSN_CAVE4_MAX} bytes")

    msn_asm2_with_syms = f".equ MSN_CAVE4_EE_SAVE_CFG, 0x{syms4['msn_ee_save_cfg'] + 1:x}\n" + MSN_ASM2
    cave2_code, syms2 = assemble_thumb(msn_asm2_with_syms, MSN_CAVE2_ADDR)
    cave2_payload = cave2_code + pwm0_icon + pwmorg_icon
    assert len(cave2_payload) <= MSN_CAVE2_MAX, f"MSN cave2 overflow: {len(cave2_payload)} > {MSN_CAVE2_MAX}"
    print(f"MSN III cave2 size: {len(cave2_payload)} / {MSN_CAVE2_MAX} bytes")

    ext_tables = {
        "MSNIII400": (
            "325, 329, 333, 337, 341, 345, 349, 353, 357, 361",
            "108, 110, 112, 114, 116, 118, 120, 122, 124, 126",
        ),
        "MSNIII600": (
            "305, 310, 315, 320, 325, 330, 335, 340, 345, 350",
            "128, 130, 133, 135, 138, 140, 142, 145, 147, 149",
        ),
        "MSNIII800": (
            "340, 346, 352, 358, 364, 370, 376, 382, 388, 394",
            "138, 140, 143, 145, 148, 150, 153, 155, 158, 160",
        ),
    }

    models = [
        ("MSNIII400", "MSNIII/MSNIII400_v41_20200102Jinbei.bin", "MSNIII400_v41_20200102Jinbei_custom.bin"),
        ("MSNIII600", "MSNIII/MSNIII600_v41_20200102Jinbei.bin", "MSNIII600_v41_20200102Jinbei_custom.bin"),
        ("MSNIII800", "MSNIII/MSNIII800_v41_20200102Jinbei.bin", "MSNIII800_v41_20200102Jinbei_custom.bin"),
    ]
    sample_out = None
    syms = None
    for name, src_rel, dst_name in models:
        frz_s, ton_s = ext_tables[name]
        asm3 = MSN_ASM3_TEMPLATE.replace("{EXT_FRZ}", frz_s).replace("{EXT_TON}", ton_s)
        cave3_code, syms3 = assemble_thumb(asm3, MSN_CAVE3_ADDR)
        assert len(cave3_code) <= MSN_CAVE3_MAX, f"{name} cave3 overflow: {len(cave3_code)} > {MSN_CAVE3_MAX}"
        if sample_out is None:
            print(f"MSN III cave3 size: {len(cave3_code)} / {MSN_CAVE3_MAX} bytes")

        msn_asm_with_syms = (
            f".equ MSN_CAVE2_ICON_LOOKUP, 0x{syms2['msn_pwm_icon_lookup'] + 1:x}\n"
            f".equ MSN_CAVE2_CALC_PWM,    0x{syms2['msn_calc_mod_pwm'] + 1:x}\n"
            f".equ MSN_CAVE2_T05_DIGITS,   0x{syms2['msn_t05_digits'] + 1:x}\n"
            f".equ MSN_CAVE3_EXT_T05,     0x{syms3['msn_ext_t05']:x}\n"
            + MSN_ASM
        )
        cave_code, syms = assemble_thumb(msn_asm_with_syms, MSN_CAVE_ADDR)
        cave_payload = cave_code + glyph_blob + jinbei_icon
        assert len(cave_payload) <= MSN_CAVE_MAX, f"MSN cave overflow: {len(cave_payload)} > {MSN_CAVE_MAX}"
        if sample_out is None:
            print(f"MSN III cave size: {len(cave_payload)} / {MSN_CAVE_MAX} bytes")

        src = os.path.join(SRC_DIR, src_rel)
        dst = os.path.join(OUT_DIR, dst_name)
        orig = open(src, "rb").read()
        buf = bytearray(orig)

        # 1. Previous modeling lamp ON/OFF fix in TTL-ALL
        apply_patch(buf, 0x19FBA, b"\x2d\xd1", b"\x00\xbf", f"{name} ON/OFF gate1")
        apply_patch(buf, 0x19FF2, b"\x78\xb9", b"\x00\xbf", f"{name} ON/OFF gate2")

        # 2. Disable old protocol handler and install cave
        apply_patch(buf, 0x18A9C, b"\x2d\xe9\xf8\x43", b"\x70\x47\x00\xbf", f"{name} disable old proto")
        buf[MSN_CAVE_ADDR - 0x10000 : MSN_CAVE_ADDR - 0x10000 + len(cave_payload)] = cave_payload

        # 3. Custom glyph lookup hook @ 0x16078 (8 bytes) & JINBEI icon hook @ 0x164c2 (8 bytes)
        hook_glyph = encode_bl(0x16078, syms["msn_glyph_lookup"]) + b"\x00\xbf\x00\xbf"
        apply_patch(buf, 0x16078, b"\x06\x49\x0b\x98\x51\xf8\x20\x00", hook_glyph, f"{name} glyph hook")
        hook_icon = encode_bl(0x164C2, syms["msn_icon_lookup"]) + b"\x00\xbf\x00\xbf"
        apply_patch(buf, 0x164C2, b"\x4c\x49\x0b\x98\x51\xf8\x20\x00", hook_icon, f"{name} icon hook")

        # 4. t0.5 Easter egg hook @ 0x17210 (12 bytes) + clear hook @ 0x175a6 (4 bytes)
        hook_t05 = encode_bl(0x17210, syms["msn_t05_hook"]) + b"\x00\x28" + encode_beq_w(0x17216, 0x175AA) + b"\x00\xbf"
        apply_patch(buf, 0x17210, b"\x36\x48\x90\xf9\x00\x00\x36\x49\x31\xf8\x10\x00", hook_t05, f"{name} t05 hook")
        apply_patch(buf, 0x175A6, b"\xfe\xf7\x0b\xfd", encode_bl(0x175A6, syms["msn_t05_clear_hook"]), f"{name} t05 clear")

        # 5. Modeling lamp RF mode dispatch (edge-triggered) @ 0x1a05e (8 bytes -> bl msn_rf_mod_dispatch + b.w 0x1a0b0)
        rf_repl = encode_bl(0x1A05E, syms["msn_rf_mod_dispatch"]) + encode_b_w(0x1A062, 0x1A0B0)
        apply_patch(buf, 0x1A05E, b"\x10\xb1\x04\x28\x25\xd1\x25\xe0", rf_repl, f"{name} RF mod dispatch")

        # 6. Modeling lamp PWM hooks @ 0x23d68, 0x24d66, 0x240d8 & local knob hook @ 0x240c6
        apply_patch(buf, 0x23D68, b"\xed\xf7\x1f\xf8", encode_bl(0x23D68, syms["msn_set_mod_pwm_hook"]), f"{name} PWM hook1")
        apply_patch(buf, 0x24D66, b"\xec\xf7\x20\xf8", encode_bl(0x24D66, syms["msn_set_mod_pwm_hook"]), f"{name} PWM hook2")
        apply_patch(buf, 0x240D8, b"\xec\xf7\x67\xfe", encode_bl(0x240D8, syms["msn_set_mod_pwm_hook"]), f"{name} PWM hook knob")
        apply_patch(buf, 0x240C6, b"\xf2\xf7\xef\xfd", encode_bl(0x240C6, syms["msn_local_knob_hook"]), f"{name} knob hook")

        # 7. Modeling lamp LCD display hook @ 0x16ca8 (4 bytes)
        apply_patch(buf, 0x16CA8, b"\xf8\xb5\x04\x46", encode_b_w(0x16CA8, syms["msn_draw_mod_level"]), f"{name} mod display")

        # 8. Bump firmware version display V4.1/x -> V4.3/x
        apply_patch(buf, 0x17BAC, b"\x01\x20", b"\x03\x20", f"{name} version V4.1->V4.3")

        # 9. Restrict wireless modes to OFF (0) and TTL-ALL/JINBEI (1)
        apply_patch(buf, 0x23810, b"\x08\x28", b"\x02\x28", f"{name} wireless mode OFF/JINBEI only")

        # 10. TR-Q7III STROBO (Multi-flash) support
        apply_patch(buf, 0x19D5A, b"\x43\x48\x40\x78", encode_bl(0x19D5A, syms["msn_strobo_b0_hook"]), f"{name} STROBO B0 hook")
        apply_patch(buf, 0x19EF6, b"\x02\x28\x27\xd1", b"\x03\x28\x27\xd8", f"{name} STROBO grp mode 3")
        apply_patch(buf, 0x19D0A, b"\xf9\xf7\xec\xf8", encode_bl(0x19D0A, syms["msn_strobo_fire_hook"]), f"{name} STROBO fire hook")

        # 11. Modeling lamp PWM range menu (Page 2, Slot 4: PWM 0% vs PWM ORG)
        apply_patch(buf, 0x1A320, b"\x2d\xe9\xf0\x41", b"\x70\x47\x00\xbf", f"{name} disable mode3 proto")
        buf[MSN_CAVE2_ADDR - 0x10000 : MSN_CAVE2_ADDR - 0x10000 + len(cave2_payload)] = cave2_payload
        apply_patch(buf, 0x17000, b"\xff\xf7\x03\xfa", encode_bl(0x17000, syms2["msn_draw_pwm_mode_btn"]), f"{name} PWM mode btn draw")
        btn4_repl = encode_bl(0x23AFA, syms2["msn_btn4_page2_hook"]) + encode_b_w(0x23AFE, 0x23B26)
        apply_patch(buf, 0x23AFA, b"\xc0\x48\x00\x78\x01\x28\x10\xd1", btn4_repl, f"{name} Page 2 btn4 hook")

        # 12. Install MSN_ICON_CAVE (0x1a8c8) + MSN_CAVE3 (0x1aee0), 9/10/10EXT stop mode, CH SCAN
        apply_patch(buf, 0x1A8C4, b"\xf8\xb5\x06\x46", b"\x70\x47\x00\xbf", f"{name} disable mode4 proto")
        buf[MSN_ICON_CAVE_ADDR - 0x10000 : MSN_ICON_CAVE_ADDR - 0x10000 + len(extra_icons)] = extra_icons
        buf[MSN_CAVE3_ADDR - 0x10000 : MSN_CAVE3_ADDR - 0x10000 + len(cave3_code)] = cave3_code
        apply_patch(buf, 0x1B0C0, b"\x2d\xe9\xf8\x4f", b"\x70\x47\x00\xbf", f"{name} disable mode5 proto")
        buf[MSN_CAVE4_ADDR - 0x10000 : MSN_CAVE4_ADDR - 0x10000 + len(cave4_code)] = cave4_code
        apply_patch(buf, 0x11B0A, b"\xff\xf7\x0e\xff", encode_bl(0x11B0A, syms4["msn_ee_load_hook"]), f"{name} EEPROM load hook")

        apply_patch(buf, 0x16FEE, b"\xff\xf7\x0c\xfa", encode_bl(0x16FEE, syms3["msn_draw_stop_mode_btn"]), f"{name} Page 2 stop btn")
        apply_patch(buf, 0x17038, b"\xff\xf7\xe7\xf9", encode_bl(0x17038, syms2["msn_draw_chscan_btn"]), f"{name} Page 3 chscan btn")
        apply_patch(buf, 0x2363C, b"\xc2\x48\x00\x78\x01\x28\x0f\xd1", encode_bl(0x2363C, syms4["msn_btn3_page2_hook"]) + encode_b_w(0x23640, 0x23664), f"{name} Page 2 btn3")
        apply_patch(buf, 0x235FA, b"\xcf\x48\x00\x78\x01\x28\x1b\xd1", encode_bl(0x235FA, syms2["msn_ch_scan"]) + encode_b_w(0x235FE, 0x23664), f"{name} Page 3 btn3")

        apply_patch(buf, 0x1A184, b"\x47\x48\x00\x79\x0a\x28\x10\xdb", encode_bl(0x1A184, syms2["msn_rf_pwr_decode"]) + encode_b_w(0x1A188, 0x1A1AE), f"{name} RF pwr decode")
        apply_patch(buf, 0x24078, b"\x50\x28\x0e\xda", encode_bl(0x24078, syms3["msn_clamp_pwr_knob"]), f"{name} knob pwr up")
        apply_patch(buf, 0x2409E, b"\x50\x28\x02\xdd\x50\x20", encode_bl(0x2409E, syms3["msn_clamp_pwr_r0"]) + b"\x00\xbf", f"{name} knob pwr clamp")
        apply_patch(buf, 0x17620, orig[0x7620:0x762C], encode_bl(0x17620, syms2["msn_draw_big_pwr_hook"]) + encode_b_w(0x17624, 0x17668) + b"\x00\xbf\x00\xbf", f"{name} big pwr 10 draw")
        apply_patch(buf, 0x2375E, orig[0x1375E:0x13764], encode_bl(0x2375E, syms3["msn_prop_idx_hook"]) + b"\x00\xbf", f"{name} PROP idx hook")

        apply_patch(buf, 0x12EE6, b"\x38\xb5\xfa\x48", encode_b_w(0x12EE6, syms3["msn_fire_enter"]), f"{name} fire enter")
        apply_patch(buf, 0x13AC8, b"\x2b\x49\x08\x70\x38\xbd", encode_b_w(0x13AC8, syms3["msn_fire_exit"]) + b"\x00\xbf", f"{name} fire exit")
        apply_patch(buf, 0x13402, b"\xc9\x4a\x52\xf8\x21\x00", encode_bl(0x13402, syms3["msn_ext_freeze_load"]) + b"\x00\xbf", f"{name} ext freeze")
        apply_patch(buf, 0x1354E, b"\x78\x4a\x32\xf8\x11\x00", encode_bl(0x1354E, syms3["msn_ext_norm_ton_load"]) + b"\x00\xbf", f"{name} ext norm Ton1")
        apply_patch(buf, 0x13568, orig[0x3568:0x356E], encode_bl(0x13568, syms3["msn_ext_norm_ton_load"]) + b"\x00\xbf", f"{name} ext norm Ton2")
        apply_patch(buf, 0x13584, b"\x6b\x49\x31\xf8\x10\x00", encode_bl(0x13584, syms3["msn_ext_norm_cnt_load"]) + b"\x00\xbf", f"{name} ext norm Cnt")

        out = bytes(buf)
        assert len(out) == len(orig)
        assert struct.unpack("<I", out[0x20:0x24])[0] == 0x11223344
        with open(dst, "wb") as f:
            f.write(out)
        print(f"Wrote {dst} ({len(out)} bytes)")
        if sample_out is None:
            sample_out = out
    return sample_out, syms


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    glyph_blob = build_glyph_blob()
    jinbei_icon = build_text_icon_78x40("JINBEI")
    pwm0_icon = build_text_icon_78x40("PWM 0%")
    pwmorg_icon = build_text_icon_78x40("PWM ORG")
    extra_icons = (
        build_text_icon_78x40("9 STOP")
        + build_text_icon_78x40("10 STOP")
        + build_text_icon_78x40("10 EXT")
        + build_text_icon_78x40("CH SCAN")
    )
    assert len(glyph_blob) == 11 * 36
    assert len(jinbei_icon) == 78 * 5
    assert len(pwm0_icon) == 78 * 5
    assert len(pwmorg_icon) == 78 * 5
    assert len(extra_icons) == 4 * 78 * 5
    hd_out, hd_syms = build_hd601(glyph_blob, jinbei_icon, pwm0_icon, pwmorg_icon, extra_icons)
    msn_out, msn_syms = build_msn(glyph_blob, jinbei_icon, pwm0_icon, pwmorg_icon, extra_icons)

    print("\n=== Verify HD-601 hook sites ===")
    for s, e in [(0x12B70, 0x12B74), (0x14040, 0x14044), (0x12F6C, 0x12F72), (0x136C2, 0x136D0), (0x1691C, 0x16928), (0x1713C, 0x17142), (0x17362, 0x17368), (0x1747E, 0x17484), (0x17BB6, 0x17BC0), (0x1C96A, 0x1C972), (0x137D0, 0x137D6), (0x1C582, 0x1C586), (0x176D8, 0x176E4), (0x17A56, 0x17A5A), (0x23208, 0x2320C), (0x2365C, 0x23666)]:
        print(disasm_range(hd_out, s, e).strip())

    print("\n=== Verify MSNIII400 hook sites ===")
    for s, e in [(0x11B0A, 0x11B0E), (0x12EE6, 0x12EEA), (0x13402, 0x13408), (0x13AC8, 0x13ACE), (0x16FEE, 0x16FF4), (0x17038, 0x1703E), (0x17620, 0x1762C), (0x1A184, 0x1A18C), (0x19D5A, 0x19D5E), (0x17210, 0x1721C), (0x175A6, 0x175AA), (0x1A8C4, 0x1A8CA), (0x235FA, 0x23604), (0x2363C, 0x23646), (0x24078, 0x2407E)]:
        print(disasm_range(msn_out, s, e).strip())


if __name__ == "__main__":
    main()
