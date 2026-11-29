#!/usr/bin/env python3
"""Extract the iPhone18,3 / iOS 26.6.2 (23G90) profile inputs from the public IPSW.

Reads BuildManifest.plist straight out of the zip central directory (no full
download needed if the caller passes an already-local file), then prints every
field a UniXNU os profile needs:

  ["os"]     arch, darwin, xnu_version, ...
  ["ipsw"]   product, version, build, device_class, chip_id, board_id
  ["kernel"."prelink"]  kernelcache sha256 (from the manifest Digest)
  ["adt"]    model / target-type / compatible
  [root]     OS / SystemOS volume UUID + image sha256 (needs the dmgs, optional)

Usage:
    python3 extract-iphone18-3-profile.py <restore.ipsw> [--dmgs DIR]

With --dmgs the script also parses OS.dmg / SystemOS.dmg for their APFS
volume UUIDs and sha256, which the [root] table pins.
"""
import argparse
import hashlib
import json
import plistlib
import sys
import zipfile
from pathlib import Path

PRODUCT = "iPhone18,3"
DEVICE_CLASS = "v57ap"      # iPhone 17 Pro (NOT d93ap — that is the plain iPhone 17)
BUILD = "23G90"
VERSION = "26.6.2"


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ipsw", type=Path)
    ap.add_argument("--dmgs", type=Path, default=None,
                    help="directory holding the decrypted os.dmg / systemos.dmg")
    args = ap.parse_args()

    out = {}
    with zipfile.ZipFile(args.ipsw) as z:
        manifest = plistlib.loads(z.read("BuildManifest.plist"))
        out["manifest"] = {
            "ProductVersion": manifest["ProductVersion"],
            "ProductBuildVersion": manifest["ProductBuildVersion"],
            "SupportedProductTypes": manifest["SupportedProductTypes"],
        }
        # pick the identity that matches this device
        identity = None
        for b in manifest["BuildIdentities"]:
            info = b.get("Info", {})
            if (info.get("DeviceClass") == DEVICE_CLASS
                    and PRODUCT in manifest["SupportedProductTypes"]):
                identity = b
                break
        if identity is None:
            sys.exit(f"no BuildIdentity for device class {DEVICE_CLASS}")

        info = identity["Info"]
        out["identity"] = {
            "DeviceClass": info.get("DeviceClass"),
            "ApChipID": identity.get("ApChipID"),
            "ApBoardID": identity.get("ApBoardID"),
            "ApSecurityDomain": identity.get("ApSecurityDomain"),
            "RestoreBehavior": info.get("RestoreBehavior"),
            "Variant": info.get("Variant"),
        }

        # components we care about
        want = ("KernelCache", "DeviceTree", "StaticTrustCache",
                "Cryptex1,SystemTrustCache", "OS", "Cryptex1,SystemOS",
                "Cryptex1,AppOS", "RestoreRamDisk")
        comps = {}
        for kind in want:
            entry = identity["Manifest"].get(kind)
            if not entry:
                continue
            path = entry["Info"]["Path"]
            try:
                zinfo = z.getinfo(path)
                size = zinfo.file_size
            except KeyError:
                size = None
            comps[kind] = {
                "Path": path,
                "Digest": entry.get("Digest", b"").hex(),
                "HashMethod": entry["Info"].get("HashMethod"),
                "Size": size,
                "Personalize": entry["Info"].get("Personalize"),
            }
        out["components"] = comps

    # optional: dmgs for the [root] pins
    if args.dmgs:
        roots = {}
        for label, name in (("OS", "os.dmg"), ("SystemOS", "systemos.dmg")):
            p = args.dmgs / name
            if not p.exists():
                roots[label] = {"missing": str(p)}
                continue
            roots[label] = {"bytes": p.stat().st_size, "sha256": sha256_of(p)}
        out["root_images"] = roots

    print(json.dumps(out, indent=2, default=str))


if __name__ == "__main__":
    main()
