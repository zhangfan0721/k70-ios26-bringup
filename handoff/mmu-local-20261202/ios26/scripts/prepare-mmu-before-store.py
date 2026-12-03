#!/usr/bin/env python3
"""V106: minimal V103-based control after native SUB SP, before STP; no AT queries."""
import importlib.util,json,struct,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];DEST=ROOT/'evidence/mmu-local-20261202/controls';NAME='V106-before-stack-store';ENTRY=0xfffffff007c03fbc

def load(name,path):
    s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m

def main():
    b=load('builder',ROOT/'scripts/prepare-mmu-controls.py');m=load('official',ROOT/'patches/patch-xnu-entry-probe.py')
    raw=(DEST/'V103-high-va-entry.img').read_bytes();old=(DEST/'V103-high-va-entry.macho').read_bytes()
    assert b.sha(raw)=='979d2dba942c83a9b3ed68a633dd88b7218f37c9b38188da57eea11cd4a34107'
    assert b.sha(old)=='439e7959fe82cdcd095f941b0d527986d81f03f453d4282eb07ddf7a34f98122'
    replacements={ENTRY+4:(b.branch(ENTRY+4,b.CAVE),0xd10343ff),ENTRY+8:(0xa9076ffc,b.branch(ENTRY+8,b.CAVE)),b.CAVE+0x64:(0x529fe006,0x529fffe6),b.CAVE+0x68:(0x72bfffe6,0x72bfe006)}
    kernel=bytearray(old)
    for va,(was,now) in replacements.items():
        assert b.word(old,va)==was,hex(va);struct.pack_into('<I',kernel,b.off(va),now)
    assert {i&~3 for i,(a,c) in enumerate(zip(old,kernel)) if a!=c}=={b.off(v) for v in replacements}
    assert b.word(kernel,ENTRY)==0xd503237f and b.word(kernel,0xfffffff007533450)==0xd65f03c0
    source=(DEST/'V103-high-va-entry.S').read_text()
    a='  movz w6, #0xff00\n  movk w6, #0xffff, lsl #16\n';assert source.count(a)==1
    source=source.replace(a,'  movz w6, #0xffff\n  movk w6, #0xff00, lsl #16\n')
    with tempfile.TemporaryDirectory() as t:code=m.assemble(source,b.CAVE,{},Path(t))
    assert len(code)==132 and kernel[b.off(b.CAVE):b.off(b.CAVE)+132]==code
    pg=struct.unpack_from('<I',raw,36)[0];ks=struct.unpack_from('<I',raw,8)[0];rs=struct.unpack_from('<I',raw,16)[0];ro=pg+((ks+pg-1)//pg)*pg
    path='EFI/UniXNU/Payloads/kernel.macho';fat=raw[ro:ro+rs];f=b.Fat32(fat);assert f.read(path)==old;nf=f.replace_same_size(path,kernel)
    image=bytearray(raw);image[ro:ro+rs]=nf;image[576:608]=b.boot_id(image)
    assert len(image)==len(raw) and image[:576]==raw[:576] and image[608:ro]==raw[608:ro] and image[ro+rs:]==raw[ro+rs:]
    with tempfile.TemporaryDirectory() as t:
        t=Path(t);trees=[]
        for label,blob in [('old',fat),('new',nf)]:
            fp=t/(label+'.fat');fp.write_bytes(blob);tree=t/label;tree.mkdir();subprocess.run(['mcopy','-s','-i',str(fp),'::*',str(tree)],check=True)
            trees.append({str(p.relative_to(tree)):b.sha(p.read_bytes()) for p in tree.rglob('*') if p.is_file()})
        assert trees[0].keys()==trees[1].keys() and [p for p in trees[0] if trees[0][p]!=trees[1][p]]==[path]
        assert trees[1][path]==b.sha(kernel)
    ip=DEST/(NAME+'.img');kp=DEST/(NAME+'.macho')
    for p,data in [(ip,image),(kp,kernel),(DEST/(NAME+'.S'),source.encode())]:
        if p.exists():assert p.read_bytes()==data,'Existing output differs: '+str(p)
        else:p.write_bytes(data)
    for label,lo,hi in [('cave',b.CAVE,b.CAVE+144),('entry',ENTRY,ENTRY+16),('ret',b.AFTER,0xfffffff007533454)]:
        text=subprocess.check_output(['llvm-objdump','-d','--mattr=+bti,+pauth','--start-address='+hex(lo),'--stop-address='+hex(hi),str(kp)],text=True)
        (DEST/(NAME+'-'+label+'-disassembly.txt')).write_text(text)
    v={'name':NAME,'mode':'before-stack-store-control','delay_seconds':0,'image':str(ip.relative_to(ROOT)),'sha256':b.sha(image),'kernel_sha256':b.sha(kernel),'bytes':len(image),'code_bytes':132,'entry_patch':hex(ENTRY+8),'changed_instruction_vas_from_v103':[hex(x) for x in replacements],'expected_terminal_behavior':'screen_halt','observation_window_s':30,'no_automatic_reset':True,'band3':'cyan after native SUB SP and existing V103 high-PC, PA-equal-alias and M=1 guards; no AT query or real stack store','independent_fat_all_files_verified':True,'header_id_correct':image[576:608]==b.boot_id(image)}
    report={'baseline_boot_sha256':b.sha(raw),'baseline_kernel_sha256':b.sha(old),'variants':[v],'device_execution':'NOT RUN','limits':'Cyan witnesses SUB SP completed before first native stack store. No cyan does not isolate SUB SP failure; re-establish the entry control. No actual stack write or translation claim.'}
    (DEST/'before-store-manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
