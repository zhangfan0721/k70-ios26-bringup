#!/usr/bin/env python3
"""V109: stackless EL1 exception screen, BRK calibration and matched SUB-SP reproduction.
Installs after the original MMU-on ISB, before native RET. No hardware commands.
"""
import importlib.util,json,re,struct,subprocess,tempfile
from pathlib import Path
R=Path(__file__).resolve().parents[1];D=R/'evidence/mmu-local-20261202/controls'
H=0xfffffff007530200;V=0xfffffff007530800;SET=0xfffffff0075315c0;PROBE=0xfffffff007531680;E=0xfffffff007c03fbc;AFTER=0xfffffff007533438

def module(name,path):
    s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m

FONT=[[14,17,19,21,25,17,14],[4,12,4,4,4,4,14],[14,17,1,2,4,8,31],[30,1,1,14,1,1,30],[2,6,10,18,31,2,2],[31,16,16,30,1,1,30],[14,16,16,30,17,17,14],[31,1,2,4,8,8,8],[14,17,17,14,17,17,14],[14,17,17,15,1,1,14],[14,17,17,31,17,17,17],[30,17,17,30,17,17,30],[14,17,16,16,16,17,14],[30,17,17,17,17,17,30],[31,16,16,30,16,16,31],[31,16,16,30,16,16,16]]

def sources(m):
    handler='''.text
.global _start
_start:
  bti jc
  cbnz x28, .Lnested
  mov x28, #1
  msr DAIFSet, #15
  mrs x9, ELR_EL1
  mrs x10, ESR_EL1
  mrs x11, FAR_EL1
  mrs x12, SPSR_EL1
  mrs x13, SCTLR_EL1
  mrs x14, SP_EL0
  mov x15, sp
  mrs x24, CurrentEL
  mov x25, x17
  mov x26, x27
  bic x8, x13, #1
  adr x16, .Loff
  tbz x16, #63, .Lgo
  sub x16, x16, x22
  add x16, x16, x23
.Lgo:
  dsb sy
  br x16
.Loff:
  bti jc
  adr x16, vec_base
  msr VBAR_EL1, x16
  isb
  msr SCTLR_EL1, x8
  isb
''' + m.PAINT.format(args='x20',band=3,lo='0x8000',hi='0xffff') + '''
  ldr x0, [x20, #0x28]
  ldr x1, [x20, #0x38]
  ldr x2, [x20, #0x40]
  cmp x2, #1024
  b.lo .Lnested
  ldr x3, [x20, #0x48]
  cmp x3, #1900
  b.lo .Lnested
  lsl x2, x2, #2
  cmp x1, x2
  b.lo .Lnested
  tst x1, #7
  b.ne .Lnested
  mov x2, #750
  madd x3, x2, x1, x0
  mov x2, #1100
  mul x2, x2, x1
  mov w4, #0xff000000
.Lclear:
  stp w4, w4, [x3], #8
  subs x2, x2, #8
  b.ne .Lclear
'''
    for row,reg in enumerate([9,10,11,12,13,14,15,24,25,26],1):handler+=f'  mov x19, x{reg}\n  mov x18, #{row}\n  bl .Ldraw\n'
    handler+='''  dsb sy
.Lnested:
  wfe
  b .Lnested
.Ldraw:
  mov x4, #0
.Lchar:
  cmp x4, #0
  b.ne .Lnot0
  mov x3, #0
  b .Lglyph
.Lnot0:
  cmp x4, #1
  b.ne .Lnot1
  mov x3, x18
  b .Lglyph
.Lnot1:
  cmp x4, #2
  b.eq .Lnext
  sub x2, x4, #3
  lsl x2, x2, #2
  mov x3, #60
  sub x2, x3, x2
  lsrv x3, x19, x2
  and x3, x3, #15
.Lglyph:
  adr x16, .Lfont
  mov x2, #7
  madd x16, x3, x2, x16
  mov x5, #0
.Lfontrow:
  ldrb w7, [x16, x5]
  mov x6, #0
.Lbit:
  mov x8, #4
  sub x8, x8, x6
  lsrv w8, w7, w8
  tbz w8, #0, .Lskip
  sub x2, x18, #1
  mov x8, #96
  mul x2, x2, x8
  add x2, x2, #800
  add x2, x2, x5, lsl #3
  madd x2, x2, x1, x0
  mov x8, #48
  mul x8, x4, x8
  add x8, x8, #64
  add x8, x8, x6, lsl #3
  add x2, x2, x8, lsl #2
  mov w3, #0xffffffff
  mov x17, #8
.Lpixelrow:
  mov x29, #8
.Lpixel:
  str w3, [x2], #4
  subs x29, x29, #1
  b.ne .Lpixel
  sub x2, x2, #32
  add x2, x2, x1
  subs x17, x17, #1
  b.ne .Lpixelrow
.Lskip:
  add x6, x6, #1
  cmp x6, #5
  b.lo .Lbit
  add x5, x5, #1
  cmp x5, #7
  b.lo .Lfontrow
.Lnext:
  add x4, x4, #1
  cmp x4, #19
  b.lo .Lchar
  ret
.Lfont:
'''
    handler+='  .byte '+','.join(str(n) for rows in FONT for n in rows)+'\n  .org 0x600, 0\nvec_base:\n'
    for i in range(16):handler+=f'  bti jc\n  mov x17, #{i}\n  b _start\n  .space 116, 0\n'
    setup='''.text
.global _start
_start:
  mrs x27, VBAR_EL1
  mov x28, #0
  adr x16, vectors
  tbnz x16, #63, 1f
  add x16, x16, x22
  sub x16, x16, x23
1:
  dsb sy
  msr VBAR_EL1, x16
  isb
  mov x0, #0x300000
  b continuation
'''
    probe=(D/'V106-before-stack-store.S').read_text()
    probe=probe.replace('  msr SCTLR_EL1, x7','  adr x16, vectors\n  msr VBAR_EL1, x16\n  isb\n  msr SCTLR_EL1, x7')
    assert not re.search(r'\b(?:ldr|str|ldp|stp)\b[^\n]*\[sp',handler+setup+probe)
    return handler,setup,probe

def main():
    b=module('builder',R/'scripts/prepare-mmu-controls.py');m=module('assembler',R/'patches/patch-xnu-entry-probe.py')
    raw=(D/'V107-highbank-qualified.img').read_bytes();old=(D/'V107-highbank-qualified.macho').read_bytes()
    assert b.sha(raw)=='93ead53c4c81ba27005ad54c42e854aa3214467a8fbb1c7babb9e7bd13589e7b'
    assert b.sha(old)=='439e7959fe82cdcd095f941b0d527986d81f03f453d4282eb07ddf7a34f98122'
    assert H%0x100==0 and V%0x800==0
    assert old[b.off(H):b.off(V+0x800)]==bytes(V+0x800-H)
    assert old[b.off(SET)+132:b.off(PROBE+0x180)]==bytes(PROBE+0x180-SET-132)
    assert b.word(old,AFTER)==0xd2a00600 and b.word(old,E+4)==b.branch(E+4,SET) and b.word(old,E+8)==0xa9076ffc
    assert tuple(b.word(old,AFTER+4*i) for i in range(7))==(0xd2a00600,0xd5181040,0xd518d09f,0xb5000095,0x8b160280,0xcb170000,0xd65f03c0)
    assert 64+18*48+5*8<=1024 and 800+9*96+7*8<1850
    assert len(FONT)==16 and all(len(g)==7 and all(0<=r<32 for r in g) for g in FONT)
    hsrc,ssrc,psrc=sources(m)
    with tempfile.TemporaryDirectory() as td:
        td=Path(td);h=m.assemble(hsrc,H,{},td);setup=m.assemble(ssrc,SET,{'vectors':V,'continuation':AFTER+4},td);probe=m.assemble(psrc,PROBE,{'vectors':V},td)
    assert len(h)==0xe00 and len(setup)<=PROBE-SET and len(probe)<=0x180
    for i in range(16):
        slot=V+128*i;off=slot-H
        assert struct.unpack_from('<III',h,off)==(0xd50324df,0xd2800011+(i<<5),b.branch(slot+8,H))
    base=bytearray(old);allowed=set()
    def put(va,code):
        at=b.off(va);base[at:at+len(code)]=code;allowed.update(range(at,at+len(code)))
    put(H,h);put(SET,setup.ljust(PROBE-SET,b'\0'));put(PROBE,probe.ljust(0x180,b'\0'))
    put(AFTER,struct.pack('<I',b.branch(AFTER,SET)));put(E+8,struct.pack('<I',b.branch(E+8,PROBE)))
    pg=struct.unpack_from('<I',raw,36)[0];ks=struct.unpack_from('<I',raw,8)[0];rs=struct.unpack_from('<I',raw,16)[0];ro=pg+((ks+pg-1)//pg)*pg
    variants=[];kernels=[]
    for mode,word in [('calibration',0xd4202120),('repro',0xd10343ff)]:
        name='V109-exception-'+mode;kernel=bytearray(base);struct.pack_into('<I',kernel,b.off(E+4),word)
        changes={i for i,(x,y) in enumerate(zip(old,kernel)) if x!=y};assert changes<=allowed|set(range(b.off(E+4),b.off(E+4)+4))
        assert b.word(kernel,E)==0xd503237f and b.word(kernel,0xfffffff007533450)==0xd65f03c0
        fat=b.Fat32(raw[ro:ro+rs]);assert fat.read('EFI/UniXNU/Payloads/kernel.macho')==old
        nf=fat.replace_same_size('EFI/UniXNU/Payloads/kernel.macho',kernel)
        first,size=fat.entry('EFI/UniXNU/Payloads/kernel.macho');clusters=set(fat.chain(first))
        for i,(x,y) in enumerate(zip(raw[ro:ro+rs],nf)):
            if x!=y:assert i>=fat.base and (i-fat.base)//fat.cs+2 in clusters,'Change outside kernel clusters'
        image=bytearray(raw);image[ro:ro+rs]=nf;image[576:608]=b.boot_id(image)
        assert len(image)==len(raw) and image[:576]==raw[:576] and image[608:ro]==raw[608:ro]
        with tempfile.TemporaryDirectory() as td:
            td=Path(td);fp=td/'fat';fp.write_bytes(nf);kp=td/'kernel'
            subprocess.run(['mcopy','-i',str(fp),'::EFI/UniXNU/Payloads/kernel.macho',str(kp)],check=True);assert kp.read_bytes()==kernel
        for path,data in [(D/(name+'.img'),image),(D/(name+'.macho'),kernel)]:
            if path.exists():assert path.read_bytes()==data,'Existing output differs: '+str(path)
            else:path.write_bytes(data)
        for label,va,end in [('entry',E,E+16),('handler',H,V),('vectors',V,V+0x800),('setup',SET,SET+len(setup)),('probe',PROBE,PROBE+len(probe))]:
            text=subprocess.check_output(['llvm-objdump','-d','--mattr=+bti,+pauth','--start-address='+hex(va),'--stop-address='+hex(end),str(D/(name+'.macho'))],text=True)
            (D/(name+'-'+label+'-disassembly.txt')).write_text(text)
        variants.append({'name':name,'mode':'exception-'+mode,'delay_seconds':0,'image':str((D/(name+'.img')).relative_to(R)),'sha256':b.sha(image),'kernel_sha256':b.sha(kernel),'bytes':len(image),'firmware_byte_identical_to_v107':True,'expected_terminal_behavior':'screen_halt','observation_window_s':30,'no_automatic_reset':True,'vector_va':hex(V),'handler_va':hex(H),'installation_hook':hex(AFTER),'brk_site':hex(E+4) if mode=='calibration' else None,'expected_calibration_elr':hex(E+4) if mode=='calibration' else None,'expected_calibration_esr':'0xf2000109' if mode=='calibration' else None,'expected_display':'orange band plus indexed register hex rows on exception; repro cyan on normal checkpoint'})
        kernels.append(kernel)
    assert {i&~3 for i,(x,y) in enumerate(zip(*kernels)) if x!=y}=={b.off(E+4)}
    for label,source in [('handler',hsrc),('setup',ssrc),('probe',psrc)]:(D/('V109-'+label+'.S')).write_text(source)
    report={'baseline_boot_sha256':b.sha(raw),'variants':variants,'device_execution':'NOT RUN','rows':{'01':'ELR_EL1','02':'ESR_EL1','03':'FAR_EL1 (check exception validity)','04':'SPSR_EL1','05':'SCTLR_EL1 at exception','06':'SP_EL0','07':'handler-entry SP (origin SPx depends on SPSR)','08':'CurrentEL raw','09':'vector index 0..15','0A':'previous VBAR_EL1'},'targeted_checks':{'all_16_vector_branches_verified':True,'two_modes_differ_in_exactly_one_instruction':True,'no_stack_memory_in_source':True,'independent_mtools_kernel_readback':True},'limits':'Calibration must succeed on hardware before trusting reproduction. Installation occurs after native ISB; earlier faults, EL2/EL3 traps, masked SError and external resets may leave no record. Physical alias reachability and screen readability remain hardware checks. No blank-screen inference.'}
    (D/'exception-capture-manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
