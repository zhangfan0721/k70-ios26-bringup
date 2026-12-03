#!/usr/bin/env python3
"""V108: qualified V107 firmware plus the existing V106 SUB-SP-before-STP kernel."""
import importlib.util,json,struct,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];DEST=ROOT/'evidence/mmu-local-20261202/controls';NAME='V108-qualified-before-stack-store'
def main():
    s=importlib.util.spec_from_file_location('builder',ROOT/'scripts/prepare-mmu-controls.py');b=importlib.util.module_from_spec(s);s.loader.exec_module(b)
    raw=(DEST/'V107-highbank-qualified.img').read_bytes();kernel=(DEST/'V106-before-stack-store.macho').read_bytes()
    assert b.sha(raw)=='93ead53c4c81ba27005ad54c42e854aa3214467a8fbb1c7babb9e7bd13589e7b'
    assert b.sha(kernel)=='22ba94eb71e977169b0acf09aecfd893ad37212bfb9dfeb003695e498dfdb6c7'
    pg=struct.unpack_from('<I',raw,36)[0];ks=struct.unpack_from('<I',raw,8)[0];rs=struct.unpack_from('<I',raw,16)[0];ro=pg+((ks+pg-1)//pg)*pg
    assert b.sha(raw[pg:pg+ks])=='b52d67a41bcc50ad0b33bb62a5157e0f531eee34c6e6a9a1eb5fb2591f57d3c1'
    fat=raw[ro:ro+rs];f=b.Fat32(fat);path='EFI/UniXNU/Payloads/kernel.macho';old=f.read(path)
    assert b.sha(old)=='439e7959fe82cdcd095f941b0d527986d81f03f453d4282eb07ddf7a34f98122' and len(kernel)==len(old)
    entry=0xfffffff007c03fbc
    changes={entry+4:(b.branch(entry+4,b.CAVE),0xd10343ff),entry+8:(0xa9076ffc,b.branch(entry+8,b.CAVE)),b.CAVE+0x64:(0x529fe006,0x529fffe6),b.CAVE+0x68:(0x72bfffe6,0x72bfe006)}
    assert {i&~3 for i,(x,y) in enumerate(zip(old,kernel)) if x!=y}=={b.off(va) for va in changes}
    for va,(before,after) in changes.items():assert b.word(old,va)==before and b.word(kernel,va)==after
    assert b.word(kernel,entry)==0xd503237f and b.word(kernel,0xfffffff007533450)==0xd65f03c0
    nf=f.replace_same_size(path,kernel);image=bytearray(raw);image[ro:ro+rs]=nf;image[576:608]=b.boot_id(image)
    assert len(image)==len(raw) and image[:576]==raw[:576] and image[608:ro]==raw[608:ro] and image[ro+rs:]==raw[ro+rs:]
    with tempfile.TemporaryDirectory() as td:
        td=Path(td);trees=[]
        for name,blob in [('baseline',fat),('candidate',nf)]:
            fp=td/(name+'.fat');fp.write_bytes(blob);tree=td/name;tree.mkdir()
            subprocess.run(['mcopy','-s','-i',str(fp),'::*',str(tree)],check=True)
            trees.append({str(p.relative_to(tree)):b.sha(p.read_bytes()) for p in tree.rglob('*') if p.is_file()})
        assert trees[0].keys()==trees[1].keys() and [p for p in trees[0] if trees[0][p]!=trees[1][p]]==[path]
        assert trees[1][path]==b.sha(kernel)
    ip=DEST/(NAME+'.img');kp=DEST/(NAME+'.macho')
    for p,blob in [(ip,image),(kp,kernel)]:
        if p.exists():assert p.read_bytes()==blob,'Existing output differs: '+str(p)
        else:p.write_bytes(blob)
    for label,lo,hi in [('entry',entry,entry+16),('cave',b.CAVE,b.CAVE+144)]:
        text=subprocess.check_output(['llvm-objdump','-d','--mattr=+bti,+pauth','--start-address='+hex(lo),'--stop-address='+hex(hi),str(kp)],text=True)
        (DEST/(NAME+'-'+label+'-disassembly.txt')).write_text(text)
    v={'name':NAME,'mode':'qualified-before-stack-store','delay_seconds':0,'image':str(ip.relative_to(ROOT)),'sha256':b.sha(image),'kernel_sha256':b.sha(kernel),'bytes':len(image),'firmware_sha256':b.sha(image[pg:pg+ks]),'firmware_byte_identical_to_v107':True,'changed_instruction_vas_from_v107':[hex(va) for va in changes],'native_sub_sp_preserved':True,'first_native_stp_not_executed':True,'expected_terminal_behavior':'screen_halt','observation_window_s':30,'no_automatic_reset':True,'band3':'broad cyan after native SUB SP, before first STP; distinct from thin loader cyan line','independent_fat_all_files_verified':True,'header_id_correct':image[576:608]==b.boot_id(image)}
    report={'baseline_boot_sha256':b.sha(raw),'baseline_kernel_sha256':b.sha(old),'reused_kernel':'V106-before-stack-store','variants':[v],'device_execution':'NOT RUN','limits':'Cyan witnesses the native SUB SP path before the first stack store. No cyan does not identify a faulting instruction. No translation or real STP success claim.'}
    (DEST/'qualified-before-store-manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
