
import sys
p = sys.argv[1]
t = open(p, encoding='utf-8').read()

# Replace the stock SOURCES[1] (which dereferences boot_args via x0) with a probe that
# paints a range using only x14/x15/w17, prepared by DarwinEnter before the branch.
old = '''    1: ".text\\n.global _start\\n_start:\\n" + PAINT.format(args='x0', band=1, lo='0x00FF', hi='0xFF00') + "  b target\\n",'''
new = '''    1: ".text\\n.global _start\\n_start:\\n"
       "1:\\n"
       "  stp w17, w17, [x14], #8\\n"
       "  cmp x14, x15\\n"
       "  b.lo 1b\\n"
       "  dsb sy\\n"
       "2:\\n"
       "  b 2b\\n",'''
assert old in t, 'SOURCES[1] pattern not found'
t = t.replace(old, new, 1)
open(p, 'w', encoding='utf-8').write(t)
print('stage-1 cave replaced: paints [x14,x15) with w17, no boot_args read')
