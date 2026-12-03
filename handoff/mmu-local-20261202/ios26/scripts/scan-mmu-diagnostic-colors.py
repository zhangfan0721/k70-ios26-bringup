#!/usr/bin/env python3
"""Whole-clip band candidates, including V106 cyan. Negative scans do not locate CPU faults."""
import argparse,hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
COLORS=('blue','magenta','green','red','white','cyan','yellow')

def qualifies(r,g,b):
    return {'blue':b>150 and r<110 and g<155,
            'magenta':r>140 and b>140 and g<0.85*min(r,b),
            'green':g>150 and max(r,b)<0.6*g,
            'red':r>150 and max(g,b)<0.6*r,
            'white':min(r,g,b)>=175 and max(r,g,b)-min(r,g,b)<=45,
            'cyan':g>150 and b>150 and r<0.6*min(g,b),
            'yellow':r>150 and g>150 and b<0.6*min(r,g)}

def frame_metrics(data):
    assert len(data)==72*128*3
    runs=dict.fromkeys(COLORS,0);best=dict.fromkeys(COLORS,0)
    for y in range(8,44):
        counts=dict.fromkeys(COLORS,0)
        for x in range(12,58):
            n=(y*72+x)*3
            for k,v in qualifies(*data[n:n+3]).items():counts[k]+=v
        for k in COLORS:
            runs[k]=runs[k]+1 if counts[k]>=35 else 0;best[k]=max(best[k],runs[k])
    return best

def self_test():
    tests=[]
    def fixture(rgb,width=46,height=3):
        data=bytearray(72*128*3)
        for y in range(20,20+height):
            for x in range(12,12+width):
                n=(y*72+x)*3;data[n:n+3]=bytes(rgb)
        return data
    for color,rgb in {'blue':(0,0,255),'magenta':(255,0,255),'green':(0,255,0),'red':(255,0,0),'white':(255,255,255),'cyan':(0,255,255),'yellow':(255,255,0)}.items():
        result=frame_metrics(fixture(rgb));assert result[color]==3 and all(v==0 for k,v in result.items() if k!=color)
        tests.append('synthetic_'+color+'_three_broad_rows')
    assert not any(frame_metrics(fixture((0,0,255),width=1)).values());tests.append('narrow_blue_not_a_band')
    assert frame_metrics(fixture((0,255,255),height=2))['cyan']==2;tests.append('two_rows_below_three_row_candidate_threshold')
    assert not any(frame_metrics(bytes(72*128*3)).values());tests.append('dark_fixture_no_band')
    return {'kind':'synthetic classifier checks, not device results','tests':len(tests),'passed':True,'cases':tests}

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('prefix',nargs='?');ap.add_argument('--self-test',action='store_true');ap.add_argument('--rotate-cw',action='store_true');a=ap.parse_args()
    if a.self_test:print(json.dumps(self_test(),indent=2));return
    if not a.prefix or len(a.prefix)!=16 or any(c not in '0123456789abcdef' for c in a.prefix):ap.error('prefix must be 16 lowercase hexadecimal characters')
    out=ROOT/'evidence/mmu-local-20261202/video'/a.prefix
    meta=json.loads((out/'metadata.json').read_text());frames=json.loads((out/'frame-pts.json').read_text())
    assert len(frames)==meta['frame_count'] and frames
    digest=hashlib.sha256()
    with Path(meta['source']).open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):digest.update(block)
    assert digest.hexdigest()==meta['sha256'] and digest.hexdigest().startswith(a.prefix)
    vs=next(x for x in meta['metadata']['streams'] if x['codec_type']=='video')
    if a.rotate_cw:assert vs['width']>vs['height'],'Explicit clockwise rotation expects landscape source'
    else:assert vs['width']<=vs['height'],'Inspect phone orientation before using portrait ROIs'
    rotation='transpose=1,' if a.rotate_cw else ''
    p=subprocess.Popen(['ffmpeg','-v','error','-i',meta['source'],'-vf',rotation+'scale=72:128','-f','rawvideo','-pix_fmt','rgb24','-'],stdout=subprocess.PIPE)
    rows=[]
    try:
        for i,f in enumerate(frames):rows.append({'frame':i,'pts_seconds':float(f['best_effort_timestamp_time']),**frame_metrics(p.stdout.read(72*128*3))})
    finally:p.stdout.close();exit_code=p.wait()
    assert exit_code==0
    report={'detector_version':2,'rotation_clockwise_degrees':90 if a.rotate_cw else 0,'source_sha256':meta['sha256'],'frame_count':len(rows),'roi':'72x128 computational sample; x12..57 y8..43; >=35/46 qualifying pixels in >=3 consecutive rows','colors':{},'limits':'Candidate detection only. Inspect native frames and correlate the actual image. Missing bands, reflections or a later reboot do not prove a particular fault.'}
    for k in COLORS:
        hits=[r for r in rows if r[k]>=3];report['colors'][k]={'hit_frames':len(hits),'max_consecutive_rows':max(r[k] for r in rows),'first':hits[0] if hits else None,'last':hits[-1] if hits else None}
    indices=sorted(set([len(rows)-1]+[min(range(len(rows)),key=lambda n:abs(rows[n]['pts_seconds']-t)) for t in (6.5,7,7.5,8)]))
    expr=rotation+'select='+('+'.join('eq(n\\,'+str(n)+')' for n in indices))
    targets=[out/('diagnostic-v2-%02d.png'%i) for i in range(len(indices))]
    assert not any(p.exists() for p in targets),'V2 extraction already exists; preserve it and inspect instead of overwriting'
    subprocess.run(['ffmpeg','-v','error','-i',meta['source'],'-vf',expr,'-vsync','0','-start_number','0','-n',str(out/'diagnostic-v2-%02d.png')],check=True)
    report['review_candidates']=[{'file':targets[i].name,'frame':n,'pts_seconds':rows[n]['pts_seconds']} for i,n in enumerate(indices)]
    (out/'diagnostic-color-scan-v2.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
