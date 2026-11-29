import zipfile, hashlib, os
base = "/mnt/d/DeepSeek Harness/XUNiosK70/ios26"
z = zipfile.ZipFile(base + "/ipsw/iPhone18,3_26.6.2_23G90_Restore.ipsw")
want = [
    "Firmware/all_flash/DeviceTree.v57ap.im4p",
    "094-96441-094.dmg",
    "Firmware/094-96558-090.dmg.aea.trustcache",
    "Firmware/094-95851-092.dmg.aea.trustcache",
    "BuildManifest.plist",
]
for n in want:
    if n not in z.namelist():
        print("MISS", n); continue
    out = os.path.join(base, "ipsw-out", os.path.basename(n))
    if os.path.exists(out) and os.path.getsize(out) == z.getinfo(n).file_size:
        print("skip", n, "(already there)")
        continue
    with z.open(n) as s, open(out, "wb") as d:
        while True:
            b = s.read(8 << 20)
            if not b: break
            d.write(b)
    print("ok  ", n, os.path.getsize(out))
