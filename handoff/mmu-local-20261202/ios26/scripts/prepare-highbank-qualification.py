#!/usr/bin/env python3
"""Prepare, but do not apply, a conservative high-bank source correction for the next firmware build."""
import difflib,hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'evidence/mmu-local-20261202/global-handoff-20261203'
comparison=json.loads((OUT/'memory-map-comparison.json').read_text())
high=next(x for x in comparison['conventional_claims_outside_live_memory_reg'] if x['name']=='DRAM bank 1 low')
low=next(x for x in comparison['conventional_claims_outside_live_memory_reg'] if x['name']=='DRAM gap 0xE671D000')
assert high['packaged_conventional_system_memory'] and len(high['packaged_base_size_pair_offsets'])==3
assert not low['packaged_conventional_system_memory']
assert all(d['resource_type']==5 and d['efi_memory_type']==0 for d in low['packaged_descriptor_interpretations'])
assert high['not_listed_in_live_memory_reg']==[{'start':'0x8b9d00000','end_exclusive':'0x8b9f00000','bytes':2097152}]
source=ROOT/'uefi-vermeer/Platforms/Xiaomi/vermeerPkg/Library/MemoryMapLib/MemoryMapLib.c';old=source.read_text()
assert hashlib.sha256(source.read_bytes()).hexdigest()==comparison['source_sha256']
a='  {"DRAM bank 1 low", 0x880000000, 0x3B300000, AddMem, SYS_MEM, SYS_MEM_CAP, Conv, WRITE_BACK_XN},'
b='  // K70 live memory/reg ends this run at 0x8B9D00000; do not span the omitted 2 MiB.\n'+a.replace('0x3B300000','0x39D00000')
assert old.count(a)==1;new=old.replace(a,b)
path='Platforms/Xiaomi/vermeerPkg/Library/MemoryMapLib/MemoryMapLib.c'
patch=''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile='a/'+path,tofile='b/'+path))
output=OUT/'qualify-highbank-live-fdt.patch';output.write_text(patch)
subprocess.run(['git','apply','--check',str(output)],cwd=ROOT/'uefi-vermeer',check=True)
report={'source_patch':output.name,'git_apply_check':True,'patch_applied':False,'firmware_rebuilt':False,'device_tested':False,'old_high_bank_bytes':hex(0x3b300000),'candidate_high_bank_bytes':hex(0x39d00000),'excluded_gap_bytes':0x200000,'temporarily_unadvertised_valid_tail_bytes':0x1400000,'kernel_owned_window_unchanged':comparison['current_owned_window'],'retain_existing_low_gap_reservation':True,'limits':'Conservative input-qualification experiment, not a confirmed boot-cause repair. Keep the existing CI low-gap reservation; do not replace a build tree with the older local source snapshot.'}
(OUT/'highbank-qualification-candidate.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
