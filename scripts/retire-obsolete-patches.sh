#!/bin/bash
# Retire the MuPatches that upstream Mu_Basecore has already absorbed.
#
# AsmMacroLib.patch was written against a Mu_Basecore predating commit
# 701605fd50 (2026-10-22, "Use PE Friendly Section Syntax"). That commit gave PE
# targets `.text$<name>`, which is exactly the segment merging the patch was
# added for, so the patch is obsolete as well as unappliable. It cannot simply be
# deleted: build_uefi.py's handle_git_patch() returns False for a missing file and
# the caller exits 1. The name has to leave build_uefi.py's two hard-coded lists.
#
# This script insists on changing exactly two lists and on keeping the remaining
# four patch names in their original order, so an upstream restructure is
# reported instead of silently accepted.
set -euo pipefail
cd "${1:-uefi-vermeer}"

RETIRE="${RETIRE_PATCHES:-AsmMacroLib.patch}"
KEEP="${KEEP_PATCHES:-Auth-Service.patch Boot-Manager.patch Timer.patch Usb-Bus.patch}"

echo "=== before ==="
grep -n "for patch_name in" build_uefi.py
BEFORE_COUNT=$(grep -c "for patch_name in" build_uefi.py || true)
echo "patch lists found: $BEFORE_COUNT"
test "$BEFORE_COUNT" -eq 2 || { echo "expected exactly 2 patch lists, found $BEFORE_COUNT"; exit 1; }

python3 - "$RETIRE" <<'PY'
import re, sys
from pathlib import Path

retire = set(sys.argv[1].split())
p = Path("build_uefi.py")
src = p.read_text()

pattern = re.compile(r'(for patch_name in \[)([^\]]*)(\])')
changed = 0

def repl(m):
    global changed
    names = [n.strip().strip(chr(34)).strip(chr(39))
             for n in m.group(2).split(",") if n.strip()]
    removed = [n for n in names if n in retire]
    if not removed:
        return m.group(0)
    changed += 1
    kept = [n for n in names if n not in retire]
    return m.group(1) + ", ".join(chr(34) + n + chr(34) for n in kept) + m.group(3)

new = pattern.sub(repl, src)
if changed != 2:
    sys.exit("expected 2 lists to change, changed %d" % changed)
p.write_text(new)
print("rewrote %d patch list(s)" % changed)
PY

echo "=== after ==="
grep -n "for patch_name in" build_uefi.py

echo "=== the retired name must be gone ==="
if grep -q "for patch_name in .*AsmMacroLib" build_uefi.py; then
  echo "FAIL: the retired name is still listed"
  exit 1
fi

echo "=== the other four must survive, in order ==="
for want in $KEEP; do
  if ! grep -q "for patch_name in .*\"$want\"" build_uefi.py; then
    echo "FAIL: $want disappeared from the lists"
    exit 1
  fi
  echo "  ok $want"
done

echo "=== order preserved ==="
python3 - <<'PY'
import re
from pathlib import Path
src = Path("build_uefi.py").read_text()
want = ["Auth-Service.patch", "Boot-Manager.patch", "Timer.patch", "Usb-Bus.patch"]
for m in re.finditer(r'for patch_name in \[([^\]]*)\]', src):
    names = [n.strip().strip(chr(34)) for n in m.group(1).split(",") if n.strip()]
    if names != want:
        raise SystemExit("order/content mismatch: %r != %r" % (names, want))
print("both lists are exactly %r" % (want,))
PY

echo "OK"