"""Independent packaged Blood AI Room acceptance. Offline, stdlib-only, no provider accounts.
Run on the target OS from a clean extraction, not the developer checkout. See accompanying README.
"""
import argparse, ctypes, hashlib, http.client, json, os, platform, re, secrets, shutil, signal
import sqlite3, struct, subprocess, sys, tempfile, time, traceback
from pathlib import Path

def sha(path):
    dig = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024), b''):
            dig.update(block)
    return dig.hexdigest()

def fmt(p):
    with p.open('rb') as f:
        h=f.read(64)
        if h.startswith(b'MZ'):
            n=struct.unpack_from('<I',h,60)[0];f.seek(n); h=f.read(6)
            if h[:4]!=b'PE\0\0':return 'unknown PE'
            return 'PE '+{0x8664:'x86_64',0xaa64:'arm64'}.get(int.from_bytes(h[4:6],'little'),'other')
        if h.startswith(b'\x7fELF'):
            return 'ELF '+{62:'x86_64',183:'arm64'}.get(int.from_bytes(h[18:20],'little' if h[5]==1 else 'big'),'other')
        if h[:4] in (bytes.fromhex('cffaedfe'), bytes.fromhex('feedfacf')):
            return 'Mach-O '+{0x1000007:'x86_64',0x100000c:'arm64'}.get(int.from_bytes(h[4:8],'little' if h[0]==0xcf else 'big'),'other')
        if h[:4] in (bytes.fromhex('cafebabe'),bytes.fromhex('cafebabf')):
            return 'Mach-O universal (inspect lipo on target)'
    return 'unknown'

def host():
    d={'os':platform.system(),'os_release':platform.release(),'arch_python':platform.machine(),'python':platform.python_version()}
    if d['os']=='Darwin':
        for k in ('hw.optional.arm64','sysctl.proc_translated'):
            r=subprocess.run(['sysctl','-n',k],capture_output=True,text=True);d[k]=r.stdout.strip() if not r.returncode else None
        d['macos_version']=platform.mac_ver()[0]
    if d['os']=='Windows':
        try:
            pm=ctypes.c_ushort();nm=ctypes.c_ushort()
            if ctypes.windll.kernel32.IsWow64Process2(ctypes.windll.kernel32.GetCurrentProcess(),ctypes.byref(pm),ctypes.byref(nm)):
                d['native_windows_machine']=hex(nm.value);d['python_process_machine']=hex(pm.value)
        except (AttributeError,OSError):pass
    return d

def require(ok,detail):
    if not ok:raise AssertionError(detail)

def run(*args,cwd=None,env=None,stdin=None,rc=0):
    r=subprocess.run([str(a) for a in args],cwd=cwd,env=env,input=stdin,capture_output=True,timeout=60)
    out=r.stdout.decode('utf-8','replace'); err=r.stderr.decode('utf-8','replace')
    if rc is not None:require(r.returncode==rc,'expected rc %r, got %s: %s' % (rc,r.returncode,(err+' '+out)[-850:]))
    return r.returncode,out,err

class Room:
    def __init__(self,exe,repo,base,env,token=None,changed=False):
        self.exe,self.repo,self.base,self.env=exe,repo,base,env.copy()
        if token:self.env['AI_ROOM_TOKEN']=token
        self.changed=changed
    def __enter__(self):
        log=self.base/'server.log'; self.out=log.open('wb');args=[str(self.exe),'--web',str(self.base/'room.sqlite'),str(self.repo),'--port','0','--worktrees-dir',str(self.base/'trees'),'--test-cmd',sys.executable,'-B','check.py']
        if self.changed:args+=['--updated-test-profile']
        self.proc=subprocess.Popen(args,cwd=self.base,env=self.env,stdin=subprocess.DEVNULL,stdout=self.out,stderr=subprocess.STDOUT,
                creationflags=(subprocess.CREATE_NEW_PROCESS_GROUP if os.name=='nt' else 0))
        try:
            limit=time.monotonic()+25
            while time.monotonic()<limit:
                s=log.read_bytes().decode('utf-8','replace');m=re.search(r'Web UI: http://127\.0\.0\.1:([1-9][0-9]*)/',s)
                if m:
                    self.port=int(m[1]);self.url='http://127.0.0.1:%d/mcp'%self.port
                    try:
                        if self.get('/health')[0]==200:return self
                    except OSError:pass
                if self.proc.poll() is not None:raise RuntimeError('room exited before health: '+s[-500:])
                time.sleep(.05)
            raise TimeoutError('no healthy loopback port')
        except BaseException:
            self.__exit__(None,None,None);raise
    def __exit__(self,*exc):
        self.stop_type='already-exited' if self.proc.poll() is not None else 'graceful'
        if self.proc.poll() is None:
            try:
                if os.name=='nt':self.proc.send_signal(signal.CTRL_BREAK_EVENT)
                else:self.proc.terminate()
                self.proc.wait(timeout=3)
            except (OSError,subprocess.TimeoutExpired):
                self.stop_type='terminated-fixture-process';self.proc.kill();self.proc.wait(timeout=5)
        self.out.close()
    def get(self,path,auth=None):
        conn=http.client.HTTPConnection('127.0.0.1',self.port,timeout=5)
        try:
            conn.request('GET',path,headers=({'Authorization':'Bearer '+auth} if auth else {}));r=conn.getresponse();return r.status,r.read()
        finally:conn.close()
    def call(self,tool,params=None,rc=0):
        code,out,err=run(self.exe,'--call',self.url,tool,'-',cwd=self.base,env=self.env,stdin=json.dumps(params or {},ensure_ascii=False).encode(),rc=rc)
        if rc==0:
            val=json.loads(out);require(not val.get('error'),'tool returned an application error instead of success');return val
        return code,out,err

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--binary',type=Path,required=True,help='path in the real clean extracted product archive')
    ap.add_argument('--archive',type=Path,help='original installed archive, if supplied hashed for provenance')
    ap.add_argument('--expected-archive-sha');ap.add_argument('--expected-binary-sha')
    ap.add_argument('--report',type=Path,required=True)
    args=ap.parse_args();exe=args.binary.resolve(strict=True); args.report=args.report.resolve()
    result={'schema':1,'host':host(),'binary_sha256':sha(exe),'format':fmt(exe),'limits':['No live provider or market/quality claim','Native UI/interactive copy matrix requires supplemental QA; native-vs-emulated verdict requires matching host and image evidence.'],'checks':{}}
    if args.expected_binary_sha:require(result['binary_sha256']==args.expected_binary_sha,'binary checksum mismatch')
    if args.archive:
        with_path=args.archive.resolve(strict=True);result['archive_sha256']=sha(with_path)
        if args.expected_archive_sha:require(result['archive_sha256']==args.expected_archive_sha,'archive checksum mismatch')
    elif args.expected_archive_sha:raise ValueError('supply --archive to verify its SHA-256')
    def test(name,fn):
        t=time.monotonic()
        try:
            v=fn();result['checks'][name]={'result':'pass','evidence':v}
        except Exception as e:
            result['checks'][name]={'result':'fail','error':str(e)[:1250]}
        result['checks'][name]['elapsed_s']=round(time.monotonic()-t,3)
        print(name,result['checks'][name]['result'],flush=True)
    env={k:v for k,v in os.environ.items() if not k.upper().startswith(('AI_ROOM_','GIT_'))}
    env.update(GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=os.devnull,GIT_TERMINAL_PROMPT='0',PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1')
    with tempfile.TemporaryDirectory(prefix='blood-qa-') as tmp:
        base=Path(tmp)/'Данные café';base.mkdir();repo=base/'my project';repo.mkdir()
        env['AI_ROOM_DATA_DIR']=str(base/'local data')
        def git(*a,work=repo):return run('git',*a,cwd=work,env=env)[1].strip()
        git('init','-q','-b','main');git('config','user.name','QA Fixture');git('config','user.email','qa@example.invalid');git('config','core.autocrlf','false')
        (repo/'note.txt').write_bytes('задача café\n'.encode());(repo/'value.txt').write_bytes(b'old\n')
        (repo/'check.py').write_text("from pathlib import Path\nassert Path('value.txt').read_bytes().strip()==b'fixed','initial value is not fixed'\nprint('fixture passed')\n",encoding='utf-8')
        git('add','.');git('commit','-qm','initial fixture');base_oid=git('rev-parse','HEAD')
        result['git_version']=git('--version')
        test('native_version',lambda:run(exe,'--version',cwd=base,env=env)[1].strip())
        def inspect():
            o=run(exe,'--inspect',repo,'note.txt',cwd=base,env=env)[1];require('задача café' in o and base_oid in o,'wrong selected file or revision')
            require('stub-analyst-v1' not in o and 'src/budget.txt' not in o,'inspect printed a synthetic model and irrelevant citation');return {'commit':base_oid,'unicode_ok':True}
        test('inspect_exact_blob_no_stub',inspect)
        def eol(label,config,attr,before,after,expect_clean):
            root=base/label;root.mkdir();git('init','-q','-b','main',work=root);git('config','user.name','QA',work=root);git('config','user.email','test@example.invalid',work=root);git('config','core.autocrlf',config,work=root)
            if attr:(root/'.gitattributes').write_bytes(('note.txt '+attr+'\n').encode())
            f=root/'note.txt';f.write_bytes(before);git('add','.',work=root);git('commit','-qm','eol fixture',work=root)
            f.write_bytes(after)
            oracle=git('status','--porcelain','--','note.txt',work=root);require(bool(oracle) != expect_clean,'incorrect oracle setup: '+oracle)
            data=run(exe,'--working-diff',root,cwd=base,env=env)[1];m=re.search(r'staged:\s*0,\s*unstaged:\s*(\d+)',data)
            require(m and int(m[1])==int(not expect_clean),'git='+repr(oracle)+' room='+data[0:650])
            if not expect_clean and b'three' in after:
                require('+three' in data and '-one\n' not in data.replace('\r\n','\n'),'wrong ordinary change hunk')
            return {'git_porcelain':oracle,'unstaged':int(m[1])}
        cases=[
            ('eol_autocrlf_clean','true','',b'one\r\ntwo\r\n',b'one\r\ntwo\r\n',True),
            ('eol_attribute_clean','false','text eol=crlf',b'one\r\ntwo\r\n',b'one\r\ntwo\r\n',True),
            ('eol_attribute_edit','false','text eol=crlf',b'one\r\ntwo\r\n',b'one\r\nthree\r\n',False),
            ('eol_raw_preserved','true','-text',b'one\ntwo\n',b'one\r\ntwo\r\n',False),
            ('eol_binary_preserved','true','-text',b'a\0b\n',b'a\0b\r\n',False)]
        for c in cases:test(c[0],lambda c=c:eol(*c))
        def config():
            doc=json.loads(run(exe,'--mcp-config','--port','39876',env=env)[1])
            require(doc.get('endpoint')=='http://127.0.0.1:39876/mcp','bad endpoint')
            tag='nonsecret-test-marker-'+secrets.token_hex(10)
            r=run(exe,'--mcp-config','--port','39876',env={**env,'AI_ROOM_TOKEN':tag})[1]
            require(tag not in r,'config should not echo even a disposable token');return {'top_level':sorted(doc),'no_credential_echo':True}
        test('config_endpoint_no_secret',config)
        def sample():
            script=exe.parent/'examples'/'walkthrough_csv'/'walkthrough.py';require(script.is_file(),'missing packaged CSV example')
            out=run(sys.executable,script,exe,cwd=base,env=env)[1];require('4/4 Main unchanged' in out and '3/4 PASS:' in out,'packaged CSV replay did not complete')
            return {'checkpoints':4,'real_git_receipt':True,'providers_called':False}
        test('packaged_csv_replay',sample)
        def flow():
            # Independently drive the room (not the shipped walkthrough). Separate DB/worktree.
            c={'card_id':'review-cross-platform'}; proof={};token=secrets.token_hex(24)
            with Room(exe,repo,base,env,token) as srv:
                status,web=srv.get('/'); require(status==200 and len(web)>2000,'web page not served')
                require(srv.get('/api/overview')[0] in (401,403),'anonymous authenticated overview unexpectedly succeeded')
                st=srv.call('room_status');require(st.get('test_cmd_enabled') is True,'configured test not enabled')
                require(srv.get('/api/overview',token)[0]==200,'authenticated overview unavailable')
                msg='тест café';srv.call('room_post',{'author':'qa','body':msg})
                found=srv.call('room_messages',{'limit':8})
                require(msg in json.dumps(found,ensure_ascii=False),'Unicode room post did not round trip')
                srv.call('solve_create',{**c,'mode':'normal','goal':'repair incorrect test fixture value','scope':['value.txt']})
                srv.call('worktree_create',c); work=base/'trees'/c['card_id']
                require(git('branch','--show-current',work=work)=='ai-room/'+c['card_id'],'incorrect isolated branch')
                failed=srv.call('worktree_test',c);require(failed['passed'] is False and failed['commit_oid']==base_oid,'missing initial RED')
                srv.call('solve_submit',{**c,'author':'worker-a','summary':'first fixture attempt'})
                srv.call('solve_review',{**c,'reviewer':'reviewer-b','accept':False})
                (work/'value.txt').write_bytes(b'fixed\n');git('commit','-qam','fix fixture',work=work)
                solved=git('rev-parse','HEAD',work=work);pass1=srv.call('worktree_test',c)
                require(pass1['passed'] and pass1['commit_oid']==solved,'no exact green receipt')
                srv.call('solve_submit',{**c,'author':'worker-a','summary':'actual repair'})
                require(srv.call('solve_review',{**c,'reviewer':'reviewer-b','accept':True})['status']=='accepted','no accepted handoff')
                require(git('rev-parse','HEAD')==base_oid and git('status','--porcelain')=='','main dirty before operator action')
                proof['red_sha']=base_oid;proof['green_sha']=solved;proof['receipt_test_cmd_hash']=pass1['test_cmd_hash'];proof['native_ui_http']=status
            proof['shutdown']=srv.stop_type
            with Room(exe,repo,base,env,token,changed=True) as resume:
                summary=resume.call('solve_handoff_summary',c)
                require(summary.get('test_receipt_matches_cmd') is False,'stale test profile reported as current')
                rc,o,e=resume.call('worktree_merge',{**c,'cleanup':True},rc=None)
                require(rc!=0 and git('rev-parse','HEAD')==base_oid,'stale-profile merge was allowed')
                pass2=resume.call('worktree_test',c);require(pass2['passed'] and pass2['commit_oid']==solved and pass2['test_cmd_hash']!=pass1['test_cmd_hash'],'missing fresh exact receipt')
                resume.call('worktree_merge',{**c,'cleanup':True})
                require((repo/'value.txt').read_bytes().strip()==b'fixed' and git('status','--porcelain')=='','operator merge incorrect')
                proof['merged_head']=git('rev-parse','HEAD');proof['stale_merge_refused']=True;proof['reviewer_was_distinct']=True
            return proof
        test('real_rework_resume_stale_profile_merge',flow)
    result['verdict']='PASS' if all(i['result']=='pass' for i in result['checks'].values()) else 'CHANGES_REQUIRED'
    args.report.write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    return 0 if result['verdict']=='PASS' else 1

if __name__=='__main__':sys.exit(main())
