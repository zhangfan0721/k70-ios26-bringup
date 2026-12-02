#!/usr/bin/env python3
"""Offline V102: capture post-native-ISB SCTLR.M and actual x30 read translation.
Render the captured bits ONLY AFTER disabling M, preserving C/I. Terminal screen
probe: no timer, no PSCI, no new vectors, no high-VA branch or dereference.
"""
import importlib.util,json,struct,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'evidence/mmu-local-20261202';DEST=OUT/'controls'
def load(name,path):
    s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
b=load('builder',ROOT/'scripts/prepare-mmu-controls.py');m=load('official',ROOT/'patches/patch-xnu-entry-probe.py')
raw=(DEST/'V99-on-5s.img').read_bytes();old=(DEST/'V99-on-5s.macho').read_bytes()
assert b.sha(raw)=='5051ede44fc3602cf953b34aa16d0b1b4d8967bd2d9624b510eecdd89947e2d6'
assert b.sha(old)=='d24a36845f936bf3316313608d10da21ec8ee940e620242435bfc9fe9d043a30'
assert b.word(old,b.MSR)==0xd5181000 and b.word(old,b.ISB)==0xd5033fdf
assert b.word(old,b.RETURN)==b.branch(b.RETURN,b.ISB) and b.word(old,b.AFTER)==b.branch(b.AFTER,b.CAVE)
assert not any(old[b.off(b.CAVE)+0x60:b.off(b.CAVE)+0xc0]), 'Unused stage4 cave must be zero'
# Verify native LR construction and its preservation around set_mmu_ttb.
for va,w in [(0xfffffff0075330cc,0x8b1603de),(0xfffffff0075330d0,0xcb1703de),(0xfffffff0075332b0,0xaa1e03f3),(0xfffffff0075332b8,0xaa1303fe)]:assert b.word(old,va)==w,(hex(va),hex(b.word(old,va)))
head='''.text
.global _start
_start:
  mov x0, #0x300000
  mrs x7, SCTLR_EL1
  mov x8, x30
  at s1e1r, x8
  isb
  mrs x9, PAR_EL1
  bic x11, x7, #1
  dsb sy
  msr SCTLR_EL1, x11
  isb
  movz w12, #0x0000
  movk w12, #0xffff, lsl #16
  movz w13, #0xff00
  movk w13, #0xff00, lsl #16
'''
def paint(band,reg,cond):
    p=m.PAINT.format(args='x20',band=band,lo='0xff00',hi='0xff00')
    color='  movz w6, #0xff00\n  movk w6, #0xff00, lsl #16\n';assert p.count(color)==1
    return p.replace(color,f'  tst {reg}, #1\n  csel w6, w13, w12, {cond}\n')
source=head+paint(3,'x7','ne')+paint(4,'x9','eq')+'''.Lpark:
  wfe
  b .Lpark
'''
with tempfile.TemporaryDirectory() as t:code=m.assemble(source,b.CAVE,{},Path(t))
assert len(code)==184 and len(code)<=0xc0
# Validate opcode/operand fields independently of the assembly source strings.
words=list(struct.unpack('<'+'I'*(len(code)//4),code))
assert words[0]==0xd2a00600 and words[2]==0xaa1e03e8
assert words[4]==0xd5033fdf and words[8]==0xd518100b and words[9]==0xd5033fdf
assert words[3]==0xd5087808, 'AT must be S1E1R,x8'
assert words[1]==0xd5381007 and words[5]==0xd5387409
for offset,condition in [(0x60,1),(0x9c,0)]:
    w=words[offset//4];assert (w&0x7fe00c00)==0x1a800000
    assert (w&31)==6 and ((w>>5)&31)==13 and ((w>>16)&31)==12 and ((w>>12)&15)==condition
new=bytearray(old);new[b.off(b.CAVE):b.off(b.CAVE)+0xc0]=code+bytes(0xc0-len(code))
diffs=[i for i,(a,c) in enumerate(zip(old,new)) if a!=c];assert set(diffs)<=set(range(b.off(b.CAVE),b.off(b.CAVE)+0xc0))
pg=struct.unpack_from('<I',raw,36)[0];ks=struct.unpack_from('<I',raw,8)[0];rs=struct.unpack_from('<I',raw,16)[0];ro=pg+((ks+pg-1)//pg)*pg
path='EFI/UniXNU/Payloads/kernel.macho';fat=raw[ro:ro+rs];f=b.Fat32(fat);assert f.read(path)==old;nf=f.replace_same_size(path,new)
image=bytearray(raw);image[ro:ro+rs]=nf;image[576:608]=b.boot_id(image)
assert len(image)==len(raw) and image[:576]==raw[:576] and image[608:ro]==raw[608:ro] and image[ro+rs:]==raw[ro+rs:]
name='V102-mmu-readback';ip=DEST/(name+'.img');kp=DEST/(name+'.macho')
for p,data in [(ip,image),(kp,new),(DEST/(name+'.S'),source.encode())]:
    if p.exists():assert p.read_bytes()==data, 'Existing output differs: '+str(p)
    else:p.write_bytes(data)
with tempfile.TemporaryDirectory() as t:
    tmp=Path(t);trees=[]
    for label,blob in [('before',fat),('after',nf)]:
        fp=tmp/(label+'.fat');fp.write_bytes(blob);tree=tmp/label;tree.mkdir();subprocess.run(['mcopy','-s','-i',str(fp),'::*',str(tree)],check=True)
        trees.append({str(p.relative_to(tree)):b.sha(p.read_bytes()) for p in tree.rglob('*') if p.is_file()})
    assert trees[0].keys()==trees[1].keys() and [p for p in trees[0] if trees[0][p]!=trees[1][p]]==[path]
    assert trees[1][path]==b.sha(new)
d=subprocess.run(['llvm-objdump','-d','--start-address='+hex(b.CAVE),'--stop-address='+hex(b.CAVE+0xc0),str(kp)],capture_output=True,text=True,check=True)
(DEST/(name+'-disassembly.txt')).write_text(d.stdout)
v={'name':name,'mode':'mmu-readback','delay_seconds':0,'image':str(ip.relative_to(ROOT)),'sha256':b.sha(image),'bytes':len(image),'kernel_sha256':b.sha(new),'source_assembly_sha256':b.sha(source.encode()),'kernel_diff_bytes_from_v99_on5':len(diffs),'code_bytes':len(code),'cave_capacity':192,'native_isb':hex(b.ISB),'captured_translation_target':'actual native x30 (_arm_init high-VA return target)','expected_terminal_behavior':'screen_halt','observation_window_s':30,'no_automatic_reset':True,'render_after_only_M_cleared':True,'green_argb':'0xff00ff00','red_argb':'0xffff0000','band3':'captured SCTLR.M: green=1 red=0','band4':'captured PAR.F for AT S1E1R x30: green=0 red=1; interpret only if band3 green','independent_fat_all_files_verified':True,'header_id_correct':image[576:608]==b.boot_id(image)}
r={'baseline_boot_sha256':b.sha(raw),'baseline_kernel_sha256':b.sha(old),'variants':[v],'device_execution':'NOT RUN','limits':['Green M is readback captured before intentionally clearing M for display.','PAR.F=0 is read-translation status, not execution permission or successful high-VA RET.','No new bands is inconclusive, not a precise fault location.','Phone is expected to stay on screen; photograph/video, then use hardware reboot.']}
(DEST/'readback-manifest.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
