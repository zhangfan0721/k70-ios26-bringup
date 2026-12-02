#!/usr/bin/env python3
"""Measure video color-band intervals; save exact boundary frames for visual review.
Pixel thresholds describe frames only, never CPU execution after a displayed band.
"""
import argparse,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--sha-prefix',default='2894bc70ea5127c7');args=ap.parse_args()
assert len(args.sha_prefix)==16 and all(c in '0123456789abcdef' for c in args.sha_prefix)
out=ROOT/'evidence/mmu-local-20261202/video'/args.sha_prefix
meta=json.loads((out/'metadata.json').read_text());pts=json.loads((out/'frame-pts.json').read_text());src=meta['source']
p=subprocess.Popen(['ffmpeg','-v','error','-i',src,'-vf','scale=72:128','-f','rawvideo','-pix_fmt','rgb24','-'],stdout=subprocess.PIPE)
rows=[];size=72*128*3
for i,frame in enumerate(pts):
    raw=p.stdout.read(size);assert len(raw)==size
    def fraction(box,predicate):
        x0,y0,x1,y1=box;n=0;count=0
        for y in range(y0,y1):
            for x in range(x0,x1):
                off=(y*72+x)*3;r,g,b=raw[off:off+3];n+=bool(predicate(r,g,b));count+=1
        return n/count
    pink=fraction((12,22,60,27),lambda r,g,b:r>140 and b>140 and g<0.85*min(r,b))
    blue=fraction((12,14,60,19),lambda r,g,b:b>150 and r<100 and g<150)
    white=fraction((29,59,43,66),lambda r,g,b:min(r,g,b)>150 and max(r,g,b)-min(r,g,b)<50)
    rows.append({'frame':i,'pts_seconds':float(frame['best_effort_timestamp_time']),'pink_fraction':pink,'blue_fraction':blue,'center_white_fraction':white})
assert p.wait()==0
hits=[r['frame'] for r in rows if r['pink_fraction']>0.5 and r['blue_fraction']>0.5]
assert hits
intervals=[]
for n in hits:
    if intervals and intervals[-1][1]+1==n:intervals[-1][1]=n
    else:intervals.append([n,n])
first,last=hits[0],hits[-1]
candidates={max(0,first-1),first,last,min(len(rows)-1,last+1)}
# Native frames at half-second steps after band disappearance reveal black/Redmi transition.
for delta in [0.5,1,1.5,2,2.5,3]:
    target=rows[last]['pts_seconds']+delta;candidates.add(min(range(len(rows)),key=lambda n:abs(rows[n]['pts_seconds']-target)))
indices=sorted(candidates);expr='select='+('+'.join('eq(n\\,'+str(n)+')' for n in indices))
subprocess.run(['ffmpeg','-v','error','-i',src,'-vf',expr,'-vsync','0','-start_number','0','-n',str(out/'boundary-%02d.png')],check=True)
report={'source_sha256':meta['sha256'],'threshold':'pink>0.5 and blue>0.5 over fixed ROI; review exact frames before asserting event boundaries','band_intervals':[{'first_frame':a,'first_pts':rows[a]['pts_seconds'],'last_frame':b,'last_pts':rows[b]['pts_seconds'],'next_pts':rows[min(b+1,len(rows)-1)]['pts_seconds']} for a,b in intervals],'boundaries':[{'file':'boundary-%02d.png'%i,**rows[n]} for i,n in enumerate(indices)]}
(out/'color-measurements.json').write_text(json.dumps(rows,indent=2));(out/'boundaries.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
