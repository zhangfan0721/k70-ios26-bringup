#!/usr/bin/env python3
"""V105: witness native SUB SP and query first/last stack-write addresses without writing them."""
import importlib.util,json,struct,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];DEST=ROOT/'evidence/mmu-local-20261202/controls';NAME='V105-stack-write-translation';ENTRY=0xfffffff007c03fbc;SIZE=192

def load(name,path):
    s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m

def main():
    b=load('builder',ROOT/'scripts/prepare-mmu-controls.py');m=load('official',ROOT/'patches/patch-xnu-entry-probe.py')
    raw=(DEST/'V103-high-va-entry.img').read_bytes();old=(DEST/'V103-high-va-entry.macho').read_bytes()
    assert b.sha(raw)=='979d2dba942c83a9b3ed68a633dd88b7218f37c9b38188da57eea11cd4a34107'
    assert b.sha(old)=='439e7959fe82cdcd095f941b0d527986d81f03f453d4282eb07ddf7a34f98122'
    start=b.off(b.CAVE);assert not any(old[start+144:start+SIZE])
    assert b.word(old,ENTRY)==0xd503237f and b.word(old,ENTRY+4)==b.branch(ENTRY+4,b.CAVE) and b.word(old,ENTRY+8)==0xa9076ffc
    source='''.text
.global _start
_start:
  adr x7, _start
  tbz x7, #63, .Lpark
  mov x8, sp
  add x8, x8, #0x70
  at s1e1w, x8
  isb
  mrs x9, PAR_EL1
  add x8, x8, #0x58
  at s1e1w, x8
  isb
  mrs x10, PAR_EL1
  adr x16, .Lphysical
  sub x16, x16, x22
  add x16, x16, x23
  tbnz x16, #63, .Lpark
  br x16
.Lphysical:
  bti jc
  adr x7, .Lphysical
  tbnz x7, #63, .Lpark
  mrs x7, SCTLR_EL1
  tbz x7, #0, .Lpark
  bic x7, x7, #1
  dsb sy
  msr SCTLR_EL1, x7
  isb
  orr x9, x9, x10
  movz w12, #0
  movk w12, #0xffff, lsl #16
  movz w13, #0xff00
  movk w13, #0xff00, lsl #16
'''
    paint=m.PAINT.format(args='x20',band=3,lo='0xff00',hi='0xff00')
    color='  movz w6, #0xff00\n  movk w6, #0xff00, lsl #16\n';assert paint.count(color)==1
    source+=paint.replace(color,'  tst x9, #1\n  csel w6, w13, w12, eq\n')+'.Lpark:\n  wfe\n  b .Lpark\n'
    with tempfile.TemporaryDirectory() as t:code=m.assemble(source,b.CAVE,{},Path(t))
    assert len(code)==188<=SIZE,len(code)
    kernel=bytearray(old);struct.pack_into('<I',kernel,b.off(ENTRY+4),0xd10343ff);struct.pack_into('<I',kernel,b.off(ENTRY+8),b.branch(ENTRY+8,b.CAVE));kernel[start:start+SIZE]=code.ljust(SIZE,b'\0')
    allowed=set(range(start,start+SIZE))|set(range(b.off(ENTRY+4),b.off(ENTRY+12)))
    assert len(kernel)==len(old) and {i for i,(a,c) in enumerate(zip(old,kernel)) if a!=c}<=allowed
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
    for label,lo,hi in [('cave',b.CAVE,b.CAVE+SIZE),('entry',ENTRY,ENTRY+0x2c)]:
        text=subprocess.check_output(['llvm-objdump','-d','--mattr=+bti,+pauth','--start-address='+hex(lo),'--stop-address='+hex(hi),str(kp)],text=True)
        (DEST/(NAME+'-'+label+'-disassembly.txt')).write_text(text)
    v={'name':NAME,'mode':'stack-write-translation','delay_seconds':0,'image':str(ip.relative_to(ROOT)),'sha256':b.sha(image),'kernel_sha256':b.sha(kernel),'bytes':len(image),'code_bytes':len(code),'entry_patch':hex(ENTRY+8),'stack_addresses':'current SP+0x70 and SP+0xc8 after native sub sp,sp,#0xd0','expected_terminal_behavior':'screen_halt','observation_window_s':30,'no_automatic_reset':True,'band3':'green if both AT S1E1W PAR.F bits zero; red if either is one','independent_fat_all_files_verified':True,'header_id_correct':image[576:608]==b.boot_id(image)}
    report={'baseline_boot_sha256':b.sha(raw),'baseline_kernel_sha256':b.sha(old),'variants':[v],'device_execution':'NOT RUN','limits':'Witness before first real stack store. AT does not prove actual STP success, alignment or whole-range mapping. Red does not identify which endpoint failed. No band is inconclusive.'}
    (DEST/'stack-write-manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
