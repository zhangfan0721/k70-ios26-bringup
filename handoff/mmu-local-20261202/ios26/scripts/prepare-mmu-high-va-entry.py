#!/usr/bin/env python3
"""Offline V103/V104: native RET -> _arm_init entry or stack prologue -> screen witness.
No stack accesses in the probe; branch to the PA-equal alias before clearing M.
A terminal yellow (V103) or white (V104) band is painted after all guards pass.
"""
import argparse
import importlib.util
import json
from pathlib import Path
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / 'evidence/mmu-local-20261202/controls'
NAME = 'V103-high-va-entry'
ARM_INIT = 0xfffffff007c03fbc
NATIVE_RET = 0xfffffff007533450
CAVE_SIZE = 0x90
KERNEL_PATH = 'EFI/UniXNU/Payloads/kernel.macho'


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stack-prologue', action='store_true', help='build V104 instead of V103')
    stack = parser.parse_args().stack_prologue
    name = 'V104-arm-init-stack' if stack else NAME
    patch_va = ARM_INIT+0x24 if stack else ARM_INIT+4
    # V104 uses white rather than V103 yellow, with the same renderer and guards.
    color_lo = '0xffff' if stack else '0xff00'
    b = load('builder', ROOT / 'scripts/prepare-mmu-controls.py')
    m = load('probe', ROOT / 'patches/patch-xnu-entry-probe.py')
    raw = (DEST / 'V99-on-5s.img').read_bytes()
    old = (DEST / 'V99-on-5s.macho').read_bytes()
    assert b.sha(raw) == '5051ede44fc3602cf953b34aa16d0b1b4d8967bd2d9624b510eecdd89947e2d6'
    assert b.sha(old) == 'd24a36845f936bf3316313608d10da21ec8ee940e620242435bfc9fe9d043a30'
    assert m.kernel_symbols(DEST / 'V99-on-5s.macho')[ARM_INIT] == '_arm_init'
    for va, word in {
        b.MSR: 0xd5181000, b.ISB: 0xd5033fdf, b.RETURN: b.branch(b.RETURN, b.ISB),
        b.AFTER: b.branch(b.AFTER, b.CAVE), NATIVE_RET: 0xd65f03c0,
        ARM_INIT: 0xd503237f, ARM_INIT+4: 0xd10343ff, ARM_INIT+8: 0xa9076ffc,
        0xfffffff007533448: 0x8b160280, 0xfffffff00753344c: 0xcb170000,
        0xfffffff0075330cc: 0x8b1603de, 0xfffffff0075330d0: 0xcb1703de,
    }.items():
        assert b.word(old, va) == word, hex(va)
    prologue = (0xd503237f, 0xd10343ff, 0xa9076ffc, 0xa90867fa, 0xa9095ff8,
                0xa90a57f6, 0xa90b4ff4, 0xa90c7bfd, 0x910303fd)
    assert tuple(b.word(old, ARM_INIT+4*i) for i in range(len(prologue))) == prologue
    assert b.word(old, ARM_INIT+0x24) == 0xaa0003f3  # mov x19,x0; before first global read.
    start = b.off(b.CAVE)
    assert old[start+0x60:start+CAVE_SIZE] == bytes(CAVE_SIZE-0x60)

    source = '''.text
.global _start
_start:
  adr x7, _start
  tbz x7, #63, .Lpark
  adr x16, .Lphysical
  sub x16, x16, x22
  add x16, x16, x23
  tbnz x16, #63, .Lpark
  br x16
.Lphysical:
  bti jc
  adr x7, .Lphysical
  tbnz x7, #63, .Lpark
  mrs x7, SCTLR_EL1
  tbz x7, #0, .Lpark
  bic x7, x7, #1
  dsb sy
  msr SCTLR_EL1, x7
  isb
''' + m.PAINT.format(args='x20', band=3, lo=color_lo, hi='0xffff') + '''.Lpark:
  wfe
  b .Lpark
'''
    with tempfile.TemporaryDirectory() as tmp:
        code = m.assemble(source, b.CAVE, {}, Path(tmp))
    assert len(code) == 132 <= CAVE_SIZE, len(code)

    kernel = bytearray(old)
    struct.pack_into('<I', kernel, b.off(b.AFTER), 0xd2a00600)  # Native mov x0,#0x300000.
    struct.pack_into('<I', kernel, b.off(patch_va), b.branch(patch_va, b.CAVE))
    if stack:
        assert tuple(b.word(kernel, ARM_INIT+4*i) for i in range(len(prologue))) == prologue
    kernel[start:start+CAVE_SIZE] = code.ljust(CAVE_SIZE, b'\x00')
    assert len(kernel) == len(old)
    changes = {i for i, (a, c) in enumerate(zip(old, kernel)) if a != c}
    allowed = set(range(start, start+CAVE_SIZE))
    for va in (b.AFTER, patch_va):
        allowed.update(range(b.off(va), b.off(va)+4))
    assert changes <= allowed
    assert b.word(kernel, NATIVE_RET) == 0xd65f03c0 and b.word(kernel, ARM_INIT) == 0xd503237f

    page = struct.unpack_from('<I', raw, 36)[0]
    fw_size = struct.unpack_from('<I', raw, 8)[0]
    fat_size = struct.unpack_from('<I', raw, 16)[0]
    offset = page + ((fw_size+page-1)//page)*page
    baseline_fat = raw[offset:offset+fat_size]
    fat = b.Fat32(baseline_fat)
    assert fat.read(KERNEL_PATH) == old
    new_fat = fat.replace_same_size(KERNEL_PATH, kernel)
    image = bytearray(raw)
    image[offset:offset+fat_size] = new_fat
    image[576:608] = b.boot_id(image)
    assert len(image) == len(raw) and image[:576] == raw[:576]
    assert image[608:offset] == raw[608:offset] and image[offset+fat_size:] == raw[offset+fat_size:]

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        trees = []
        for label, data in [('old', baseline_fat), ('new', new_fat)]:
            ff, tree = tmp / (label+'.fat'), tmp / label
            ff.write_bytes(data)
            tree.mkdir()
            subprocess.run(['mcopy', '-s', '-i', str(ff), '::*', str(tree)], check=True)
            trees.append({str(p.relative_to(tree)): b.sha(p.read_bytes()) for p in tree.rglob('*') if p.is_file()})
        assert trees[0].keys() == trees[1].keys()
        assert [p for p in trees[0] if trees[0][p] != trees[1][p]] == [KERNEL_PATH]
        assert trees[1][KERNEL_PATH] == b.sha(kernel)

    if stack:
        v103 = (DEST / (NAME+'.macho')).read_bytes()
        assert b.sha(v103) == '439e7959fe82cdcd095f941b0d527986d81f03f453d4282eb07ddf7a34f98122'
        permitted = {b.off(ARM_INIT+4), b.off(patch_va), start+0x64}
        assert {i & ~3 for i, (a, c) in enumerate(zip(v103, kernel)) if a != c} == permitted
    ip, kp = (DEST / (name+ext) for ext in ('.img', '.macho'))
    for p, data in [(ip, image), (kp, kernel), (DEST/(name+'.S'), source.encode())]:
        if p.exists():
            assert p.read_bytes() == data, f'Existing output differs: {p}'
        else:
            p.write_bytes(data)
    for label, lo, hi in [('cave', b.CAVE, b.CAVE+CAVE_SIZE), ('ret', b.AFTER, NATIVE_RET+4), ('entry', ARM_INIT, patch_va+8 if stack else ARM_INIT+12)]:
        text = subprocess.check_output(['llvm-objdump','-d','--mattr=+bti,+pauth','--start-address='+hex(lo),'--stop-address='+hex(hi),kp], text=True)
        (DEST/f'{name}-{label}-disassembly.txt').write_text(text)
    v = {
        'name': name, 'mode': 'arm-init-stack' if stack else 'high-va-entry', 'delay_seconds': 0, 'image': str(ip.relative_to(ROOT)),
        'sha256': b.sha(image), 'kernel_sha256': b.sha(kernel), 'bytes': len(image), 'code_bytes': len(code),
        'native_isb': hex(b.ISB), 'native_ret': hex(NATIVE_RET), 'ret_target': hex(ARM_INIT),
        'entry_patch': hex(patch_va), 'kernel_diff_bytes_from_v99_on5': len(changes),
        'expected_terminal_behavior': 'screen_halt', 'observation_window_s': 30, 'no_automatic_reset': True,
        'band3': ('white after native stack prologue and high-PC, PA-equal-alias, and M=1 checks' if stack else 'yellow after native RET target/PACIBSP and high-PC, PA-equal-alias, and M=1 checks'),
        'independent_fat_all_files_verified': True, 'header_id_correct': image[576:608] == b.boot_id(image),
    }
    report = {'baseline_boot_sha256': b.sha(raw), 'baseline_kernel_sha256': b.sha(old), 'variants': [v], 'device_execution': 'NOT RUN', 'limits': 'Yellow confirms the instrumented high-VA target path only; it stops before the stack prologue. No yellow does not isolate a fault.'}
    if stack:
        v['native_prologue_words'] = len(prologue)
        report['limits'] = 'White confirms the native stack prologue executed in this trial; the probe stops before the first global read. No white does not isolate a fault.'
    manifest = 'arm-init-stack-manifest.json' if stack else 'high-va-entry-manifest.json'
    (DEST/manifest).write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
