#!/usr/bin/env python3
"""Publish an isolated, allow-listed handoff bundle through GitHub Git Data API.
Default is read-only inspection. --apply creates/advances only the named non-main
branch with force=false. Existing remote root sources/workflows are never replaced.
Credentials are read in memory from the project-configured location; never logged.
"""
import argparse,base64,datetime,hashlib,json,os,re,urllib.error,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'evidence/mmu-local-20261202';REPO='zhangfan0721/k70-ios26-bringup'
BRANCH='bringup/mmu-v99-local-20261202';PREFIX='handoff/mmu-local-20261202/ios26/'

def api(path,method='GET',data=None,auth=False):
    headers={'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28','User-Agent':'K70-Mmu-Local-Handoff'}
    if auth:
        token=os.environ.get('GH_TOKEN') or os.environ.get('GITHUB_TOKEN')
        if not token:
            p=Path('/mnt/c/Users/gwnan/.70/gh_token.txt') if os.name!='nt' else Path('C:/Users/gwnan/.70/gh_token.txt')
            token=p.read_text().strip()
        headers['Authorization']='Bearer '+token
    req=urllib.request.Request('https://api.github.com/repos/'+REPO+('/'+path if path else ''),data=json.dumps(data).encode() if data is not None else None,headers=headers,method=method)
    try:
        with urllib.request.urlopen(req,timeout=30) as f:return json.load(f)
    except urllib.error.HTTPError as e:
        # Never print request headers/credentials.
        detail=e.read().decode(errors='replace');raise RuntimeError(f'GitHub {method} {path}: HTTP {e.code}: {detail[:1200]}') from None

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--apply',action='store_true');ap.add_argument('--message',default='Add isolated V99 MMU controls and audited local evidence');args=ap.parse_args()
    meta=api('');default=meta['default_branch'];head=api('git/ref/heads/'+default)['object']['sha'];commit=api('git/commits/'+head);tree=api('git/trees/'+commit['tree']['sha']+'?recursive=1')
    assert not tree.get('truncated');paths={e['path']:e for e in tree['tree']}
    instructions=[p for p in paths if p=='AGENTS.md' or (p.startswith('handoff/') and p.endswith('AGENTS.md'))]
    cloud={}
    for p in ['patches/patch-xnu-entry-probe.py','.github/workflows/workflow-payload-V93.yml','.github/workflows/m2-payload.yml']+instructions:
        if p in paths and paths[p]['type']=='blob':
            d=api('git/blobs/'+paths[p]['sha']);raw=base64.b64decode(d['content']);cloud[p]={'git_blob':paths[p]['sha'],'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)}
            target=OUT/'remote-before'/p;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
    inspection={'repository':REPO,'default_branch':default,'head':head,'tree':commit['tree']['sha'],'relevant_files':cloud,'applicable_instructions':instructions,'paths_total':len(paths),'selected_namespace':PREFIX,'branch':BRANCH}
    (OUT/'remote-inspection.json').write_text(json.dumps(inspection,indent=2));print(json.dumps(inspection,indent=2))
    if not args.apply:return
    assert not instructions,'Read downloaded remote AGENTS before publishing; adapt explicit review gate first'
    # Explicit text-only allow-list. No credentials, full device tree, raw dmesg, images or backups.
    rels=['PROJECT.md','PROGRESS.md','patches/patch-xnu-entry-probe.py']
    rels += ['scripts/'+p for p in ['audit-mmu-baseline.py','prepare-mmu-controls.py','boot-mmu-control.py','mmu-timer-probe.S','test-mmu-controls.py','inspect-mmu-adt.py','run-mmu-trial-cycle.py','summarize-mmu-trials.py','verify-mmu-trials.py','publish-mmu-review.py','analyze-mmu-video.py','refine-mmu-video.py','prepare-mmu-native-checkpoint.py','inspect-mmu-next-checkpoint.py','test-publish-scan.py','prepare-mmu-before-vm-init.py','check-mmu-resume.py','scan-mmu-video-bands.py']]
    ev=['REVIEW.md','audit.json','adt-entry-inputs.json','historical-header-ids.json','independent-fat-readback.json','offline-tests.json','offline-tests.txt','offline-tests-first.txt','final-integrity.json','controls/manifest.json']
    ev += [f'{v}-{part}-disassembly.txt' for v in ['V87','V96','V97','V98'] for part in ['caves','native']]
    ev += [f'controls/V99-{mode}-{sec}s-disassembly.txt' for mode in ['off','on'] for sec in [5,15]]
    ev += ['TRIALS.md','trial-summary.json','trial-verification.json','VIDEO-REVIEW.md','video-associations.json','next-checkpoint.json','arm-init-native-disassembly.txt','start-first-cpu-native-disassembly.txt','publish-scan-tests.json','controls/native-checkpoint-manifest.json','controls/before-vm-init-manifest.json','controls/V101-before-arm-vm-init-disassembly.txt']
    rels.append('scripts/prepare-mmu-readback.py')
    ev += ['controls/V100-after-arm-vm-init-'+kind+'-disassembly.txt' for kind in ['cave','call','mmu']]
    ev += ['NEXT-MMU-READBACK.md','controls/readback-manifest.json','controls/V102-mmu-readback-disassembly.txt']
    rels.append('scripts/prepare-mmu-high-va-entry.py')
    ev += ['NEXT-HIGH-VA-ENTRY.md','controls/high-va-entry-manifest.json']
    ev += [f'controls/V103-high-va-entry-{kind}-disassembly.txt' for kind in ['cave','ret','entry']]
    ev += ['V104-STACK.md','controls/arm-init-stack-manifest.json']
    ev += [f'controls/V104-arm-init-stack-{kind}-disassembly.txt' for kind in ['cave','ret','entry']]
    rels.append('scripts/prepare-mmu-stack-write.py')
    ev += ['V105-STACK-WRITE.md','controls/stack-write-manifest.json']
    ev += [f'controls/V105-stack-write-translation-{kind}-disassembly.txt' for kind in ['cave','entry']]
    rels += ['scripts/prepare-mmu-before-store.py','scripts/scan-mmu-diagnostic-colors.py']
    ev += ['V106-BEFORE-STORE.md','controls/before-store-manifest.json','video/c61edca954fd4b94/diagnostic-color-scan.json']
    ev += [f'controls/V106-before-stack-store-{kind}-disassembly.txt' for kind in ['cave','entry','ret']]
    rels.append('scripts/audit-mmu-before-store-path.py')
    ev.append('v106-path-audit.json')
    ev += ['diagnostic-color-tests.json','video/c61edca954fd4b94/diagnostic-color-scan-v2.json']
    rels += ['scripts/inspect-active-firmware-handoff.py','scripts/compare-handoff-memory-map.py','scripts/prepare-highbank-qualification.py']
    rels += ['scripts/firmware-containers.py','scripts/prepare-mmu-highbank.py','scripts/prepare-mmu-qualified-before-store.py','scripts/inspect-exception-space.py','scripts/prepare-exception-capture.py','scripts/capture-current-boot-reason.py']
    ev += ['V108-RESULT.md','video/d49179e02eee9afc/diagnostic-color-scan-v2.json','bootreason-snapshots/20261203T161955-after-v108.json']
    ev += ['V109-EXCEPTION-CAPTURE.md','exception-space.json','controls/exception-capture-manifest.json','v109-calibration-offline-plan.json','v109-repro-offline-plan.json']
    rels += ['NEXT-AI-HANDOFF.md','scripts/fetch-qusno1-reference.py']
    ev += ['V109-CALIBRATION-AND-REFERENCE.md','reference-qusno1/reference-manifest.json']
    ev += ['controls/V109-'+kind+'.S' for kind in ['handler','setup','probe']]
    ev += [f'controls/V109-exception-{mode}-{kind}-disassembly.txt' for mode in ['calibration','repro'] for kind in ['entry','handler','vectors','setup','probe']]
    ev += ['V108-QUALIFIED-BEFORE-STORE.md','controls/qualified-before-store-manifest.json','v108-offline-plan.json']
    ev += [f'controls/V108-qualified-before-stack-store-{kind}-disassembly.txt' for kind in ['entry','cave']]
    ev += ['V107-HIGHBANK.md','V107-RESULT-AND-DIRECTION.md','controls/highbank-manifest.json','global-handoff-20261203/firmware-container-layout.json','v107-offline-plan.json']
    ev += ['GLOBAL-HANDOFF-REVIEW.md','video/ac2764e12b93cca9/diagnostic-color-scan-v2.json','video/2f4c9875bed67598/diagnostic-color-scan-v2.json']
    ev += ['global-handoff-20261203/'+x for x in ['active-firmware-report.json','packaged-handoff-selected-disassembly.txt','memory-map-comparison.json','qualify-highbank-live-fdt.patch','highbank-qualification-candidate.json']]
    interruption_path=OUT/'interrupted-trials.json'
    interruptions=json.loads(interruption_path.read_text()) if interruption_path.exists() else {}
    if interruption_path.exists():ev.append('interrupted-trials.json')
    for trial in sorted((OUT/'trials').glob('*.jsonl')):
        events=[json.loads(line) for line in trial.read_text().splitlines() if line.strip()]
        assert events[-1]['event'] in ('trial_end','cycle_end','cycle_stopped') or str(trial.relative_to(ROOT)) in interruptions, 'Do not publish an active trial'
        ev.append('trials/'+trial.name)
    rels += ['evidence/mmu-local-20261202/'+p for p in ev]
    previous=None
    receipt_path=OUT/'publish-receipt.json'
    if receipt_path.exists():
        previous=json.loads(receipt_path.read_text())
        history=OUT/'publish-history';history.mkdir(exist_ok=True)
        saved=history/(previous['commit']+'.json')
        if not saved.exists():saved.write_text(json.dumps(previous,indent=2))
    try:
        ref=api('git/ref/heads/'+BRANCH,auth=True);parent=ref['object']['sha'];base_tree=api('git/commits/'+parent,auth=True)['tree']['sha'];exists=True
    except RuntimeError as e:
        if 'HTTP 404' not in str(e):raise
        parent=head;base_tree=commit['tree']['sha'];exists=False
    if previous and exists:
        assert parent==previous['commit'], 'Remote handoff branch advanced independently; inspect before overwriting bundle files'
    entries=[];hashes={}
    for rel in rels:
        raw=(ROOT/rel).read_bytes();assert len(raw)<400000
        if re.search(rb'(github_pat_[A-Za-z0-9_]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|-----BEGIN (?:RSA |EC |DSA |OPENSSH |ENCRYPTED )?PRIVATE KEY-----)',raw):raise SystemExit('Secret scan rejected selected file: '+rel)
        text=raw.decode('utf-8')
        if rel.endswith('/REVIEW.md'):
            text=text.replace('(<android-live.dts#L2421-L2426>)','(<device-tree-extract.md>)').replace('(<android-live.dts#L871-L874>)','(<device-tree-extract.md>)')
            text+='\n\n## Published bundle scope\n\nThis is an isolated snapshot, not a replacement of remote main. Original images, complete live FDT, raw Android logs, private backups and credentials are excluded. Local source/integrity hashes refer to the original host evidence; publication may rewrite links in this report. Supply the hash-matching V87 image locally before rebuilding. Original sibling UniXNU references remain local project context.\n'
        dest=PREFIX+rel;entries.append({'path':dest,'mode':'100644','type':'blob','content':text});hashes[dest]=hashlib.sha256(text.encode()).hexdigest()
    extract='# Live device-tree declaration excerpt (read-only, 2026-12-02)\n\nFull device FDT is retained only locally; it contains unrelated identifiers. These declarations are not register measurements.\n\n```dts\npsci { compatible = "arm,psci-1.0"; method = "smc"; };\ntimer { compatible = "arm,armv8-timer"; clock-frequency = <0x124f800>; };\n```\n\nOriginal local DTB SHA256: `53611cfeb995e70b88b97a73838c626c62e5981862cca3361cb8d2bbfd2c21aa`.\n'
    entries.append({'path':PREFIX+'evidence/mmu-local-20261202/device-tree-extract.md','mode':'100644','type':'blob','content':extract})
    hashes[entries[-1]['path']]=hashlib.sha256(extract.encode()).hexdigest()
    readme='# V99 isolated local handoff\n\nParent is the remote head inspected before publishing. Root project sources and workflows are preserved.\n\nSee [review](ios26/evidence/mmu-local-20261202/REVIEW.md), [manifest](ios26/evidence/mmu-local-20261202/controls/manifest.json) and [project progress](ios26/PROGRESS.md).\n\nBaseline `boot-V87.img` and `boot-V87-k.macho` are intentionally not committed. Copy matching local artifacts into ios26, then run from ios26:\n\n```sh\npython3 scripts/prepare-mmu-controls.py\npython3 scripts/boot-mmu-control.py V99-off-5s\n```\n\nThe full offline regression suite additionally expects the original V96/97/98 images, extracted evidence and historical sources retained in the local project. Default boot command is a dry run; --execute performs a single temporary boot only when already in fastboot.\n'
    entries.append({'path':PREFIX.rsplit('ios26/',1)[0]+'README.md','mode':'100644','type':'blob','content':readme});hashes[entries[-1]['path']]=hashlib.sha256(readme.encode()).hexdigest()
    # Save exact proposal locally before any remote mutation.
    plan={'parent':parent,'base_main_inspected':head,'branch':BRANCH,'paths_sha256':hashes,'files':len(entries),'time':datetime.datetime.now(datetime.timezone.utc).isoformat()}
    (OUT/'publish-plan.json').write_text(json.dumps(plan,indent=2))
    newtree=api('git/trees','POST',{'base_tree':base_tree,'tree':entries},auth=True)
    if newtree['sha']==base_tree:
        print('Isolated branch already contains the exact selected bundle; no empty commit created');return
    newcommit=api('git/commits','POST',{'message':args.message+' [skip ci]','tree':newtree['sha'],'parents':[parent]},auth=True)
    if exists:api('git/refs/heads/'+BRANCH,'PATCH',{'sha':newcommit['sha'],'force':False},auth=True)
    else:api('git/refs','POST',{'ref':'refs/heads/'+BRANCH,'sha':newcommit['sha']},auth=True)
    current=api('git/ref/heads/'+BRANCH,auth=True)['object']['sha'];assert current==newcommit['sha']
    remote_tree=api('git/trees/'+newtree['sha']+'?recursive=1',auth=True);remote={e['path']:e for e in remote_tree['tree']}
    for e in entries:
        raw=e['content'].encode();gitsha=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest();assert remote[e['path']]['sha']==gitsha
    receipt={**plan,'commit':current,'tree':newtree['sha'],'branch_url':'https://github.com/'+REPO+'/tree/'+BRANCH,'commit_url':'https://github.com/'+REPO+'/commit/'+current,'verified_all_git_blob_hashes':True,'remote_main_after':api('git/ref/heads/'+default)['object']['sha']}
    (OUT/'publish-receipt.json').write_text(json.dumps(receipt,indent=2));print(json.dumps(receipt,indent=2))
if __name__=='__main__':main()
