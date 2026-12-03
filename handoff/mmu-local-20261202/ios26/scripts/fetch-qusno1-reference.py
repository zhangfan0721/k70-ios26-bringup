#!/usr/bin/env python3
"""Read pinned public reference sources; never execute or apply downloaded content."""
import base64,concurrent.futures,hashlib,json,urllib.request
from pathlib import Path
R=Path(__file__).resolve().parents[1];O=R/'evidence/mmu-local-20261202/reference-qusno1';O.mkdir(exist_ok=True)
COMMIT='2b350fb0ed773978e59f5fceb595ca0edf93648a';REPO='qusno1/UniXNU-vermeer'
FILES=['README.md','porting.toml','reports/2026-11-09-uefi-menu.md','reports/2026-11-10-kernel-to-bsd-init.md','reports/2026-11-10-framebuffer-console-and-apfs.md','patches/xnu/vermeer-kernel-stack-shift.patch','patches/xnu/vermeer-framebuffer-console.patch','package/BootWatchdogPolicy.c','package/BootReset.c','scripts/patch-xnu-entry-probe.py','board.toml','patches/xnu/series']
def fetch(path):
    url='https://api.github.com/repos/'+REPO+'/contents/'+path+'?ref='+COMMIT
    req=urllib.request.Request(url,headers={'User-Agent':'bringup-reference-reader','Accept':'application/vnd.github+json'})
    with urllib.request.urlopen(req,timeout=30) as f:d=json.load(f)
    assert d['encoding']=='base64';content=base64.b64decode(d['content']);assert len(content)==d['size']
    gitsha=hashlib.sha1(b'blob '+str(len(content)).encode()+b'\0'+content).hexdigest();assert gitsha==d['sha']
    target=O/path;target.parent.mkdir(parents=True,exist_ok=True)
    if target.exists():assert target.read_bytes()==content,'Pinned reference changed'
    else:target.write_bytes(content)
    return {'path':path,'git_blob_sha1':gitsha,'bytes':len(content),'source_url':'https://github.com/'+REPO+'/blob/'+COMMIT+'/'+path}
rows=[];errors=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    futures={pool.submit(fetch,p):p for p in FILES}
    for f in concurrent.futures.as_completed(futures):
        try:rows.append(f.result())
        except Exception as e:errors.append({'path':futures[f],'error':str(e)})
report={'repository':REPO,'commit':COMMIT,'fetched':sorted(rows,key=lambda r:r['path']),'errors':errors,'downloaded_code_executed':False}
(O/'reference-manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
