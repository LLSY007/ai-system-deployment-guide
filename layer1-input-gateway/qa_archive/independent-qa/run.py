"""Usage: python run.py SNAPSHOT NEW_OUTPUT TEST_LIST; TEST_LIST: one unittest id/line."""
import sys, pathlib, subprocess as sp, tempfile, json, os, shutil, hashlib, time, platform
P=pathlib.Path
source=P(sys.argv[1]).resolve(); result=P(sys.argv[2]).resolve(); ids=P(sys.argv[3]).resolve(); here=P(__file__).resolve().parent
result.mkdir(exist_ok=False);work=result/'tmp';work.mkdir(); home=result/'home';home.mkdir()
env={'HOME':str(home),'TMPDIR':str(work),'PATH':os.defpath+':'+str(P(sys.executable).parent),'LANG':'C.UTF-8','LC_ALL':'C.UTF-8','PIP_NO_INDEX':'1','PIP_DISABLE_PIP_VERSION_CHECK':'1','PIP_CONFIG_FILE':os.devnull,'NO_PROXY':'*','PYTHONDONTWRITEBYTECODE':'1','PYTHONNOUSERSITE':'1','PYTHONUTF8':'1'}
src=result/'src'
SKIP={'.git','.hg','__pycache__','.pytest_cache','.venv','build','dist','.mypy_cache','.ruff_cache'}
def skip(p): return any(part in SKIP or part.endswith('.egg-info') for part in p.parts) or p.suffix in {'.pyc','.pyo'}
def collect(root):
    files={}
    for f in sorted(root.rglob('*')):
        rel=f.relative_to(root)
        if skip(rel):continue
        if f.is_symlink():raise ValueError(f'Symlinks not supported: {rel}')
        if f.is_file():files[rel.as_posix()]=hashlib.sha256(f.read_bytes()).hexdigest()
    return files
def write(path,data):path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
def fp(obj):return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(',',':')).encode()).hexdigest()
man=collect(source)
for rel in man:
    dest=src/rel;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source/rel,dest)
assert collect(src)==man
write(result/'snapshot-manifest.json',man)
commands=[]
def run(tag,cmd,cwd,timeout=240,allow_failed=False,local_env=None):
    t=time.perf_counter()
    try:
        p=sp.run([str(i) for i in cmd],cwd=cwd,env=local_env or env,capture_output=True,text=True,timeout=timeout)
        rc=p.returncode;out=p.stdout;err=p.stderr
    except sp.TimeoutExpired as e:
        rc=124;out=e.stdout or b'';err=e.stderr or b'';out=out.decode() if isinstance(out,bytes) else out;err=err.decode() if isinstance(err,bytes) else err
    text=out+'\n'+err
    (result/(tag+'.log')).write_text(text)
    commands.append(dict(tag=tag,command=list(map(str,cmd)),cwd=str(cwd),rc=rc,sec=round(time.perf_counter()-t,3)))
    write(result/'commands.json',commands)
    print(f'{tag} rc={rc}',flush=True)
    if rc and not allow_failed: raise SystemExit(text[-1600:])
    return rc,text
v=result/'venv'; dist=result/'wheels';dist.mkdir()
run('venv',[sys.executable,'-m','venv',v],result)
py=v/'bin/python'
if not py.exists():raise SystemExit('POSIX test harness; different OS unverified')
run('build',[sys.executable,'-m','pip','wheel','--no-index','--no-deps','--no-build-isolation','--no-cache-dir','--wheel-dir',dist,src],result)
wheel,=dist.glob('*.whl')
run('install',[py,'-m','pip','install','--no-index','--no-deps','--no-cache-dir',wheel],work)
_,sitep=run('site',[py,'-c','import site;print(site.getsitepackages()[0])'],work)
# Prevent any unexpected real network use in the Python-under-test process and its Python children.
(P(sitep.strip())/'sitecustomize.py').write_text("import sys\ndef _offline(ev,args):\n if ev in {'socket.connect','socket.bind','socket.getaddrinfo','socket.gethostbyname','socket.sendto'}: raise OSError('Offline QA: network disabled')\nsys.addaudithook(_offline)\n")
run('wheel_cli_version',[v/'bin/fde-gateway','--version'],work)
_,fl=run('installed_distributions',[py,'-m','pip','list','--format=json'],work)
write(result/'identity.json',dict(python=platform.python_version(),release=platform.platform(),source_sha256=fp(man),files=len(man),wheel=wheel.name,wheel_sha256=hashlib.sha256(wheel.read_bytes()).hexdigest(),harness_sha256=hashlib.sha256((here/'accept.py').read_bytes()).hexdigest(),dispatcher_sha256=hashlib.sha256(P(__file__).read_bytes()).hexdigest(),offline_installed=json.loads(fl),test_selection_sha256=hashlib.sha256(ids.read_bytes()).hexdigest()))
env['PATH']=str(v/'bin')+':'+env['PATH']
sel=[i.strip() for i in ids.read_text().splitlines() if i.strip() and not i.startswith('#')]
if sel:
    testenv=dict(env,PYTHONPATH=os.pathsep.join(map(str,[src/'tests',src])))
    run('official_regression',[py,'-m','unittest','-v',*sel],work,allow_failed=True,local_env=testenv)
run('installed_wheel_normal_acceptance',[py,'-I',here/'accept.py',result],work,allow_failed=True)
assert collect(source)==man,'upstream snapshot changed during run'
