#!/usr/bin/env python3
"""Generate the UniXNU os profile for iPhone18,3 / iOS 26.6.2 (23G90).

Input:  the JSON that extract-iphone18-3-profile.py prints
Output: profiles/os/ios-26.6.2-23G90-iphone18,3/profile.toml

The template is profiles/os/ipados-26.5.2-23F84/profile.toml: same XNU
(12377.121.6), same Darwin (25.5.0), same source pins. Only the donor
identity, the IPSW inputs and the root image pins change.
"""
import argparse
import json
import re
import sys
from pathlib import Path

NAME = "ios-26.6.2-23G90-iphone18,3"
PRODUCT = "iPhone18,3"
DEVICE_CLASS = "v57ap"      # iPhone 17 Pro (NOT d93ap -- that is the plain iPhone 17)
BOARD = "D93"          # iPhone 17 Pro
BOARD_COMPAT = "D93AP"


def replace_key(text, key, value, section=None):
    """Replace '"key" = <anything>' possibly only inside [section]."""
    pattern = re.compile(r'^("?' + re.escape(key) + r'"?)\s*=\s*.*$', re.M)
    if section is None:
        new, n = pattern.subn(f'"{key}" = {value}' if not value.startswith('[') else f'"{key}" = {value}', text, count=1)
        return new if n else text
    # section-scoped
    start = text.find(section)
    if start < 0:
        return text
    end = text.find('\n[', start + len(section))
    if end < 0:
        end = len(text)
    block = text[start:end]
    block2, n = pattern.subn(f'"{key}" = {value}', block, count=1)
    return text[:start] + block2 + text[end:]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("info", type=Path, help="JSON from extract-iphone18-3-profile.py")
    ap.add_argument("template", type=Path, help="profile.toml of ipados-26.5.2-23F84")
    ap.add_argument("out", type=Path, help="output profile.toml")
    ap.add_argument("--unwrapped-kernelcache", type=Path, default=None,
                    help="the decompressed arm64 Mach-O (IM4P payload -> LZFSE -> arm64 slice). "
                         "Required for kernelcache_sha256; the BuildManifest Digest is not it.")
    args = ap.parse_args()

    info = json.loads(args.info.read_text())
    t = args.template.read_text()

    ident = info["identity"]
    comps = info["components"]
    man = info["manifest"]

    # ---- ["os"] ----
    t = replace_key(t, "name", f'"{NAME}"', '["os"]')
    t = replace_key(t, "ios_version", f'"{man["ProductVersion"]}"', '["os"]')

    # ---- ["ipsw"] ----
    t = replace_key(t, "product", f'"{PRODUCT}"', '["ipsw"]')
    t = replace_key(t, "version", f'"{man["ProductVersion"]}"', '["ipsw"]')
    t = replace_key(t, "build", f'"{man["ProductBuildVersion"]}"', '["ipsw"]')
    t = replace_key(t, "device_class", f'"{DEVICE_CLASS}"', '["ipsw"]')
    t = replace_key(t, "chip_id", str(ident["ApChipID"]), '["ipsw"]')
    t = replace_key(t, "board_id", str(ident["ApBoardID"]), '["ipsw"]')

    # ---- ["kernel"."prelink"] ----
    # kernelcache_sha256 pins the DECOMPRESSED arm64 Mach-O, not the IM4P and not
    # the BuildManifest Digest. scripts/unixnu/ipsw.py:kernelcache() writes that
    # Mach-O to out/ipsw/kernelcache.decompressed and checks the pin against it;
    # scripts/unixnu/kernel.py re-checks it before the prelink runs.
    # So the value has to come from the same unwrap, never from ["components"].
    kc = comps.get("KernelCache", {})
    kc_sha256 = None
    unwrapped = args.unwrapped_kernelcache
    if unwrapped is not None:
        import hashlib
        data = unwrapped.read_bytes()
        if data[:4] != b"\xcf\xfa\xed\xfe":
            sys.exit(f"{unwrapped}: not a 64-bit little-endian Mach-O ({data[:4].hex()})")
        kc_sha256 = hashlib.sha256(data).hexdigest()
        t = replace_key(t, "kernelcache_sha256", f'"{kc_sha256}"', '["kernel"."prelink"]')
    elif kc.get("Digest"):
        sys.exit(
            "refusing to write kernelcache_sha256 from the BuildManifest Digest:\n"
            f"  the Digest is a {len(kc['Digest']) * 4}-bit hash of a different stage\n"
            "  pass --unwrapped-kernelcache PATH (the output of the IM4P+LZFSE unwrap)"
        )

    # ---- ["adt"] ----
    t = replace_key(t, "model", f'"{PRODUCT}"', '["adt"."root"."string"]')
    t = replace_key(t, "target-type", f'"{BOARD}"', '["adt"."root"."string"]')
    t = replace_key(t, "compatible", f'"{BOARD_COMPAT}"', '["adt"."root"."string"]')

    # ---- [root] (only if the dmgs were parsed) ----
    if "root_images" in info:
        # UUIDs need APFS parsing; leave a marker the caller fills in
        pass

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(t)
    print(f"wrote {args.out}")
    print(f"  product      {PRODUCT}")
    print(f"  build        {man['ProductBuildVersion']}")
    print(f"  device_class {DEVICE_CLASS}")
    print(f"  chip_id      {ident['ApChipID']}")
    print(f"  board_id     {ident['ApBoardID']}")
    if kc_sha256:
        print(f"  kernelcache  {kc_sha256[:32]}...  (sha256 of the decompressed Mach-O)")
    if kc.get("Digest"):
        print(f"  manifest Digest {kc['Digest'][:32]}...  (NOT the pin; different stage)")
    print()
    print("STILL MANUAL (needs the decrypted dmgs):")
    print("  [root] os_volume_uuid / os_image_sha256")
    print("  [root] systemos_volume_uuid / systemos_image_sha256")
    print("  [payload.adt] root_match_volume_uuid")


if __name__ == "__main__":
    main()
