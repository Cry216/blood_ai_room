"""Offline Linux acceptance: real app, Git, and tests; deterministic simulated reviewer frames."""
import argparse, hashlib, http.client, json, os, re, sqlite3, subprocess, sys, tempfile, time
from pathlib import Path

def check(cond,msg):
    if not cond: raise AssertionError(msg)

FAKE=r'''#!/usr/bin/env python3
# Offline vendor fixture. Real worker Git commit, scripted reviewer output; no network.
import json,subprocess,sys
from pathlib import Path
state=Path(__file__).resolve().parent
role='worker' if 'acceptEdits' in sys.argv else 'reviewer'
if role=='worker': assert sys.argv[1]=='-p'
else: assert sys.argv[1:4]==['exec','--json','-s'] and sys.argv[4]=='read-only'
with (state/'calls.jsonl').open('a') as f:f.write(json.dumps({'role':role,'head':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()})+'\n')
if role=='worker':
    p=Path('app.txt');p.write_text(p.read_text()+'implemented\n')
    subprocess.run(['git','add','app.txt'],check=True,stdout=subprocess.DEVNULL)
    subprocess.run(['git','commit','-qm','fixture worker'],check=True)
    reply='Implemented app.txt'
    print(json.dumps({'result':reply,'usage':{'input_tokens':11,'output_tokens':5},'total_cost_usd':0.000007}))
else:
    cfg=json.loads((state/'mode.json').read_text())
    verdict={'accept':True,'edge_cases_checked':True,'feedback':'Verified'}
    raw=json.dumps(verdict)
    mode=cfg['mode']
    if mode=='fenced':reply='\x60\x60\x60json\n'+raw+'\n\x60\x60\x60'
    elif mode=='prose':reply='Here is my review:\n'+raw
    elif mode=='multi':reply='\x60\x60\x60json\n'+raw+'\n\x60\x60\x60\n\x60\x60\x60json\n'+raw+'\n\x60\x60\x60'
    elif mode=='edges-false':reply=json.dumps({'accept':True,'edge_cases_checked':False,'feedback':'Not checked'})
    elif mode=='duplicate':reply='{"accept":true,"accept":true,"edge_cases_checked":true,"feedback":"ok"}'
    elif mode=='truncated':reply='\x60\x60\x60json\n'+raw
    elif mode=='trailing':reply=raw+'\n'+raw
    elif mode=='control':reply=raw.replace('Verified','bad\x01')
    elif mode=='invalid-utf8':
        sys.stdout.buffer.write(raw.encode().replace(b'Verified',b'bad\xff')+b'\n');sys.exit(0)
    elif mode=='legacy':reply='VERDICT: ACCEPT\nEDGE_CASES_CHECKED: true'
    elif mode=='plain-fenced':
        print('\x60\x60\x60json\n'+json.dumps(verdict,indent=2)+'\n\x60\x60\x60');sys.exit(0)
    elif mode=='plain-json':
        print(json.dumps(verdict,indent=2));sys.exit(0)
    elif mode=='rework-once':
        count=sum(json.loads(x)['role']=='reviewer' for x in (state/'calls.jsonl').read_text().splitlines())
        reply=json.dumps({'accept':False,'edge_cases_checked':True,'feedback':'Fix edge'}) if count==1 else raw
    elif mode=='timeout-exit':
        print(json.dumps({'type':'turn.completed','usage':{'input_tokens':13,'output_tokens':2}}))
        print('deadline exceeded',file=sys.stderr);sys.exit(124)
    else:reply=raw
    print(json.dumps({'type':'item.completed','item':{'type':'agent_message','text':reply}}))
    print(json.dumps({'type':'turn.completed','usage':{'input_tokens':13,'output_tokens':2}}))
'''
class Lab:
    def __init__(self,exe,base,mode,max_calls=64):
        self.exe,self.base,self.repo=exe,base,base/'repo'
        self.repo.mkdir(); self.db=base/'room.db'; self.trees=base/'trees'
        self.fake=base/'fake-agent';self.fake.write_text(FAKE);self.fake.chmod(0o755);self.mode(mode)
        self.env={k:v for k,v in os.environ.items() if not k.upper().startswith(('AI_ROOM_','GIT_','BLOOD_','LD_'))}
        self.env.update(GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=os.devnull,GIT_TERMINAL_PROMPT='0',
                        PYTHONDONTWRITEBYTECODE='1',AI_ROOM_DATA_DIR=str(base/'app-data'),AI_ROOM_MAX_CALLS=str(max_calls))
        self.git('init','-q','-b','main');self.git('config','user.name','Review Fixture');self.git('config','user.email','fixture@example.invalid')
        (self.repo/'app.txt').write_text('base\n');(self.repo/'check.py').write_text("from pathlib import Path\nassert 'implemented' in Path('app.txt').read_text()\n")
        self.git('add','.');self.git('commit','-qm','initial');self.main_head=self.git('rev-parse','HEAD')
    def git(self,*argv,path=None):
        return subprocess.check_output(['git','-C',str(path or self.repo),*argv],env=self.env,text=True,stderr=subprocess.STDOUT).strip()
    def mode(self,mode): (self.base/'mode.json').write_text(json.dumps({'mode':mode}))
    def calls(self):
        p=self.base/'calls.jsonl'
        return [json.loads(line) for line in p.read_text().splitlines()] if p.exists() else []
    def start(self,max_calls=None):
        if max_calls is not None:self.env['AI_ROOM_MAX_CALLS']=str(max_calls)
        log=self.base/'server.log';self.f=log.open('wb')
        args=[str(self.exe),'--web',str(self.db),str(self.repo),'--port','0','--worktrees-dir',str(self.trees),
              '--auto-worker','claude','--auto-worker-bin',str(self.fake),'--auto-reviewer','codex','--auto-reviewer-bin',str(self.fake),
              '--test-cmd',sys.executable,'-B','check.py']
        self.proc=subprocess.Popen(args,cwd=self.base,env=self.env,stdin=subprocess.DEVNULL,stdout=self.f,stderr=subprocess.STDOUT)
        for i in range(300):
            s=log.read_text(errors='replace');m=re.search(r'Web UI: http://127\.0\.0\.1:([1-9][0-9]*)/',s)
            if m:
                self.port=int(m[1])
                try:
                    c=http.client.HTTPConnection('127.0.0.1',self.port,timeout=2)
                    c.request('GET','/health');r=c.getresponse();r.read();c.close()
                    if r.status==200:return
                except OSError:pass
            if self.proc.poll() is not None:raise AssertionError('server failed: '+s[-700:])
            time.sleep(.05)
        raise AssertionError('server readiness timeout')
    def stop(self):
        if hasattr(self,'proc'):
            if self.proc.poll() is None:
                self.proc.terminate()
                try:self.proc.wait(timeout=10)
                except subprocess.TimeoutExpired:self.proc.kill();self.proc.wait()
            self.f.close();del self.proc
    def call(self,tool,params=None):
        r=subprocess.run([str(self.exe),'--call',f'http://127.0.0.1:{self.port}/mcp',tool,'-'],cwd=self.base,env=self.env,input=json.dumps(params or {}).encode(),capture_output=True,timeout=75)
        out=r.stdout.decode('utf8','replace');err=r.stderr.decode('utf8','replace')
        try:val=json.loads(out.strip())
        except Exception:val={'unparsed':(out+err)[:400]}
        return r.returncode,val,str(out+err)
    def success(self,tool,p=None):
        rc,v,raw=self.call(tool,p);check(rc==0 and not v.get('error'),f'{tool} rc={rc}: {raw[:400]}');return v
    def create(self):
        return self.success('solve_create',{'card_id':'review-case','goal':'review precise fixture','mode':'normal','scope':['app.txt']})
    def auto(self,async_run=False):
        return self.call('solve_auto_run',{'card_id':'review-case','max_reworks':2,'async_run':async_run})
    def overview(self):
        c=http.client.HTTPConnection('127.0.0.1',self.port,timeout=5)
        try:
            c.request('GET','/api/overview');r=c.getresponse();check(r.status==200,'overview unavailable');return json.loads(r.read())
        finally:c.close()
    def persisted(self):
        self.stop()
        with sqlite3.connect(self.db.as_uri()+'?mode=ro',uri=True) as c:
            status=c.execute('select status from solve_cards where id=?',('review-case',)).fetchone()[0]
            state=json.loads(c.execute('select state_json from solve_card_state where card_id=?',('review-case',)).fetchone()[0])
            rev=c.execute('select commit_oid, author_agent, is_stale from revisions where card_id=? order by id',('review-case',)).fetchall()
            tests=c.execute('select commit_oid, passed, test_cmd_hash from card_test_runs where card_id=? order by id',('review-case',)).fetchall()
            sums=c.execute('select coalesce(sum(calls_delta),0),coalesce(sum(input_tokens),0),coalesce(sum(output_tokens),0) from budget_events where card_id=?',('review-case',)).fetchone()
            leases=c.execute('select count(*) from file_leases').fetchone()[0];fences=c.execute('select count(*) from auto_attempt_fences').fetchone()[0]
        check(self.git('rev-parse','HEAD')==self.main_head and not self.git('status','--porcelain'),'main changed')
        return {'status':status,'state_reworks':state['reworks'],'turns':state['turns'],'revisions':rev,'receipts':tests,'budget':sums,'leases':leases,'fences':fences,'roles':[x['role'] for x in self.calls()]}
def run_case(exe,base,case):
    mode={'resume':'prose','stale':'prose','budget':'prose','async':'prose','timeout':'timeout-exit'}.get(case,case)
    lab=Lab(exe,base,mode,max_calls=2 if case=='budget' else 64)
    try:
        lab.start();lab.create();rc,out,raw=lab.auto(case=='async')
        if case=='async':
            check(rc==0,'async enqueue failed')
            for _ in range(300):
                data=lab.overview();jobs=data.get('auto_runs',[])
                if jobs and jobs[0].get('state') in ('completed','failed','halted'):
                    out=jobs[0];raw=json.dumps(out)
                    check(out.get('state')=='failed' and out.get('result') is None,'invalid reviewer must be visible as a failed async job, not a successful verdict')
                    break
                time.sleep(.05)
            else:raise AssertionError('async never terminal')
        before=lab.persisted()
        if case in ('fenced','legacy','plain-json','plain-fenced','rework-once'):
            want=2 if case=='rework-once' else 1
            check(before['status']=='accepted',f'{case}: expected acceptance, got {before}')
            check(before['roles']==['worker','reviewer']*want,f'{case}: wrong dispatch sequence {before}')
            usage=(2,11,5) if case in ('plain-json','plain-fenced') else (2*want,24*want,7*want)
            check(before['budget']==usage,f'{case}: wrong settled accounting {before["budget"]}')
            check(len(before['revisions'])==want and len(before['receipts'])==want and all(t[1]==1 for t in before['receipts']),f'{case}: wrong Git/receipt facts')
        else:
            check(before['status'] in ('submitted','in_review'),f'{case}: not preserved submission {before}')
            check(before['roles']==['worker','reviewer'] and before['state_reworks']==0 and len(before['revisions'])==1 and len(before['receipts'])==1,f'{case}: invalid review invoked worker or mutated review counters')
            expected=(2,11,5) if case=='invalid-utf8' else (2,24,7)
            check(before['budget']==expected,f'{case}: wrong settled usage {before["budget"]}')
            if case!='timeout':
                check('ReviewFormatInvalid' in raw or 'review_format_invalid' in raw,f'{case}: no actionable format failure {raw[:550]}')
                check('review' in raw.lower() and 'solve_auto_run' in raw, f'{case}: no same-card review recovery')
            else:check('timeout' in raw.lower(),f'timeout not classified {raw[:400]}')
        check(before['leases']==before['fences']==0,'durable attempt fence or lease leaked')
        after=None
        if case in ('resume','stale','budget','timeout'):
            lab.mode('raw');wt=lab.trees/'review-case';save=lab.git('rev-parse','HEAD',path=wt)
            if case=='stale':lab.git('commit','--allow-empty','-qm','new unsubmitted change',path=wt)
            lab.start();rc2,v2,raw2=lab.auto();after=lab.persisted()
            if case in ('resume','timeout'):
                check(after['status']=='accepted' and after['roles']==['worker','reviewer','reviewer'],'resume was not review-only')
                check(after['budget']==(3,37,9) and len(after['revisions'])==1 and len(after['receipts'])==2,'wrong resumed receipt/accounting')
                check(after['revisions'][0][0]==save and all(t[0]==save and t[1]==1 and len(t[2])==64 for t in after['receipts']),'resume HEAD/profile mismatch')
            else:
                check(rc2!=0 and ('RevisionStale' in raw2 if case=='stale' else 'BudgetExceeded' in raw2),'restart should refuse')
                check(after['roles']==before['roles'] and after['budget']==before['budget'],'refused restart dispatched')
            check(after['leases']==after['fences']==0,'restart leaked ownership')
        return {'before':before,'after':after,'initial_response':out}
    finally:lab.stop()

def main():
    p=argparse.ArgumentParser();p.add_argument('exe',type=Path);p.add_argument('--case',action='append');p.add_argument('--report',type=Path,required=True)
    a=p.parse_args();exe=a.exe.resolve(strict=True);cases=a.case or ['fenced','legacy','plain-json','plain-fenced','prose','multi','edges-false','duplicate','truncated','trailing','control','invalid-utf8','rework-once','resume','stale','budget','async','timeout']
    r={'binary_sha256':hashlib.sha256(exe.read_bytes()).hexdigest(),'cases':{}}
    with tempfile.TemporaryDirectory(prefix='blood-review-fixture-') as d:
        for case in cases:
            base=Path(d)/case;base.mkdir()
            try:r['cases'][case]={'result':'pass','proof':run_case(exe,base,case)}
            except Exception as e:r['cases'][case]={'result':'fail','error':str(e)}
            print(case,r['cases'][case]['result'],r['cases'][case].get('error',''),flush=True)
    a.report.write_text(json.dumps(r,indent=2)+'\n')
    sys.exit(not all(x['result']=='pass' for x in r['cases'].values()))
if __name__=='__main__':main()
