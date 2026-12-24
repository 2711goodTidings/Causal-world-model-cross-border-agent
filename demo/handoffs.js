// Handoffs stay in the browser. Imported traces never replace built-in examples.
const roles={S:'主控',M1:'监测',M2:'取证',M3:'方案',M4:'守门',M5:'审计',env:'仿真执行',human:'转人工',blackboard:'共享黑板'};
const roleName=id=>Object.hasOwn(roles,id)?roles[id]:id;
const ma={index:0,round:1,step:1,external:null};
const traceSource=()=>ma.external||db.handoffs[ma.index];
const traceRows=()=>traceSource().trace.filter(row=>row.round===ma.round);
const pickText=x=>typeof x==='string'?x:JSON.stringify(x);
// Keep stage-local action IDs separate from the final scored action.
const transferTerms=new Map([
 ['port_congestion','目的港拥堵'],['customs_hold','欧盟海关查验'],['no_signal','无明确异常'],
 ['route_changed','起运港改挂'],['observed','已观测'],['detected','已检出'],['insufficient_signal','信号不足'],
 ['dispatch_manager','调度主管'],['customs_manager','关务经理'],['customer_manager','客户经理'],
 ['human_escalation','转人工'],['monitoring','继续观察'],
 ['hold_and_escalate_to_customs_manager','暂停操作并提交关务经理'],
 ['hold_and_request_signal','维持现状并补充核实信号'],
 ['hold_at_EU_PORT_and_escalate','留在入境港并申请人工复核'],
 ['query_then_conditional_rebook','先查替代船期，满足条件后提交改订审批']
]);
const term=value=>transferTerms.get(value)??value;
function describeTransfer(row){
 const c=row.content;
 if(typeof c==='string')return c.slice(0,180);
 if(c.summary)return pickText(c.summary).slice(0,180);
 const rec=c.recommended??c.recommended_action;
 const choice=Array.isArray(c.candidates)?c.candidates.find(a=>a&&(a.id??a.action_id)===rec):null;
 const label=choice?.label??choice?.action;
 const metrics=c.metrics;
 const fields={
  M1:[term(c.event_type),term(c.status),c.confidence!=null?'置信度 '+c.confidence:null],
  M2:[Array.isArray(c.claims)?'整理 '+c.claims.length+' 条判断':null,
      Array.isArray(c.gaps)?c.gaps.length+' 项信息待核实':null,
      c.forbidden_hits?.length?'命中 '+c.forbidden_hits.length+' 项限制':null],
  M3:[rec?'方案建议 '+pickText(rec):null,term(label)??c.lookahead_note],
  M4:[c.auth_level?c.auth_level+' 级':null,term(c.accountable_role),
      c.gate_pass===false?'已拦截':c.gate_pass===true?'通过授权检查':c.reason],
  M5:[metrics?.steps!=null?'记录 '+metrics.steps+' 步动作':null,
      term(metrics?.termination??c.stop_reason),c.memory_write?'已写入交接记录':null]
 };
 const parts=Object.hasOwn(fields,row.from)?fields[row.from].filter(Boolean):[];
 return parts.length?parts.map(pickText).join(' · ').slice(0,180):'查看交接原文';
}

function handoffPage(){
 const options=db.handoffs.map((s,i)=>`<option value="${i}" ${!ma.external&&ma.index===i?'selected':''}>${html(s.label)}</option>`).join('');
 const source=traceSource();
 const rounds=[...new Set(source.trace.map(row=>row.round))];
 const controls=button('导入轨迹','traceImport','btn','plus')+button('导出轨迹','traceExport','btn primary','download');
 return headline('多智能体分工',controls)+`
 <div id="ma-view">
  <input hidden id="ma-file" type="file" accept=".jsonl,.ndjson">
  <div class="ma-bar">
   <select id="ma-case" aria-label="交接案例">${options}${ma.external?`<option selected disabled>${html(source.label)}</option>`:''}</select>
   ${tag(ma.external?'本地导入':'Mock 预计算','grey')}
   <span class="ma-count">主控 S　${rounds.length} 轮 · ${source.trace.length} 条交接</span>
   <div class="ma-rounds">${rounds.length===1?tag('第 '+ma.round+' 轮','grey'):rounds.map(n=>`<button data-round="${n}" aria-pressed="${n===ma.round}">第 ${n} 轮</button>`).join('')}</div>
  </div>
  <div class="ma-columns">
   <section class="box">
    ${heading('角色交接',`<span class="muted">本轮 ${traceRows().length} 条</span>`)}
    <div id="ma-list">${traceRows().map((row,i)=>`
     <button class="ma-row" data-transfer="${i}" aria-pressed="${i===ma.step}">
      <span class="ma-track"><span>${html(/^M[1-5]$|^S$/.test(row.from)?row.from:'↳')}</span></span>
      <span class="ma-result"><b>${html(roleName(row.from))}</b><span>${html(describeTransfer(row))}</span></span>
      <span class="ma-to">${icon('arrow',15)} ${html(roleName(row.to))}</span>
     </button>`).join('')}</div>
   </section>
   <section class="box ma-inspector" aria-live="polite" id="ma-detail"></section>
  </div>
 </div>`;
}

function transferDetail(){
 const rows=traceRows(), row=rows[ma.step];
 const refs=row.evidence_ids||[];
 const c=row.content;
 const facts=[['轮次','第 '+row.round+' 轮'],['交接时间',row.ts],['案例',row.case_id??traceSource().trace.find(r=>r.content.memory_write?.case_id)?.content.memory_write.case_id],['授权级别',c.auth_level],['主责角色',term(c.accountable_role)],['建议动作',c.recommended],['置信度',c.confidence],['终止原因',term(c.metrics?.termination??c.stop_reason)]];
 $('ma-detail').innerHTML=heading('交接详情',`<span class="muted">${ma.step+1} / ${rows.length}</span>`)+`
  <div class="ma-meta">
   <div class="ma-edge">${html(row.from)} ${icon('arrow',18)} ${html(row.to==='blackboard'?'共享黑板':row.to)}</div>
   <p>${html(describeTransfer(row))}</p>
   ${facts.filter(([,v])=>v!=null).map(([k,v])=>kv(k,pickText(v))).join('')}
   <div class="ma-evidence"><span>证据编号</span><div>${refs.map(id=>tag(id,'grey')).join('')||'—'}</div></div>
   <div class="ma-raw">agent_trace <span>JSONL</span></div>
   <pre tabindex="0" aria-label="交接原始记录">${html(JSON.stringify(row,null,2))}</pre>
  </div>`;
}

function bindHandoffs(){
 const view=$('ma-view');
 transferDetail();
 $('ma-case').onchange=e=>{
  ma.index=Number(e.target.value);ma.external=null;ma.round=1;ma.step=1;render();
 };
 view.onclick=e=>{
  const tab=e.target.closest('[data-round]'),step=e.target.closest('[data-transfer]');
  if(tab&&Number(tab.dataset.round)!==ma.round){ma.round=Number(tab.dataset.round);ma.step=0;render();return}
  if(!step)return;
  ma.step=Number(step.dataset.transfer);
  for(const btn of view.querySelectorAll('[data-transfer]'))btn.setAttribute('aria-pressed',String(btn===step));
  transferDetail();
  if(matchMedia('(max-width:960px)').matches)$('ma-detail').scrollIntoView({block:'start'});
 };
 $('ma-file').onchange=e=>importTrace(e.target.files[0]);
}

async function importTrace(file){
 if(!file)return;
 try{
  if(file.size>2*1024*1024)throw Error();
  const trace=(await file.text()).split(/\r?\n/).filter(line=>line.trim()).map(line=>JSON.parse(line));
  if(!trace.length||trace.length>200||trace.some(row=>!row||![1,2].includes(row.round)||
     ![row.from,row.to].every(s=>typeof s==='string'&&s.trim())||
     !row.content||!['object','string'].includes(typeof row.content)||
     !Array.isArray(row.evidence_ids)||row.evidence_ids.some(s=>typeof s!=='string')))throw Error();
  if(new Set(trace.map(r=>r.case_id).filter(Boolean)).size>1||
     new Set(trace.map(r=>r.run_id).filter(Boolean)).size>1)throw Error();
  ma.external={label:file.name,trace};ma.step=0;ma.round=trace[0].round;render();
 }catch{notify('请导入单次运行的交接记录（.trace.jsonl）')}
 finally{if($('ma-file'))$('ma-file').value=''}
}

function exportTrace(){
 const {trace}=traceSource();
 const name=ma.external?'imported':'Mock-'+trace[0].case_id;
 download(name+'.trace.jsonl',trace.map(row=>JSON.stringify(row)).join('\n')+'\n','application/x-ndjson');
}
