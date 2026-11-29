#!/bin/bash
# Retire the MuPatches that upstream Mu_Basecore has already absorbed.
#
# AsmMacroLib.patch was written against a Mu_Basecore predating commit
# 701605fd50 (2026-10-22, "Use PE Friendly Section Syntax"). That upstream
# commit added an `#ifdef __ELF__` fork so PE targets use `.text$<name>` and
# segments merge. The project patch instead forces `.text` unconditionally,
# which would break the ELF branch and change nothing for PE. It no longer
# applies: its recorded base blob ccd834359a is gone from the repository.
#
# build_uefi.py cannot simply be given a missing patch file --
# handle_git_patch() returns False when the file is absent, which also exits 1.
# So the name has to leave the two hard-coded lists.
set -euo pipefail
cd "${1:-uefi-vermeer}"

PATCHES_TO_RETIRE="${RETIRE_PATCHES:-AsmMacroLib.patch}"

echo "=== before ==="
grep -n "for patch_name in" build_uefi.py

python3 - "$PATCHES_TO_RETIRE" <<'PY'
import re, sys
from pathlib import Path

retire = set(sys.argv[1].split())
p = Path("build_uefi.py")
src = p.read_text()

pattern = re.compile(r'(for patch_name in \[)([^\]]*)(\])')

def repl(m):
    names = [n.strip().strip(chr(34)).strip(chr(39)) for n in m.group(2).split(",") if n.strip()]
    kept = [n for n in names if n not in retire]
    body = ", ".join(chr(34) + n + chr(34) for n in kept)
    return m.group(1) + body + m.group(3)

new, count = pattern.subn(repl, src)
if count == 0:
    sys.exit("no patch list found in build_uefi.py")
p.write_text(new)
print("rewrote %d patch list(s)" % count)
PY

echo "=== after ==="
grep -n "for patch_name in" build_uefi.py

echo "=== confirm the retired name is gone ==="
if grep -q "for patch_name in .*AsmMacroLib" build_uefi.py; then
  echo "FAIL: AsmMacroLib still listed"
  exit 1
fi
echo "OK"