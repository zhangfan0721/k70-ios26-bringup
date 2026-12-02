#!/usr/bin/env python3
"""Preserve source-video hash and exact frame PTS; extract native-resolution evidence.
No upload or modification of the original video. Frame indices map to ffprobe PTS.
"""
import argparse,hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('video',type=Path);args=ap.parse_args();src=args.video
h=hashlib.sha256()
with src.open('rb') as f:
    for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
digest=h.hexdigest();out=ROOT/'evidence/mmu-local-20261202/video'/digest[:16];out.mkdir(parents=True,exist_ok=True)
meta=json.loads(subprocess.run(['ffprobe','-v','error','-show_format','-show_streams','-of','json',str(src)],capture_output=True,text=True,check=True).stdout)
frames=json.loads(subprocess.run(['ffprobe','-v','error','-select_streams','v:0','-show_frames','-show_entries','frame=best_effort_timestamp_time,key_frame','-of','json',str(src)],capture_output=True,text=True,check=True).stdout)['frames']
indices=list(range(0,len(frames),145));expr='select='+('+'.join('eq(n\\,'+str(n)+')' for n in indices))
subprocess.run(['ffmpeg','-v','error','-i',str(src),'-vf',expr,'-vsync','0','-start_number','0','-n',str(out/'coarse-%02d.png')],check=True)
report={'source':str(src),'sha256':digest,'bytes':src.stat().st_size,'metadata':meta,'frame_count':len(frames),'extracted':[{'file':'coarse-%02d.png'%i,'frame_index':n,'pts_seconds':float(frames[n]['best_effort_timestamp_time'])} for i,n in enumerate(indices)],'privacy':'Keep full clip and any Android/personal screens local; publish only relevant boot evidence with review.'}
(out/'metadata.json').write_text(json.dumps(report,indent=2));(out/'frame-pts.json').write_text(json.dumps(frames,indent=2));print(json.dumps({k:v for k,v in report.items() if k!='metadata'},indent=2))
