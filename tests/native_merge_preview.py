"""Black-box Git integration checks for the unpacked room binary, no provider calls.
Usage: python3 tests/native_merge_preview.py /path/to/ai_room [--timeout-case]
Fixtures exercise public HTTP via --call. A preview-only barrier lets a second
ordinary Git client change HEAD/worktree while the app waits for the trusted test.
"""
import argparse, concurrent.futures, contextlib, hashlib, json, os, re, signal, subprocess, sys, tempfile, time
from pathlib import Path

def run(cmd, cwd, env, check=True, stdin=None):
    p=subprocess.run([str(x) for x in cmd],cwd=cwd,env=env,input=stdin,encoding="utf-8",capture_output=True,timeout=45)
    if check and p.returncode: raise AssertionError((p.returncode,p.stdout,p.stderr))
    return p

def request_stop(proc):
    if os.name == 'nt':
        try:
            proc.send_signal(signal.CTRL_BREAK_EVENT)
            return
        except OSError:
            pass
    proc.terminate()

@contextlib.contextmanager
def serve(exe,root,repo,env,profile):
    cmd=[exe,'--web',root/'room.db',repo,'--port','0','--worktrees-dir',root/'trees','--test-timeout','10']
    if profile: cmd.extend(['--test-cmd',sys.executable,'-B','check.py',*profile[1:]])
    with (root/'room.log').open('wb') as f:
        proc=subprocess.Popen([str(x) for x in cmd],env=env,stdout=f,stderr=f,cwd=root,
                              creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name=="nt" else 0)
        try:
            for _ in range(400):
                if proc.poll() is not None: raise RuntimeError((root/'room.log').read_text(encoding='utf-8', errors='replace'))
                m=re.search(r'Web UI: (http://127\.0\.0\.1:\d+)',(root/'room.log').read_text(encoding='utf-8',errors='replace'))
                if m: break
                time.sleep(.025)
            else: raise TimeoutError('no listening room')
            def call(tool,check=True,**params):
                q=run([exe,'--call',m[1]+'/mcp',tool,'-'],root,env,check,stdin=json.dumps(params))
                return json.loads(q.stdout) if check else (q.returncode,q.stdout+q.stderr)
            yield proc,call
        finally:
            if proc.poll() is None:
                request_stop(proc)
                try: proc.wait(timeout=5)
                except subprocess.TimeoutExpired: proc.kill();proc.wait()

def trial(exe,case):
    with tempfile.TemporaryDirectory(prefix='room-merge-') as td:
        root=Path(td)/'Пример с пробелами';root.mkdir();repo=root/'target';repo.mkdir()
        env={k:v for k,v in os.environ.items() if not k.upper().startswith(('GIT_','AI_ROOM_'))}
        env.update(GIT_CONFIG_GLOBAL=os.devnull,GIT_CONFIG_NOSYSTEM='1',GIT_TERMINAL_PROMPT='0',PYTHONDONTWRITEBYTECODE='1')
        def git(*args,at=repo):return run(['git','-C',at,*args],root,env).stdout.strip()
        git('init','-q','-b','main');git('config','user.name','Fixture');git('config','user.email','qa@example.invalid')
        (repo/'calc.py').write_text('def title(v): return v\n')
        (repo/'mode.py').write_text('value = 4\n')
        (repo/'check.py').write_text("""from pathlib import Path
import subprocess, time
from calc import title
from mode import value
if Path('write-test-output.flag').exists():
    Path('ignored-report.tmp').write_text('intentionally generated')
if subprocess.run(['git','symbolic-ref','--quiet','HEAD'],stdout=subprocess.DEVNULL).returncode==1:
    parent=Path(__FIXTURE_ROOT__)
    if (parent/'pause').exists():
        (parent/'entered').touch()
        for i in range(2400):
            if (parent/'go').exists(): break
            time.sleep(.01)
assert str(title(value)) == str(value)
""".replace("__FIXTURE_ROOT__",repr(str(root))),encoding="utf-8")
        if case in ('ignored-ff','ignored-diverged'):
            (repo/'.gitignore').write_text('ignored-report.tmp\n')
            (repo/'write-test-output.flag').write_text('test output enabled\n')
        git('add','.');git('commit','-qm','initial');base=git('rev-parse','HEAD');git('branch','alternative')
        cid={'card_id':'repair'}
        profile=[] if case.startswith('no-test') else ['trusted']
        with serve(exe,root,repo,env,profile) as (_,call):
            call('solve_create',goal='Keep identifiers unchanged',mode='normal',scope=['calc.py'],**cid)
            call('worktree_create',**cid);wd=root/'trees'/'repair'
            (wd/'calc.py').write_text('def title(v): return v + 0\n');git('commit','-qam','card change',at=wd)
            card=git('rev-parse','HEAD',at=wd)
            if profile:
                accepted_receipt=call('worktree_test',**cid)
                assert accepted_receipt['passed'] is True
            call('solve_submit',author='worker',summary='Integer adjustment',**cid)
            assert call('solve_review',reviewer='reviewer',accept=True,**cid)['status']=='accepted'
        # Restart is intentional: approval and test evidence must be durable.
        # Only a genuinely different integration tree needs a duplicate test.
        # Race barriers below deliberately use compatible, diverged branches.
        if case in ('compatible','incompatible','no-test-diverged','ignored-diverged','target-move','card-move','checkout-switch','new-dirt','card-dirt','cancel-server','timeout'):
            (repo/'mode.py').write_text('value = "004"\n' if case=='incompatible' else 'value = 17\n');git('commit','-qam','independent change')
        if case=='conflict':
            (repo/'calc.py').write_text('def title(v): return str(v)\n');git('commit','-qam','overlap')
        if case=='stale-argv':profile.append('new-arg')
        if case=='ignored-cleanup':
            exclude=Path(git('rev-parse','--path-format=absolute','--git-path','info/exclude'))
            with exclude.open('a') as f:f.write('\nkeep-me.private\n')
            (wd/'keep-me.private').write_text('preserved')
        if case=='hidden-index':git('update-index','--skip-worktree','mode.py')
        target=git('rev-parse','HEAD');original_target=target;orig_card=card;currbranch='main';dirt=''
        with serve(exe,root,repo,env,profile) as (proc,call):
            actions=('target-move','card-move','checkout-switch','new-dirt','card-dirt','cancel-server','timeout')
            if case in actions:
                (root/'pause').touch()
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                future=pool.submit(call,'worktree_merge',False,cleanup=case in ('ignored-cleanup','fast-forward'),**cid)
                if case in actions:
                    for _ in range(800):
                        if (root/'entered').exists(): break
                        if future.done():raise RuntimeError(('preview never entered',future.result()))
                        time.sleep(.01)
                    else: raise TimeoutError('preview barrier')
                    if case=='target-move':git('commit','--allow-empty','-qm','concurrent target');target=git('rev-parse','HEAD')
                    if case=='card-move':git('commit','--allow-empty','-qm','concurrent card',at=wd);card=git('rev-parse','HEAD',at=wd)
                    if case=='checkout-switch':git('switch','alternative');currbranch='alternative'
                    if case=='new-dirt':(repo/'human.txt').write_text('not touched');dirt='?? human.txt'
                    if case=='card-dirt':(wd/'calc.py').write_text('human change')
                    if case=='cancel-server':request_stop(proc);time.sleep(.1)
                    if case!='timeout':(root/'go').touch()
                code,out=future.result(timeout=30)
            if case in ('fast-forward','no-test-ff','ignored-ff'):
                assert code==0,(case,code,out);j=json.loads(out);r=j['integration']
                assert r['target_oid']==base and r['card_oid']==orig_card and r['result_oid']==orig_card and r['tree_oid']==git('rev-parse','HEAD^{tree}')
                assert (len(r['test_cmd_hash'])==64)==bool(profile)
                assert (len(r['output_hash'])==64)==bool(profile)
                assert r['evidence_source']==('accepted_card_test' if profile else 'no_test_configured')
                if profile: assert r['output_hash']==accepted_receipt['output_hash']
                assert git('rev-parse','HEAD')==orig_card and not git('status','--porcelain')
                if case=='fast-forward':assert not wd.exists()
                if case=='ignored-ff':
                    assert (wd/'ignored-report.tmp').read_text()=='intentionally generated'
                    assert git('worktree','list','--porcelain').count('worktree ')==2
                    assert not r['retained_test_outputs']
                return case,'exact result applied'
            errors={'ignored-diverged':'TargetDiverged','compatible':'TargetDiverged','incompatible':'IntegrationTestFailed','conflict':'MergeConflict',
              'no-test-diverged':'IntegrationTestRequired','stale-argv':'TestGateFailed','target-move':'TargetMoved',
              'card-move':'RevisionStale','checkout-switch':'TargetBranchMismatch','new-dirt':'DirtyMainRepo',
              'card-dirt':'DirtyWorktree','hidden-index':'DirtyMainRepo','ignored-cleanup':'CleanupDeferred','timeout':'CommandFailed'}
            if case=='timeout':
                # The pinned process backend can surface a deadline as an OS
                # IoFailure or a captured command timeout. Neither is success.
                failure=json.loads(out)
                assert code!=0 and failure['error'] in ('IoFailure','CommandFailed'),(case,code,out)
                assert 'timed out' in failure['message'].lower() or 'timeout' in failure['message'].lower(),failure
                errors[case]=failure['error']
            else:
                assert code!=0 and (case=='cancel-server' or errors[case] in out),(case,code,out)
            if case=='ignored-diverged':
                assert 'preserved' in out.lower() and 'git worktree list' in out
                paths=[Path(line[len('worktree '):]) for line in git('-c','core.quotePath=false','worktree','list','--porcelain').splitlines() if line.startswith('worktree ')]
                kept=[p/'ignored-report.tmp' for p in paths if p.resolve() not in (repo.resolve(),wd.resolve())]
                assert len(kept)==1 and kept[0].read_text()=='intentionally generated'
                assert (wd/'ignored-report.tmp').read_text()=='intentionally generated'
            if case=='ignored-cleanup':
                assert git('rev-parse','HEAD')==orig_card and (wd/'keep-me.private').read_text()=='preserved'
            else:
                assert git('rev-parse','refs/heads/main')==target,(case,original_target,target,out)
            assert git('branch','--show-current')==currbranch
            assert git('status','--porcelain')==dirt,(case,git('status','--porcelain'),dirt)
            assert wd.exists() and git('rev-parse','HEAD',at=wd)==card
            if case=='card-dirt':assert (wd/'calc.py').read_text()=='human change'
            if case=='new-dirt':assert (repo/'human.txt').read_text()=='not touched'
            if case=='compatible':
                # An accepted card is historical; no rewriting its tested
                # branch or replaying an old approval onto a new revision.
                # Follow the documented operator route on today's target.
                fresh={'card_id':'repair-reconciled'}
                call('solve_create',goal='Reapply the scoped fix to current main',mode='normal',scope=['calc.py'],**fresh)
                call('worktree_create',**fresh)
                current=root/'trees'/'repair-reconciled'
                assert git('rev-parse','HEAD',at=current)==target
                git('cherry-pick',orig_card,at=current)
                assert git('diff','--name-only',target,'HEAD',at=current)=='calc.py'
                renewed=git('rev-parse','HEAD',at=current)
                assert renewed not in (target,orig_card)
                rr=call('worktree_test',**fresh)
                assert rr['passed'] and rr['commit_oid']==renewed
                call('solve_submit',author='worker',summary='Scoped fix on current target',**fresh)
                assert call('solve_review',reviewer='independent-reviewer',accept=True,**fresh)['status']=='accepted'
                assert git('rev-parse','HEAD')==target and git('rev-parse','HEAD',at=wd)==orig_card
                receipt=call('worktree_merge',cleanup=True,**fresh)['integration']
                assert receipt['target_oid']==target and receipt['card_oid']==receipt['result_oid']==renewed
                assert git('rev-parse','HEAD')==renewed and not git('status','--porcelain')
                assert git('rev-parse','HEAD',at=wd)==orig_card and wd.exists() and not current.exists()
                run([sys.executable,'-B','check.py'],repo,env)
                return case,'stale accepted card refused; new scoped card on current target → fresh test/review → exact clean merge'
            return case,errors.get(case,'shutdown without publish')

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('binary',type=Path)
    ap.add_argument('--timeout-case',action='store_true');args=ap.parse_args()
    exe=args.binary.resolve(strict=True)
    checks=['incompatible','compatible','ignored-ff','ignored-diverged','conflict','fast-forward','no-test-ff','no-test-diverged','stale-argv','target-move','card-move','checkout-switch','new-dirt','card-dirt','hidden-index','ignored-cleanup','cancel-server']
    if args.timeout_case:checks.append('timeout')
    print('Executable SHA-256',hashlib.sha256(exe.read_bytes()).hexdigest(),flush=True)
    for case in checks:print(*trial(exe,case),sep=': ',flush=True)
    print(f'{len(checks)}/{len(checks)} passed; no provider calls')
