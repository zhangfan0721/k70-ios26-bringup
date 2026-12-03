#!/usr/bin/env python3
"""V107: data-only high-bank qualification in all four packaged firmware tables; V103 XNU unchanged."""
import gzip,hashlib,importlib.util,json,lzma,struct,zlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'evidence/mmu-local-20261202';G=OUT/'global-handoff-20261203';DEST=OUT/'controls';NAME='V107-highbank-qualified'
def load(name,path):
    s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
sha=lambda x:hashlib.sha256(x).hexdigest()
def main():
    c=load('containers',ROOT/'scripts/firmware-containers.py');b=load('boot_builder',ROOT/'scripts/prepare-mmu-controls.py')
    raw=(DEST/'V103-high-va-entry.img').read_bytes();assert sha(raw)=='979d2dba942c83a9b3ed68a633dd88b7218f37c9b38188da57eea11cd4a34107'
    pg=struct.unpack_from('<I',raw,36)[0];ks=struct.unpack_from('<I',raw,8)[0];rs=struct.unpack_from('<I',raw,16)[0];ro=pg+c.align(ks,pg)
    decoder=zlib.decompressobj(31);old_outer=decoder.decompress(raw[pg:pg+ks]);assert decoder.eof
    trailer=decoder.unused_data;assert trailer.startswith(b'\xd0\x0d\xfe\xed');outer=bytearray(old_outer)
    assert sha(old_outer)=='37ef154c98e14d25b0151f7417dc7ee91277d4ae8d1be8c7036bb052728602a1'
    layout=json.loads((G/'firmware-container-layout.json').read_text())
    container=next(h for h in layout['firmware-stream-01.bin']['target_containers'] if h['file']['type']==11)
    fv,f,s=container['fv'],container['file'],container['sections'][0]
    assert container['last_file_in_volume'] and s['guid']=='ee4e5898-3914-4259-9d6e-dc7bd79403cf' and s['attributes']==1
    assert f['header_size']==24 and s['header_size']==4 and f['size']==24+s['size']
    payload=s['off']+s['data_offset'];old_lzma=old_outer[payload:s['off']+s['size']]
    old_inner=lzma.decompress(old_lzma,format=lzma.FORMAT_ALONE);inner=bytearray(old_inner)
    assert sha(old_inner)=='54cc4888e77eae31bbc3a206395f5035b7bada95337bb86a59d3ea130727107c'
    mutations=[]
    def fix_tables(data,original,label):
        allowed=set();pattern=struct.pack('<QQ',0x880000000,0x3b300000);positions=[];at=0
        while True:
            at=original.find(pattern,at)
            if at<0:break
            positions.append(at);at+=1
        assert len(positions)==(1 if label=='outer' else 3)
        for at in positions:
            assert original[at-32:at].split(b'\0')[0]==b'DRAM bank 1 low'
            assert struct.unpack_from('<5I',original,at+16)[1:4:2]==(0,7)
            low=at-72;assert struct.unpack_from('<QQ',original,low)==(0xe671d000,0x190e3000)
            assert struct.unpack_from('<5I',original,low+16)[1:4:2]==(5,0),'Preserve actual low-gap reservation'
            match=[]
            for v in c.volumes(original):
                for file in c.files(original,v):
                    if file['off']<=at<file['off']+file['size']:match.append((file,c.sections(original,file)))
            assert len(match)==1;file,sections=match[0]
            section=next(x for x in sections if x['off']<=at<x['off']+x['size']);base=section['off']+section['header_size']
            # Confirm the changed constant is in non-executable PE/TE section data.
            if section['type']==0x10:
                pe=base+struct.unpack_from('<I',original,base+60)[0];assert original[pe:pe+4]==b'PE\0\0'
                n=struct.unpack_from('<H',original,pe+6)[0];opt=pe+24;optsz=struct.unpack_from('<H',original,pe+20)[0];table=opt+optsz;adjust=0
                assert struct.unpack_from('<II',original,opt+112+4*8)==(0,0),'Signed PE requires source rebuild'
                assert struct.unpack_from('<I',original,opt+64)[0]==0,'Nonzero PE checksum requires dedicated handling'
            else:
                assert section['type']==0x12 and original[base:base+2]==b'VZ';n=original[base+4];table=base+40;adjust=struct.unpack_from('<H',original,base+6)[0]-40
            owners=[]
            for j in range(n):
                sh=table+j*40;size,pointer=struct.unpack_from('<II',original,sh+16);lo=base+pointer-adjust
                if lo<=at and at+16<=lo+size:owners.append(struct.unpack_from('<I',original,sh+36)[0])
            assert len(owners)==1 and not owners[0]&0x20000000,'Constant must not reside in code'
            assert not file['attrs']&0x40,'Unexpected checksummed leaf; stop before output'
            struct.pack_into('<Q',data,at+8,0x39d00000);allowed.update(range(at+8,at+16))
            mutations.append({'stream':label,'descriptor_offset':hex(at),'ffs_guid':file['guid'],'image_format':'PE' if section['type']==0x10 else 'TE','low_gap_still_reserved':True,'code_section_unchanged':True})
        assert all(i in allowed for i,(x,y) in enumerate(zip(original,data)) if x!=y)
        for v in c.volumes(data):c.files(data,v)
    fix_tables(inner,old_inner,'inner');fix_tables(outer,old_outer,'outer')
    dictionary=struct.unpack_from('<I',old_lzma,1)[0]
    compressed=lzma.compress(bytes(inner),format=lzma.FORMAT_ALONE,filters=[{'id':lzma.FILTER_LZMA1,'dict_size':dictionary,'lc':3,'lp':0,'pb':2,'preset':9}])
    compressed=compressed[:5]+struct.pack('<Q',len(inner))+compressed[13:]
    assert compressed[:5]==old_lzma[:5] and lzma.decompress(compressed,format=lzma.FORMAT_ALONE)==inner
    section=bytearray(old_outer[s['off']:payload])+compressed;assert len(section)<0xffffff
    section[:3]=len(section).to_bytes(3,'little')
    header=bytearray(old_outer[f['off']:f['off']+24]);new_size=24+len(section);assert new_size<0xffffff
    header[20:23]=new_size.to_bytes(3,'little');header[16]=0;state=header[23];file_sum=header[17];header[17]=header[23]=0;header[16]=(-sum(header))&255;header[17]=file_sum;header[23]=state
    old_end=f['off']+f['size'];new_end=f['off']+new_size;end=c.align(max(old_end,new_end),8)
    assert end+24<=fv['off']+fv['size']
    assert old_outer[old_end:end+24]==b'\xff'*(end+24-old_end),'Expansion must consume only verified erased space'
    outer[f['off']:end]=b'\xff'*(end-f['off']);outer[f['off']:new_end]=header+section
    for v in c.volumes(outer):
        fs=c.files(outer,v)
        for ff in fs:c.sections(outer,ff)
    assert outer[:192]==old_outer[:192] and len(outer)==len(old_outer)
    assert outer[end:]==old_outer[end:],'Opaque trailing firmware data must be preserved'
    assert lzma.decompress(outer[payload:s['off']+len(section)],format=lzma.FORMAT_ALONE)==inner
    # Independent round-trip parses inspect the regenerated container rather than old offsets.
    ff=next(x for x in c.files(outer,c.volumes(outer)[0]) if x['guid']==f['guid']);ss=c.sections(outer,ff)[0]
    decoded=lzma.decompress(outer[ss['off']+ss['data_offset']:ss['off']+ss['size']],format=lzma.FORMAT_ALONE);assert decoded==inner
    fw=gzip.compress(bytes(outer),compresslevel=9,mtime=0)+trailer
    check=zlib.decompressobj(31);assert check.decompress(fw)==outer and check.eof and check.unused_data==trailer
    new_ro=pg+c.align(len(fw),pg);image=bytearray(raw[:pg]+fw+bytes(new_ro-pg-len(fw))+raw[ro:])
    struct.pack_into('<I',image,8,len(fw));image[576:608]=b.boot_id(image)
    assert image[new_ro:new_ro+rs]==raw[ro:ro+rs] and len(image)==new_ro+rs
    h0=bytearray(raw[:pg]);h1=bytearray(image[:pg]);h0[8:12]=h1[8:12];h0[576:608]=h1[576:608];assert h0==h1
    kernel=b.Fat32(image[new_ro:new_ro+rs]).read('EFI/UniXNU/Payloads/kernel.macho');assert sha(kernel)=='439e7959fe82cdcd095f941b0d527986d81f03f453d4282eb07ddf7a34f98122'
    for path,data in [(DEST/(NAME+'.img'),image),(DEST/(NAME+'.macho'),kernel)]:
        if path.exists():assert path.read_bytes()==data,'Existing output differs: '+str(path)
        else:path.write_bytes(data)
    v={'name':NAME,'mode':'firmware-highbank-qualification','delay_seconds':0,'image':str((DEST/(NAME+'.img')).relative_to(ROOT)),'sha256':sha(image),'kernel_sha256':sha(kernel),'bytes':len(image),'firmware_sha256':sha(fw),'expected_terminal_behavior':'screen_halt','observation_window_s':30,'no_automatic_reset':True,'band3':'unchanged V103 yellow native-entry witness; no new kernel probe','changed_highbank_descriptors':mutations,'fat_byte_identical_to_v103':True,'header_id_correct':image[576:608]==b.boot_id(image),'bootshim_byte_identical':True,'appended_dtb_trailer_sha256':sha(trailer),'appended_dtb_trailer_bytes':len(trailer),'appended_dtb_trailer_unchanged':True,'firmware_code_sections_unchanged':True}
    report={'baseline_boot_sha256':sha(raw),'baseline_firmware_sha256':sha(raw[pg:pg+ks]),'variants':[v],'packaging':{'old_firmware_bytes':ks,'new_firmware_bytes':len(fw),'old_fat_offset':ro,'new_fat_offset':new_ro,'compression_and_container_roundtrip_passed':True,'leaf_checksum_policy':'original zero optional PE checksums and fixed FFS checksums preserved; changing no executable bytes','source_change_equivalent':'qualify-highbank-live-fdt.patch in all four actual tables'},'device_execution':'NOT RUN','limits':'Data-only conservative memory qualification. Does not prove this gap caused earlier failures or a successful boot. No source checkout replaced.'}
    (DEST/'highbank-manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
