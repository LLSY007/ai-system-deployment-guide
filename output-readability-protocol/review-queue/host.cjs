'use strict';
// Local host adapter. Never pass document contents to the process as command text.
const {spawnSync}=require('node:child_process'),p=require('node:path'),fs=require('node:fs'),crypto=require('node:crypto');
const states={conflict:'冲突',gap:'缺口',decision:'决策',inference:'作者推断',claimed_checked:'作者声称已验证'};
function main(args){
  const preview=args.length===2&&args[0]==='--local-preview';
  if((!preview&&args.length!==1)||!args.at(-1)||args.at(-1).startsWith('-'))throw new Error();
  const path=args.at(-1);
  const r=spawnSync(process.execPath,[p.join(__dirname,'review.cjs'),path],{encoding:'utf8',windowsHide:true,maxBuffer:32*1024*1024});
  if(![0,1].includes(r.status))throw new Error();
  const v=JSON.parse(r.stdout);
  if(v.contract!=='armada.review-queue/1'||v.release_authorized!==false||v.semantics_verified!==false)throw new Error();
  let lines=[];
  if(preview){
    if(fs.statSync(path).size>1024*1024)throw new Error();
    const bytes=fs.readFileSync(path);
    if(crypto.createHash('sha256').update(bytes).digest('hex')!==v.sha256)throw new Error();
    lines=bytes.toString('utf8').replace(/^\uFEFF/,'').split(/\r\n?|\n/);
  }
  const statuses={READY_FOR_READER:'结构就绪，交给人读；不表示验收通过。',HUMAN_REVIEW:'先处理未决项，再决定是否交付。',FIX_STRUCTURE:'模板有缺项；不要为了过检查而编造来源。'};
  const out=[statuses[v.status],'结论区：'+(v.sections.summary?'L'+v.sections.summary:'未定位')+'；结构提醒 '+v.findings.length+' 项，阅读定位 '+v.queue.length+' 项。'];
  for(const x of v.findings.slice(0,8))out.push('规则 '+x.rule+(x.line?' @L'+x.line:' @全文'));
  for(const q of v.queue.slice(0,8)){
    let excerpt='';
    if(preview){ // Preview is local, opt-in. Neutralise invisible control characters before terminal display.
      excerpt=' ｜ '+[...(lines[q.line-1]||'').replace(/[\u0000-\u001f\u007f-\u009f\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]/g,' ')].slice(0,100).join('');
    }
    out.push('L'+q.line+' '+states[q.state]+(q.source_ids.length?' '+q.source_ids.join(', '):'')+excerpt);
  }
  if(v.findings.length>8||v.queue.length>8)out.push('此处仅显示各类前八项，完整列表见 review.cjs JSON。');
  return {code:r.status,text:out.join('\n')+'\n'};
}
if(require.main===module){try{const o=main(process.argv.slice(2));process.stdout.write(o.text);process.exitCode=o.code;}catch{process.stderr.write('无法生成本地复核卡；请检查参数、依赖、文件或是否在读取时修改。\n');process.exitCode=2;}}
