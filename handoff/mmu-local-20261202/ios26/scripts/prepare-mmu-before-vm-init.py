#!/usr/bin/env python3
"""One-instruction comparison against V100: witness the arm_vm_init call site BEFORE callee.
V100 cave: BL arm_vm_init; timer. V101 cave: NOP; same timer.
No delay change, new vector, MMU change, native-path change, or original file overwrite.
"""
import importlib.util,json,struct,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'evidence/mmu-local-20261202';DEST=OUT/'controls'
s=importlib.util.spec_from_file_location('builder',ROOT/'scripts/prepare-mmu-controls.py');b=importlib.util.module_from_spec(s);s.loader.exec_module(b)
raw=(DEST/'V100-after-arm-vm-init.img').read_bytes();old=(DEST/'V100-after-arm-vm-init.macho').read_bytes()
assert b.sha(raw)=='4c027c6fdd9818585c6f4ff55d46dff93218799ea7e8b7077fbcd2be0552e65d' and b.sha(old)=='3f492ffa182bda8a747f311fe9abcb8a1c9f2bc84f84fedb1f16f7767efab249'
assert b.word(old,b.CAVE)==0x97ffd969
new=bytearray(old);struct.pack_into('<I',new,b.off(b.CAVE),0xd503201f)
diff=[i for i,(a,c) in enumerate(zip(old,new)) if a!=c];assert diff and set(diff)<=set(range(b.off(b.CAVE),b.off(b.CAVE)+4))
pg=struct.unpack_from('<I',raw,36)[0];ks=struct.unpack_from('<I',raw,8)[0];rs=struct.unpack_from('<I',raw,16)[0];ro=pg+((ks+pg-1)//pg)*pg
path='EFI/UniXNU/Payloads/kernel.macho';fat=raw[ro:ro+rs];f=b.Fat32(fat);assert f.read(path)==old;nf=f.replace_same_size(path,new)
image=bytearray(raw);image[ro:ro+rs]=nf;image[576:608]=b.boot_id(image)
assert len(image)==len(raw) and image[pg:pg+ks]==raw[pg:pg+ks]
assert image[:576]==raw[:576] and image[608:ro]==raw[608:ro] and image[ro+rs:]==raw[ro+rs:]
name='V101-before-arm-vm-init';ip=DEST/(name+'.img');kp=DEST/(name+'.macho')
for p,data in [(ip,image),(kp,new)]:
    if p.exists():assert p.read_bytes()==data
    else:p.write_bytes(data)
with tempfile.TemporaryDirectory() as t:
    tmp=Path(t);fp=tmp/'payload.fat';fp.write_bytes(nf);dest=tmp/'kernel.macho'
    subprocess.run(['mcopy','-i',str(fp),'::'+path,str(dest)],check=True);assert dest.read_bytes()==new
p=subprocess.run(['llvm-objdump','-d','--start-address='+hex(b.CAVE),'--stop-address='+hex(b.CAVE+0x60),str(kp)],capture_output=True,text=True,check=True)
(DEST/(name+'-disassembly.txt')).write_text(p.stdout)
v={'name':name,'mode':'before-native-call','delay_seconds':5,'image':str(ip.relative_to(ROOT)),'sha256':b.sha(image),'bytes':len(image),'kernel_sha256':b.sha(new),'baseline_v100_boot_sha256':b.sha(raw),'kernel_diff_bytes_from_v100':len(diff),'sole_instruction_change':{'va':hex(b.CAVE),'from':'BL _arm_vm_init','to':'NOP'},'checkpoint':'arm_vm_init call site reached; original callee intentionally NOT executed before terminal timer','native_isb':hex(b.ISB),'native_after_mmu_restored':True,'independent_kernel_readback':True,'header_id_correct':image[576:608]==b.boot_id(image)}
m={'variants':[v],'device_execution':'NOT RUN','limits':'Positive reset alone does not establish callee completion; compare actual screen/checkpoint evidence. This probe terminates BEFORE arm_vm_init.'}
(DEST/'before-vm-init-manifest.json').write_text(json.dumps(m,indent=2));print(json.dumps(m,indent=2))
