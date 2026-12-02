#!/usr/bin/env python3
"""Advance from V99-on-5s: restore native MMU continuation and witness arm_vm_init return.
Offline only. Uses existing stage3 cave; replays the exact displaced BL before the
same timer. Caller arguments/SP are untouched before BL. No original artifact edits.
"""
import hashlib,importlib.util,json,struct,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'evidence/mmu-local-20261202';DEST=OUT/'controls'
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
b=load('builder',ROOT/'scripts/prepare-mmu-controls.py');m=load('official',ROOT/'patches/patch-xnu-entry-probe.py')
base=DEST/'V99-on-5s.img';raw=base.read_bytes();assert b.sha(raw)=='5051ede44fc3602cf953b34aa16d0b1b4d8967bd2d9624b510eecdd89947e2d6'
pg=struct.unpack_from('<I',raw,36)[0];ks=struct.unpack_from('<I',raw,8)[0];rs=struct.unpack_from('<I',raw,16)[0];ro=pg+((ks+pg-1)//pg)*pg
fat=raw[ro:ro+rs];f=b.Fat32(fat);path='EFI/UniXNU/Payloads/kernel.macho';old=f.read(path)
assert b.sha(old)=='d24a36845f936bf3316313608d10da21ec8ee940e620242435bfc9fe9d043a30'
m.load_segments(old);symbols=m.kernel_symbols(DEST/'V99-on-5s.macho');site,callee=m.find_call(old,symbols,'_arm_init','_arm_vm_init',1)
assert site==0xfffffff007c04a2c and callee==0xfffffff007527b64
original=struct.unpack_from('<I',old,m.file_offset(site))[0];assert original==0x97e48c4e
assert b.word(old,b.AFTER)==b.branch(b.AFTER,b.CAVE)
source=(ROOT/'scripts/mmu-timer-probe.S').read_text().replace('DELAY_SECONDS','5').replace('_start:\n','_start:\n  bl callee\n',1)
with tempfile.TemporaryDirectory() as t:code=m.assemble(source,b.CAVE,{'callee':callee},Path(t))
assert len(code)==84 and len(code)<=0x60
# The first cave instruction must call exactly the displaced native callee.
bl=struct.unpack_from('<I',code)[0];imm=bl&0x3ffffff;imm-=1<<26 if imm&(1<<25) else 0
assert bl>>26==0b100101 and b.CAVE+4*imm==callee
new=bytearray(old);struct.pack_into('<I',new,b.off(b.AFTER),0xd2a00600);struct.pack_into('<I',new,m.file_offset(site),b.branch(site,b.CAVE))
new[b.off(b.CAVE):b.off(b.CAVE)+0x60]=code+bytes(0x60-len(code))
allowed=set(range(b.off(b.AFTER),b.off(b.AFTER)+4))|set(range(m.file_offset(site),m.file_offset(site)+4))|set(range(b.off(b.CAVE),b.off(b.CAVE)+0x60))
diffs=[i for i,(a,c) in enumerate(zip(old,new)) if a!=c];assert set(diffs)<=allowed
for va in [0xfffffff007531488,b.MSR,b.RETURN,b.MMU,b.ISB]:assert b.word(new,va)==b.word(old,va)
newfat=f.replace_same_size(path,new);assert b.Fat32(newfat).read(path)==new
image=bytearray(raw);image[ro:ro+rs]=newfat;image[576:608]=b.boot_id(image)
assert len(image)==len(raw) and image[pg:pg+ks]==raw[pg:pg+ks]
assert image[:576]==raw[:576] and image[608:ro]==raw[608:ro] and image[ro+rs:]==raw[ro+rs:]
name='V100-after-arm-vm-init';kp=DEST/(name+'.macho');ip=DEST/(name+'.img')
for p,data in [(kp,new),(ip,image),(DEST/(name+'.S'),source.encode())]:
    if p.exists():assert p.read_bytes()==data,'Existing output differs: '+str(p)
    else:p.write_bytes(data)
# Independent mtools full-tree readback; exactly one file differs.
with tempfile.TemporaryDirectory() as t:
    temp=Path(t);trees=[]
    for label,blob in [('before',fat),('after',newfat)]:
        fp=temp/(label+'.fat');fp.write_bytes(blob);tree=temp/label;tree.mkdir();subprocess.run(['mcopy','-s','-i',str(fp),'::*',str(tree)],check=True)
        trees.append({str(p.relative_to(tree)):b.sha(p.read_bytes()) for p in tree.rglob('*') if p.is_file()})
    assert trees[0].keys()==trees[1].keys();changed=[p for p in trees[0] if trees[0][p]!=trees[1][p]];assert changed==[path]
for tag,lo,hi in [('cave',b.CAVE,b.CAVE+0x60),('mmu',b.ISB-4,b.AFTER+8),('call',site-16,site+20)]:
    p=subprocess.run(['llvm-objdump','-d','--start-address='+hex(lo),'--stop-address='+hex(hi),str(kp)],capture_output=True,text=True,check=True);(DEST/(name+'-'+tag+'-disassembly.txt')).write_text(p.stdout)
v={'name':name,'mode':'native-checkpoint','delay_seconds':5,'image':str(ip.relative_to(ROOT)),'sha256':b.sha(image),'bytes':len(image),'kernel_sha256':b.sha(new),'kernel_diff_bytes_from_v99_on5':len(diffs),'stage3_bytes':len(code),'restored_native_after_mmu':hex(b.AFTER),'native_isb':hex(b.ISB),'replaced_call':hex(site),'replayed_callee':hex(callee),'checkpoint':'after _arm_vm_init returns','psci_fid':'0x84000009','psci_conduit':'smc','independent_fat_readback':True,'header_id_correct':image[576:608]==b.boot_id(image)}
manifest={'baseline_boot_sha256':b.sha(raw),'baseline_kernel_sha256':b.sha(old),'variants':[v],'device_execution':'NOT RUN','limits':'Negative reset/video result is not a precise fault location; static bars alone do not prove this checkpoint was reached.'}
(DEST/'native-checkpoint-manifest.json').write_text(json.dumps(manifest,indent=2));print(json.dumps(manifest,indent=2))
