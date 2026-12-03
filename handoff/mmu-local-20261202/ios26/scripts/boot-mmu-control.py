#!/usr/bin/env python3
"""Single temporary-boot trial. Default is OFFLINE plan; --execute boots once.
Run with Windows Python, or WSL Python with Windows adb/fastboot paths.
No flash, erase, set_active, device push, or automatic reboot command exists here.
"""
import argparse, datetime, hashlib, json, os, subprocess, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SERIAL='1f35b0a7'

def device_rows(raw):
    """Exact serial+state matching. splitlines/split tolerate CRLF and metadata."""
    rows={}
    for line in raw.decode('utf-8',errors='replace').splitlines():
        parts=line.split()
        if len(parts)>=2 and parts[1] in ('device','offline','unauthorized','fastboot','recovery','sideload'):
            rows[parts[0]]=parts[1]
    return rows

def checked_variant(manifest,name):
    d=json.loads(Path(manifest).read_text());v=next(x for x in d['variants'] if x['name']==name)
    p=(ROOT/v['image']).resolve();assert ROOT.resolve() in p.parents
    assert hashlib.sha256(p.read_bytes()).hexdigest()==v['sha256'],'image hash mismatch'
    return v,p

def host_path(p):
    # Windows fastboot.exe gets a native Windows image path even when called by WSL.
    if os.name!='nt' and str(p).startswith('/mnt/'):
        parts=str(p).split('/');return parts[2].upper()+':/'+('/'.join(parts[3:]))
    return str(p)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('variant',choices=['V99-off-5s','V99-off-15s','V99-on-5s','V99-on-15s','V100-after-arm-vm-init','V101-before-arm-vm-init','V102-mmu-readback','V103-high-va-entry','V104-arm-init-stack','V105-stack-write-translation','V106-before-stack-store','V107-highbank-qualified','V108-qualified-before-stack-store','V109-exception-calibration','V109-exception-repro'])
    ap.add_argument('--manifest',type=Path)
    ap.add_argument('--execute',action='store_true',help='boot exactly once; device must already be in fastboot')
    ap.add_argument('--adb',default='D:/Desktop/adb-fastboot/adb.exe' if os.name=='nt' else '/mnt/d/Desktop/adb-fastboot/adb.exe')
    ap.add_argument('--fastboot',default='D:/Desktop/adb-fastboot/fastboot.exe' if os.name=='nt' else '/mnt/d/Desktop/adb-fastboot/fastboot.exe')
    ap.add_argument('--window',type=int)
    ap.add_argument('--screen-ready',action='store_true',help='operator is ready to record and manually restart a screen-halt probe')
    args=ap.parse_args()
    if args.manifest is None:
        filename={'V100-after-arm-vm-init':'native-checkpoint-manifest.json','V101-before-arm-vm-init':'before-vm-init-manifest.json','V102-mmu-readback':'readback-manifest.json','V103-high-va-entry':'high-va-entry-manifest.json','V104-arm-init-stack':'arm-init-stack-manifest.json','V105-stack-write-translation':'stack-write-manifest.json','V106-before-stack-store':'before-store-manifest.json','V107-highbank-qualified':'highbank-manifest.json','V108-qualified-before-stack-store':'qualified-before-store-manifest.json','V109-exception-calibration':'exception-capture-manifest.json','V109-exception-repro':'exception-capture-manifest.json'}.get(args.variant,'manifest.json')
        args.manifest=ROOT/'evidence/mmu-local-20261202/controls'/filename
    v,img=checked_variant(args.manifest,args.variant)
    expected_halt=v.get('expected_terminal_behavior')=='screen_halt'
    window=args.window if args.window is not None else v.get('observation_window_s',90)
    if not 30<=window<=180:ap.error('--window must be between 30 and 180 seconds')
    if args.execute and expected_halt and not args.screen_ready:
        ap.error('screen-halt probe requires --screen-ready (recording and manual restart ready)')
    cmds=[[args.fastboot,'-s',SERIAL,'getvar','product'],[args.fastboot,'-s',SERIAL,'getvar','current-slot'],[args.fastboot,'-s',SERIAL,'boot',host_path(img)]]
    if not args.execute:
        print(json.dumps({'mode':'OFFLINE PLAN ONLY','variant':v,'commands':cmds,'note':'Device must already be in fastboot. No device command executed.'},indent=2));return
    stamp=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime('%Y%m%dT%H%M%S')
    log=ROOT/'evidence/mmu-local-20261202/trials'/f'{stamp}-{v["name"]}.jsonl';log.parent.mkdir(parents=True,exist_ok=True)
    t0=time.monotonic_ns()
    def emit(event,**kw):
        entry={'event':event,'wall':datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),'mono_ns':time.monotonic_ns(),'since_start_s':(time.monotonic_ns()-t0)/1e9,**kw}
        with log.open('a',encoding='utf-8') as f:f.write(json.dumps(entry,ensure_ascii=False)+'\n')
        print(json.dumps(entry,ensure_ascii=False),flush=True);return entry
    def run(cmd,timeout):
        start=time.monotonic_ns()
        try:
            p=subprocess.run(cmd,capture_output=True,timeout=timeout)
            r={'command':cmd,'exit':p.returncode,'stdout':p.stdout.decode(errors='replace'),'stderr':p.stderr.decode(errors='replace'),'started_mono_ns':start,'ended_mono_ns':time.monotonic_ns()}
        except subprocess.TimeoutExpired as e:
            r={'command':cmd,'timeout':timeout,'stdout':(e.stdout or b'').decode(errors='replace'),'stderr':(e.stderr or b'').decode(errors='replace'),'started_mono_ns':start,'ended_mono_ns':time.monotonic_ns()}
        emit('command',**r);return r
    emit('trial_start',variant=v,manifest_sha256=hashlib.sha256(args.manifest.read_bytes()).hexdigest(),observer_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    r=run([args.adb,'devices','-l'],5)
    if r.get('exit')!=0 or device_rows(r['stdout'].encode()).get(SERIAL)=='device':
        emit('aborted',reason='ADB still online or query failed. Enter fastboot before running.');return
    r=run(cmds[0],5)
    if r.get('exit')!=0 or 'product: vermeer' not in r['stdout']+r['stderr']:
        emit('aborted',reason='Fastboot product not verified as vermeer.');return
    slot=run(cmds[1],5)
    if slot.get('exit')!=0:
        emit('aborted',reason='Read-only slot query failed.');return
    # Start the bounded observer BEFORE fastboot boot, avoiding the former blind interval.
    boot_start=time.monotonic_ns();emit('boot_send_start',command=cmds[2],reference_mono_ns=boot_start)
    p=subprocess.Popen(cmds[2],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    deadline=time.monotonic()+window;boot_collected=False;first_adb=None;last_state=None;absent=False
    try:
        while time.monotonic()<deadline:
            if p.poll() is not None and not boot_collected:
                out,err=p.communicate();boot_collected=True
                emit('boot_command_complete',exit=p.returncode,stdout=out.decode(errors='replace'),stderr=err.decode(errors='replace'))
                if p.returncode!=0:
                    emit('trial_inconclusive',reason='fastboot boot failed; no automatic retry');break
            r=run([args.adb,'devices','-l'],2)
            state=device_rows(r['stdout'].encode()).get(SERIAL,'absent') if r.get('exit')==0 else 'query_error'
            if state=='absent':absent=True
            if state!=last_state:emit('adb_state',state=state);last_state=state
            if state=='device' and absent and first_adb is None:
                first_adb=r['ended_mono_ns'];emit('first_adb_online',elapsed_from_boot_send_s=(first_adb-boot_start)/1e9,note='ADB availability, NOT exact reset time')
                r=run([args.adb,'-s',SERIAL,'shell','cat','/proc/uptime','/proc/sys/kernel/random/boot_id'],3)
                if r.get('exit')==0:
                    parts=r['stdout'].split()
                    try:
                        uptime=float(parts[0]);mid=(r['started_mono_ns']+r['ended_mono_ns'])//2
                        emit('android_kernel_start_estimate',uptime_s=uptime,boot_id=parts[2] if len(parts)>2 else None,elapsed_from_boot_send_s=(mid-boot_start)/1e9-uptime,note='Estimate includes ADB sampling error and excludes bootloader reset-to-kernel gap; not direct PSCI evidence')
                    except (ValueError,IndexError):emit('uptime_parse_failed')
                break
            time.sleep(0.25)
        if first_adb is None:
            expected_halt=v.get('expected_terminal_behavior')=='screen_halt'
            emit('window_end',adb_seen=False,expected_screen_halt=expected_halt,note='Screen halt is intended; wait for actual video/photo, absence is not proof of execution' if expected_halt else 'Negative result; not a localization of fault/MMU failure')
    finally:
        if not boot_collected:
            if p.poll() is None:
                p.kill();emit('boot_client_killed',note='Unknown device execution state; no retry')
            out,err=p.communicate();emit('boot_command_final',exit=p.returncode,stdout=out.decode(errors='replace'),stderr=err.decode(errors='replace'))
        emit('trial_end',log=str(log.relative_to(ROOT)),screen_evidence='PENDING user video/photo and visual reset timestamp',verdict='UNJUDGED')
if __name__=='__main__':main()
