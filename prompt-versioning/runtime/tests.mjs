import fs from 'node:fs';import os from 'node:os';import path from 'node:path';import {fileURLToPath} from 'node:url';import {spawnSync} from 'node:child_process';import {strict as a} from 'node:assert';import {createHash} from 'node:crypto';
const base=path.dirname(fileURLToPath(import.meta.url)),d=fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(),'m04-smoke-'))),store=path.join(d,'store'),s1=path.join(base,'examples','v1.md'),s2=path.join(base,'examples','v2.md'),out=path.join(d,'old.md'),results=[];
function run(expected,prog,...argv){const r=spawnSync(process.execPath,[path.join(base,prog),...argv],{encoding:'utf8'});a.equal(r.status,expected,r.stderr);return JSON.parse(expected===2?r.stderr:r.stdout)}
const snap=(code,p)=>run(code,'bin/m04-snapshot.mjs','--input',p,'--store',store),restore=(code,ver,pin,to)=>run(code,'restore.mjs',store,'syn-brief',ver,pin,to);
const t=(label,fn)=>{fn();results.push(label)},hash=x=>createHash('sha256').update(x).digest('hex');let v1,v2;
try{
t('save-v1',()=>{v1=snap(0,s1);a.equal(v1.status,'OK');a.equal(v1.hashes.raw_sha256,hash(fs.readFileSync(s1)))});
t('save-v2',()=>{v2=snap(0,s2);a.notEqual(v1.hashes.raw_sha256,v2.hashes.raw_sha256)});
t('save-idempotent',()=>a.equal(snap(0,s1).idempotent,true));
t('refuse-conflicting-version',()=>{let x=path.join(d,'collision.md');fs.writeFileSync(x,fs.readFileSync(s1,'utf8')+'changed');snap(2,x)});
t('restore-v1-exact',()=>{a.equal(restore(0,'1.0.0',v1.hashes.raw_sha256,out).active_version_changed,false);a.deepEqual(fs.readFileSync(out),fs.readFileSync(s1))});
t('refuse-overwrite',()=>{restore(2,'1.0.0',v1.hashes.raw_sha256,out);a.deepEqual(fs.readFileSync(out),fs.readFileSync(s1))});
t('refuse-mismatched-pin',()=>restore(2,'1.0.0',v2.hashes.raw_sha256,path.join(d,'bad.md')));
t('refuse-output-in-store',()=>restore(2,'1.0.0',v1.hashes.raw_sha256,path.join(store,'misplaced.md')));
t('snapshot-preserved',()=>a.equal(snap(0,s2).idempotent,true));
t('refuse-tampered-blob',()=>{fs.appendFileSync(path.join(store,'blobs',v1.hashes.raw_sha256+'.bin'),'x');restore(2,'1.0.0',v1.hashes.raw_sha256,path.join(d,'bad.md'));a.equal(fs.existsSync(path.join(d,'bad.md')),false)});
const score={schema:'m04-eval-score/0.1.0',synthetic:true,model_invoked:false,semantic_label:null,snapshot_label:'baseline',binding_sha256:'a'.repeat(64),fixtures_sha256:'b'.repeat(64),case_results:[{gate:'PASS',score:100,semantic_label:null},{gate:'FAIL',score:null,semantic_label:null}]},sc=path.join(d,'score.json'),rc=path.join(d,'receipt.json');
fs.writeFileSync(sc,JSON.stringify(score));const receipt={schema:'m04-eval-run-receipt/0.1.0',version:'0.1.0',binding_sha256:score.binding_sha256,fixtures_sha256:score.fixtures_sha256,snapshot_label:'baseline',score_sha256:hash(fs.readFileSync(sc)),model_invoked:false,synthetic_fixture_only:true};fs.writeFileSync(rc,JSON.stringify(receipt));const rp=hash(fs.readFileSync(rc));
t('import-reference-synthetic',()=>{let r=run(0,'eval-receipt.mjs',rc,sc,rp);a.equal(r.cases,2);a.equal(r.passed,1);a.equal(r.unscored,1);a.equal(r.semantic_quality,null)});
t('refuse-wrong-receipt',()=>run(2,'eval-receipt.mjs',rc,sc,'f'.repeat(64)));
t('refuse-changed-score',()=>{fs.appendFileSync(sc,' ');run(2,'eval-receipt.mjs',rc,sc,rp)});
console.log(JSON.stringify({passed:results.length,checks:results,platform:process.platform,arch:process.arch,node:process.version,model_calls:0}));
}finally{fs.rmSync(d,{recursive:true,force:true})}
