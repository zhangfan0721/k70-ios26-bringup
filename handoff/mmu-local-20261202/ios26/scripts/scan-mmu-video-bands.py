#!/usr/bin/env python3
"""Scan all submitted-video frames for horizontal blue/magenta bands despite camera shifts.
Saves candidate native frames for visual review. A negative scan is not CPU evidence.
"""
import argparse,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];ap=argparse.ArgumentParser();ap.add_argument('prefix');ap.add_argument('--rotate-cw',action='store_true');args=ap.parse_args();assert len(args.prefix)==16 and all(c in '0123456789abcdef' for c in args.prefix)
out=ROOT/'evidence/mmu-local-20261202/video'/args.prefix;meta=json.loads((out/'metadata.json').read_text());frames=json.loads((out/'frame-pts.json').read_text())
vs=next(s for s in meta['metadata']['streams'] if s['codec_type']=='video')
assert vs['width']<=vs['height'] or args.rotate_cw, 'Review landscape phone orientation and pass --rotate-cw when its head is at the left'
filtergraph=('transpose=1,' if args.rotate_cw else '')+'scale=72:128'
tag='scan-cw' if args.rotate_cw else 'scan'
p=subprocess.Popen(['ffmpeg','-v','error','-i',meta['source'],'-vf',filtergraph,'-f','rawvideo','-pix_fmt','rgb24','-'],stdout=subprocess.PIPE)
rows=[]
for i,frame in enumerate(frames):
    raw=p.stdout.read(72*128*3);assert len(raw)==72*128*3;blue=[];pink=[]
    for y in range(8,40):
        bn=pn=0
        for x in range(10,62):
            k=(y*72+x)*3;r,g,b=raw[k:k+3]
            bn+=b>150 and r<110 and g<155;pn+=r>140 and b>140 and g<0.85*min(r,b)
        blue.append(bn/52);pink.append(pn/52)
    rows.append({'frame':i,'pts_seconds':float(frame['best_effort_timestamp_time']),'blue_rows_over_half':sum(x>0.5 for x in blue),'pink_rows_over_half':sum(x>0.5 for x in pink),'max_pink_row_fraction':max(pink)})
assert p.wait()==0;hits=[r['frame'] for r in rows if r['blue_rows_over_half']>=3 and r['pink_rows_over_half']>=3]
ranked=sorted(rows,key=lambda r:(r['pink_rows_over_half'],r['max_pink_row_fraction']),reverse=True)
indices=set()
if hits:
    for n in [hits[0]-1,hits[0],hits[-1],hits[-1]+1]:indices.add(max(0,min(len(rows)-1,n)))
else:
    for r in ranked[:3]:indices.add(r['frame'])
    # Inspect the loader handoff more densely even when colors were not detected.
    for seconds in [4.5,5,5.5,6,6.5,7]:indices.add(min(range(len(rows)),key=lambda n:abs(rows[n]['pts_seconds']-seconds)))
indices=sorted(indices);expr='select='+('+'.join('eq(n\\,'+str(n)+')' for n in indices))
subprocess.run(['ffmpeg','-v','error','-i',meta['source'],'-vf',expr,'-vsync','0','-start_number','0','-n',str(out/(tag+'-%02d.png'))],check=True)
r={'source_sha256':meta['sha256'],'scan':'columns 10..61; rows 8..39 in 72x128 computational RGB sample; >=3 blue and >=3 pink rows with >half qualifying pixels','hit_frames':len(hits),'first_hit':rows[hits[0]] if hits else None,'last_hit':rows[hits[-1]] if hits else None,'max_pink_rows':max(x['pink_rows_over_half'] for x in rows),'orientation_correction':'clockwise 90 degrees before ROI analysis' if args.rotate_cw else 'none','review_candidates':[{'file':tag+'-%02d.png'%i,**rows[n]} for i,n in enumerate(indices)],'limits':'No visible band in sampled frames does not prove XNU was never entered; inspect original frames, scanout and camera timing.'}
(out/('all-frame-band-scan-cw.json' if args.rotate_cw else 'all-frame-band-scan.json')).write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
