import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
const dir=path.dirname(fileURLToPath(import.meta.url));
const text=fs.readFileSync(path.join(dir,'VENDOR.sha256'),'utf8');
let n=0;
for(const line of text.trimEnd().split('\n')){
  const m=/^([a-f0-9]{64})  (vendor\/yaml\/[^\r\n]+)$/.exec(line);
  if(!m || m[2].split('/').some(p=>p==='..'))throw Error('manifest format');
  const b=fs.readFileSync(path.join(dir,...m[2].split('/')));
  if(createHash('sha256').update(b).digest('hex')!==m[1])throw Error('vendor digest mismatch');
  n++;
}
console.log(JSON.stringify({vendor_files_verified:n}));
