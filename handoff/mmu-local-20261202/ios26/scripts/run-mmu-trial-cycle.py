#!/usr/bin/env python3
"""One operator-requested V99 temporary-boot cycle. No partition or slot writes.
Checks Android model, boot completion and slot, reboots to bootloader, then calls
the hash-pinned single-trial collector once. Negative results stop the cycle.
"""
import argparse,datetime,hashlib,importlib.util,json,subprocess,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'evidence/mmu-local-20261202';SERIAL='1f35b0a7'
ADB='/mnt/d/Desktop/adb-fastboot/adb.exe';FB='/mnt/d/Desktop/adb-fastboot/fastboot.exe'
s=importlib.util.spec_from_file_location('boot_control',ROOT/'scripts/boot-mmu-control.py');m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('variant',choices=['V99-off-5s','V99-off-15s','V99-on-5s','V99-on-15s','V100-after-arm-vm-init','V101-before-arm-vm-init','V102-mmu-readback','V103-high-va-entry','V104-arm-init-stack','V105-stack-write-translation','V106-before-stack-store','V107-highbank-qualified','V108-qualified-before-stack-store','V109-exception-calibration','V109-exception-repro']);ap.add_argument('--manifest',type=Path);ap.add_argument('--screen-ready',action='store_true',help='operator is ready to record and manually restart a screen-halt probe');args=ap.parse_args()
    filename={'V100-after-arm-vm-init':'native-checkpoint-manifest.json','V101-before-arm-vm-init':'before-vm-init-manifest.json','V102-mmu-readback':'readback-manifest.json','V103-high-va-entry':'high-va-entry-manifest.json','V104-arm-init-stack':'arm-init-stack-manifest.json','V105-stack-write-translation':'stack-write-manifest.json','V106-before-stack-store':'before-store-manifest.json','V107-highbank-qualified':'highbank-manifest.json','V108-qualified-before-stack-store':'qualified-before-store-manifest.json','V109-exception-calibration':'exception-capture-manifest.json','V109-exception-repro':'exception-capture-manifest.json'}.get(args.variant,'manifest.json')
    manifest=args.manifest or OUT/'controls'/filename;v,img=m.checked_variant(manifest,args.variant)
    expected_halt=v.get('expected_terminal_behavior')=='screen_halt'
    if expected_halt and not args.screen_ready:
        ap.error('screen-halt probe requires --screen-ready (recording and manual restart ready)')
    window=v.get('observation_window_s',90)
    if not 30<=window<=180:ap.error('manifest observation window must be between 30 and 180 seconds')
    stamp=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime('%Y%m%dT%H%M%S');log=OUT/'trials'/(stamp+'-'+args.variant+'-cycle.jsonl');log.parent.mkdir(exist_ok=True)
    def emit(event,**kw):
        row={'event':event,'wall':datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),'mono_ns':time.monotonic_ns(),**kw}
        with log.open('a') as f:f.write(json.dumps(row)+'\n')
        print(json.dumps(row),flush=True)
    def call(cmd,timeout=8):
        start=time.monotonic_ns()
        try:
            p=subprocess.run(cmd,capture_output=True,timeout=timeout);r={'command':cmd,'exit':p.returncode,'stdout':p.stdout.decode(errors='replace'),'stderr':p.stderr.decode(errors='replace')}
        except subprocess.TimeoutExpired as e:r={'command':cmd,'timeout':timeout,'stdout':(e.stdout or b'').decode(errors='replace'),'stderr':(e.stderr or b'').decode(errors='replace')}
        emit('command',started_mono_ns=start,ended_mono_ns=time.monotonic_ns(),**r);return r
    emit('cycle_start',variant=v,device=SERIAL,source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),screen_capture='not available through USB during firmware/XNU; no visual outcome inferred')
    r=call([ADB,'devices','-l']);assert r.get('exit')==0
    state=m.device_rows(r['stdout'].encode()).get(SERIAL)
    if state=='device':
        props={}
        for key in ['ro.product.device','ro.boot.slot_suffix','sys.boot_completed']:
            p=call([ADB,'-s',SERIAL,'shell','getprop',key]);assert p.get('exit')==0;props[key]=p['stdout'].strip()
        assert props['ro.product.device']=='vermeer'
        ready_deadline=time.monotonic()+90
        while props['sys.boot_completed']!='1' and time.monotonic()<ready_deadline:
            time.sleep(2)
            q=call([ADB,'-s',SERIAL,'shell','getprop','sys.boot_completed']);assert q.get('exit')==0
            props['sys.boot_completed']=q['stdout'].strip()
        assert props['sys.boot_completed']=='1','Android not fully booted within readiness window; no reboot attempted'
        assert props['ro.boot.slot_suffix'] in ('_a','_b');emit('android_preflight',properties=props)
        call([ADB,'-s',SERIAL,'shell','cat','/proc/uptime','/proc/sys/kernel/random/boot_id'])
        r=call([ADB,'-s',SERIAL,'reboot','bootloader']);assert r.get('exit')==0,'Reboot command uncertain; stop'
    elif state is not None:raise SystemExit('ADB state '+state+'; stop')
    # Bounded readiness reads only. Never send boot until fastboot reports vermeer.
    deadline=time.monotonic()+45;ready=False
    while time.monotonic()<deadline:
        r=call([FB,'-s',SERIAL,'getvar','product'],5)
        if r.get('exit')==0 and 'product: vermeer' in r['stdout']+r['stderr']:ready=True;break
        time.sleep(1)
    if not ready:emit('cycle_stopped',reason='fastboot vermeer not ready within bounded window');return
    r=call([FB,'-s',SERIAL,'getvar','current-slot'],5);assert r.get('exit')==0
    # Exactly one boot is performed by the previously tested collector; do not retry automatically.
    cmd=['python3',str(ROOT/'scripts/boot-mmu-control.py'),args.variant,'--manifest',str(manifest),'--execute','--window',str(window)]
    if expected_halt:cmd.append('--screen-ready')
    emit('collector_start',command=cmd)
    p=subprocess.run(cmd,timeout=window+25)
    emit('collector_end',exit=p.returncode)
    # Post state is read-only; no attempt to force-reset a negative trial.
    r=call([ADB,'devices','-l'])
    if r.get('exit')==0 and m.device_rows(r['stdout'].encode()).get(SERIAL)=='device':
        call([ADB,'-s',SERIAL,'shell','getprop','ro.boot.slot_suffix'])
        call([ADB,'-s',SERIAL,'shell','getprop','sys.boot_completed'])
        call([ADB,'-s',SERIAL,'shell','getprop','ro.boot.bootreason'])
        call([ADB,'-s',SERIAL,'shell','getprop','sys.boot.reason'])
        emit('cycle_end',adb='device',visual_evidence='not captured',no_partition_or_slot_write=True)
    else:emit('cycle_end',adb='not online',visual_evidence='not captured',verdict='screen halt expected; await visual evidence' if expected_halt else 'inconclusive; no forced recovery performed')
if __name__=='__main__':main()
