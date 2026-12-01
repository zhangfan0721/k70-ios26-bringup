
import sys
p = sys.argv[1]
t = open(p, encoding='utf-8').read()

# After build-stage1-board2.py the stage-1 source is a guarded multi-line block that
# still dereferences boot_args (x0). Replace the whole block with a probe that paints
# [x14,x15) using w17 and never touches boot_args.
old = '''    1: (".text\\n.global _start\\n_start:\\n"
        "  ldr x1, [x0, #0x28]\\n"
        "  cbz x1, target\\n"
        "  ldr x2, [x0, #0x38]\\n"
        "  ldr x3, [x0, #0x48]\\n"
        "  mul x2, x2, x3\\n"
        "  lsr x2, x2, #4\\n"
        "  bic x2, x2, #7\\n"
        "  cbz x2, target\\n"
        + PAINT.format(args='x0', band=1, lo='0x00FF', hi='0xFF00')
        + "  b target\\n"),'''
new = '''    1: (".text\\n.global _start\\n_start:\\n"
        "1:\\n"
        "  stp w17, w17, [x14], #8\\n"
        "  cmp x14, x15\\n"
        "  b.lo 1b\\n"
        "  dsb sy\\n"
        "2:\\n"
        "  b 2b\\n"),'''
assert old in t, 'guarded SOURCES[1] block not found'
t = t.replace(old, new, 1)
open(p, 'w', encoding='utf-8').write(t)
print('stage-1 cave replaced: paints [x14,x15) with w17, no boot_args read')
