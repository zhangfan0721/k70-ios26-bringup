#!/usr/bin/env python3
"""Search every plist in the kernelcache for _PrelinkInfoDictionary."""
import plistlib, sys
from pathlib import Path

blob = Path(sys.argv[1]).read_bytes()
N = len(blob)
markers = []
start = 0
while True:
    p = blob.find(b"<plist version=", start)
    if p < 0: break
    e = blob.find(b"</plist>", p)
    if e < 0: break
    markers.append((p, e + 8))
    start = e + 8
print(f"found {len(markers)} plists")

best = None
for (a, b) in markers:
    raw = blob[a - len(b'<?xml version="1.0" encoding="UTF-8"?>'):b] if False else blob[a:b]
    clean = raw.replace(b"\x00", b"")
    try:
        obj = plistlib.loads(b"<?xml version=\"1.0\" encoding=\"UTF-8\"?>" + clean)
    except Exception:
        try:
            obj = plistlib.loads(clean)
        except Exception:
            continue
    if isinstance(obj, dict) and "_PrelinkInfoDictionary" in obj:
        pd = obj["_PrelinkInfoDictionary"]
        print(f"  plist at {hex(a)}: {len(pd)} kexts  <-- THE ONE")
        best = pd
        break
    elif isinstance(obj, dict):
        print(f"  plist at {hex(a)}: keys={list(obj.keys())[:5]}")

if not best:
    # secondary: look for the string and parse from a bit before it
    idx = blob.find(b"_PrelinkInfoDictionary")
    print("string at:", hex(idx) if idx >= 0 else "not found")
    if idx >= 0:
        # search backwards for <plist
        a = blob.rfind(b"<plist version=", max(0, idx - 0x400000), idx)
        e = blob.find(b"</plist>", idx)
        print("plist span:", hex(a), hex(e))
        if a >= 0 and e > 0:
            raw = blob[a:e + 8].replace(b"\x00", b"")
            obj = plistlib.loads(raw)
            best = obj.get("_PrelinkInfoDictionary")
            print("kexts:", len(best) if best else 0)

if best:
    print()
    print("=== AppleSecurityExtension ===")
    for k in best:
        if k.get("AppleSecurityExtension"):
            print(" ", k.get("CFBundleIdentifier"),
                  "| addr:", hex(k.get("_PrelinkExecutableLoadAddr", 0)))
    print()
    print("=== AMFI ===")
    for k in best:
        if k.get("CFBundleIdentifier") == "com.apple.driver.AppleMobileFileIntegrity":
            for key, val in sorted(k.items()):
                if isinstance(val, (str, int, bool)):
                    print(f"  {key} = {hex(val) if isinstance(val,int) and val>0x1000 else val}")
            break
