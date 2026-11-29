#!/bin/bash
cd "/mnt/d/DeepSeek Harness/XUNiosK70/ios26" || exit 1
export AEA_LZFSE_LIB="$PWD/liblzfse-local/usr/lib/x86_64-linux-gnu/liblzfse.so.1"
rm -f ipsw-out/systemos.dmg
echo "start $(date +%H:%M:%S)"
python3 aea.py "ipsw-out/094-95851-092.dmg.aea" "ipsw-out/systemos.dmg" 2>&1
echo "EXIT=$? $(date +%H:%M:%S)"
ls -lh ipsw-out/systemos.dmg 2>/dev/null