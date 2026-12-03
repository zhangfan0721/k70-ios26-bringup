#!/usr/bin/env python3
"""Offline validation of real trial records; never contact the phone."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'evidence/mmu-local-20261202';SERIAL='1f35b0a7'
manifest=json.loads((OUT/'controls/manifest.json').read_text());variants={v['name']:v for v in manifest['variants']}
extra=OUT/'controls/native-checkpoint-manifest.json'
if extra.exists():variants.update({v['name']:v for v in json.loads(extra.read_text())['variants']})
extra=OUT/'controls/before-vm-init-manifest.json'
if extra.exists():variants.update({v['name']:v for v in json.loads(extra.read_text())['variants']})
extra=OUT/'controls/readback-manifest.json'
if extra.exists():variants.update({v['name']:v for v in json.loads(extra.read_text())['variants']})
extra=OUT/'controls/high-va-entry-manifest.json'
if extra.exists():variants.update({v['name']:v for v in json.loads(extra.read_text())['variants']})
extra=OUT/'controls/arm-init-stack-manifest.json'
if extra.exists():variants.update({v['name']:v for v in json.loads(extra.read_text())['variants']})
extra=OUT/'controls/stack-write-manifest.json'
if extra.exists():variants.update({v['name']:v for v in json.loads(extra.read_text())['variants']})
extra=OUT/'controls/before-store-manifest.json'
if extra.exists():variants.update({v['name']:v for v in json.loads(extra.read_text())['variants']})
extra=OUT/'controls/highbank-manifest.json'
if extra.exists():variants.update({v['name']:v for v in json.loads(extra.read_text())['variants']})
extra=OUT/'controls/qualified-before-store-manifest.json'
if extra.exists():variants.update({v['name']:v for v in json.loads(extra.read_text())['variants']})
extra=OUT/'controls/exception-capture-manifest.json'
if extra.exists():variants.update({v['name']:v for v in json.loads(extra.read_text())['variants']})
summary=json.loads((OUT/'trial-summary.json').read_text());verified=[]
for trial in summary['trials']:
    path=ROOT/trial['trial_log'];raw=path.read_bytes();assert hashlib.sha256(raw).hexdigest()==trial['log_sha256']
    ev=[json.loads(x) for x in raw.splitlines()];assert all(a['mono_ns']<=b['mono_ns'] for a,b in zip(ev,ev[1:]))
    start=next(e for e in ev if e['event']=='trial_start');v=variants[trial['variant']]
    assert start['variant']['sha256']==v['sha256']==trial['image_sha256']
    assert hashlib.sha256((ROOT/v['image']).read_bytes()).hexdigest()==v['sha256']
    sent=next(e for e in ev if e['event']=='boot_send_start');done=next(e for e in ev if e['event']=='boot_command_complete')
    assert done['exit']==0 and 'Booting' in done['stderr'] and 'OKAY' in done['stderr']
    if trial.get('observation_interrupted'):
        verified.append({'variant':trial['variant'],'trial_log':trial['trial_log'],'trial_sha256':trial['log_sha256'],'image_sha256':v['sha256'],'fastboot_boot_okay':True,'observation_interrupted':True,'boot_id_changed':None,'raw_timestamp_math_verified':None,'judgment':'INCOMPLETE_NOT_A_FAILURE_OR_SUCCESS'})
        continue
    if trial.get('no_adb_in_window'):
        end=next(e for e in ev if e['event']=='window_end' and e.get('adb_seen') is False)
        expected_halt=v.get('expected_terminal_behavior')=='screen_halt'
        assert bool(end.get('expected_screen_halt'))==expected_halt
        judgment='EXPECTED_HALT_WINDOW_RECORDED_VISUAL_PROOF_REQUIRED' if expected_halt else 'NEGATIVE_OBSERVATION_NOT_LOCALIZED'
        verified.append({'variant':trial['variant'],'trial_log':trial['trial_log'],'trial_sha256':trial['log_sha256'],'image_sha256':v['sha256'],'fastboot_boot_okay':True,'no_adb_in_window':True,'expected_screen_halt':expected_halt,'boot_id_changed':None,'raw_timestamp_math_verified':None,'judgment':judgment})
        continue
    first=next(e for e in ev if e['event']=='first_adb_online');estimate=next(e for e in ev if e['event']=='android_kernel_start_estimate')
    assert abs(first['elapsed_from_boot_send_s']-trial['adb_first_online_elapsed_s'])<1e-9
    uptime=next(e for e in ev if e['event']=='command' and '/proc/uptime' in e['command'])
    observed_uptime=float(uptime['stdout'].split()[0]);mid=(uptime['started_mono_ns']+uptime['ended_mono_ns'])//2
    recomputed=(mid-sent['reference_mono_ns'])/1e9-observed_uptime
    assert abs(recomputed-estimate['elapsed_from_boot_send_s'])<1e-9
    assert abs(recomputed-trial['kernel_start_estimate_elapsed_s'])<1e-9
    matching=[]
    for cycle in sorted((OUT/'trials').glob('*-cycle.jsonl')):
        ce=[json.loads(x) for x in cycle.read_text().splitlines()]
        if ce[0]['variant']['name']==trial['variant'] and ce[0]['wall']<=start['wall']:
            matching.append((cycle,ce))
    assert matching;cp,ce=matching[-1]
    pre=next(e for e in ce if e['event']=='command' and '/proc/uptime' in e['command'])
    old_id=pre['stdout'].split()[2];new_id=uptime['stdout'].split()[2];assert old_id!=new_id
    before=next(e for e in ce if e['event']=='android_preflight')['properties']['ro.boot.slot_suffix']
    after=[e for e in ce if e['event']=='command' and e['command'][-1]=='ro.boot.slot_suffix'][-1]['stdout'].strip()
    assert before==after=='_a'
    commands=[e['command'] for e in ce+ev if e['event']=='command']+[sent['command']]
    for cmd in commands:
        assert not {'flash','erase','set_active','set-active','format','push'}&set(cmd)
        if 'reboot' in cmd:assert cmd[-2:]==['reboot','bootloader']
        # Do not publish a raw listing of an unrelated connected device.
    for e in ce+ev:
        if e['event']=='command' and 'devices' in e['command']:
            for line in e['stdout'].splitlines():
                parts=line.split()
                if len(parts)>1 and parts[1] in ('device','offline','unauthorized'):assert parts[0]==SERIAL
    verified.append({'variant':trial['variant'],'trial_log':trial['trial_log'],'trial_sha256':trial['log_sha256'],'cycle_log':str(cp.relative_to(ROOT)),'cycle_sha256':hashlib.sha256(cp.read_bytes()).hexdigest(),'image_sha256':v['sha256'],'boot_id_changed':True,'slot_before_after':'a','fastboot_boot_okay':True,'raw_timestamp_math_verified':True,'query_roundtrip_s':(uptime['ended_mono_ns']-uptime['started_mono_ns'])/1e9,'screen_evidence':trial['screen_evidence']})
assert len(verified)>=2 and {'V99-off-5s','V99-off-15s'}<={v['variant'] for v in verified}
result={'verified_trials':verified,'all_checks_passed':True,'device_commands_issued_by_this_verifier':0,'mmu_or_psci_success_claimed':False,'next_device_action_requires_recording_ready':True}
(OUT/'trial-verification.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
