#!/usr/bin/env python3
"""Whole-clip diagnostic-band candidate scan. Negative results do not locate a CPU fault."""
import argparse,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser();ap.add_argument('prefix');a=ap.parse_args()
assert len(a.prefix)==16 and all(c in '0123456789abcdef' for c in a.prefix)
out=ROOT/'evidence/mmu-local-20261202/video'/a.prefix
meta=json.loads((out/'metadata.json').read_text());frames=json.loads((out/'frame-pts.json').read_text())
vs=next(x for x in meta['metadata']['streams'] if x['codec_type']=='video');assert vs['width']<=vs['height'],'Inspect phone orientation before using portrait ROIs'
p=subprocess.Popen(['ffmpeg','-v','error','-i',meta['source'],'-vf','scale=72:128','-f','rawvideo','-pix_fmt','rgb24','-'],stdout=subprocess.PIPE)
colors=['blue','magenta','green','red','white'];rows=[]
for i,f in enumerate(frames):
    data=p.stdout.read(72*128*3);assert len(data)==72*128*3
    runs={k:0 for k in colors};best={k:0 for k in colors}
    for y in range(8,44):
        counts={k:0 for k in colors}
        for x in range(12,58):
            n=(y*72+x)*3;r,g,b=data[n:n+3]
            counts['blue']+=b>150 and r<110 and g<155
            counts['magenta']+=r>140 and b>140 and g<0.85*min(r,b)
            counts['green']+=g>150 and max(r,b)<0.6*g
            counts['red']+=r>150 and max(g,b)<0.6*r
            counts['white']+=min(r,g,b)>=175 and max(r,g,b)-min(r,g,b)<=45
        for k in colors:
            runs[k]=runs[k]+1 if counts[k]>=35 else 0;best[k]=max(best[k],runs[k])
    rows.append({'frame':i,'pts_seconds':float(f['best_effort_timestamp_time']),**best})
assert p.wait()==0
report={'source_sha256':meta['sha256'],'frame_count':len(rows),'roi':'72x128 computational sample; x12..57 y8..43; >=35/46 qualifying pixels in >=3 consecutive rows','colors':{},'limits':'Candidate detection only; darkness, missing bands and a later reboot do not prove a particular fault.'}
for k in colors:
    hits=[r for r in rows if r[k]>=3]
    report['colors'][k]={'hit_frames':len(hits),'max_consecutive_rows':max(r[k] for r in rows),'first':hits[0] if hits else None,'last':hits[-1] if hits else None}
# Keep exact source frames for later review, not computational downsample images.
indices=sorted(set([len(rows)-1]+[min(range(len(rows)),key=lambda n:abs(rows[n]['pts_seconds']-t)) for t in (6.5,7,7.5,8)]))
expr='select='+('+'.join('eq(n\\,'+str(n)+')' for n in indices))
subprocess.run(['ffmpeg','-v','error','-i',meta['source'],'-vf',expr,'-vsync','0','-start_number','0','-n',str(out/'diagnostic-%02d.png')],check=True)
report['review_candidates']=[{'file':'diagnostic-%02d.png'%i,'frame':n,'pts_seconds':rows[n]['pts_seconds']} for i,n in enumerate(indices)]
(out/'diagnostic-color-scan.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
