#!/usr/bin/env python3
"""Read the actual V87 Apple tree; retain only entry-relevant properties in report."""
import hashlib,json,struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'evidence/mmu-local-20261202'
p=OUT/'V87-fat-files/EFI/UniXNU/Payloads/kernel.macho.adt';blob=p.read_bytes();nodes={}
def parse(at,parent):
    np,nc=struct.unpack_from('<II',blob,at);at+=8;props={};assert np<1000 and nc<1000
    for _ in range(np):
        name=blob[at:at+32].split(b'\0')[0].decode();n=struct.unpack_from('<I',blob,at+32)[0]&0xffffff;at+=36
        assert at+n<=len(blob);props[name]=blob[at:at+n];at+=(n+3)&~3
    name=props.get('name',b'').rstrip(b'\0').decode(errors='replace');path=parent+'/'+name if parent else '/'+name
    nodes[path]=props
    for _ in range(nc):at=parse(at,path)
    return at
end=parse(0,'');assert end==len(blob)
report={'adt_sha256':hashlib.sha256(blob).hexdigest(),'bytes':len(blob),'nodes':{},'warning':'Payload ADT before DarwinBoot fixups, not runtime boot_args or page-table proof.'}
for path,props in nodes.items():
    if path.endswith('/chosen') or path.endswith('/psci') or 'memory' in path or path.count('/')<2:
        keep={}
        for k,v in props.items():
            if k in ('name','compatible','device_type','method','dram-base','dram-size','darwinboot-memory-size','reg','clock-frequency','timebase-frequency'):
                keep[k]={'hex':v.hex()}
                if len(v) in (4,8):keep[k]['little_endian_integer']=hex(int.from_bytes(v,'little'))
                if v.endswith(b'\0') and all(c in range(32,127) or c==0 for c in v):keep[k]['text']=v.rstrip(b'\0').decode()
        report['nodes'][path]=keep
(OUT/'adt-entry-inputs.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
