#!/bin/bash
cd "/mnt/d/DeepSeek Harness/XUNiosK70/ios26" || exit 1
python3 - <<"PY"
import hashlib, json
out = {}
for name, path in (("OS", "ipsw-out/os.dmg"), ("SystemOS", "ipsw-out/systemos.dmg")):
    h256 = hashlib.sha256()
    h384 = hashlib.sha384()
    n = 0
    with open(path, "rb") as f:
        while True:
            b = f.read(16 << 20)
            if not b: break
            h256.update(b); h384.update(b); n += len(b)
    out[name] = {"bytes": n, "sha256": h256.hexdigest(), "sha384": h384.hexdigest()}
    print(f"{name}: {n} bytes")
    print(f"  sha256 {h256.hexdigest()}")
    print(f"  sha384 {h384.hexdigest()}")
json.dump(out, open("dmg-hashes.json", "w"), indent=2)
print()
print("wrote dmg-hashes.json")
PY