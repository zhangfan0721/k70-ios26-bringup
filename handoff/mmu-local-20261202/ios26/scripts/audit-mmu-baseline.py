#!/usr/bin/env python3
"""Read-only audit of historical images; writes new evidence only."""
import ast, hashlib, json, struct, subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'evidence' / 'mmu-local-20261202'
OUT.mkdir(parents=True, exist_ok=True)
def sha(b): return hashlib.sha256(b).hexdigest()
def run(cmd):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return {'command': [str(x) for x in cmd], 'exit': p.returncode, 'stdout': p.stdout.decode(errors='replace'), 'stderr': p.stderr.decode(errors='replace')}
def ranges(a,b):
    ids=[i for i,(x,y) in enumerate(zip(a,b)) if x!=y]; groups=[]
    for i in ids:
        if groups and groups[-1][1]==i: groups[-1][1]=i+1
        else: groups.append([i,i+1])
    return {'byte_count':len(ids),'length_delta':len(b)-len(a),'ranges':[[hex(s),hex(e),a[s:e].hex(),b[s:e].hex()] for s,e in groups]}
def segments(data):
    at=32; seg=[]; pc=None
    for _ in range(struct.unpack_from('<I',data,16)[0]):
        cmd,n=struct.unpack_from('<II',data,at)
        if cmd==0x19:
            vm,sz,off,fs=struct.unpack_from('<QQQQ',data,at+24)
            seg.append({'name':data[at+8:at+24].rstrip(b'\0').decode(),'vm':vm,'size':sz,'off':off,'filesize':fs})
        if cmd==5: pc=struct.unpack_from('<Q',data,at+16+32*8)[0]
        at+=n
    return seg,pc
def foff(segs,va):
    return next(s['off']+va-s['vm'] for s in segs if s['vm']<=va<s['vm']+s['filesize'])
def branch(va,w):
    if w>>26!=5: return None
    d=w&0x3ffffff
    if d&(1<<25):d-=1<<26
    return hex(va+4*d)
report={'images':{},'scripts':{},'git':[]}
for rel in ['.','ios26','ios26/UniXNU','ios26/UniXNU-vermeer','ios26/uefi-vermeer','work']:
    report['git'].append(run(['git','-C',str(ROOT.parent/rel),'status','--short','--branch']))
kernels={}; filesets={}; fw={}
for name,img,km in [('V87','boot-V87.img','boot-V87-k.macho'),('V96','boot-V96-halt.img','v96-halt-kernel.macho'),('V97','boot-V97-mmuon-halt.img','v97-mmuon-halt-kernel.macho'),('V98','boot-V98-5s.img','v98-5s-kernel.macho')]:
    b=(ROOT/img).read_bytes(); assert b[:8]==b'ANDROID!'
    ks,ka,rs,ra,ss,sa,tags,pg,dt,unused=struct.unpack_from('<10I',b,8)
    ro=pg+((ks+pg-1)//pg)*pg
    info={'path':img,'sha256':sha(b),'bytes':len(b),'kernel_size':ks,'ramdisk_size':rs,'second_size':ss,'page':pg,'dt_size_or_header_version':dt,'ramdisk_offset':ro,'header_id_hex':b[576:608].hex(),'fat_at_declared_offset':b[ro:ro+16].hex()}
    info['firmware_sha256']=sha(b[pg:pg+ks]); fw[name]=b[pg:pg+ks]
    expected=(ROOT/km).read_bytes()
    candidates=[ro]
    # Old mk-v9x shell scripts use b'\\x00' rather than NUL; detect, never silently accept.
    wrong=pg+ks+4*((-ks)%pg)
    if wrong!=ro:candidates.append(wrong)
    for off in candidates:
        if b[off:off+3] not in (b'\xeb\x3c\x90',b'\xeb\x58\x90',b'\xeb\xfe\x90') and b[off+510:off+512]!=b'\x55\xaa':continue
        fat=OUT/(name+'.fat'); fat.write_bytes(b[off:off+rs])
        dst=OUT/(name+'-embedded.macho')
        result=run(['mcopy','-o','-i',str(fat),'::EFI/UniXNU/Payloads/kernel.macho',str(dst)])
        info.setdefault('fat_candidates',[]).append({'offset':off,'mcopy':result})
        if result['exit']==0:
            k=dst.read_bytes(); kernels[name]=k
            info.update({'actual_fat_offset':off,'embedded_sha256':sha(k),'standalone_sha256':sha(expected),'embedded_matches_standalone':k==expected})
            listing=run(['mdir','-i',str(fat),'-/','::']); info['fat_listing']=listing
            # Extract all files to compare ADT, toml, policy and loaders independently.
            tree=OUT/(name+'-fat-files');tree.mkdir(exist_ok=True)
            info['extract']=run(['mcopy','-s','-o','-i',str(fat),'::*',str(tree)])
            filesets[name]={str(p.relative_to(tree)):sha(p.read_bytes()) for p in tree.rglob('*') if p.is_file()}
            break
    if name not in kernels:
        info['error']='NO EXTRACTABLE FAT'; kernels[name]=expected
    segs,pc=segments(kernels[name]);info['entry_pc']=hex(pc);info['segments']=segs
    info['words']=[]
    for va in [pc,0xfffffff00753159c,0xfffffff0075315a0,0xfffffff007531600,0xfffffff007533418,0xfffffff00753341c,0xfffffff007533430,0xfffffff007533438]:
        w=struct.unpack_from('<I',kernels[name],foff(segs,va))[0]
        info['words'].append({'va':hex(va),'word':hex(w),'b_target':branch(va,w)})
    dis=run(['llvm-objdump','-d','--start-address=0xfffffff007531488','--stop-address=0xfffffff007531620',str(OUT/(name+'-embedded.macho'))])
    (OUT/(name+'-caves-disassembly.txt')).write_text(dis['stdout']+dis['stderr'])
    dis2=run(['llvm-objdump','-d','--start-address=0xfffffff007533298','--stop-address=0xfffffff007533454',str(OUT/(name+'-embedded.macho'))])
    (OUT/(name+'-native-disassembly.txt')).write_text(dis2['stdout']+dis2['stderr'])
    report['images'][name]=info
report['kernel_diffs_from_V87']={n:ranges(kernels['V87'],k) for n,k in kernels.items() if n!='V87'}
report['firmware_equal_V87']={n:v==fw['V87'] for n,v in fw.items()}
report['fat_file_diffs_from_V87']={n:{p:[filesets['V87'].get(p),v.get(p)] for p in filesets['V87'].keys()|v.keys() if filesets['V87'].get(p)!=v.get(p)} for n,v in filesets.items() if n!='V87'}
for rel in ['patches/patch-xnu-entry-probe.py','UniXNU-vermeer/scripts/patch-xnu-entry-probe.py','ref-board-entry-probe.py','workflow-payload-V87.yml','workflow-payload-V93.yml','mk-v96.sh','mk-v97.sh','mk-v98.sh']:
    p=ROOT/rel
    if p.exists():
        b=p.read_bytes();item={'sha256':sha(b),'bytes':len(b)}
        if p.suffix=='.py':
            try: ast.parse(b);item['syntax']='PASS'
            except SyntaxError as e:item['syntax']=str(e)
        report['scripts'][rel]=item
(OUT/'audit.json').write_text(json.dumps(report,indent=2))
print(json.dumps({k:v for k,v in report.items() if k not in ('images','git')},indent=2))
for n,i in report['images'].items():print(n,json.dumps({k:v for k,v in i.items() if k not in ('segments','fat_listing','extract','fat_candidates')},indent=2))
