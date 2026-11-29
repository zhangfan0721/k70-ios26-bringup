#!/bin/bash
cd "/mnt/d/DeepSeek Harness/XUNiosK70/ios26" || exit 1
export AEA_LZFSE_LIB="$PWD/liblzfse-local/usr/lib/x86_64-linux-gnu/liblzfse.so.1"
rm -f ipsw-out/os.dmg
echo "start $(date +%H:%M:%S)"
python3 aea.py "ipsw-out/094-96558-090.dmg.aea" "ipsw-out/os.dmg" 2>&1
echo "EXIT=$? $(date +%H:%M:%S)"
ls -lh ipsw-out/os.dmg 2>/dev/null