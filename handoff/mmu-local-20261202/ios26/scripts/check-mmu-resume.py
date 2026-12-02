#!/usr/bin/env python3
"""Read-only resume checks, with bounded USB queries and project-process filtering."""
import datetime,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'evidence/mmu-local-20261202';results=[]
for cmd in [['/mnt/d/Desktop/adb-fastboot/adb.exe','devices','-l'],['/mnt/d/Desktop/adb-fastboot/fastboot.exe','-s','1f35b0a7','getvar','product']]:
    try:
        p=subprocess.run(cmd,capture_output=True,timeout=5);r={'command':cmd,'exit':p.returncode,'stdout':p.stdout.decode(errors='replace'),'stderr':p.stderr.decode(errors='replace')}
    except subprocess.TimeoutExpired as e:r={'command':cmd,'timeout':5,'stdout':(e.stdout or b'').decode(errors='replace'),'stderr':(e.stderr or b'').decode(errors='replace')}
    results.append(r)
p=subprocess.run(['ps','-eo','pid,args'],capture_output=True,text=True,check=True)
processes=[l for l in p.stdout.splitlines() if any(n in l for n in ['run-mmu-trial-cycle.py','boot-mmu-control.py']) and 'ps -eo' not in l]
r={'time':datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),'queries':results,'matching_project_processes':processes,'device_mutations':0}
(OUT/'resume-20261203.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
