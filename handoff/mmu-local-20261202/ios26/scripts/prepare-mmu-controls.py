#!/usr/bin/env python3
"""Offline only: build hash-pinned V87 MMU-off/on 5/15-second controls.
Uses the existing official probe assembler; does NOT patch historical artifacts.
The FAT kernel is replaced in its existing cluster chain, retaining all other bytes.
"""
import argparse, hashlib, importlib.util, json, struct, subprocess, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BASE_SHA='13f282ed44ee9e2bed911efb4da8e0d8969c9725ed8b51230674f52e43e950e7'
KERNEL_SHA='f6e9ecba9f7dd991fed0cdca4d1f8e86b6428fcc1159c1d8adb0341a11af604c'
CAVE=0xfffffff0075315c0; MSR=0xfffffff00753159c; RETURN=MSR+4
ISB=0xfffffff00753341c; MMU=ISB-4; AFTER=ISB+0x1c
VM=0xfffffff0072c8000; FO=0x2c4000

def sha(b):return hashlib.sha256(b).hexdigest()
def off(va):return FO+va-VM
def word(b,va):return struct.unpack_from('<I',b,off(va))[0]
def branch(va,target):
    d=target-va; assert d%4==0 and -(1<<27)<=d<(1<<27)
    return 0x14000000|((d//4)&0x3ffffff)
def boot_id(image):
    # Android boot v0 mkbootimg: kernel,size; ramdisk,size; second,size (including 0).
    ks,rs,ss=struct.unpack_from('<I',image,8)[0],struct.unpack_from('<I',image,16)[0],struct.unpack_from('<I',image,24)[0]
    pg=struct.unpack_from('<I',image,36)[0]; at=pg; h=hashlib.sha1()
    for size in (ks,rs,ss):
        h.update(image[at:at+size]);h.update(struct.pack('<I',size));at+=((size+pg-1)//pg)*pg
    return h.digest()+bytes(12)

class Fat32:
    def __init__(self,b):
        self.b=b; self.bps=struct.unpack_from('<H',b,11)[0];self.spc=b[13]
        self.res=struct.unpack_from('<H',b,14)[0]; self.nfat=b[16]
        self.fatsz=struct.unpack_from('<I',b,36)[0];self.root=struct.unpack_from('<I',b,44)[0]
        assert self.bps==512 and self.spc>0 and b[510:512]==b'\x55\xaa'
        self.base=(self.res+self.nfat*self.fatsz)*self.bps; self.cs=self.spc*self.bps
    def chain(self,c):
        seen=set()
        while c<0xffffff8:
            assert c>=2 and c not in seen;seen.add(c);yield c
            c=struct.unpack_from('<I',self.b,self.res*self.bps+c*4)[0]&0xfffffff
    def co(self,c):return self.base+(c-2)*self.cs
    def entry(self,path):
        c=self.root
        for name in path.split('/'):
            lfn={};found=None
            for cluster in self.chain(c):
                at=self.co(cluster)
                for i in range(at,at+self.cs,32):
                    e=self.b[i:i+32]
                    if e[0]==0:break
                    if e[0]==0xe5:lfn={};continue
                    if e[11]==15:
                        chars=e[1:11]+e[14:26]+e[28:32]
                        lfn[e[0]&31]=chars.decode('utf-16le').split('\x00')[0].replace('\uffff','');continue
                    short=e[:8].decode('ascii',errors='replace').rstrip();ext=e[8:11].decode('ascii',errors='replace').rstrip()
                    short+=('.'+ext) if ext else ''
                    full=''.join(lfn[k] for k in sorted(lfn)) if lfn else short;lfn={}
                    if full.lower()==name.lower():found=e;break
                if found:break
            assert found is not None, name
            c=(struct.unpack_from('<H',found,20)[0]<<16)|struct.unpack_from('<H',found,26)[0]
        return c,struct.unpack_from('<I',found,28)[0]
    def read(self,path):
        c,size=self.entry(path);return b''.join(self.b[self.co(k):self.co(k)+self.cs] for k in self.chain(c))[:size]
    def replace_same_size(self,path,data):
        c,size=self.entry(path);assert size==len(data)
        out=bytearray(self.b);i=0
        for k in self.chain(c):
            n=min(self.cs,size-i)
            if n<=0:break
            a=self.co(k);out[a:a+n]=data[i:i+n];i+=n
        assert i==size
        return bytes(out)

def prepare(out):
    base=(ROOT/'boot-V87.img').read_bytes();assert sha(base)==BASE_SHA
    pg=struct.unpack_from('<I',base,36)[0];ks=struct.unpack_from('<I',base,8)[0];rs=struct.unpack_from('<I',base,16)[0]
    ro=pg+((ks+pg-1)//pg)*pg;fat=base[ro:ro+rs]
    f=Fat32(fat);path='EFI/UniXNU/Payloads/kernel.macho';kernel=f.read(path);assert sha(kernel)==KERNEL_SHA
    assert kernel==(ROOT/'boot-V87-k.macho').read_bytes()
    for va,w in [(MSR,0xd5181000),(RETURN,branch(RETURN,ISB)),(ISB,0xd5033fdf),(MMU,branch(MMU,0xfffffff007531560)),(AFTER,branch(AFTER,CAVE))]:assert word(kernel,va)==w,(hex(va),hex(word(kernel,va)))
    p=ROOT/'patches/patch-xnu-entry-probe.py';spec=importlib.util.spec_from_file_location('probe_assembler',p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    source=(ROOT/'scripts/mmu-timer-probe.S').read_text()
    out.mkdir(parents=True,exist_ok=True)
    manifest={'baseline_boot_sha256':BASE_SHA,'baseline_kernel_sha256':KERNEL_SHA,'assembler_sha256':sha(p.read_bytes()),'timer_source_sha256':sha(source.encode()),'old_header_id_matches':base[576:608]==boot_id(base),'variants':[],'device_execution':'NOT RUN','evidence_boundary':'offline structure only; no MMU success claim'}
    for seconds in (5,15):
        with tempfile.TemporaryDirectory() as t:
            code=m.assemble(source.replace('DELAY_SECONDS',str(seconds)),CAVE,{},Path(t))
        assert len(code)<=0x60
        for mode in ('off','on'):
            name=f'V99-{mode}-{seconds}s';k=bytearray(kernel)
            k[off(CAVE):off(CAVE)+0x60]=code+bytes(0x60-len(code))
            if mode=='off':struct.pack_into('<I',k,off(MSR),0xd503201f)
            assert word(k,RETURN)==branch(RETURN,ISB) and word(k,ISB)==0xd5033fdf
            # Only stage-3 cave and the single MMU-off control instruction may differ.
            allowed=set(range(off(CAVE),off(CAVE)+0x60))
            if mode=='off':allowed.update(range(off(MSR),off(MSR)+4))
            diff=[i for i,(a,b) in enumerate(zip(kernel,k)) if a!=b];assert set(diff)<=allowed
            newfat=f.replace_same_size(path,bytes(k));assert Fat32(newfat).read(path)==k
            boot=bytearray(base);boot[ro:ro+rs]=newfat;oldid=bytes(boot[576:608]);boot[576:608]=boot_id(boot)
            assert len(boot)==len(base) and boot[pg:pg+ks]==base[pg:pg+ks]
            assert boot[:576]==base[:576] and boot[608:ro]==base[608:ro] and boot[ro+rs:]==base[ro+rs:]
            img=out/(name+'.img');kp=out/(name+'.macho')
            for dest,data in [(img,boot),(kp,k),(out/(name+'.S'),source.replace('DELAY_SECONDS',str(seconds)).encode())]:
                if dest.exists():assert dest.read_bytes()==data, 'existing output differs: '+str(dest)
                else:dest.write_bytes(data)
            d=subprocess.run(['llvm-objdump','-d','--start-address='+hex(CAVE),'--stop-address='+hex(CAVE+0x60),str(kp)],capture_output=True,text=True,check=True)
            (out/(name+'-disassembly.txt')).write_text(d.stdout)
            manifest['variants'].append({'name':name,'mode':mode,'delay_seconds':seconds,'image':str(img.relative_to(ROOT)),'sha256':sha(boot),'bytes':len(boot),'kernel_sha256':sha(k),'kernel_diff_bytes':len(diff),'stage3_bytes':len(code),'native_isb':hex(ISB),'stage2_return':hex(ISB),'psci_fid':'0x84000009','psci_conduit':'smc','header_id_correct':bytes(boot[576:608])==boot_id(boot)})
    # The paired on/off builds must differ in kernel ONLY at the MSR word.
    for s in (5,15):
        a=(out/f'V99-off-{s}s.macho').read_bytes();b=(out/f'V99-on-{s}s.macho').read_bytes()
        assert all(x==y for x,y in zip(a[:off(MSR)],b[:off(MSR)])) and a[off(MSR)+4:]==b[off(MSR)+4:]
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2))
    print(json.dumps(manifest,indent=2))
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--out',type=Path,default=ROOT/'evidence/mmu-local-20261202/controls');args=ap.parse_args();prepare(args.out)
