'use strict';
const fs = require('node:fs');
const crypto = require('node:crypto');
const { TextDecoder } = require('node:util');
const MAX = 1024 * 1024;
const aliases = new Map([
  ['结论','summary'],['summary','summary'],
  ['证据','evidence'],['evidence','evidence'],
  ['待核与决策','review'],['review','review']
]);
const states = new Map([['已验证','claimed_checked'],['verified','claimed_checked'],['推断','inference'],['inference','inference'],['缺口','gap'],['gap','gap'],['冲突','conflict'],['conflict','conflict'],['决策','decision'],['decision','decision'],['无待核项','declared_clear'],['none','declared_clear']]);
function parse(bytes) {
  if (bytes.length > MAX) throw new Error('TOO_LARGE');
  const text = new TextDecoder('utf-8',{fatal:true}).decode(bytes);
  if (text.includes('\u0000')) throw new Error('NOT_TEXT');
  const MarkdownIt = require('markdown-it');
  const tokens = MarkdownIt('commonmark',{html:true}).parse(text,{});
  const stack=[], sections={}, findings=[], queue=[], counts={};
  let scope=null, prev=0, title=0, firstH2=true, summaryHasContent=false;
  const warn=(rule,line)=>findings.push({rule,line});
  for(let i=0; i<tokens.length; i++){
    const t=tokens[i];
    if(t.nesting===-1){stack.pop();continue;}
    if(t.type==='heading_open' && stack.length===0){
      const depth=Number(t.tag.slice(1)),line=t.map[0]+1;
      const label=tokens[i+1].content.trim().toLowerCase();
      if(depth!==1 && !prev)warn('FIRST_HEADING_NOT_TITLE',line);
      if(prev && depth>prev+1)warn('SKIPPED_HEADING_LEVEL',line);
      if(depth===1){
        title++;scope=null;
        if(title>1)warn('MULTIPLE_TITLES',line);
      }
      if(depth===2){
        scope=aliases.get(label)||null;
        if(firstH2 && scope!=='summary')warn('SUMMARY_NOT_FIRST_H2',line);
        firstH2=false;
        if(scope){
          if(sections[scope])warn('DUPLICATE_SECTION',line);
          else sections[scope]=line;
        }
      }
      prev=depth;
    }
    if(t.type==='inline' && stack.at(-1)==='paragraph_open'){
      const line=t.map[0]+1;
      const direct=stack.length===1;
      const list=stack.length===3 && stack[0]==='bullet_list_open' && stack[1]==='list_item_open';
      if(scope==='summary' && (direct||list) && t.children.some(c=>c.type==='text' && c.content.trim()))summaryHasContent=true;
      if((scope==='evidence'||scope==='review') && list){
        // Only literal single-line status items count; quoted/code/HTML headings or statuses are not evidence.
        const raw=t.content.trim();
        const m=/^(?:(?:✅|⚠️?|❌|📌)\s*)?(已验证|推断|缺口|冲突|决策|无待核项|verified|inference|gap|conflict|decision|none)\s*[:：]\s*(.+)$/iu.exec(raw);
        if(!m){warn('UNRECOGNIZED_STATUS_ITEM',line);continue;}
        const kind=states.get(m[1].toLowerCase());
        let inLink=0,linkLabel='';const plain=[],linkIds=[];
        for(const c of t.children){
          if(c.type==='link_open'){inLink++;linkLabel='';}
          else if(c.type==='link_close'){inLink--;if(/^S[1-9]\d{0,5}$/.test(linkLabel))linkIds.push('['+linkLabel+']');}
          else if(c.type==='text' && inLink)linkLabel+=c.content;
          else if(c.type==='text' && !inLink)plain.push(c.content);
        }
        const ids=[...new Set([...plain.flatMap(s=>s.match(/\[S[1-9]\d{0,5}\]/g)||[]),...linkIds])];
        const allowed=scope==='evidence'?['claimed_checked','inference']:['gap','conflict','decision','declared_clear'];
        if(!allowed.includes(kind)){warn('STATUS_OUT_OF_SECTION',line);continue;}
        counts[kind]=(counts[kind]||0)+1;
        if(kind==='claimed_checked'&&ids.length===0)warn('MISSING_SOURCE_ANCHOR',line);
        if(kind!=='declared_clear')queue.push({state:kind,line,source_ids:ids});
      }
    }
    if(t.nesting===1)stack.push(t.type);
  }
  if(!title)warn('MISSING_TITLE',null);
  for(const k of ['summary','evidence','review'])if(!sections[k])warn('MISSING_'+k.toUpperCase(),null);
  if(sections.summary&&!summaryHasContent)warn('EMPTY_SUMMARY',sections.summary);
  if(sections.evidence&&!(counts.claimed_checked||counts.inference))warn('EMPTY_EVIDENCE',sections.evidence);
  if(sections.review&&!['gap','conflict','decision','declared_clear'].some(k=>counts[k]))warn('EMPTY_REVIEW',sections.review);
  if(counts.declared_clear && ['gap','conflict','decision'].some(k=>counts[k]))warn('CLEAR_CONTRADICTS_OPEN_ITEM',sections.review);
  const order=['conflict','gap','decision','inference','claimed_checked'];
  queue.sort((a,b)=>order.indexOf(a.state)-order.indexOf(b.state)||a.line-b.line);
  const status=findings.length?'FIX_STRUCTURE':queue.some(o=>['gap','conflict','decision'].includes(o.state))?'HUMAN_REVIEW':'READY_FOR_READER';
  return {contract:'armada.review-queue/1',status,sha256:crypto.createHash('sha256').update(bytes).digest('hex'),sections,queue,findings,semantics_verified:false,release_authorized:false};
}
function read(path){
  if(!path || path.startsWith('-'))throw new Error('BAD_INPUT');
  const st=fs.statSync(path);
  if(!st.isFile())throw new Error('NOT_REGULAR_FILE');
  if(st.size>MAX)throw new Error('TOO_LARGE');
  const fd=fs.openSync(path,'r');
  try{const buf=Buffer.alloc(MAX+1);let n=0;
    while(n<buf.length){const k=fs.readSync(fd,buf,n,buf.length-n,null);if(!k)break;n+=k;}
    return buf.subarray(0,n);
  } finally{fs.closeSync(fd);}
}
if(require.main===module){
  try{
    const args=process.argv.slice(2);
    if(args.length!==1)throw new Error('EXPECTED_ONE_FILE');
    const report=parse(read(args[0]));
    process.stdout.write(JSON.stringify(report,null,2)+'\n');
    process.exitCode=report.status==='READY_FOR_READER'?0:1;
  }catch(e){
    const known=['EXPECTED_ONE_FILE','BAD_INPUT','NOT_REGULAR_FILE','TOO_LARGE','NOT_TEXT'];
    const code=e.code==='MODULE_NOT_FOUND'?'MISSING_DEPENDENCY':e.code==='ERR_ENCODING_INVALID_ENCODED_DATA'?'INVALID_UTF8':known.includes(e.message)?e.message:'READ_OR_RUNTIME_ERROR';
    process.stderr.write(JSON.stringify({error:code})+'\n');process.exitCode=2;
  }
}
module.exports={parse};
