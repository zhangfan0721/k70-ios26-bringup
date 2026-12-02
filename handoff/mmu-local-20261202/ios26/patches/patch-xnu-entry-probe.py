#!/usr/bin/env python3
"""Put boot-progress probes into a COPY of the source XNU kernel (never the original).

There is no serial console on the device and the kernel cannot draw before its
own video console exists, so the early boot stages are reported by side
channels. The stage code lives in the zero padding after the kernel entry
(_start is one `b`) and displaced instructions are re-executed there:

  stage 1 (kernel entry, MMU off)       blue bar, then continues
  stage 2 (just before the MMU is on)   magenta bar, then continues
  stage 3 (right after the MMU is on)   waits --reset-delay seconds, then PSCI
                                        SYSTEM_RESET. A reboot by itself after
                                        that time shows the CPU got through the
                                        MMU enable; the frame buffer is not
                                        mapped by then, so time is the signal.
  panic screen (--panic-screen)         panic() and its common panic funnel draw
                                        their format string on the
                                        kernel's own frame buffer mapping and
                                        stops (scripts/xnu-panic-screen.c).
                                        --no-reset leaves out stages 3 and 4.
  stage 4 (--reset-after SYMBOL)        the same wait and reset, but placed after
                                        the call to SYMBOL in --in FUNCTION (the
                                        Nth call, --occurrence). It replaces
                                        stage 3, so one run asks one question:
                                        did the kernel get past that call?

The bars are the 1/16th bands of the frame buffer below the green one that
DarwinBoot paints (band index = stage). Each patch site is checked against its
expected original instruction first, and the tool refuses a kernel that does
not match. Offsets are specific to the kernel built by build-xnu-4k-baseline.sh.
"""
import argparse
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ENTRY_VA = 0xFFFFFFF00B9D0488        # LC_UNIXTHREAD pc, `b start_first_cpu`
START_FIRST_CPU = 0xFFFFFFF00B9D205C
MMU_ENABLE_VA = 0xFFFFFFF00B9D2330   # msr SCTLR_EL1, x0
AFTER_MMU_VA = 0xFFFFFFF00B9D2350    # mov x0, #0x300000
PANIC_VA = 0xFFFFFFF00BF69B04      # _panic
VINFO_VA = 0xFFFFFFF00C0A2970      # _vinfo
PANIC_CAVE_END = 0xFFFFFFF00B9D1000   # vermeer: the 16 bytes before the vector base are zero too
CAVE_SIZE = 0x60
# A zero run inside __TEXT_EXEC large enough for an EL1 vector table. The handler is
# installed with `msr VBAR_EL1` before the SCTLR write, so if anything faults during or
# after the MMU switch the vector itself is still reachable at a PA-equal address.
# VBAR_EL1 has bits[10:0] RES0, so the table must be 2 KiB aligned. 0x…7531800 is
# the only aligned slot inside the 0x…7530108 zero run and it is 672 bytes from the
# stage 2 cave, so the cave can reach it with a plain adr.
VECTOR_BASE = 0xFFFFFFF00B9CF800   # 2 KiB aligned; +0x200 is the SPx synchronous slot
# The handler runs with whatever translation regime was live when the fault was taken,
# so it turns the MMU OFF itself before touching the frame buffer. After MMU-on the
# frame buffer VA (and the cave VA) are only reachable as PAs; the PA of a VA in the
# kernel window is VA - 0xfffffff007004000 + 0x880004000. The band index encodes
# ESR_EL1.EC, so one photo says which exception class fired:
#   EC 0x21 -> band 5 (instruction abort)   EC 0x25 -> band 9 (data abort)
#   EC 0x00 -> band 4 (unknown)             EC 0x0e -> band 18 (illegal exception)
# x20 still holds the frame buffer descriptor the stage 2 PAINT used, because the
# cave is reached by a branch and nothing between the PAINT and the msr writes x20.
VECTOR_HANDLER = """
.text
.global _start
_start:
  b .
  .space 0x1fc, 0
  b vec_common
  .space 0x7c, 0
  b vec_common
  .space 0x7c, 0
  b vec_common
  .space 0x7c, 0
  b vec_common
  .space 0x7c, 0
vec_common:
  mrs x1, esr_el1
  mrs x2, elr_el1
  mrs x3, far_el1
  ldr x9,  [x20, #0x28]
  ldr x10, [x20, #0x38]
  ldr x11, [x20, #0x48]
  mul x10, x10, x11
  lsr x10, x10, #4
  bic x10, x10, #7
  lsr x12, x1, #26
  and x12, x12, #0xf
  add x12, x12, #4
  mul x14, x10, x12
  add x9, x9, x14
  movz w15, #0xFF00
  movk w15, #0xFF00, lsl #16
1:
  stp w15, w15, [x9], #8
  subs x10, x10, #8
  b.hi 1b
  dsb sy
2:
  wfe
  b 2b
"""
CAVES = {1: 0xFFFFFFF00B9D0500, 2: 0xFFFFFFF00B9D0560, 3: 0xFFFFFFF00B9D05C0, 4: 0xFFFFFFF00B9D0620,
         # Stage 5 needs room for two PAINTs, the SCTLR write and the timer/reset.
         5: 0xFFFFFFF00B9D1800}
CAVE_SIZE_BIG = 0x800
TIMEBASE = 19200000

PAINT = """
  ldr x1, [{args}, #0x28]
  ldr x2, [{args}, #0x38]
  ldr x3, [{args}, #0x48]
  mul x2, x2, x3
  lsr x2, x2, #4
  bic x2, x2, #7
  mov x4, #{band}
  mul x5, x2, x4
  add x1, x1, x5
  movz w6, #{lo}
  movk w6, #{hi}, lsl #16
1:
  stp w6, w6, [x1], #8
  subs x2, x2, #8
  b.hi 1b
  dsb sy
"""

SOURCES = {
    1: ".text\n.global _start\n_start:\n" + PAINT.format(args='x0', band=1, lo='0x00FF', hi='0xFF00') + "  b target\n",
    # MMU-off control (NOP_MMS): replace the SCTLR write with a nop so the same
    # stage 3 timing/reset path can be exercised without ever enabling the MMU.
    # If this shows the expected delay, the timer and PSCI call work and the failure
    # is tied to the MMU switch itself.
    # Stage 2. Variants selected by environment variable so each run differs from V88
    # by exactly one thing:
    #   (default)          msr SCTLR_EL1, x0 ; b target        <- V88 baseline
    #   ISB_AFTER_MSR=1    msr SCTLR_EL1, x0 ; isb ; b target   <- the single change
    #   NOP_MMS=1          nop ; b target                       <- V89 MMU-off control
    #   VECTOR_TRAP=1      install VBAR_EL1 -> our handler, then the SCTLR write
    # VECTOR_TRAP is the only way to see WHY execution stops: without a vector of our
    # own the kernel has none installed at this point (no `msr vbar_el1` anywhere in
    # __TEXT_EXEC), so a fault during the switch cascades into a platform reset and the
    # ESR/ELR/FAR are lost.
    2: ".text\n.global _start\n_start:\n" + PAINT.format(args='x20', band=2, lo='0x00FF', hi='0xFFFF')
       + ("  adrp x9, vec_base\n  add x9, x9, :lo12:vec_base\n  msr VBAR_EL1, x9\n"
          if os.environ.get("VECTOR_TRAP") else "")
       + ("  nop\n" if os.environ.get("NOP_MMS")
          else ("  msr SCTLR_EL1, x0\n  isb\n" if os.environ.get("ISB_AFTER_MSR")
                else "  msr SCTLR_EL1, x0\n"))
       + "  b target\n",
    3: """.text
.global _start
_start:
  mov x0, #0x300000
  mrs x1, cntpct_el0
  ldr x2, ={ticks}
  add x2, x1, x2
1:
  isb
  mrs x1, cntpct_el0
  cmp x1, x2
  b.lo 1b
  movz w0, #0x0009
  movk w0, #0x8400, lsl #16
  mov x1, xzr
  mov x2, xzr
  mov x3, xzr
  smc #0
2:
  wfe
  b 2b
""" + ".ltorg\n",
    # Stage 5 answers two questions in one run, so a single flash settles what four
    # earlier runs could not:
    #   band 3 white -> SCTLR_EL1.M was already 1 when the cave ran (MMU already on)
    #   band 3 red   -> M was 0 (MMU off, this write is what turns it on)
    #   then the timer/PSCI reset proves execution continued past the msr. A reset
    #   well before {ticks} means the write itself faulted; no reset at all means the
    #   core hung. Band 2 (magenta) still proves the cave was entered.
    5: ".text\n.global _start\n_start:\n"
       + PAINT.format(args='x20', band=2, lo='0x00FF', hi='0xFFFF')
       + ("  adrp x9, vec_base\n  add x9, x9, :lo12:vec_base\n  msr VBAR_EL1, x9\n"
          if os.environ.get("VECTOR_TRAP") else "")
       + "  mrs x7, sctlr_el1\n  tbz x7, #0, .Lred_stage5\n"
       + PAINT.format(args='x20', band=3, lo='0xFFFF', hi='0xFFFF')     # white: M was 1
       + "  b .Lcont_stage5\n.Lred_stage5:\n"
       + PAINT.format(args='x20', band=3, lo='0x0000', hi='0xFFFF')     # red: M was 0
       + """.Lcont_stage5:
  msr sctlr_el1, x0
  isb
  mov x0, #0x300000
  mrs x1, cntpct_el0
  ldr x2, ={ticks}
  add x2, x1, x2
3:
  isb
  mrs x1, cntpct_el0
  cmp x1, x2
  b.lo 3b
  movz w0, #0x0009
  movk w0, #0x8400, lsl #16
  mov x1, xzr
  mov x2, xzr
  mov x3, xzr
  smc #0
4:
  wfe
  b 4b
""" + ".ltorg\n",
    4: """.text
.global _start
_start:
  bl callee
  mrs x1, cntpct_el0
  ldr x2, ={ticks}
  add x2, x1, x2
1:
  isb
  mrs x1, cntpct_el0
  cmp x1, x2
  b.lo 1b
  movz w0, #0x0009
  movk w0, #0x8400, lsl #16
  mov x1, xzr
  mov x2, xzr
  mov x3, xzr
  smc #0
2:
  wfe
  b 2b
""" + ".ltorg\n",
}

RESET_BEFORE = """.text
.global _start
_start:
  movz w0, #0x0009
  movk w0, #0x8400, lsl #16
  mov x1, xzr
  mov x2, xzr
  mov x3, xzr
  smc #0
1:
  wfe
  b 1b
"""


def kernel_symbols(kernel):
    """Address -> name for the kernel's symbols, from llvm-nm.

    A kernel collection prints a "Symbols for <entry>:" header per fileset entry. That
    header also splits into three whitespace-separated fields, so a line counts as a
    symbol only when its first field is all hex digits.
    """
    nm = find_tool('llvm-nm')   # GNU nm cannot read Mach-O
    table = {}
    for line in subprocess.run([nm, '-n', kernel], capture_output=True, text=True, check=True).stdout.splitlines():
        parts = line.split()
        if len(parts) == 3 and all(c in '0123456789abcdef' for c in parts[0]):
            table.setdefault(int(parts[0], 16), parts[2])
    return table


def function_range(symbols, name):
    """Start and end (next symbol) of a function by its symbol name."""
    starts = sorted(symbols)
    for start, symbol in symbols.items():
        if symbol == name:
            return start, next(address for address in starts if address > start)
    raise SystemExit(f'No symbol {name} in the kernel')


def find_call(data, symbols, function, name, occurrence):
    """The VA and target of the Nth `bl name` inside FUNCTION."""
    hits = []
    low, high = function_range(symbols, function)
    for va in range(low, high, 4):
        word = struct.unpack_from('<I', data, file_offset(va))[0]
        if word >> 26 == 0b100101:
            delta = word & 0x3FFFFFF
            delta -= (1 << 26) if delta & (1 << 25) else 0
            target = va + delta * 4
            if symbols.get(target) == name:
                hits.append((va, target))
    if len(hits) < occurrence:
        raise SystemExit(f'{function} has {len(hits)} call(s) to {name}, not {occurrence}')
    return hits[occurrence - 1]


def assemble_c(source, va, workdir, symbols):
    """Build a freestanding C file for VA; returns (bytes, load address of the first byte, address of panic_screen).

    The linker may start .text a little after VA (it keeps the ELF headers in front), so the
    load address is read back from the ELF and is what the caller must write the bytes to."""
    clang = find_tool('clang')
    lld = find_tool('ld.lld', extra=['/usr/bin/ld.lld', 'ld.lld-18', 'ld.lld-17'])
    objcopy = find_tool('llvm-objcopy')
    nm = find_tool('llvm-nm')
    # UNIXNU_UEFI is the Mu-Silicium checkout when the unixnu driver runs this script.
    font_dir = Path(os.environ.get('UNIXNU_UEFI') or ROOT / 'uefi-sheng') / 'Silicon/Silicium/SiliciumPkg/Library/FrameBufferSerialPortLib'
    if not (font_dir / 'Font.h').is_file():
        raise SystemExit('Panic screen requires Mu-Silicium FrameBufferSerialPortLib/Font.h; '
                         'set --uefi PATH or [build] uefi in unixnu.local.toml '
                         '(UNIXNU_UEFI for direct script calls)')
    obj, elf, binary = (workdir / name for name in ('panic.o', 'panic.elf', 'panic.bin'))
    definitions = []
    for macro, name, width in (('MAX_MEM', '_max_mem', 8),
                               ('PAGE_TOTAL', '_vm_page_pages', 4),
                               ('PAGE_FREE', '_vm_page_free_count', 4)):
        address = symbols.get(name)
        if address is None or address % width or not any(
                base <= address and address + width <= base + size
                for base, size, _, _ in SEGMENTS):
            raise SystemExit(f'Missing or invalid diagnostic symbol {name}')
        definitions.append(f'-D{macro}={address:#x}UL')
    # Optional: the board's banner buffer for the panic message (kits/sheng/BootProgress.c); kernels without it get 0 (no copy).
    text = symbols.get('_boot_progress_panic_text')
    if text is not None:
        if not any(base <= text and text + 256 <= base + size for base, size, _, _ in SEGMENTS):
            raise SystemExit('Invalid _boot_progress_panic_text')
        definitions.append(f'-DPANIC_TEXT={text:#x}UL')
    subprocess.run([clang, '--target=aarch64-none-elf', '-ffreestanding', '-fno-builtin', '-fno-stack-protector',
                    '-mgeneral-regs-only', '-fno-pic', '-mcmodel=tiny', '-Oz', f'-DVINFO={VINFO_VA:#x}UL',
                    *definitions, f'-I{font_dir}', '-c', source, '-o', obj], check=True)
    script = workdir / 'panic.ld'
    script.write_text('SECTIONS { . = %#x; .text : { *(.text.a_entry) *(.text.a_common) *(.text*) *(.rodata*) } /DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) *(.ARM.*) } }\n' % va)
    size = find_tool('llvm-size')
    sizes = subprocess.run([size, '--format=berkeley', obj], capture_output=True, text=True, check=True).stdout.splitlines()[-1].split()
    if int(sizes[1]) or int(sizes[2]):
        # The code runs from the kernel's read-only text: a global would fault on its first store.
        raise SystemExit(f'{source.name} has writable data (data {sizes[1]}, bss {sizes[2]}); use the stack')
    subprocess.run([lld, '-T', script, '-e', 'panic_screen', obj, '-o', elf], check=True)
    # Only .text: a plain binary dump would start at the ELF headers kept in front of it.
    subprocess.run([objcopy, '-O', 'binary', '-j', '.text', elf, binary], check=True)
    readelf = find_tool('llvm-readelf')
    load = None
    for line in subprocess.run([readelf, '-S', elf], capture_output=True, text=True, check=True).stdout.splitlines():
        parts = line.replace('[', ' ').replace(']', ' ').split()
        if len(parts) >= 4 and parts[1] == '.text':
            load = int(parts[3], 16)
    if load is None or load < va:
        raise SystemExit('Cannot find where the linker put .text')
    entry = None
    for line in subprocess.run([nm, elf], capture_output=True, text=True, check=True).stdout.splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[2] == 'panic_screen':
            entry = int(parts[0], 16)
    if entry != load:
        raise SystemExit(f'panic_screen at {entry:#x} is not the first byte {load:#x}')
    return binary.read_bytes(), load, entry


def panic_common_entry(workdir, code, load):
    """Resolve the real alternate entry and verify its distinct argument ABI."""
    nm = find_tool('llvm-nm')
    names = {parts[2]: int(parts[0], 16)
             for line in subprocess.check_output([nm, workdir / 'panic.elf'], text=True).splitlines()
             if len(parts := line.split()) == 3}
    entry = names.get('panic_screen_common')
    main = names.get('panic_screen_main')
    if entry is None or main is None or not load <= entry <= load + len(code) - 8:
        raise SystemExit('Common panic renderer entry is missing or out of bounds')
    at = entry - load
    if code[at:at + 8] != struct.pack('<II', 0xf9400021, branch(entry + 4, main)):
        raise SystemExit('Common panic entry does not dereference the Darwin va_list pointer and branch to the renderer')
    return entry


ROOT = Path(__file__).resolve().parents[1]


SEGMENTS = []   # (vmaddr, vmsize, fileoff, filesize) of the kernel being patched


def load_segments(data):
    """Read the Mach-O segment table; the file layout differs between kernel builds."""
    magic, _, _, _, ncmds = struct.unpack_from('<IiiII', data, 0)
    if magic != 0xFEEDFACF:
        raise SystemExit('Not a 64-bit Mach-O')
    offset = 32
    SEGMENTS.clear()
    for _ in range(ncmds):
        cmd, size = struct.unpack_from('<II', data, offset)
        if cmd == 0x19:
            _, vmaddr, vmsize, fileoff, filesize = struct.unpack_from('<16sQQQQ', data, offset + 8)
            if filesize:
                SEGMENTS.append((vmaddr, vmsize, fileoff, filesize))
        offset += size


def unixthread_pc(data):
    """LC_UNIXTHREAD entry pc (arm64 thread state: flavor, count, x0..x28, fp, lr, sp, pc)."""
    offset = 32
    for _ in range(struct.unpack_from('<I', data, 16)[0]):
        cmd, size = struct.unpack_from('<II', data, offset)
        if cmd == 0x5:
            return struct.unpack_from('<Q', data, offset + 16 + 32 * 8)[0]
        offset += size
    raise SystemExit('No LC_UNIXTHREAD in kernel')


def rebase(kernel, data):
    """The probe sites are fixed offsets from the entry; shift them for another kernel build.

    _panic and _vinfo come from the symbol table when the kernel has one (the plain source
    kernel does); the retained candidate layout is the unshifted case.
    """
    global ENTRY_VA, START_FIRST_CPU, MMU_ENABLE_VA, AFTER_MMU_VA, PANIC_VA, VINFO_VA, PANIC_CAVE_END, CAVES, VECTOR_BASE
    delta = unixthread_pc(data) - ENTRY_VA
    if delta:
        ENTRY_VA += delta
        START_FIRST_CPU += delta
        MMU_ENABLE_VA += delta
        AFTER_MMU_VA += delta
        PANIC_CAVE_END += delta
        CAVES = {stage: va + delta for stage, va in CAVES.items()}
        VECTOR_BASE += delta
        PANIC_VA += delta
        VINFO_VA += delta
    names = {name: va for va, name in kernel_symbols(kernel).items()}
    if '_start_first_cpu' in names:
        START_FIRST_CPU = names['_start_first_cpu']
        # Native bootstrap table-capacity checks can grow before SCTLR setup.
        # Locate the unique instruction sequence in this bounded entry body;
        # do not assume a constant offset from the Mach-O entry point.
        matches = []
        for va in range(START_FIRST_CPU, START_FIRST_CPU + 0x1000, 4):
            def instruction(at):
                return struct.unpack_from('<I', data, file_offset(at))[0]
            if (instruction(va) == 0xD5181000 and
                    instruction(va + 4) == 0xD5033FDF and
                    instruction(va + 0x20) == 0xD2A00600 and
                    instruction(va + 0x24) == 0xD5181040):
                matches.append(va)
        if len(matches) != 1:
            raise SystemExit('Require one verified SCTLR/ISB/CPACR entry sequence')
        MMU_ENABLE_VA = matches[0]
        AFTER_MMU_VA = MMU_ENABLE_VA + 0x20
    if '_panic' in names and '_vinfo' in names:
        PANIC_VA = names['_panic']
        # Board diagnostics seed this ABI-compatible prefix from valid console
        # mappings, then pin it to their retained GOP mapping. Ordinary source
        # kernels without the observer retain the original vinfo path.
        VINFO_VA = names.get('_boot_progress_panic_vinfo', names['_vinfo'])
    return names


def file_offset(va):
    for vmaddr, vmsize, fileoff, filesize in SEGMENTS:
        if vmaddr <= va < vmaddr + min(vmsize, filesize):
            return fileoff + (va - vmaddr)
    raise SystemExit(f'{va:#x} is not in a file-backed segment of this kernel')


def branch(from_va, to_va):
    delta = (to_va - from_va) // 4
    if (to_va - from_va) % 4 or not -(1 << 25) <= delta < (1 << 25):
        raise SystemExit('Branch out of range')
    return 0x14000000 | (delta & 0x3FFFFFF)


def find_tool(name, extra=()):
    """Locate an LLVM tool on Linux or macOS.

    The upstream script hardcodes /opt/homebrew/opt/llvm/bin/<name> as its only fallback,
    which does not exist on the Ubuntu runner and raised FileNotFoundError part way
    through the patch (RUN 46844414567). Ubuntu also ships versioned names such as
    llvm-nm-18, and ld.lld lives in /usr/bin once lld is installed.
    """
    cands = [name] + ["%s-%d" % (name, v) for v in (19, 18, 17, 16, 15, 14)]
    cands += list(extra)
    cands += ["/usr/bin/" + name, "/usr/lib/llvm-18/bin/" + name,
              "/usr/lib/llvm-17/bin/" + name, "/opt/homebrew/opt/llvm/bin/" + name]
    for c in cands:
        found = shutil.which(c)
        if found:
            return found
        if os.path.exists(c):
            return c
    raise SystemExit("%s not found; install LLVM (apt install llvm lld)" % name)

def assemble(source, va, symbols, workdir):
    asm, obj, elf, binary = (workdir / name for name in ('cave.S', 'cave.o', 'cave.elf', 'cave.bin'))
    asm.write_text(source)
    clang = find_tool('clang')
    lld = find_tool('ld.lld', extra=['/usr/bin/ld.lld', 'ld.lld-18', 'ld.lld-17'])
    objcopy = find_tool('llvm-objcopy')
    subprocess.run([clang, '--target=aarch64-none-elf', '-c', asm, '-o', obj], check=True)
    subprocess.run([lld, f'-Ttext={va:#x}', *[f'--defsym={name}={value:#x}' for name, value in symbols.items()], '-e', '_start', obj, '-o', elf], check=True)
    subprocess.run([objcopy, '-O', 'binary', elf, binary], check=True)
    return binary.read_bytes()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('kernel', type=Path, help='the COPY of the kernel to patch in place')
    parser.add_argument('--reset-delay', type=int, default=6, help='seconds before the reset')
    parser.add_argument('--reset-after', metavar='SYMBOL', help='place the reset after this call in arm_init instead of stage 3')
    parser.add_argument('--reset-before', action='store_true', help='reset at the call site before invoking SYMBOL (requires --reset-after)')
    parser.add_argument('--panic-screen', action='store_true', help='draw panic() messages on the screen')
    parser.add_argument('--no-reset', action='store_true', help='no reset probe at all')
    parser.add_argument('--stage5', action='store_true',
                        help='one-run diagnosis: report SCTLR_EL1.M, do the write, then time the reset')
    parser.add_argument('--occurrence', type=int, default=1, help='which call to SYMBOL (1 = first)')
    parser.add_argument('--in', dest='function', default='_arm_init', help='function that makes the call (default _arm_init)')
    args = parser.parse_args()
    if args.reset_before and not args.reset_after:
        raise SystemExit('--reset-before requires --reset-after')
    data = bytearray(args.kernel.read_bytes())
    load_segments(data)
    kernel_names = rebase(args.kernel, data)

    def word(va):
        return struct.unpack_from('<I', data, file_offset(va))[0]

    expected = {ENTRY_VA: branch(ENTRY_VA, START_FIRST_CPU), MMU_ENABLE_VA: 0xD5181000, AFTER_MMU_VA: 0xD2A00600}
    for va, value in expected.items():
        if word(va) != value:
            raise SystemExit(f'{va:#x} holds {word(va):#010x}, expected {value:#010x}: not the kernel these probes are for')
    for stage, va in CAVES.items():
        size = CAVE_SIZE_BIG if stage == 5 else CAVE_SIZE
        if any(data[file_offset(va):file_offset(va) + size]):
            raise SystemExit(f'Padding at {va:#x} is not empty')

    # (site, cave stage, symbols the cave is linked with)
        stage2_symbols = {'target': MMU_ENABLE_VA + 4}
    if os.environ.get("VECTOR_TRAP"):
        # The handler lives at VECTOR_BASE; the cave installs it with `adr x9, vec_base`.
        stage2_symbols['vec_base'] = VECTOR_BASE
    sites = [(ENTRY_VA, 1, {'target': START_FIRST_CPU}),
             (MMU_ENABLE_VA, 2, stage2_symbols)]
    if args.stage5:
        # Stage 2 already paints the magenta band; stage 5 replaces the plain stage 2
        # cave at the same site so the site's branch target does not change meaning.
        stage5_symbols = {'target': MMU_ENABLE_VA + 4}
        if os.environ.get("VECTOR_TRAP"):
            stage5_symbols['vec_base'] = VECTOR_BASE
        sites = [(ENTRY_VA, 1, {'target': START_FIRST_CPU}),
                 (MMU_ENABLE_VA, 5, stage5_symbols)]
        description = f'stage 5 SCTLR_EL1.M report + reset after {args.reset_delay} s'
    elif args.no_reset:
        description = 'no reset probe'
    elif args.reset_after:
        symbols = kernel_symbols(args.kernel)
        call_va, callee = find_call(data, symbols, args.function, args.reset_after, args.occurrence)
        sites.append((call_va, 4, {'callee': callee, 'target': call_va + 4}))
        description = f'stage 4 reset {"before" if args.reset_before else "after"} call #{args.occurrence} to {args.reset_after} in {args.function} (at {call_va:#x})'
    else:
        sites.append((AFTER_MMU_VA, 3, {'target': AFTER_MMU_VA + 4}))
        description = f'stage 3 reset {args.reset_delay} s after the MMU is on'

    with tempfile.TemporaryDirectory() as tmp:
        for site, stage, symbols in sites:
            source = RESET_BEFORE if (stage == 4 and args.reset_before) else SOURCES[stage].format(ticks=TIMEBASE * args.reset_delay)
            code = assemble(source, CAVES[stage], symbols, Path(tmp))
            limit = CAVE_SIZE_BIG if stage == 5 else CAVE_SIZE
            if len(code) > limit:
                raise SystemExit(f'Stage {stage} code is too large ({len(code):#x} > {limit:#x})')
            data[file_offset(CAVES[stage]):file_offset(CAVES[stage]) + len(code)] = code
    for site, stage, _ in sites:
        struct.pack_into('<I', data, file_offset(site), branch(site, CAVES[stage]))
    if os.environ.get("VECTOR_TRAP"):
        # Assemble the handler at VECTOR_BASE and define vec_base for the stage 2 cave.
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "vec.S"
            src.write_text(VECTOR_HANDLER)
            obj = Path(tmp) / "vec.o"
            elf = Path(tmp) / "vec.elf"
            binf = Path(tmp) / "vec.bin"
            subprocess.run([find_tool("clang"), "--target=aarch64-none-elf", "-c", str(src), "-o", str(obj)], check=True)
            subprocess.run([find_tool("ld.lld"), f"-Ttext={VECTOR_BASE:#x}", "-e", "_start", str(obj), "-o", str(elf)], check=True)
            subprocess.run([find_tool("llvm-objcopy"), "-O", "binary", str(elf), str(binf)], check=True)
            blob = binf.read_bytes()
        # The 16 slots take 0x400 bytes and the handler follows them, so the whole
        # blob is what must fit the zero run. VECTOR_BASE 0x…7530800 has 0x801 bytes
        # of zero before the run ends at 0x…7531001.
        if len(blob) > 0x800:
            raise SystemExit(f"vector table is {len(blob):#x} bytes, expected <= 0x800")
        off = file_offset(VECTOR_BASE)
        if any(data[off:off + len(blob)]):
            raise SystemExit(f"vector padding at {VECTOR_BASE:#x} is not empty")
        data[off:off + len(blob)] = blob
        description += f", vector handler at {VECTOR_BASE:#x} ({len(blob):#x} bytes)"
    if args.panic_screen:
        # Right after the last probe cave in use, so the padding is shared as tightly as possible.
        PANIC_CAVE = max(CAVES[stage] for _, stage, _ in sites) + CAVE_SIZE
        if word(PANIC_VA) in (0, 0xFFFFFFFF) or any(data[file_offset(PANIC_CAVE):file_offset(PANIC_CAVE_END)]):
            raise SystemExit('panic() or the panic screen padding is not as expected')
        with tempfile.TemporaryDirectory() as tmp:
            # The C source normally sits beside this script under a full UniXNU checkout.
            # CI keeps it in patches/, so honour PANIC_SCREEN_C when set.
            panic_c = Path(os.environ.get("PANIC_SCREEN_C") or (ROOT / 'scripts' / 'xnu-panic-screen.c'))
            if not panic_c.exists():
                raise SystemExit("panic screen source not found: %s (set PANIC_SCREEN_C)" % panic_c)
            print("panic screen source:", panic_c)
            code, load, entry = assemble_c(panic_c, PANIC_CAVE, Path(tmp), kernel_names)
            common_entry = panic_common_entry(Path(tmp), code, load)
        if load + len(code) > PANIC_CAVE_END:
            raise SystemExit(f'panic screen is {len(code):#x} bytes at {load:#x}, the padding ends at {PANIC_CAVE_END:#x}')
        if any(data[file_offset(load):file_offset(load) + len(code)]):
            raise SystemExit(f'Padding at {load:#x} is not empty')
        data[file_offset(load):file_offset(load) + len(code)] = code
        struct.pack_into('<I', data, file_offset(PANIC_VA), branch(PANIC_VA, entry))
        common = kernel_names.get('_panic_trap_to_debugger')
        if common is None or word(common) in (0, 0xFFFFFFFF):
            raise SystemExit('Common panic funnel is missing; refuse a partially covered panic screen')
        struct.pack_into('<I', data, file_offset(common), branch(common, common_entry))
        description += f', panic screen ({len(code):#x} bytes at {entry:#x}; common funnel at {common:#x})'
    args.kernel.write_bytes(data)
    print(f'patched {args.kernel.name}: stage 1 blue bar, stage 2 magenta bar, {description}')

if __name__ == '__main__':
    main()
