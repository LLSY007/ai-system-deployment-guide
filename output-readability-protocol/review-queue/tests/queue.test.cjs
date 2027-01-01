'use strict';
const test=require('node:test'),a=require('node:assert/strict'),fs=require('node:fs'),os=require('node:os'),p=require('node:path'),cp=require('node:child_process');
const crypto=require('node:crypto');
const cli=p.resolve(__dirname,'../review.cjs'), ex=p.resolve(__dirname,'../examples');
const ready=fs.readFileSync(p.join(ex,'ready.md'),'utf8'), review=fs.readFileSync(p.join(ex,'review.md'),'utf8');
// Raw repository fixtures are used in tests 01/02. Only normalize a fixture copy before synthesizing line endings.
const canonicalLF=s=>s.replace(/\r\n/g,'\n');
const toEOL=(s,eol)=>canonicalLF(s).replaceAll('\n',eol);
const run=(args)=>cp.spawnSync(process.execPath,[cli,...args],{encoding:'utf8',windowsHide:true});
function sample(input,fn){const dir=fs.mkdtempSync(p.join(os.tmpdir(),'review-queue-'));try{const path=p.join(dir,'资料 example.md');fs.writeFileSync(path,input);const before=fs.readFileSync(path),out=run([path]);a.deepEqual(fs.readFileSync(path),before);fn(out,before);}finally{fs.rmSync(dir,{recursive:true,force:true});}}
const check=(txt,code,fn)=>sample(txt,(o,b)=>{a.equal(o.status,code,o.stderr);a.equal(o.stderr,'');const j=JSON.parse(o.stdout);a.equal(j.sha256,crypto.createHash('sha256').update(b).digest('hex'));a.equal(j.release_authorized,false);a.equal(j.semantics_verified,false);fn(j);});
const rules=j=>j.findings.map(f=>f.rule);
test('01 ready synthetic document',()=>check(ready,0,j=>{a.equal(j.status,'READY_FOR_READER');a.deepEqual(j.queue,[{state:'claimed_checked',line:7,source_ids:['[S1]']}]);}));
test('02 an accurate gap is editorial work, not syntax error',()=>check(review,1,j=>{a.equal(j.status,'HUMAN_REVIEW');a.deepEqual(j.findings,[]);a.deepEqual(j.queue.map(x=>x.state),['conflict','gap','decision','inference']);a.deepEqual(j.queue.map(x=>x.line),[11,10,12,7]);}));
test('03 broken headings and contradictory declarations',()=>check(fs.readFileSync(p.join(ex,'broken.md')),1,j=>{for(const x of ['SKIPPED_HEADING_LEVEL','MISSING_SUMMARY','MISSING_SOURCE_ANCHOR','CLEAR_CONTRADICTS_OPEN_ITEM'])a.ok(rules(j).includes(x),x);}));
test('04 BOM, CRLF and non-ASCII path',()=>check('\uFEFF'+toEOL(ready,'\r\n'),0,j=>a.equal(j.queue[0].line,7)));
test('05 fenced sample not real structure',()=>check('~~~markdown\n'+ready+'\n~~~\n',1,j=>{a.ok(rules(j).includes('MISSING_EVIDENCE'));a.equal(j.queue.length,0);}));
test('06 quoted sample not real structure',()=>check(ready.split('\n').map(s=>'> '+s).join('\n'),1,j=>a.equal(j.queue.length,0)));
test('07 inline code does not back claimed evidence',()=>check(ready.replace('[S1]',String.fromCharCode(96)+'[S1]'+String.fromCharCode(96)),1,j=>a.ok(rules(j).includes('MISSING_SOURCE_ANCHOR'))));
test('08 setext title and English labels',()=>check('Brief\n=====\n## Summary\nRead the sample.\n## Evidence\n- Verified: card [S2](https://example.org).\n## Review\n- None: nothing pending.\n',0,j=>a.deepEqual(j.queue[0].source_ids,['[S2]'])));
test('09 unlabelled item rejected',()=>check(ready.replace('已验证：',''),1,j=>a.ok(rules(j).includes('UNRECOGNIZED_STATUS_ITEM'))));
test('10 misplaced decision',()=>check(ready.replace('已验证：','决策：'),1,j=>a.ok(rules(j).includes('STATUS_OUT_OF_SECTION'))));
test('11 duplicate summary',()=>check(ready+'\n## 结论\n备选\n',1,j=>a.ok(rules(j).includes('DUPLICATE_SECTION'))));
test('12 nested list cannot manufacture review',()=>check(ready.replace('- 无待核项：','- outer\n  - 无待核项：'),1,j=>a.ok(rules(j).includes('EMPTY_REVIEW'))));
test('13 omitted summary body',()=>check(ready.replace('先检查来源卡 S1，再决定是否入库。',''),1,j=>a.ok(rules(j).includes('EMPTY_SUMMARY'))));
test('14 deterministic repeat without input echo',()=>{const path=p.join(ex,'ready.md'),o=run([path]);a.equal(o.stdout,run([path]).stdout);a.ok(!o.stdout.includes('演示中有'));a.ok(!o.stdout.includes(path));});
test('15 empty file needs structure',()=>check('',1,j=>a.ok(rules(j).includes('MISSING_TITLE'))));
test('16 invalid UTF8 errors, no content',()=>sample(Buffer.from([255,0]),o=>{a.equal(o.status,2);a.equal(o.stdout,'');a.deepEqual(JSON.parse(o.stderr),{error:'INVALID_UTF8'});}));
test('17 input above 1 MiB refused',()=>sample(Buffer.alloc(1024*1024+1),o=>{a.equal(o.status,2);a.equal(JSON.parse(o.stderr).error,'TOO_LARGE');}));
test('18 directory and missing arg both exit 2',()=>{for(const args of [[ex],[]]){const o=run(args);a.equal(o.status,2);a.equal(o.stdout,'');}});
test('19 contiguous HTML block is not live Markdown (LF and CRLF)',()=>{for(const eol of ['\n','\r\n']){const html='<div>\n'+canonicalLF(ready).replaceAll('\n\n','\n')+'</div>\n';check(toEOL(html,eol),1,j=>{a.equal(j.queue.length,0);a.ok(rules(j).includes('MISSING_TITLE'));});}});
test('20 unknown anchor zero ignored',()=>check(ready.replace('[S1]','[S0]'),1,j=>a.ok(rules(j).includes('MISSING_SOURCE_ANCHOR'))));
test('21 only summary first H2 is accepted',()=>check(ready.replace('## 结论','## Notes\nDraft.\n\n## 结论'),1,j=>a.ok(rules(j).includes('SUMMARY_NOT_FIRST_H2'))));
test('22 linked definitions carry source ID without lookup',()=>check(ready+'\n[S1]: https://example.org/dummy\n',0,j=>a.deepEqual(j.queue[0].source_ids,['[S1]'])));
const host=(...args)=>cp.spawnSync(process.execPath,[p.resolve(__dirname,'../host.cjs'),...args],{encoding:'utf8',windowsHide:true});
test('23 host default local card does not reproduce source text',()=>{const o=host(p.join(ex,'review.md'));a.equal(o.status,1);a.ok(o.stdout.includes('L11 冲突'));a.ok(!o.stdout.includes('示例计划'));});
test('24 optional local preview uses verified same-byte source',()=>{const o=host('--local-preview',p.join(ex,'review.md'));a.equal(o.status,1);a.ok(o.stdout.includes('示例计划 A 与 B 日期不同'));a.ok(o.stdout.indexOf('L11')<o.stdout.indexOf('L10'));});
test('25 host wrong arguments fail closed',()=>{const o=host('--local-preview');a.equal(o.status,2);a.equal(o.stdout,'');});
test('26 actual CRLF and LF documents have the same semantic line numbers but different byte digests',()=>{
  const crlf=toEOL(ready,'\r\n'),lf=toEOL(ready,'\n');
  a.equal(crlf.replaceAll('\r\n',''),lf.replaceAll('\n',''));
  let x,y;
  check(lf,0,j=>{x=j;});
  check(crlf,0,j=>{y=j;});
  a.notEqual(x.sha256,y.sha256);
  a.deepEqual(x.sections,y.sections);
  a.deepEqual(x.queue,y.queue);
  a.equal(y.queue[0].line,7);
});
test('27 CRCRLF is two line breaks, never silently collapsed to CRLF',()=>{
  const malformed=toEOL(ready,'\r\r\n');
  check(malformed,0,j=>{a.equal(j.queue[0].line,13);a.equal(j.sections.summary,5);});
});
test('28 Markdown after HTML and blank separator is real in both LF and CRLF',()=>{
  for(const eol of ['\n','\r\n'])check(toEOL('<div>\nHTML only\n</div>\n\n'+canonicalLF(ready),eol),0,j=>{
    a.equal(j.queue[0].line,11);
    a.equal(j.status,'READY_FOR_READER');
  });
});
test('29 a blank line terminates a CommonMark type 6 HTML block, including inside div with CRLF',()=>{
  for(const eol of ['\n','\r\n'])check(toEOL('<div>\n'+canonicalLF(ready)+'</div>\n',eol),1,j=>{
    a.ok(rules(j).includes('MISSING_TITLE'));
    a.equal(j.queue.length,1);
    a.equal(j.queue[0].line,8);
  });
});
test('30 local host respects actual CRCRLF source line mapping',()=>{
  const malformed=toEOL(ready,'\r\r\n');
  const dir=fs.mkdtempSync(p.join(os.tmpdir(),'review-queue-host-'));
  try{
    const file=p.join(dir,'资料 example.md');fs.writeFileSync(file,malformed);
    const out=host('--local-preview',file);
    a.equal(out.status,0,out.stderr);
    a.ok(out.stdout.includes('L13 作者声称已验证 [S1]'),out.stdout);
    a.ok(out.stdout.includes('演示中有一张来源卡'),out.stdout);
  }finally{fs.rmSync(dir,{recursive:true,force:true});}
});
