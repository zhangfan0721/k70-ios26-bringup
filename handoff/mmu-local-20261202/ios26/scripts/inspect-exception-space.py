#!/usr/bin/env python3
import importlib.util,json,subprocess
from pathlib import Path
R=Path(__file__).resolve().parents[1];O=R/'evidence/mmu-local-20261202';P=O/'controls/V107-highbank-qualified.macho'
s=importlib.util.spec_from_file_location('b',R/'scripts/prepare-mmu-controls.py');b=importlib.util.module_from_spec(s);s.loader.exec_module(b);data=P.read_bytes();assert b.sha(data)=='439e7959fe82cdcd095f941b0d527986d81f03f453d4282eb07ddf7a34f98122'
lo=0xfffffff007530000;hi=0xfffffff007534000;runs=[];start=None
for va in range(lo,hi,4):
    if b.word(data,va)==0:
        if start is None:start=va
    elif start is not None:
        if va-start>=0x100:runs.append({'start':hex(start),'end':hex(va),'bytes':va-start})
        start=None
symbols=[]
for line in subprocess.check_output(['llvm-nm','-n',str(P)],text=True).splitlines():
    cols=line.split()
    if len(cols)==3 and lo<=int(cols[0],16)<hi:symbols.append(line)
report={'kernel_sha256':b.sha(data),'zero_runs':runs,'symbols':symbols,'shim_words':{hex(a):hex(b.word(data,a)) for a in range(0xfffffff007533454,0xfffffff007533468,4)}}
(O/'exception-space.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
