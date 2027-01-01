// Restore-to-new-file only. No Git checkout, live deployment, model invocation or key access.
import fs from 'node:fs';
import path from 'node:path';
import {evaluate, findSymlinkComponent} from './lib/snapshot.mjs';
import {isDeepStrictEqual} from 'node:util';
import {createHash} from 'node:crypto';
const sha=b=>createHash('sha256').update(b).digest('hex');
const ok=(v)=>{if(!v) throw Error('refused')};
function read(p,n){ok(!findSymlinkComponent(p));const st=fs.lstatSync(p);ok(st.isFile()&&st.size<=n);return fs.readFileSync(p)}
try{
 const [store0,id,version,pin,out0,...tail]=process.argv.slice(2);
 ok(!tail.length&&out0&&/^[a-zA-Z0-9_][a-zA-Z0-9_-]{0,79}$/.test(id)&&/^[0-9]+\.[0-9]+\.[0-9]+$/.test(version)&&/^[0-9a-f]{64}$/.test(pin));
 const store=path.resolve(store0),out=path.resolve(out0),rel=path.relative(store,out);ok(rel&&(rel==='..'||rel.startsWith('..'+path.sep)||path.isAbsolute(rel)));
 ok(!findSymlinkComponent(path.dirname(out))); const ref=JSON.parse(read(path.join(store,'refs',id,version+'.json'),12000));
 ok(ref.raw_sha256===pin && ref.prompt_id===id&&ref.prompt_version===version && ref.contract_version==='M04-P01-1.2.0' && /^[0-9a-f]{64}$/.test(ref.prompt_sha256));
 const data=read(path.join(store,'blobs',pin+'.bin'),2**20);ok(sha(data)===pin);
 const a=evaluate(data);ok(a.ok&&!a.securityIssues.length&&!a.summary.errors&&a.identity.prompt_id===id&&a.identity.prompt_version===version);
 const expected={contract_version:'M04-P01-1.2.0',prompt_id:id,prompt_version:version,...a.hashes,model:a.identity.model,model_profile:a.identity.model_profile};
 ok(isDeepStrictEqual(expected,ref));
 const tmp=path.join(path.dirname(out),'.m04-export-'+(await import('node:crypto')).randomUUID());
 const fd=fs.openSync(tmp,'wx',0o600);
 try { try{fs.writeFileSync(fd,data);fs.fsyncSync(fd)}finally{fs.closeSync(fd)} fs.linkSync(tmp,out) }finally{fs.unlinkSync(tmp)}
 console.log(JSON.stringify({status:'RESTORED_COPY',raw_sha256:pin,active_version_changed:false}));
}catch{ console.error(JSON.stringify({status:'REFUSED',reason:'invalid_input_or_unavailable_output'}));process.exitCode=2 }
