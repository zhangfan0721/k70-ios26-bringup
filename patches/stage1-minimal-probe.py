
import sys
p = sys.argv[1]
t = open(p, encoding='utf-8').read()

# Replace the guarded SOURCES[1] block. The new cave:
#   1) paints [x14,x15) red with w17  -> proves entry+cave fetch and framebuffer write
#   2) tries the boot_args read       -> if it returns, paints [x24,x25) cyan
#   3) stops
# Registers are supplied by DarwinEnter before the branch; boot_args is x23.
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
        "  mov x9, x14\\n"
        "1:\\n"
        "  stp w17, w17, [x9], #8\\n"
        "  cmp x9, x15\\n"
        "  b.lo 1b\\n"
        "  dsb sy\\n"
        "  movz w10, #0xffff\\n"
        "  movk w10, #0xff00, lsl #16\\n"
        "  ldr w11, [x23, #0x28]\\n"
        "  mov x9, x24\\n"
        "2:\\n"
        "  stp w10, w10, [x9], #8\\n"
        "  cmp x9, x25\\n"
        "  b.lo 2b\\n"
        "  dsb sy\\n"
        "3:\\n"
        "  b 3b\\n"),'''
assert old in t, 'guarded SOURCES[1] block not found'
t = t.replace(old, new, 1)
open(p, 'w', encoding='utf-8').write(t)
print('stage-1 cave: paints red, then tries boot_args read, cyan only if it returns')
