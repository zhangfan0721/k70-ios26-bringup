#!/usr/bin/env python3
"""Summarize raw device trials without promoting ADB visibility to reset evidence."""
import datetime,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'evidence/mmu-local-20261202';rows=[]
association_file=OUT/'video-associations.json'
associations=json.loads(association_file.read_text()) if association_file.exists() else {}
for p in sorted((OUT/'trials').glob('*.jsonl')):
    events=[json.loads(l) for l in p.read_text().splitlines() if l.strip()]
    starts=[e for e in events if e['event']=='trial_start']
    if not starts:continue
    start=starts[0];v=start['variant'];row={'trial_log':str(p.relative_to(ROOT)),'log_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'variant':v['name'],'mode':v['mode'],'delay_seconds':v['delay_seconds'],'image_sha256':v['sha256'],'started_wall':start['wall'],'screen_evidence':'not captured','verdict':'UNJUDGED'}
    for e in events:
        if e['event']=='first_adb_online':row['adb_first_online_elapsed_s']=e['elapsed_from_boot_send_s']
        if e['event']=='android_kernel_start_estimate':row['kernel_start_estimate_elapsed_s']=e['elapsed_from_boot_send_s'];row['post_boot_id']=e.get('boot_id');row['android_uptime_at_first_query_s']=e['uptime_s']
        if e['event']=='boot_command_complete':row['fastboot_exit']=e['exit'];row['fastboot_output']=e['stdout']+e['stderr']
        if e['event']=='aborted':row['aborted']=e['reason']
        if e['event']=='window_end':row['no_adb_in_window']=True
    if row['trial_log'] in associations:
        evidence=associations[row['trial_log']];row['video_evidence']=evidence;row['screen_evidence']=evidence['screen_evidence']
    rows.append(row)
result={'generated_at':datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),'trials':rows,'pairs':[],'evidence_boundary':'Kernel start is uptime-derived host estimate, not direct reset timestamp. ADB timing alone does not prove PSCI/MMU success.'}
for mode in ['off','on']:
    a=[x for x in rows if x['mode']==mode and x['delay_seconds']==5 and 'kernel_start_estimate_elapsed_s' in x]
    b=[x for x in rows if x['mode']==mode and x['delay_seconds']==15 and 'kernel_start_estimate_elapsed_s' in x]
    if a and b:
        result['pairs'].append({'mode':mode,'short_trial':a[-1]['trial_log'],'long_trial':b[-1]['trial_log'],'kernel_start_shift_s':b[-1]['kernel_start_estimate_elapsed_s']-a[-1]['kernel_start_estimate_elapsed_s'],'adb_first_shift_s':b[-1].get('adb_first_online_elapsed_s',0)-a[-1].get('adb_first_online_elapsed_s',0),'expected_delay_shift_s':10,'verdict':'requires visual reset/checkpoint corroboration; no automatic milestone promotion'})
(OUT/'trial-summary.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
