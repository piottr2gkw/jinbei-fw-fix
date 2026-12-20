import struct, sys
sys.path.insert(0, "/Users/piotrpelczar/.gemini/antigravity/scratch/jinbei-fw-fix")
import patch_fw_v2 as P
from unicorn import *
from unicorn.arm_const import *

OUT = P.OUT_DIR
SRC = P.SRC_DIR


def mk(binpath):
    mu = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    data = open(binpath, "rb").read()
    mu.mem_map(0x10000, 0x40000)
    mu.mem_write(0x10000, data)
    mu.mem_map(0x1fff0000, 0x20000)
    mu.mem_map(0x0, 0x1000)
    return mu


def call(mu, addr, regs=None, hooks=None, stack_top=0x2000F000, maxins=200000):
    regs = regs or {}
    for r in range(13):
        mu.reg_write(UC_ARM_REG_R0 + r, 0)
    for k, v in regs.items():
        mu.reg_write(k, v)
    mu.reg_write(UC_ARM_REG_SP, stack_top)
    END = 0x500  # in low mem
    mu.mem_write(END & ~1, b"\x00\xbf\x00\xbf")
    mu.reg_write(UC_ARM_REG_LR, END | 1)
    mu.emu_start(addr | 1, END, count=maxins)
    return mu.reg_read(UC_ARM_REG_R0)


def run_t05(mu, syms_hook, pwr_addr, stop_addr, strobo_addr, glyph_fn, idx, mode, strobo, y):
    draws = []

    def hk(uc, address, size, ud):
        sp = uc.reg_read(UC_ARM_REG_SP)
        g = struct.unpack("<I", uc.mem_read(sp, 4))[0]
        draws.append((uc.reg_read(UC_ARM_REG_R0), uc.reg_read(UC_ARM_REG_R1), uc.reg_read(UC_ARM_REG_R2), g))
        lr = uc.reg_read(UC_ARM_REG_LR)
        uc.reg_write(UC_ARM_REG_PC, lr)
    h = mu.hook_add(UC_HOOK_CODE, hk, begin=glyph_fn & ~1, end=glyph_fn & ~1)
    mu.mem_write(pwr_addr, bytes([idx & 0xFF]))
    mu.mem_write(stop_addr, bytes([mode]))
    mu.mem_write(strobo_addr, bytes([strobo]))
    r = call(mu, syms_hook)
    mu.hook_del(h)
    return r, draws


def text_from(draws, y):
    cells = {}
    for x, yy, fg, g in draws:
        assert yy == y, (hex(yy), hex(y))
        cells[x] = g
    s = ""
    for x in sorted(cells):
        g = cells[x]
        s += "_" if g == 0x11 else (str(g) if g < 10 else f"<{g:x}>")
    return s, cells


def expected_value(tbl, ext, idx, mode):
    if mode == 0:
        return tbl[min(idx, 80)]
    if mode == 2 and idx < 10:
        return ext[idx]
    return tbl[min(max(idx - 10, 0), 80)]


def hd_tests():
    path = f"{OUT}/HD-601-V.40-20200103_custom.bin"
    mu = mk(path)
    orig = open(f"{SRC}/HD-601-V.40-20200103.bin", "rb").read()
    tbl = [struct.unpack_from("<H", orig, 0x24B8E - 0x10000 + 2 * i)[0] for i in range(81)]
    cave2, s2 = P.assemble_thumb(P.HD_ASM2, P.HD_CAVE2_ADDR)
    hd_asm = f".equ HD_CAVE2_EXT_T05, 0x{s2['hd_ext_t05']:x}\n.equ HD_CAVE2_T05_DIGITS, 0x{s2['hd_t05_digits']+1:x}\n.equ HD_CAVE2_EE_SAVE_CFG, 0x{s2['hd_ee_save_cfg']+1:x}\n" + P.HD_ASM
    cave, s1 = P.assemble_thumb(hd_asm, P.HD_CAVE_ADDR)
    ext = [struct.unpack_from("<H", cave2, s2["hd_ext_t05"] - P.HD_CAVE2_ADDR + 2 * i)[0] for i in range(10)]
    bad = 0
    for mode in (0, 1, 2):
        for idx in range(0, 91):
            if mode == 0 and idx > 80:
                continue
            if idx == 44:
                continue
            r, d = run_t05(mu, s1["hd_t05_hook"], 0x1fffc072, 0x1fffc05d, 0x1fffc04a, 0x16402, idx, mode, 0, 0xAE)
            txt, cells = text_from(d, 0xAE)
            exp = expected_value(tbl, ext, idx, mode)
            digits = [c for c in txt if c != "_"]
            got = int("".join(digits))
            if r != 0 or got != exp or len(cells) != 7:
                bad += 1
                print("HD t05 MISMATCH mode", mode, "idx", idx, "got", txt, "exp", exp, "r0", r)
    # piotrek
    r, d = run_t05(mu, s1["hd_t05_hook"], 0x1fffc072, 0x1fffc05d, 0x1fffc04a, 0x16402, 44, 1, 0, 0xAE)
    print("HD piotrek:", text_from(d, 0xAE)[0], r)
    # strobo
    r, d = run_t05(mu, s1["hd_t05_hook"], 0x1fffc072, 0x1fffc05d, 0x1fffc04a, 0x16402, 20, 1, 3, 0xAE)
    print("HD strobo:", sorted((x, g) for x, yy, fg, g in d), r)
    print("HD t05 bad:", bad)
    # sample displays
    for mode, idx in ((0, 0), (0, 80), (1, 10), (1, 90), (2, 0), (2, 9), (2, 10)):
        r, d = run_t05(mu, s1["hd_t05_hook"], 0x1fffc072, 0x1fffc05d, 0x1fffc04a, 0x16402, idx, mode, 0, 0xAE)
        print("  mode", mode, "idx", idx, "->", text_from(d, 0xAE)[0])

    # decode tests
    def dec(mode, rx4, strobo=0, rx1=0, rx9=0):
        mu.mem_write(0x1fffc05d, bytes([mode]))
        mu.mem_write(0x1fffc04a, bytes([strobo]))
        mu.mem_write(0x1fffc076, bytes([0x55]))
        rx = bytearray(16)
        rx[1] = rx1
        rx[4] = rx4
        rx[9] = rx9
        mu.mem_write(0x1fffc910, bytes(rx))
        call(mu, s2["hd_rf_pwr_decode"])
        return mu.mem_read(0x1fffc076, 1)[0]
    print("HD decode 9STOP: rx 10->", dec(0, 10), " 50->", dec(0, 50), " 90->", dec(0, 90), " 5->", dec(0, 5), " 100->", dec(0, 100))
    print("HD decode 10STOP: rx 0->", dec(1, 0), " 50->", dec(1, 50), " 90->", dec(1, 90), " 100->", dec(1, 100), " 101->", dec(1, 101))
    print("HD decode strobo: rx9=33 ->", dec(1, 0, 1, 3, 33), " 9STOP rx9=95 ->", dec(0, 0, 1, 3, 95))
    return s1, s2


def msn_tests():
    path = f"{OUT}/MSNIII400_v41_20200102Jinbei_custom.bin"
    mu = mk(path)
    orig = open(f"{SRC}/MSNIII/MSNIII400_v41_20200102Jinbei.bin", "rb").read()
    tbl = [struct.unpack_from("<H", orig, 0x32448 - 0x10000 + 2 * i)[0] for i in range(81)]
    cave4, s4 = P.assemble_thumb(P.MSN_ASM4, P.MSN_CAVE4_ADDR)
    cave2, s2 = P.assemble_thumb(f".equ MSN_CAVE4_EE_SAVE_CFG, 0x{s4['msn_ee_save_cfg']+1:x}\n" + P.MSN_ASM2, P.MSN_CAVE2_ADDR)
    asm3 = P.MSN_ASM3_TEMPLATE.replace("{EXT_FRZ}", "1").replace("{EXT_TON}", "1")
    cave3, s3 = P.assemble_thumb(asm3, P.MSN_CAVE3_ADDR)
    msn_asm = (
        f".equ MSN_CAVE2_ICON_LOOKUP, 0x{s2['msn_pwm_icon_lookup']+1:x}\n.equ MSN_CAVE2_CALC_PWM, 0x{s2['msn_calc_mod_pwm']+1:x}\n"
        f".equ MSN_CAVE2_T05_DIGITS, 0x{s2['msn_t05_digits']+1:x}\n.equ MSN_CAVE3_EXT_T05, 0x{s3['msn_ext_t05']:x}\n" + P.MSN_ASM
    )
    cave, s1 = P.assemble_thumb(msn_asm, P.MSN_CAVE_ADDR)
    ext = [struct.unpack_from("<H", cave3, s3["msn_ext_t05"] - P.MSN_CAVE3_ADDR + 2 * i)[0] for i in range(10)]
    bad = 0
    for mode in (0, 1, 2):
        for idx in range(0, 91):
            if mode == 0 and idx > 80:
                continue
            if idx == 44:
                continue
            r, d = run_t05(mu, s1["msn_t05_hook"], 0x1fffc040, 0x1fffc06a, 0x1fffc045, 0x15FC0, idx, mode, 0, 0xB6)
            txt, cells = text_from(d, 0xB6)
            exp = expected_value(tbl, ext, idx, mode)
            digits = [c for c in txt if c != "_"]
            got = int("".join(digits))
            if r != 0 or got != exp or len(cells) != 7:
                bad += 1
                print("MSN t05 MISMATCH mode", mode, "idx", idx, "got", txt, "exp", exp, "r0", r)
    r, d = run_t05(mu, s1["msn_t05_hook"], 0x1fffc040, 0x1fffc06a, 0x1fffc045, 0x15FC0, 44, 2, 0, 0xB6)
    print("MSN piotrek:", text_from(d, 0xB6)[0], r)
    print("MSN t05 bad:", bad)

    def dec(mode, rx4, strobo=0, rx1=0, rx9=0):
        mu.mem_write(0x1fffc06a, bytes([mode]))
        mu.mem_write(0x1fffc045, bytes([strobo]))
        mu.mem_write(0x1fffc044, bytes([0x55]))
        rx = bytearray(16)
        rx[1] = rx1
        rx[4] = rx4
        rx[9] = rx9
        mu.mem_write(0x1fffca98, bytes(rx))
        call(mu, s2["msn_rf_pwr_decode"])
        return mu.mem_read(0x1fffc044, 1)[0]
    print("MSN decode 9STOP: rx 10->", dec(0, 10), " 90->", dec(0, 90), " 5->", dec(0, 5))
    print("MSN decode 10STOP: rx 0->", dec(1, 0), " 90->", dec(1, 90), " 101->", dec(1, 101))


hd_tests()
msn_tests()


def misc_tests():
    # HD
    mu = mk(f"{OUT}/HD-601-V.40-20200103_custom.bin")
    cave2, s2 = P.assemble_thumb(P.HD_ASM2, P.HD_CAVE2_ADDR)
    hd_asm = f".equ HD_CAVE2_EXT_T05, 0x{s2['hd_ext_t05']:x}\n.equ HD_CAVE2_T05_DIGITS, 0x{s2['hd_t05_digits']+1:x}\n.equ HD_CAVE2_EE_SAVE_CFG, 0x{s2['hd_ee_save_cfg']+1:x}\n" + P.HD_ASM
    cave, s1 = P.assemble_thumb(hd_asm, P.HD_CAVE_ADDR)
    calls = []
    def mkhook(name):
        def hk(uc, address, size, ud):
            calls.append((name, uc.reg_read(UC_ARM_REG_R0), uc.reg_read(UC_ARM_REG_R1), uc.reg_read(UC_ARM_REG_R2)))
            uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))
        return hk
    for name, a in (("icon", 0x16854), ("bigpwr", 0x17a5c), ("t05", 0x17650), ("glyph", 0x16402), ("eewr", 0x1496e)):
        mu.hook_add(UC_HOOK_CODE, mkhook(name), begin=a, end=a)
    # toggle: page 4
    mu.mem_write(0x1fffc077, bytes([4]))
    mu.mem_write(0x1fffc065, bytes([0]))
    mu.mem_write(0x1fffc05d, bytes([2]))   # next press -> 0 (9 STOP)
    mu.mem_write(0x1fffc072, bytes([90, 85, 20, 81, 7]))
    r = call(mu, s2["hd_btn4_check_extra"])
    print("HD toggle ->", r, "mode", mu.mem_read(0x1fffc05d, 1)[0], "arr", list(mu.mem_read(0x1fffc072, 5)), calls)
    calls.clear()
    # b0 hook on/off
    mu.mem_write(0x1fffc05a, bytes([0]))
    rx = bytearray(16); rx[1] = 3; rx[4] = 5; rx[5] = 10; rx[7] = 0x80
    mu.mem_write(0x1fffc910, bytes(rx))
    r = call(mu, s1["hd_strobo_b0_hook"])
    print("HD b0 on: r0", r, "CNT", mu.mem_read(0x1fffc04a, 1)[0], "HZ", mu.mem_read(0x1fffc048, 1)[0], "DRAWN", mu.mem_read(0x1fffc05a, 1)[0], calls)
    calls.clear()
    r = call(mu, s1["hd_strobo_b0_hook"])
    print("HD b0 on again (no redraw):", calls)
    rx[7] = 0
    mu.mem_write(0x1fffc910, bytes(rx))
    r = call(mu, s1["hd_strobo_b0_hook"])
    print("HD b0 off: CNT", mu.mem_read(0x1fffc04a, 1)[0], "DRAWN", mu.mem_read(0x1fffc05a, 1)[0], calls)
    # clear hook with strobo
    calls.clear()
    mu.mem_write(0x1fffc04a, bytes([4]))
    sp_setup = {UC_ARM_REG_R0: 0xca, UC_ARM_REG_R1: 0xae, UC_ARM_REG_R2: 0xff80}
    mu.mem_write(0x2000F000 - 0, struct.pack("<I", 0x11))
    # emulate stack arg at [sp] before call: call() sets sp=0x2000F000
    call(mu, s1["hd_t05_clear_hook"], sp_setup)
    print("HD clear hook w/ strobo: glyph calls", sum(1 for c in calls if c[0] == "glyph"))
    calls.clear()
    mu.mem_write(0x1fffc04a, bytes([0]))
    call(mu, s1["hd_t05_clear_hook"], sp_setup)
    print("HD clear hook no strobo: glyph calls", sum(1 for c in calls if c[0] == "glyph"))

    # MSN
    mu = mk(f"{OUT}/MSNIII400_v41_20200102Jinbei_custom.bin")
    cave4, s4 = P.assemble_thumb(P.MSN_ASM4, P.MSN_CAVE4_ADDR)
    cave2, s2 = P.assemble_thumb(f".equ MSN_CAVE4_EE_SAVE_CFG, 0x{s4['msn_ee_save_cfg']+1:x}\n" + P.MSN_ASM2, P.MSN_CAVE2_ADDR)
    asm3 = P.MSN_ASM3_TEMPLATE.replace("{EXT_FRZ}", "1").replace("{EXT_TON}", "1")
    cave3, s3 = P.assemble_thumb(asm3, P.MSN_CAVE3_ADDR)
    msn_asm = (
        f".equ MSN_CAVE2_ICON_LOOKUP, 0x{s2['msn_pwm_icon_lookup']+1:x}\n.equ MSN_CAVE2_CALC_PWM, 0x{s2['msn_calc_mod_pwm']+1:x}\n"
        f".equ MSN_CAVE2_T05_DIGITS, 0x{s2['msn_t05_digits']+1:x}\n.equ MSN_CAVE3_EXT_T05, 0x{s3['msn_ext_t05']:x}\n" + P.MSN_ASM
    )
    cave, s1 = P.assemble_thumb(msn_asm, P.MSN_CAVE_ADDR)
    calls = []
    for name, a in (("icon", 0x1640a), ("bigpwr", 0x175ac), ("t05", 0x17188), ("glyph", 0x15fc0), ("eewr", 0x14940)):
        mu.hook_add(UC_HOOK_CODE, mkhook(name), begin=a, end=a)
    mu.mem_write(0x1fffc06a, bytes([2]))
    mu.mem_write(0x1fffc036, bytes([0]))
    mu.mem_write(0x1fffc040, bytes([90, 85, 20, 81, 7]))
    call(mu, s4["msn_btn3_page2_hook"])
    print("MSN toggle mode", mu.mem_read(0x1fffc06a, 1)[0], "arr", list(mu.mem_read(0x1fffc040, 5)), calls)
    calls.clear()
    mu.mem_write(0x1fffc079, bytes([0])); mu.mem_write(0x1fffc047, bytes([0]))
    rx = bytearray(16); rx[1] = 3; rx[4] = 5; rx[5] = 10; rx[7] = 0x80
    mu.mem_write(0x1fffca98, bytes(rx))
    call(mu, s1["msn_strobo_b0_hook"])
    print("MSN b0 on:", calls)
    calls.clear()
    mu.mem_write(0x1fffc079, bytes([0])); mu.mem_write(0x1fffc047, bytes([1]))
    call(mu, s1["msn_strobo_b0_hook"])
    print("MSN b0 on menu open (no draw):", calls, "DRAWN", mu.mem_read(0x1fffc079, 1)[0])


misc_tests()


def fire_tests():
    mu = mk(f"{OUT}/HD-601-V.40-20200103_custom.bin")
    cave2, s2 = P.assemble_thumb(P.HD_ASM2, P.HD_CAVE2_ADDR)
    def hk(uc, address, size, ud):
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))
    mu.hook_add(UC_HOOK_CODE, hk, begin=0x15b1a, end=0x15b1a)
    orig = open(f"{SRC}/HD-601-V.40-20200103.bin", "rb").read()
    bad = 0
    for mode in (0, 1, 2):
        for idx in range(91):
            if mode == 0 and idx > 80:
                continue
            mu.mem_write(0x1fffc05d, bytes([mode]))
            mu.mem_write(0x1fffc05f, bytes([0]))
            mu.mem_write(0x1fffc072, bytes([idx]))
            call(mu, s2["hd_fire_enter"])
            cur = mu.mem_read(0x1fffc072, 1)[0]
            ef = mu.mem_read(0x1fffc05f, 1)[0]
            if mode == 0:
                exp = (idx, False)
            elif mode == 2 and idx < 10:
                exp = (idx, True)
            else:
                exp = (max(idx - 10, 0), False)
            got = (cur, bool(ef & 0x80))
            # exit
            call(mu, s2["hd_fire_exit"]) if False else None
            if got != exp:
                bad += 1; print("fire mismatch", mode, idx, got, exp)
    print("HD fire bad:", bad)
fire_tests()
