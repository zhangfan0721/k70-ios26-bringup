#!/usr/bin/env python3
"""Bounded FV/FFS/section readers for the pinned V107 data-only firmware repack."""
import json,struct,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'evidence/mmu-local-20261202/global-handoff-20261203'
def align(n,a):return (n+a-1)&~(a-1)
def volumes(data):
    result=[];at=0
    while True:
        sig=data.find(b'_FVH',at)
        if sig<0:break
        at=sig+4;base=sig-40
        if base<0 or base+56>len(data):continue
        size=struct.unpack_from('<Q',data,base+32)[0];hlen=struct.unpack_from('<H',data,base+48)[0]
        if not 56<=hlen<=size<=len(data)-base or hlen%2:continue
        assert sum(struct.unpack_from('<'+'H'*(hlen//2),data,base))&0xffff==0,'FV header checksum'
        result.append({'off':base,'size':size,'header_size':hlen,'attrs':struct.unpack_from('<I',data,base+44)[0],'ext_header_offset':struct.unpack_from('<H',data,base+52)[0]})
    return result

def files(data,v):
    at=v['off']+align(v['header_size'],8);end=v['off']+v['size'];result=[]
    while at+24<=end:
        if data[at:at+24] in (b'\xff'*24,b'\0'*24):break
        size=int.from_bytes(data[at+20:at+23],'little');hlen=24;attrs=data[at+19]
        if size==0xffffff and attrs&1:size=struct.unpack_from('<Q',data,at+24)[0];hlen=32
        assert hlen<=size<=end-at,('FFS size',hex(at),size)
        header=bytearray(data[at:at+hlen]);file_checksum=header[17];header[17]=header[23]=0
        assert sum(header)&255==0,('FFS header checksum',hex(at))
        if attrs&0x40:assert (sum(data[at+hlen:at+size])+file_checksum)&255==0,('FFS data checksum',hex(at))
        else:assert file_checksum==0xaa,('FFS fixed checksum',hex(at),file_checksum)
        result.append({'off':at,'size':size,'header_size':hlen,'attrs':attrs,'type':data[at+18],'guid':str(uuid.UUID(bytes_le=bytes(data[at:at+16]))),'fv_off':v['off']})
        at=v['off']+align(at+size-v['off'],8)
    return result

def sections(data,f):
    at=f['off']+f['header_size'];end=f['off']+f['size'];result=[]
    if f['type'] in (1,0xf0):return result
    while at+4<=end:
        size=int.from_bytes(data[at:at+3],'little');hlen=4
        if size==0xffffff:size=struct.unpack_from('<I',data,at+4)[0];hlen=8
        assert hlen<=size<=end-at,('section size',hex(at),size,end)
        s={'off':at,'size':size,'header_size':hlen,'type':data[at+3]}
        if s['type']==2:
            s['guid']=str(uuid.UUID(bytes_le=bytes(data[at+hlen:at+hlen+16])))
            s['data_offset']=struct.unpack_from('<H',data,at+hlen+16)[0];s['attributes']=struct.unpack_from('<H',data,at+hlen+18)[0]
        if s['type']==0x15:s['ui']=data[at+hlen:at+size].decode('utf-16le',errors='replace').rstrip('\0')
        result.append(s);at=align(at+size,4)
    return result

def main():
    report={}
    for filename,targets in [('firmware-stream-01.bin',[0xc0f0]),('firmware-stream-02.bin',[0x24cfdc,0x2a8374,0x2da06c])]:
        data=(OUT/filename).read_bytes();pattern=struct.pack('<QQ',0x880000000,0x3b300000)
        high=[];pos=0
        while True:
            pos=data.find(pattern,pos)
            if pos<0:break
            high.append(pos);pos+=1
        targets=sorted(set(targets+high));vs=volumes(data);hits=[]
        for v in vs:
            fs=files(data,v)
            for f in fs:
                if any(f['off']<=a<f['off']+f['size'] for a in targets):hits.append({'fv':v,'file':f,'sections':sections(data,f),'last_file_in_volume':f==fs[-1],'following_free_bytes':v['off']+v['size']-(f['off']+f['size'])})
        assert hits and all(any(h['file']['off']<=a<h['file']['off']+h['file']['size'] for h in hits) for a in targets),(filename,hits)
        report[filename]={'volumes':vs,'high_descriptor_offsets':high,'target_containers':hits}
    (OUT/'firmware-container-layout.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
