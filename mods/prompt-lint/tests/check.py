from pathlib import Path
import sys,subprocess,tempfile,json
root=Path(__file__).resolve().parents[1]
def test():
    with tempfile.TemporaryDirectory() as d:
        db=Path(d)/'task.sqlite'
        events=[]
        def run(expected,*args):
            p=subprocess.run([sys.executable,'-B',str(root/'cli.py'),*args,'--state',str(db)],cwd=d,text=True,capture_output=True)
            if p.returncode!=expected:raise RuntimeError([args,p.stdout,p.stderr])
            rec=json.loads(p.stdout) if p.stdout else None
            events.append(dict(args=list(args),expected_exit=expected,exit=p.returncode,actual=rec,error=p.stderr.strip()))
            return rec
        a=run(0,'run',str(root/'examples/pass.json'))
        b=run(1,'run',str(root/'examples/fail.json'))
        assert a['ok'] and not b['ok'] and b['errors']
        assert run(1,'resume')==b
        run(2,'rollback','--revision','999')
        assert run(1,'resume')==b
        c=run(0,'rollback','--revision','1')
        assert c['revision']==3 and c['result']==a['result'] and c['restored_from']==1
        assert run(0,'resume')==c
        assert run(0,'history')==[dict(revision=i+1,ok=v) for i,v in enumerate([True,False,True])]
        print(json.dumps(events,ensure_ascii=False,indent=2).replace(str(root),'$MOD'))
if __name__=='__main__':test()
