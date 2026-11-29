#!/bin/bash
cd "/mnt/d/DeepSeek Harness/XUNiosK70/ios26" || exit 1
echo "=== file ==="
file ipsw-out/os.dmg ipsw-out/systemos.dmg 2>/dev/null
echo "=== os.dmg sha384 ==="
python3 -c "
import hashlib
h = hashlib.sha384()
n = 0
with open(\"ipsw-out/os.dmg\",\"rb\") as f:
    while True:
        b = f.read(16<<20)
        if not b: break
        h.update(b); n += len(b)
print(\"bytes :\", n)
print(\"sha384:\", h.hexdigest())
exp = \"e606feed815c06ce7c14648f640107f035d7c6b35b5b7b2ad309f3652a9deae20466c18057fcb29bea8b61afd2b72b08\"
print(\"match :\", h.hexdigest() == exp)"
echo "=== systemos.dmg sha384 ==="
python3 -c "
import hashlib
h = hashlib.sha384()
n = 0
with open(\"ipsw-out/systemos.dmg\",\"rb\") as f:
    while True:
        b = f.read(16<<20)
        if not b: break
        h.update(b); n += len(b)
print(\"bytes :\", n)
print(\"sha256:\", hashlib.sha256(open(\"ipsw-out/systemos.dmg\",\"rb\").read()).hexdigest())"
echo done