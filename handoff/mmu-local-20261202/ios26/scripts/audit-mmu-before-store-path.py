#!/usr/bin/env python3
"""Independent bounded instruction-path model for V106. No device commands.
This does NOT emulate page tables, fetch permissions, PAC authentication or actual CPU behavior.
"""
import hashlib,json,struct,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'evidence/mmu-local-20261202';CONTROLS=OUT/'controls'
ENTRY=0xfffffff007c03fbc;CAVE=0xfffffff0075315c0;VB=0xfffffff007004000;PB=0x880004000;MASK=(1<<64)-1

def main():
    data=(CONTROLS/'V106-before-stack-store.macho').read_bytes()
    digest=hashlib.sha256(data).hexdigest();assert digest=='22ba94eb71e977169b0acf09aecfd893ad37212bfb9dfeb003695e498dfdb6c7'
    assert struct.unpack_from('<I',data)[0]==0xfeedfacf
    commands=struct.unpack_from('<I',data,16)[0];p=32;segments=[]
    for _ in range(commands):
        cmd,size=struct.unpack_from('<II',data,p);assert size>=8
        if cmd==0x19:
            va,vm_size,off,file_size=struct.unpack_from('<QQQQ',data,p+24)
            segments.append((va,file_size,off))
        p+=size
    def word(va):
        va=va if va>>63 else (va-PB+VB)&MASK
        matches=[off+va-start for start,size,off in segments if start<=va<start+size]
        assert len(matches)==1,hex(va)
        return struct.unpack_from('<I',data,matches[0])[0]
    symbol_rows=subprocess.check_output(['llvm-nm','-n',str(CONTROLS/'V106-before-stack-store.macho')],text=True).splitlines()
    symbols={r.split()[-1]:int(r.split()[0],16) for r in symbol_rows if len(r.split())==3 and r.split()[-1] in ('_intstack_top','_excepstack_top','_arm_init')}
    assert symbols['_arm_init']==ENTRY and symbols['_intstack_top']==0xfffffff007ed8000
    def signed(n,bits):return n-(1<<bits) if n>>(bits-1) else n
    def model(high,m_on,base_adjustment):
        regs=[0]*31;regs[22]=(VB+base_adjustment)&MASK;regs[23]=PB+base_adjustment
        pc=ENTRY if high else ENTRY-VB+PB;sp=symbols['_intstack_top'];initial_sp=sp
        sctlr=0xfc54793c|int(m_on);writes=[];last_isb=-1;trace=[]
        for step in range(40):
            insn=word(pc);trace.append({'pc':hex(pc),'word':hex(insn)})
            if insn==0xd503237f:pass  # PACIBSP location checked; authentication semantics not modeled.
            elif insn==0xd10343ff:sp=(sp-0xd0)&MASK
            elif insn&0xfc000000==0x14000000:
                pc=(pc+4*signed(insn&0x3ffffff,26))&MASK;continue
            elif insn&0x9f000000==0x10000000:
                imm=((insn>>5)&0x7ffff)<<2|((insn>>29)&3)
                regs[insn&31]=(pc+signed(imm,21))&MASK
            elif insn&0x7e000000==0x36000000:
                bit=((insn>>31)&1)*32+((insn>>19)&31);value=(regs[insn&31]>>bit)&1
                if value==((insn>>24)&1):
                    pc=(pc+4*signed((insn>>5)&0x3fff,14))&MASK;continue
            elif insn==0xcb160210:regs[16]=(regs[16]-regs[22])&MASK
            elif insn==0x8b170210:regs[16]=(regs[16]+regs[23])&MASK
            elif insn==0xd61f0200:pc=regs[16];continue
            elif insn==0xd50324df:pass  # BTI landing encoding checked, permissions not modeled.
            elif insn==0xd5381007:regs[7]=sctlr
            elif insn==0x927ff8e7:regs[7]&=MASK^1
            elif insn==0xd5033f9f:pass
            elif insn==0xd5181007:sctlr=regs[7];writes.append(step)
            elif insn==0xd5033fdf:last_isb=step
            elif insn==0xf9401681:
                assert not sctlr&1 and writes and last_isb>writes[-1]
                assert pc>>63==0 and (initial_sp-sp)==0xd0
                return {'outcome':'eligible_to_render_before_first_stack_store','sp_after_sub':hex(sp),'first_store_target':hex(sp+0x70),'last_store_target':hex(sp+0xc8),'first_data_load_pc':hex(pc),'trace':trace}
            elif insn==0xd503205f:return {'outcome':'park_before_framebuffer_access','trace':trace}
            else:raise AssertionError((hex(pc),hex(insn)))
            pc=(pc+4)&MASK
        raise AssertionError('Model bound exceeded')
    cases=[]
    for high,m,shift in [(True,True,0),(True,True,0x200000),(False,True,0),(True,False,0)]:
        result=model(high,m,shift)
        assert (result['outcome']=='eligible_to_render_before_first_stack_store')==(high and m)
        cases.append({'high_pc':high,'sctlr_m':int(m),'equal_virtual_physical_base_adjustment':hex(shift),**result})
    report={'kernel_sha256':digest,'linked_symbols':{k:hex(v) for k,v in symbols.items()},'independent_macho_segment_parser':True,'tests':len(cases),'passed':True,'device_commands':0,'limits':'Bounded instruction model only. Does not prove actual SP, translations, fetch/PAC/BTI permissions, exceptions, display or a device result. Does not determine device execution state.','cases':cases}
    (OUT/'v106-path-audit.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='cases'},indent=2))
if __name__=='__main__':main()
