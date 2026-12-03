#!/usr/bin/env python3
"""Compare board conventional-memory claims with captured live FDT and packaged descriptor bytes."""
import hashlib,json,re,struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'evidence/mmu-local-20261202/global-handoff-20261203';OUT.mkdir(exist_ok=True)
blob=(ROOT/'evidence/mmu-local-20261202/android-live.dtb').read_bytes()
magic,total,off,strings=struct.unpack_from('>4I',blob);assert magic==0xd00dfeed and total<=len(blob)
props={};stack=[];p=off
while True:
    token=struct.unpack_from('>I',blob,p)[0];p+=4
    if token==1:
        end=blob.index(0,p);stack.append(blob[p:end].decode());p=(end+4)&~3;props.setdefault('/'+'/'.join(x for x in stack if x),{})
    elif token==2:stack.pop()
    elif token==3:
        n,no=struct.unpack_from('>II',blob,p);p+=8;name=blob[strings+no:blob.index(0,strings+no)].decode();props['/'+'/'.join(x for x in stack if x)][name]=blob[p:p+n];p=(p+n+3)&~3
    elif token==4:pass
    elif token==9:break
    else:raise AssertionError(token)
def ranges(v):
    assert len(v)%16==0
    return [(int.from_bytes(v[i:i+8],'big'),int.from_bytes(v[i+8:i+16],'big')) for i in range(0,len(v),16) if int.from_bytes(v[i+8:i+16],'big')]
def gaps(start,size,available):
    result=[(start,start+size)]
    for a,n in available:
        out=[];b=a+n
        for x,y in result:
            if b<=x or a>=y:out.append((x,y));continue
            if x<a:out.append((x,a))
            if b<y:out.append((b,y))
        result=out
    return [{'start':hex(a),'end_exclusive':hex(b),'bytes':b-a} for a,b in result]
memory=[r for node,d in props.items() if d.get('device_type')==b'memory\0' for r in ranges(d['reg'])]
assert memory
source=ROOT/'uefi-vermeer/Platforms/Xiaomi/vermeerPkg/Library/MemoryMapLib/MemoryMapLib.c'
text=source.read_text();firmware=(OUT/'firmware-stream-02.bin').read_bytes();claims=[]
for name,start,size in re.findall(r'\{"([^"]+)",\s*(0x[0-9a-fA-F]+),\s*(0x[0-9a-fA-F]+),\s*AddMem,\s*SYS_MEM,\s*SYS_MEM_CAP,\s*Conv,\s*WRITE_BACK_XN\}',text):
    a,n=int(start,16),int(size,16);holes=gaps(a,n,memory)
    if not holes:continue
    pattern=struct.pack('<QQ',a,n);locations=[];at=0
    while True:
        at=firmware.find(pattern,at)
        if at<0:break
        locations.append(hex(at));at+=1
    descriptors=[]
    for location in locations:
        index=int(location,16);label=firmware[index-32:index].split(b'\0')[0].decode('ascii',errors='replace')
        hob,resource,capability,efi_type,arm_attr=struct.unpack_from('<5I',firmware,index+16)
        assert label==name and 0<=efi_type<16 and 0<=resource<8
        descriptors.append({'label':label,'hob_option':hob,'resource_type':resource,'resource_capability':hex(capability),'efi_memory_type':efi_type,'arm_memory_attribute':arm_attr})
    claims.append({'name':name,'start':hex(a),'size':hex(n),'end_exclusive':hex(a+n),'not_listed_in_live_memory_reg':holes,'packaged_base_size_pair_offsets':locations,'packaged_descriptor_interpretations':descriptors,'packaged_conventional_system_memory':bool(descriptors) and all(d['resource_type']==0 and d['efi_memory_type']==7 for d in descriptors)})
owned_start=0x880004000;owned_size=0x10000000
reserved=[]
for node,d in props.items():
    if not node.startswith('/reserved-memory/') or b''!=d.get('no-map',None) or 'reg' not in d:continue
    for a,n in ranges(d['reg']):
        if a<owned_start+owned_size and owned_start<a+n:reserved.append({'node':node,'start':hex(a),'size':hex(n)})
report={'live_fdt_sha256':hashlib.sha256(blob).hexdigest(),'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'packaged_stream_sha256':hashlib.sha256(firmware).hexdigest(),'memory_reg_ranges':[{'start':hex(a),'size':hex(n),'end_exclusive':hex(a+n)} for a,n in memory],'conventional_claims_outside_live_memory_reg':claims,'current_owned_window':{'start':hex(owned_start),'size':hex(owned_size),'not_covered_by_live_memory_reg':gaps(owned_start,owned_size,memory),'no_map_overlaps':reserved},'descriptor_layout':'Name[32], uint64 base/size, uint32 HOB/resource/attributes/EFI-type/ARM-attribute; resource attributes are 32-bit','limits':'Captured Android FDT is not a UEFI live memory map or SMEM proof. A missing Linux memory/reg range may be reserved/protected, not physically absent. Matching packaged base/size bytes is evidence of a descriptor pair, not runtime allocation. No mismatch is automatically attributed to this boot failure.'}
(OUT/'memory-map-comparison.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
