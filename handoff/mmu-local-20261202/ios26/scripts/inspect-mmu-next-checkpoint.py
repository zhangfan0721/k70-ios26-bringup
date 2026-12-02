#!/usr/bin/env python3
"""Read actual V99 symbols/calls to select the next native-kernel checkpoint."""
import importlib.util,json,struct,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'evidence/mmu-local-20261202'
p=ROOT/'patches/patch-xnu-entry-probe.py';s=importlib.util.spec_from_file_location('official_probe',p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
k=OUT/'controls/V99-on-5s.macho';data=k.read_bytes();m.load_segments(data);symbols=m.kernel_symbols(k)
low,high=m.function_range(symbols,'_arm_init');calls=[]
for va in range(low,high,4):
    w=struct.unpack_from('<I',data,m.file_offset(va))[0]
    if w>>26==0b100101:
        imm=w&0x3ffffff;imm-=1<<26 if imm&(1<<25) else 0;target=va+4*imm
        calls.append({'site':hex(va),'word':hex(w),'target':hex(target),'symbol':symbols.get(target)})
call,callee=m.find_call(data,symbols,'_arm_init','_arm_vm_init',1)
r={'kernel_sha256':__import__('hashlib').sha256(data).hexdigest(),'function':'_arm_init','low':hex(low),'high':hex(high),'calls':calls,'selected_call':hex(call),'selected_callee':hex(callee),'selected_symbol':'_arm_vm_init','next_experiment':'restore native AFTER_MMU mov; replace this verified BL with B to a BL-callee then existing 5s timer cave; no new delay variants, vectors or framebuffer accesses'}
(OUT/'next-checkpoint.json').write_text(json.dumps(r,indent=2))
d=subprocess.run(['llvm-objdump','-d','--start-address='+hex(low),'--stop-address='+hex(high),str(k)],capture_output=True,text=True,check=True);(OUT/'arm-init-native-disassembly.txt').write_text(d.stdout)
print(json.dumps(r,indent=2))
