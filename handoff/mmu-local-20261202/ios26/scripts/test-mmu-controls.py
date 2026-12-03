#!/usr/bin/env python3
"""Independent offline gates, including mtools readback and CRLF regression cases."""
import contextlib,io,importlib.util,json,struct,subprocess,tempfile,unittest
from unittest import mock
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'evidence/mmu-local-20261202'
def load(name,file):
    s=importlib.util.spec_from_file_location(name,ROOT/'scripts'/file);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
b=load('builder','prepare-mmu-controls.py');r=load('runner','boot-mmu-control.py')
class Gates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.man=json.loads((OUT/'controls/manifest.json').read_text());cls.base=(ROOT/'boot-V87.img').read_bytes()
        pg=struct.unpack_from('<I',cls.base,36)[0];ks=struct.unpack_from('<I',cls.base,8)[0]
        cls.ro=pg+((ks+pg-1)//pg)*pg;cls.rs=struct.unpack_from('<I',cls.base,16)[0]
        cls.fat=b.Fat32(cls.base[cls.ro:cls.ro+cls.rs]);cls.k=cls.fat.read('EFI/UniXNU/Payloads/kernel.macho')
    def test_crlf_exact_device(self):
        self.assertEqual(r.device_rows(b'List of devices attached\r\n1f35b0a7\tdevice\r\n'),{'1f35b0a7':'device'})
        self.assertEqual(r.device_rows(b'1f35b0a7 device product:vermeer model:23113RKC6C\r\n')['1f35b0a7'],'device')
    def test_no_substring_false_positive(self):
        d=r.device_rows(b'List of devices attached\r\nWRONG_SERIAL device\r\n1f35b0a7 offline\r\n')
        self.assertNotEqual(d.get('1f35b0a7'),'device')
        self.assertEqual(r.device_rows(b'1f35b0a7 unauthorized\r\n')['1f35b0a7'],'unauthorized')
        self.assertNotIn('1f35b0a7',r.device_rows(b'prefix1f35b0a7 device\r\n'))
    def test_branch_alignment_and_range(self):
        self.assertEqual(b.branch(b.RETURN,b.ISB),0x1400079f)
        for src,dst in [(0,3),(0,1<<27)]:
            with self.assertRaises(AssertionError):b.branch(src,dst)
    def test_fat_equal_size_guard(self):
        with self.assertRaises(AssertionError):self.fat.replace_same_size('EFI/UniXNU/Payloads/kernel.macho',b'bad')
    def test_boot_ids(self):
        ids={}
        for n,file in [('V87','boot-V87.img'),('V96','boot-V96-halt.img'),('V97','boot-V97-mmuon-halt.img'),('V98','boot-V98-5s.img')]:
            image=(ROOT/file).read_bytes();ids[n]={'stored':image[576:608].hex(),'computed':b.boot_id(image).hex(),'valid':image[576:608]==b.boot_id(image)}
        (OUT/'historical-header-ids.json').write_text(json.dumps(ids,indent=2))
        self.assertTrue(ids['V87']['valid'])
        for v in self.man['variants']:
            image=(ROOT/v['image']).read_bytes();self.assertEqual(image[576:608],b.boot_id(image))
    def test_independent_mtools_all_files(self):
        path='EFI/UniXNU/Payloads/kernel.macho';records={}
        with tempfile.TemporaryDirectory() as t:
            temp=Path(t);basefat=temp/'base.fat';basefat.write_bytes(self.base[self.ro:self.ro+self.rs])
            old=temp/'baseline';old.mkdir();subprocess.run(['mcopy','-s','-i',str(basefat),'::*',str(old)],check=True)
            basefiles={str(p.relative_to(old)):b.sha(p.read_bytes()) for p in old.rglob('*') if p.is_file()}
            for v in self.man['variants']:
                image=(ROOT/v['image']).read_bytes();fat=temp/'test.fat';fat.write_bytes(image[self.ro:self.ro+self.rs]);tree=temp/v['name'];tree.mkdir()
                subprocess.run(['mcopy','-s','-i',str(fat),'::*',str(tree)],check=True)
                files={str(p.relative_to(tree)):b.sha(p.read_bytes()) for p in tree.rglob('*') if p.is_file()}
                self.assertEqual(files.keys(),basefiles.keys())
                changed=[p for p in files if files[p]!=basefiles[p]];self.assertEqual(changed,[path])
                self.assertEqual(files[path],v['kernel_sha256']);self.assertEqual((tree/path).read_bytes(),(ROOT/v['image']).with_suffix('.macho').read_bytes())
                records[v['name']]={'all_other_files_unchanged':True,'kernel_readback':files[path]}
        (OUT/'independent-fat-readback.json').write_text(json.dumps(records,indent=2))
    def test_native_path_and_assembly(self):
        for v in self.man['variants']:
            k=(ROOT/v['image']).with_suffix('.macho').read_bytes()
            self.assertEqual(b.word(k,b.ISB),0xd5033fdf);self.assertEqual(b.word(k,b.RETURN),b.branch(b.RETURN,b.ISB))
            self.assertEqual(b.word(k,b.MSR),0xd5181000 if v['mode']=='on' else 0xd503201f)
            text=(OUT/'controls'/(v['name']+'-disassembly.txt')).read_text()
            for token in ['CNTFRQ_EL0','CNTPCT_EL0','smc','wfe']:self.assertIn(token,text)
            for token in ['ldr\t','str\t','[sp','blr','hvc']:self.assertNotIn(token,text)
            self.assertEqual(b.word(k,b.CAVE+12),0xd2800002|(v['delay_seconds']<<5))
    def test_pairs_only_one_variable(self):
        for s in (5,15):
            a=(OUT/f'controls/V99-off-{s}s.macho').read_bytes();c=(OUT/f'controls/V99-on-{s}s.macho').read_bytes()
            diffs={i for i,(x,y) in enumerate(zip(a,c)) if x!=y}
            self.assertTrue(diffs<=set(range(b.off(b.MSR),b.off(b.MSR)+4)))
        for mode in ('on','off'):
            a=(OUT/f'controls/V99-{mode}-5s.macho').read_bytes();c=(OUT/f'controls/V99-{mode}-15s.macho').read_bytes()
            self.assertEqual([i for i,(x,y) in enumerate(zip(a,c)) if x!=y],[b.off(b.CAVE)+12,b.off(b.CAVE)+13])
    def test_plan_default_never_calls_device(self):
        p=subprocess.run(['python3',str(ROOT/'scripts/boot-mmu-control.py'),'V99-off-5s','--adb','/nonexistent/adb','--fastboot','/nonexistent/fastboot'],capture_output=True,text=True)
        self.assertEqual(p.returncode,0,p.stderr);self.assertEqual(json.loads(p.stdout)['mode'],'OFFLINE PLAN ONLY')
    def test_execute_mock_crlf_and_timing_events(self):
        v=self.man['variants'][0];image=ROOT/v['image'];calls=[];queries=0
        def fake_run(cmd,**kwargs):
            nonlocal queries
            calls.append(cmd)
            if cmd[0]=='FAKE_ADB':
                if 'devices' in cmd:
                    queries+=1
                    out=b'List of devices attached\r\n'+(b'1f35b0a7\tdevice\r\n' if queries>=3 else b'')
                else:out=b'4.00 0.00\r\nfixture-boot-id\r\n'
            else:out=b'product: vermeer\r\n' if 'product' in cmd else b'current-slot: a\r\n'
            return subprocess.CompletedProcess(cmd,0,out,b'')
        process=mock.Mock();process.poll.return_value=0;process.communicate.return_value=(b'OKAY\r\n',b'');process.returncode=0
        with tempfile.TemporaryDirectory() as t, mock.patch.object(r,'ROOT',Path(t)), mock.patch.object(r,'checked_variant',return_value=(v,image)), mock.patch.object(r.subprocess,'run',side_effect=fake_run), mock.patch.object(r.subprocess,'Popen',return_value=process) as popen, mock.patch.object(r.time,'sleep'), mock.patch('sys.argv',['boot-mmu-control.py',v['name'],'--manifest',str(OUT/'controls/manifest.json'),'--adb','FAKE_ADB','--fastboot','FAKE_FASTBOOT','--execute']), contextlib.redirect_stdout(io.StringIO()):
            r.main();log=next(Path(t).rglob('*.jsonl'));events=[json.loads(l) for l in log.read_text().splitlines()]
            self.assertIn('first_adb_online',[e['event'] for e in events]);self.assertIn('android_kernel_start_estimate',[e['event'] for e in events])
            popen.assert_called_once();self.assertEqual(popen.call_args.args[0][3],'boot')
            self.assertFalse(any(set(c)&{'flash','erase','set_active','reboot','push'} for c in calls))
    def test_execute_aborts_if_android_still_online(self):
        v=self.man['variants'][0]
        with tempfile.TemporaryDirectory() as t, mock.patch.object(r,'ROOT',Path(t)), mock.patch.object(r,'checked_variant',return_value=(v,ROOT/v['image'])), mock.patch.object(r.subprocess,'run',return_value=subprocess.CompletedProcess([],0,b'1f35b0a7\tdevice\r\n',b'')), mock.patch.object(r.subprocess,'Popen') as popen, mock.patch('sys.argv',['boot-mmu-control.py',v['name'],'--manifest',str(OUT/'controls/manifest.json'),'--execute']), contextlib.redirect_stdout(io.StringIO()):
            r.main();popen.assert_not_called()
    def test_screen_halt_dry_run_and_operator_gate(self):
        collector=str(ROOT/'scripts/boot-mmu-control.py')
        for variant in ('V102-mmu-readback','V103-high-va-entry','V104-arm-init-stack','V105-stack-write-translation','V106-before-stack-store'):
            with self.subTest(variant=variant):
                dry=subprocess.run(['python3',collector,variant,'--adb','/nonexistent/adb','--fastboot','/nonexistent/fastboot'],capture_output=True,text=True)
                self.assertEqual(dry.returncode,0,dry.stderr)
                plan=json.loads(dry.stdout);self.assertEqual(plan['mode'],'OFFLINE PLAN ONLY')
                self.assertEqual(plan['variant']['expected_terminal_behavior'],'screen_halt')
                for tool,extra in [(collector,['--execute']),(str(ROOT/'scripts/run-mmu-trial-cycle.py'),[])]:
                    p=subprocess.run(['python3',tool,variant,*extra],capture_output=True,text=True)
                    self.assertEqual(p.returncode,2,p.stderr)
                    self.assertIn('requires --screen-ready',p.stderr)
                    self.assertFalse(p.stdout)
    def test_high_va_entry_witness_order(self):
        name='V103-high-va-entry';controls=OUT/'controls'
        v=json.loads((controls/'high-va-entry-manifest.json').read_text())['variants'][0]
        kernel=(controls/(name+'.macho')).read_bytes()
        self.assertEqual(b.sha(kernel),v['kernel_sha256'])
        self.assertEqual(b.word(kernel,0xfffffff007533450),0xd65f03c0)
        self.assertEqual(b.word(kernel,0xfffffff007c03fbc),0xd503237f)
        self.assertEqual(b.word(kernel,0xfffffff007c03fc0),b.branch(0xfffffff007c03fc0,b.CAVE))
        self.assertEqual(b.word(kernel,b.AFTER),0xd2a00600)
        cave=(controls/(name+'-cave-disassembly.txt')).read_text()
        seq=['tbz\tx7, #0x3f','sub\tx16, x16, x22','add\tx16, x16, x23','br\tx16','bti\tjc','tbnz\tx7, #0x3f','mrs\tx7, SCTLR_EL1','tbz\tw7, #0x0','msr\tSCTLR_EL1, x7','isb','ldr\tx1, [x20, #0x28]','stp\tw6, w6','wfe']
        pos=0
        for insn in seq:pos=cave.index(insn,pos)+len(insn)
        self.assertNotIn('[sp',cave)
        self.assertNotIn('\tsmc\t',cave)
    def test_v104_preserves_native_stack_and_reuses_v103_witness(self):
        controls=OUT/'controls';name='V104-arm-init-stack'
        manifest=json.loads((controls/'arm-init-stack-manifest.json').read_text())
        v=manifest['variants'][0]
        kernel=(controls/(name+'.macho')).read_bytes()
        previous=(controls/'V103-high-va-entry.macho').read_bytes()
        self.assertEqual(b.sha(kernel),v['kernel_sha256'])
        self.assertEqual(v['entry_patch'],'0xfffffff007c03fe0')
        self.assertEqual(len(kernel),len(previous))
        start=0xfffffff007c03fbc;patch=start+0x24
        words=(0xd503237f,0xd10343ff,0xa9076ffc,0xa90867fa,0xa9095ff8,0xa90a57f6,0xa90b4ff4,0xa90c7bfd,0x910303fd)
        self.assertEqual(tuple(b.word(kernel,start+4*i) for i in range(len(words))),words)
        self.assertEqual(b.word(kernel,patch),b.branch(patch,b.CAVE))
        self.assertEqual(b.word(kernel,0xfffffff007c03fec),0xf9400108)
        expected={b.off(start+4),b.off(patch),b.off(b.CAVE)+0x64}
        self.assertEqual({i & ~3 for i,(x,y) in enumerate(zip(previous,kernel)) if x!=y},expected)
        self.assertEqual(b.word(kernel,b.CAVE+0x64),0x529fffe6)
    def test_v105_queries_actual_sp_before_first_store(self):
        controls=OUT/'controls';name='V105-stack-write-translation'
        v=json.loads((controls/'stack-write-manifest.json').read_text())['variants'][0]
        kernel=(controls/(name+'.macho')).read_bytes();entry=0xfffffff007c03fbc
        self.assertEqual(b.sha(kernel),v['kernel_sha256'])
        self.assertEqual(b.word(kernel,entry),0xd503237f)
        self.assertEqual(b.word(kernel,entry+4),0xd10343ff)
        self.assertEqual(b.word(kernel,entry+8),b.branch(entry+8,b.CAVE))
        self.assertEqual(b.word(kernel,0xfffffff007533450),0xd65f03c0)
        self.assertEqual(b.word(kernel,b.CAVE+8),0x910003e8)
        self.assertEqual(b.word(kernel,b.CAVE+12),0x9101c108)
        self.assertEqual(b.word(kernel,b.CAVE+16),0xd5087828)
        self.assertEqual(b.word(kernel,b.CAVE+28),0x91016108)
        self.assertEqual(b.word(kernel,b.CAVE+32),0xd5087828)
        self.assertEqual(b.word(kernel,b.CAVE+36),0xd5033fdf)
        csel=b.word(kernel,b.CAVE+0xa0)
        self.assertEqual(((csel>>12)&15,(csel>>5)&31,(csel>>16)&31,csel&31),(0,13,12,6))
        for first_f in (0,1):
            for last_f in (0,1):
                self.assertEqual(((first_f|last_f)&1)==0,first_f==0 and last_f==0)
        cave=(controls/(name+'-cave-disassembly.txt')).read_text();pos=0
        for text in ('mov\tx8, sp','at\ts1e1w, x8','mrs\tx9, PAR_EL1','at\ts1e1w, x8','mrs\tx10, PAR_EL1','br\tx16','msr\tSCTLR_EL1, x7','isb','ldr\tx1, [x20, #0x28]','tst\tx9, #0x1','csel\tw6, w13, w12, eq','stp\tw6, w6'):
            pos=cave.index(text,pos)+len(text)
        self.assertNotIn('[sp',cave)
    def test_v106_minimal_control_after_native_sub_sp(self):
        controls=OUT/'controls';name='V106-before-stack-store';entry=0xfffffff007c03fbc
        v=json.loads((controls/'before-store-manifest.json').read_text())['variants'][0]
        kernel=(controls/(name+'.macho')).read_bytes();old=(controls/'V103-high-va-entry.macho').read_bytes()
        self.assertEqual(b.sha(kernel),v['kernel_sha256'])
        self.assertEqual(len(kernel),len(old))
        expected={b.off(entry+4),b.off(entry+8),b.off(b.CAVE)+0x64,b.off(b.CAVE)+0x68}
        self.assertEqual({i & ~3 for i,(x,y) in enumerate(zip(old,kernel)) if x!=y},expected)
        self.assertEqual(b.word(kernel,entry+4),0xd10343ff)
        self.assertEqual(b.word(kernel,entry+8),b.branch(entry+8,b.CAVE))
        self.assertEqual(b.word(kernel,b.CAVE+0x64),0x529fffe6)
        self.assertEqual(b.word(kernel,b.CAVE+0x68),0x72bfe006)
        self.assertEqual(b.word(kernel,0xfffffff007533450),0xd65f03c0)
        cave=(controls/(name+'-cave-disassembly.txt')).read_text()
        self.assertNotIn('\tat\t',cave);self.assertNotIn('[sp',cave)
        self.assertNotIn('PAR_EL1',cave)
    def test_readback_adb_absence_is_not_execution_proof(self):
        v=json.loads((OUT/'controls/readback-manifest.json').read_text())['variants'][0]
        fake_run=[subprocess.CompletedProcess([],0,b'',b''),subprocess.CompletedProcess([],0,b'',b'product: vermeer'),subprocess.CompletedProcess([],0,b'',b'current-slot: a'),subprocess.CompletedProcess([],0,b'',b'')]
        process=mock.Mock();process.poll.return_value=0;process.communicate.return_value=(b'',b'Booting OKAY');process.returncode=0
        with tempfile.TemporaryDirectory() as t, mock.patch.object(r,'ROOT',Path(t)), mock.patch.object(r,'checked_variant',return_value=(v,ROOT/v['image'])), mock.patch.object(r.subprocess,'run',side_effect=fake_run), mock.patch.object(r.subprocess,'Popen',return_value=process) as popen, mock.patch.object(r.time,'monotonic',side_effect=[0,0,31]), mock.patch.object(r.time,'sleep'), mock.patch('sys.argv',['boot-mmu-control.py',v['name'],'--manifest',str(OUT/'controls/readback-manifest.json'),'--execute','--screen-ready']), contextlib.redirect_stdout(io.StringIO()):
            r.main();log=next(Path(t).rglob('*.jsonl'));events=[json.loads(l) for l in log.read_text().splitlines()]
            end=next(e for e in events if e['event']=='window_end')
            self.assertFalse(end['adb_seen']);self.assertTrue(end['expected_screen_halt'])
            self.assertIn('not proof',end['note']);self.assertEqual(events[-1]['verdict'],'UNJUDGED')
            popen.assert_called_once()
    def test_originals_unchanged(self):
        self.assertEqual(b.sha(self.base),b.BASE_SHA);self.assertEqual(b.sha(self.k),b.KERNEL_SHA)
        audit=json.loads((OUT/'audit.json').read_text())
        for rel,meta in audit['scripts'].items():self.assertEqual(b.sha((ROOT/rel).read_bytes()),meta['sha256'])
if __name__=='__main__':
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(Gates)
    with (OUT/'offline-tests.txt').open('w') as stream:
        result=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
    summary={'tests':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),'passed':result.wasSuccessful()}
    (OUT/'offline-tests.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary));raise SystemExit(0 if result.wasSuccessful() else 1)
