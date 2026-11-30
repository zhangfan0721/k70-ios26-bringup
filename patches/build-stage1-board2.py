
import sys
p = sys.argv[1]
L = open(p, encoding='utf-8').read().split('\n')

# 1) argparse after --no-reset
i = next(i for i,l in enumerate(L) if "'--no-reset'" in l)
L.insert(i+1, "    parser.add_argument('--stage1-only', action='store_true', help='paint only the guarded kernel-entry blue bar')")

# 2) Replace SOURCES[1] with a guarded variant. Find the SOURCES[1] entry (starts with '    1: ".text')
i = next(i for i,l in enumerate(L) if l.strip().startswith('1: ".text') and 'band=1' in l)
# The original entry may span exactly 1 line; replace it with a Python expression list.
new1 = [
'    1: (".text\\n.global _start\\n_start:\\n"',
'        "  ldr x1, [x0, #0x28]\\n"',
'        "  cbz x1, target\\n"',
'        "  ldr x2, [x0, #0x38]\\n"',
'        "  ldr x3, [x0, #0x48]\\n"',
'        "  mul x2, x2, x3\\n"',
'        "  lsr x2, x2, #4\\n"',
'        "  bic x2, x2, #7\\n"',
'        "  cbz x2, target\\n"',
'        + PAINT.format(args=\'x0\', band=1, lo=\'0x00FF\', hi=\'0xFF00\')',
'        + "  b target\\n"),',
]
L[i:i+1] = new1

# 3) sites stage1 only
i = next(i for i,l in enumerate(L) if 'sites = [(ENTRY_VA, 1,' in l)
L[i:i+2] = [
"    if getattr(args, 'stage1_only', False):",
"        sites = [(ENTRY_VA, 1, {'target': START_FIRST_CPU})]",
"        description = 'stage 1 guarded blue bar only'",
"    else:",
"        sites = [(ENTRY_VA, 1, {'target': START_FIRST_CPU}),",
"                 (MMU_ENABLE_VA, 2, {'target': MMU_ENABLE_VA + 4})]",
]

# 4) skip reset chain
i = next(i for i,l in enumerate(L) if l.strip() == 'if args.no_reset:')
L[i] = "    if getattr(args, 'stage1_only', False):\n        pass\n    elif args.no_reset:".replace('\n','\n')

open(p,'w',encoding='utf-8').write('\n'.join(L))
print('stage1 board script updated')
