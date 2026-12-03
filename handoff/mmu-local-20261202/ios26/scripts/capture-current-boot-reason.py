#!/usr/bin/env python3
"""Read-only current Android reset-reason snapshot; no reboot or device writes."""
import datetime,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];ADB='/mnt/d/Desktop/adb-fastboot/adb.exe';SERIAL='1f35b0a7'
report={'wall':datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),'scope':'read-only current Android snapshot after V108','commands':[],'limits':'Properties describe the currently observed Android boot; do not alone identify a firmware/XNU exception PC or prove a watchdog cause. No extra reboot is performed.'}
for command in [['devices','-l'],['-s',SERIAL,'shell','getprop','ro.boot.bootreason'],['-s',SERIAL,'shell','getprop','sys.boot.reason'],['-s',SERIAL,'shell','getprop','sys.boot_completed'],['-s',SERIAL,'shell','cat','/proc/uptime','/proc/sys/kernel/random/boot_id']]:
    try:
        p=subprocess.run([ADB]+command,capture_output=True,text=True,timeout=5)
        report['commands'].append({'arguments':command,'exit':p.returncode,'stdout':p.stdout,'stderr':p.stderr})
    except subprocess.TimeoutExpired:report['commands'].append({'arguments':command,'timeout_s':5});break
out=ROOT/'evidence/mmu-local-20261202/bootreason-snapshots';out.mkdir(exist_ok=True)
name=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime('%Y%m%dT%H%M%S')+'-after-v108.json'
(out/name).write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
