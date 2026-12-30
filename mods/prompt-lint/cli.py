from pathlib import Path
import argparse, json, hashlib, sqlite3, sys, math, os
from jsonschema import Draft202012Validator
from engine.run import check
ROOT=Path(__file__).resolve().parent
meta=json.loads((ROOT/'mod.yaml').read_text('utf8'))
def schema(name):
    spec=json.loads((ROOT/'contracts'/(name+'.schema.json')).read_text('utf8'))
    Draft202012Validator.check_schema(spec)
    return Draft202012Validator(spec)
def encode(x):
    return json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':'))
def unique(items):
    d={}
    for k,v in items:
        if k in d: raise ValueError('duplicate')
        d[k]=v
    return d
def main():
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['run','resume','rollback','history'])
    p.add_argument('file',nargs='?')
    p.add_argument('--state',required=True,type=Path)
    p.add_argument('--revision',type=int)
    a=p.parse_args()
    if (a.action=='run')!=bool(a.file) or (a.action=='rollback')!=(a.revision is not None):
        p.error('run needs FILE, rollback needs --revision N')
    state=a.state.resolve()
    if state.is_relative_to(ROOT): p.error('keep state outside the module')
    inp=schema('input')
    out=schema('output')
    if a.action!='run' and not state.is_file(): raise ValueError()
    os.umask(0o077)
    state.parent.mkdir(exist_ok=True,parents=True)
    db=sqlite3.connect(state)
    with db:
        db.execute('BEGIN IMMEDIATE')
        db.execute('CREATE TABLE IF NOT EXISTS runs(mod TEXT, revision INTEGER, payload TEXT, PRIMARY KEY(mod,revision))')
        mid=meta['id']
        def read(n):
            row=db.execute('SELECT payload FROM runs WHERE mod=? AND revision=?',(mid,n)).fetchone()
            if not row: raise ValueError()
            data=json.loads(row[0])
            out.validate(data)
            if data['revision']!=n: raise ValueError()
            return data
        head=db.execute('SELECT coalesce(max(revision),0) FROM runs WHERE mod=?',(mid,)).fetchone()[0]
        if a.action=='history':
            print(encode([{'revision':i,'ok':read(i)['ok']} for i in range(1,head+1)]))
            return 0
        if a.action=='resume':
            data=read(head)
        else:
            if a.action=='rollback':
                data=read(a.revision)
                data.update(revision=head+1,restored_from=a.revision)
            else:
                raw=Path(a.file).read_bytes()
                result={}
                errors=[]
                try:
                    obj=json.loads(raw.decode('utf-8-sig'),object_pairs_hook=unique)
                    encode(obj).encode()
                    if not inp.is_valid(obj): errors=['INPUT_SCHEMA']
                    else: result,errors=check(obj)
                except (ValueError,UnicodeError,RecursionError):
                    errors=['INVALID_INPUT']
                data=dict(mod=mid,version=meta['version'],revision=head+1,restored_from=None,
                          input_sha256=hashlib.sha256(raw).hexdigest(),ok=not errors,result=result,errors=errors)
            out.validate(data)
            db.execute('INSERT INTO runs VALUES(?,?,?)',(mid,head+1,encode(data)))
    print(encode(data))
    return 0 if data['ok'] else 1
if __name__=='__main__':
    try: sys.exit(main())
    except Exception as exc:
        print('NO_COMMIT: '+type(exc).__name__,file=sys.stderr)
        sys.exit(2)
