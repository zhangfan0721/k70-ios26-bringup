#!/usr/bin/env python3
"""Correct APFS nx_superblock field offsets.

obj_phys_t is 32 bytes:
  0x00 o_cksum[8]  0x08 o_oid u64  0x10 o_xid u64
  0x18 o_type u32  0x1C o_subtype u32

nx_superblock continues:
  0x20 nx_magic[4]       'NXSB'
  0x24 nx_block_size u32
  0x28 nx_block_count u64
  0x30 nx_features u64
  0x38 nx_readonly_compatible_features u64
  0x40 nx_incompatible_features u64
  0x48 nx_uuid[16]
  0x58 nx_next_oid u64
  0x60 nx_next_xid u64
  0x68 nx_xp_desc_blocks u32
  0x6C nx_xp_data_blocks u32
  0x70 nx_xp_desc_base u64
  0x78 nx_xp_data_base u64
  0x80 nx_xp_desc_next u32
  0x84 nx_xp_data_next u32
  0x88 nx_xp_desc_index u32
  0x8C nx_xp_desc_len u32
  0x90 nx_xp_data_index u32
  0x94 nx_xp_data_len u32
  0x98 nx_spaceman_oid u64
  0xA0 nx_omap_oid u64
  0xA8 nx_reaper_oid u64
  0xB0 nx_test_type u32
  0xB4 nx_max_file_systems u32
  0xB8 nx_fs_oid[100] u64   -> 0xB8 + 800 = 0x3D8
  0x3D8 nx_fs_cnt u32
"""
import sys, struct, json, uuid as U
from pathlib import Path

def main(path):
    p = Path(path)
    with open(p, "rb") as f:
        head = f.read(4096)
    if head[0x20:0x24] != b"NXSB":
        sys.exit("not NXSB")

    block_size, = struct.unpack_from("<I", head, 0x24)
    block_count, = struct.unpack_from("<Q", head, 0x28)
    nx_uuid = head[0x48:0x58]
    max_fs, = struct.unpack_from("<I", head, 0xB4)
    fs_cnt, = struct.unpack_from("<I", head, 0x3D8)
    oids = list(struct.unpack_from("<" + "Q" * min(max(fs_cnt, 1), 100), head, 0xB8))

    out = {
        "path": str(p),
        "bytes": p.stat().st_size,
        "block_size": block_size,
        "block_count": block_count,
        "container_uuid": str(U.UUID(bytes=nx_uuid)),
        "nx_max_file_systems": max_fs,
        "nx_fs_cnt": fs_cnt,
        "volumes": [],
    }

    with open(p, "rb") as f:
        for i, oid in enumerate(oids[:fs_cnt]):
            off = oid * block_size
            if off + 4096 > p.stat().st_size:
                continue
            f.seek(off)
            blk = f.read(4096)
            if blk[0x20:0x24] != b"APSB":
                out["volumes"].append({"i": i, "oid": oid, "magic": blk[0x20:0x24].hex()})
                continue
            # apfs_superblock: apfs_magic @0x20, apfs_fs_index u32 @0x24,
            # apfs_features @0x28, apfs_ro_compat @0x30, apfs_incompat @0x38,
            # apfs_unmount_time u64 @0x40, apfs_fs_reserve_block_count u64 @0x48,
            # apfs_fs_quota_block_count u64 @0x50, apfs_fs_alloc_count u64 @0x58,
            # apfs_meta_crypto @0x60 (wrapped_meta_crypto_state_t, 40 bytes),
            # apfs_root_tree_type @0x88 u32,
            # ...  apfs_vol_uuid is at 0x240 in newer layouts; dump nearby UUIDs
            cands = {}
            for o in (0x60, 0x240, 0x250, 0x260, 0x270, 0x280, 0x290):
                b = blk[o:o+16]
                if len(b) == 16 and b.count(0) < 12 and len(set(b)) > 8:
                    try:
                        cands[f"0x{o:x}"] = str(U.UUID(bytes=b))
                    except Exception:
                        pass
            out["volumes"].append({"i": i, "oid": oid, "offset": off, "uuid_candidates": cands})
    print(json.dumps(out, indent=2))

if __name__ == "__main__":
    main(sys.argv[1])
