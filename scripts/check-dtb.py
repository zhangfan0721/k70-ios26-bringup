#!/usr/bin/env python3
"""Assert the board DTB carries the splash_region the ABL keeps scanning out."""
import re, sys
from pathlib import Path

dts = Path(sys.argv[1]).read_text()
names = re.findall(r"^\s*((?:cont_)?splash_region)\s*(?:@[0-9a-fA-F]+)?\s*\{", dts, re.M)
print("candidate nodes:", names)
if not names:
    sys.exit("splash_region node missing -> ABL powers the panel off")

ok = False
for name in sorted(set(names)):
    m = re.search(r"^\s*" + name + r"\s*\{([^}]*)\}", dts, re.M | re.S)
    if not m:
        continue
    body = m.group(1)
    r = re.search(r"reg\s*=\s*<([^>]*)>", body)
    if not r:
        print(f"  {name}: no reg property")
        continue
    vals = [int(x, 0) for x in r.group(1).split()]
    if len(vals) < 4:
        print(f"  {name}: reg has {len(vals)} cells, expected 4")
        continue
    base = (vals[0] << 32) | vals[1]
    size = (vals[2] << 32) | vals[3]
    label = re.search(r'label\s*=\s*"([^"]*)"', body)
    print(f"  {name}: base={base:#x} size={size:#x} label={label.group(1) if label else None}")
    if base == 0xB8000000 and size == 0x2B00000:
        ok = True

if not ok:
    sys.exit("no splash_region with base 0xB8000000 and size 0x2b00000")
print("splash_region matches the ABL Display Reserved window")