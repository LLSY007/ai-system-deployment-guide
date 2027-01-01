// Metadata-only adapter for the separately licensed, pre-existing deterministic scorer.
import fs from 'node:fs';import {createHash} from 'node:crypto';
import {findSymlinkComponent} from './lib/snapshot.mjs';
import path from 'node:path';
const ok=x=>{if(!x)throw Error()};const sha=b=>createHash('sha256').update(b).digest('hex');
function read(p){p=path.resolve(p);ok(!findSymlinkComponent(p));const s=fs.lstatSync(p);ok(s.isFile()&&s.size<2**21);return fs.readFileSync(p)}
try{
 const [receipt,score,pin,...other]=process.argv.slice(2);ok(!other.length&&/^[0-9a-f]{64}$/.test(pin));
 const rbytes=read(receipt);ok(sha(rbytes)===pin);const r=JSON.parse(rbytes),sbytes=read(score);ok(r.score_sha256===sha(sbytes));
 const s=JSON.parse(sbytes);ok(r.schema==='m04-eval-run-receipt/0.1.0' && r.version==='0.1.0'&&r.model_invoked===false&&r.synthetic_fixture_only===true&&['baseline','candidate'].includes(r.snapshot_label));
 ok(s.schema==='m04-eval-score/0.1.0'&&s.synthetic===true&&s.model_invoked===false&&s.semantic_label===null&&s.snapshot_label===r.snapshot_label&&/^[a-f0-9]{64}$/.test(r.binding_sha256)&&/^[a-f0-9]{64}$/.test(r.fixtures_sha256));
 ok(r.binding_sha256===s.binding_sha256&&r.fixtures_sha256===s.fixtures_sha256&&Array.isArray(s.case_results)&&s.case_results.length>0);
 const rows=s.case_results;ok(rows.every(x=>['PASS','FAIL'].includes(x.gate)&&x.semantic_label===null));
 console.log(JSON.stringify({status:'IMPORTED_REFERENCE',snapshot:r.snapshot_label,cases:rows.length,passed:rows.filter(x=>x.gate==='PASS').length,unscored:rows.filter(x=>x.score===null).length,semantic_quality:null,model_invoked:false,release_authorized:false}));
}catch{console.error(JSON.stringify({status:'REFUSED',reason:'invalid_reference'}));process.exitCode=2}
