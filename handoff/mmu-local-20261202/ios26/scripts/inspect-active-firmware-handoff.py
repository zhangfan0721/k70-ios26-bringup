#!/usr/bin/env python3
"""Extract the actually packaged loader for handoff analysis. No hardware commands or source edits."""
import hashlib,json,lzma,struct,subprocess,zlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'evidence/mmu-local-20261202/global-handoff-20261203';OUT.mkdir(exist_ok=True)
sha=lambda x:hashlib.sha256(x).hexdigest()
raw=(ROOT/'evidence/mmu-local-20261202/controls/V103-high-va-entry.img').read_bytes()
assert sha(raw)=='979d2dba942c83a9b3ed68a633dd88b7218f37c9b38188da57eea11cd4a34107'
ks=struct.unpack_from('<I',raw,8)[0];page=struct.unpack_from('<I',raw,36)[0];fw=raw[page:page+ks]
assert sha(fw)=='625d0032ec7aeafc4c58aaad629a6e52113a1f9302ec6b73fe633839d70eb5ea'
queue=[('packaged-firmware',fw,0)];seen=set();streams=[];loaders=[];pe_seen=set()
def offsets(data,pat):
    p=0
    while True:
        p=data.find(pat,p)
        if p<0:return
        yield p;p+=1
while queue:
    tag,data,depth=queue.pop(0)
    if sha(data) in seen:continue
    seen.add(sha(data));stream_file='firmware-stream-%02d.bin'%len(streams);(OUT/stream_file).write_bytes(data)
    streams.append({'tag':tag,'bytes':len(data),'sha256':sha(data),'local_file':stream_file,'mz_signatures':data.count(b'MZ'),'te_signatures':data.count(b'VZ'),'pe_signatures':data.count(b'PE\0\0')})
    for at in offsets(data,b'MZ'):
        try:
            if at+64>len(data):continue
            pe=at+struct.unpack_from('<I',data,at+0x3c)[0]
            if data[pe:pe+4]!=b'PE\0\0':continue
            machine,n=struct.unpack_from('<HH',data,pe+4);opt=pe+24;optsz=struct.unpack_from('<H',data,pe+20)[0]
            if machine!=0xaa64 or not 1<=n<=32 or struct.unpack_from('<H',data,opt)[0]!=0x20b:continue
            table=opt+optsz;end=struct.unpack_from('<I',data,opt+60)[0]
            for i in range(n):
                size,pointer=struct.unpack_from('<II',data,table+i*40+16);end=max(end,pointer+size)
            if not 0<end<=len(data)-at:continue
            blob=data[at:at+end]
            if b'DARWINBOOT' not in blob and 'DARWINBOOT'.encode('utf-16le') not in blob:continue
            h=sha(blob)
            if h in pe_seen:continue
            pe_seen.add(h);name='active-darwinboot-'+h[:12];fp=OUT/(name+'.efi');fp.write_bytes(blob)
            text=subprocess.check_output(['llvm-objdump','-d','--mattr=+bti,+pauth',str(fp)],text=True)
            (OUT/(name+'-disassembly.txt')).write_text(text)
            selected=[]
            for line in text.splitlines():
                try:rva=int(line.strip().split(':')[0],16)
                except ValueError:continue
                if 0x24bc<=rva<=0x2558 or 0x4814<=rva<=0x48ec:selected.append(line)
            (OUT/'packaged-handoff-selected-disassembly.txt').write_text('Packaged driver SHA256 '+h+'\nRVAs, not observed runtime PCs.\n'+'\n'.join(selected)+'\n')
            loaders.append({'sha256':h,'bytes':len(blob),'stream':tag,'offset':hex(at),'file':fp.name,'disassembly':name+'-disassembly.txt','contains_validated_text':b'inputs validated' in blob or 'inputs validated'.encode('utf-16le') in blob,'sctlr_x4_isb_offsets':[hex(i) for i in offsets(blob,struct.pack('<II',0xd5181004,0xd5033fdf))]})
        except (struct.error,ValueError):continue
    if depth>=2:continue
    for kind,pattern in [('gzip',b'\x1f\x8b\x08'),('lzma',b'\x5d')]:
        for at in offsets(data,pattern):
            try:
                if kind=='gzip':
                    d=zlib.decompressobj(16+zlib.MAX_WBITS);result=d.decompress(data[at:],32*1024*1024)
                else:
                    if at+13>len(data):continue
                    dictionary=struct.unpack_from('<I',data,at+1)[0]
                    if dictionary not in {1<<k for k in range(16,27)}:continue
                    d=lzma.LZMADecompressor(format=lzma.FORMAT_ALONE,memlimit=256*1024*1024);result=d.decompress(data[at:],max_length=32*1024*1024)
                if d.eof and result:queue.append((tag+'/'+kind+'@'+hex(at),result,depth+1))
            except (lzma.LZMAError,zlib.error,EOFError):continue
report={'image_sha256':sha(raw),'firmware_sha256':sha(fw),'streams':streams,'active_loader_candidates':loaders,'hardware_commands':0,'limits':'Packaged artifact analysis; identifying this driver does not prove a runtime call reached it or its post-ExitBootServices path.'}
(OUT/'active-firmware-report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
assert loaders,'No DARWINBOOT-bearing PE found; inspect compression format rather than trusting a source snapshot'
