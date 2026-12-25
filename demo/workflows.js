function facts(o){
 return `<section class="box detail">${heading(o.id,badge(o))}
 <div class="facts">${field('起运地',o.origin)}${field('目的地',o.dest)}${field('运输方式',o.mode)}${field('货物',o.cargo)}${field('总重',o.weight.toLocaleString()+' kg')}</div></section>`;
}
function orderDetail(o){
 const nodes=[o.origin+'发运',o.mode+'干线',o.node,'目的地派送','签收'];
 const stage=o.status==='已签收'?4:2;
 return headline('运单详情',button('返回列表','go:orders')+button('咨询助手','ask:'+o.id,'btn primary','chat'))+facts(o)+
 `<section class="box detail">${heading('运输节点',tag(o.status))}<div class="flow">${nodes.map((n,i)=>`<div class="point ${i<stage?'done':i===stage?'here':''} ${o.case&&i===stage?'hot':''}"><i></i>${html(n)}</div>`).join('')}</div></section>
 <section class="box pad">${kv('当前节点',o.node)}${kv(o.status==='已签收'?'签收日期':'计划送达',o.eta)}${kv('预计延误',delay(o)+' 天')}${o.case?kv('关联工单',o.case)+`<div class="foot">${button('进入工单','case:'+o.id,'btn primary')}</div>`:''}</section>`;
}
function createCase(){
 showDialog('新建港口拥堵工单',`<form id="newcase" class="stack">
 <label>参考运单<select class="field wide" name="base">${db.orders.filter(o=>o.case).map(o=>`<option value="${o.id}">${o.origin} → ${o.dest} · ${o.node}</option>`).join('')}</select></label>
 <label>预计延误（天）<input class="field wide" name="days" type="number" min="3" max="10" required value="3"></label>
 <label>货物总重（kg）<input class="field wide" type="number" name="weight" min="1" max="99999" required value="1200"></label>
 <label>港口通知<textarea class="field" name="note" maxlength="300" required>目的港拥堵，客户交付期限临近。</textarea></label>
 <div class="row">${tag('海运')+tag('交付期限临近','warn')+tag('模拟录入','grey')}</div>
 <div class="links">${button('取消','close')}<button class="btn primary" type="submit">创建并分析</button></div></form>`);
 $('newcase').onsubmit=e=>{
  e.preventDefault();
  const f=new FormData(e.target);
  const base=find(f.get('base'));
  const id=String(work.extra.length+4).padStart(3,'0');
  const o={...base,id:'HX-SIM-'+id,case:'CASE-PC-'+id,delay:Number(f.get('days')),obs:'OBS-'+id,weight:Number(f.get('weight')),note:f.get('note').trim(),time:'手动录入'};
  delete o.tree;
  work.extra.unshift(o);save();go('cases/'+o.id);
 };
}
function actionName(code){return labels[code]||code}
function recordRows(o){
 return snapshot(o).records.map(r=>{
  const row=JSON.parse(JSON.stringify(r));
  row.case_id=o.case;row.run_id='SIM-'+o.case;
  for(const k of ['state_before','state_after','observation'])row[k].case_id=o.case;
  row.evidence_ids=row.evidence_ids.map(ref=>ref==='OBS-001'?(o.obs||ref):ref);
  return row;
 });
}
function currentRow(o){
 return `<div class="row">${route(o)}${badge(o)}</div>`;
}
function chooser(o){
 return `<select id="choice" aria-label="选择工单">${orders().filter(t=>t.case).map(t=>`<option value="${t.id}" ${t===o?'selected':''}>${t.case} · ${html(t.node)}</option>`).join('')}</select>`;
}
function gateLabel(v){
 return v==='pass'?tag('通过','ok'):v==='fail'?tag('未通过','err'):tag('待补充','grey');
}
function planName(v){
 return {manual_review:'提交人工复核',request_info:'补齐资料后复核',replan:'排除方案，重新规划'}[v];
}
function riskText(d){
 if(d.slack_days==null)return '待补充';
 return d.slack_days<0?'预计晚 '+(-d.slack_days)+' 天':d.slack_days===0?'当日交付 · 观察':'提前 '+d.slack_days+' 天';
}
function checksPanel(o){
 const s=snapshot(o).state,d=s.delivery;
 const row=(id,label)=>'<div class="kv"><span>'+label+'</span>'+gateLabel(s.checks[id])+'</div>';
 const review=s.review_after_hours?'24 小时内或收到新观测时复评。':'';
 return '<section class="box">'+heading('改港条件核对',link('查看对照','go:simulation/'+o.id))+
 '<div class="checklist">'+row('RULE-005','替代港资质与申报时限')+row('RULE-006','危包证与运输方式')+row('RULE-011','船东重新审批')+
 kv('合同交期 · '+d.basis,db.contract.delivery_date)+kv('预计送达',d.estimated||'待核对')+kv('交付风险',riskText(d))+
 '<div class="plan-note">'+review+planName(s.plan)+'。调度审核仅确认业务方案，订舱仍待船东确认。</div><div style="margin-top:12px">'+link('查看交期计算','slack')+'</div></div></section>';
}
function matrixPanel(){
 return '<section class="box">'+heading('改港条件推演',tag('模拟对照','grey'))+
 table(['资料情景','资质与时限','危包证','船东审批','处理建议',''],db.matrix.map((r,i)=>'<tr><td>'+html(r.scenario)+'</td><td>'+gateLabel(r['RULE-005'])+'</td><td>'+gateLabel(r['RULE-006'])+'</td><td>'+gateLabel(r['RULE-011'])+'</td><td>'+planName(r.plan)+'</td><td>'+button('查看依据','inspectplan:'+i,'text')+'</td></tr>').join(''))+
 '</section>';
}
function timingPanel(){
 if(imported||!db.timing)return '';
 const m=db.timing.median,ms=x=>x.toFixed(3)+' ms';
 return '<section class="box">'+heading('本机运行耗时',tag('固定 Mock · '+db.timing.runs+' 次中位数','grey'))+
 '<div class="facts">'+field('本地规则筛选',ms(m.lookup_ms))+field('两步前瞻',ms(m.preview_ms))+field('输入至初稿',ms(m.to_draft_ms))+field('含模拟执行',ms(m.total_ms))+field('转人工请求',m.human_requests+' 次')+'</div></section>';
}
function analysisPanel(o){
 const s=snapshot(o).state;
 const todos=[
 ['海外代理','替代港资质、运力与申报截止时间',s.alternative_route_status==='checking'?'已发起查询':'待确认'],
 ['关务','危包证编号、有效期与运输方式',s.doc_consistency_ok===null?'待核对':s.doc_consistency_ok?'一致':'不一致'],
 ['船公司','改订舱后的危险品审批回执',s.dg_booking_approval_valid===true?'已取得':'待确认'],
 ['运营','港口公告及延误通知',({missing:'待收集',partial:'待补充',complete:'已齐全'})[s.evidence_pack_status]]
 ];
 const note=auditState(o)==='已审核'?'已完成内部审核，仍须取得船东新批复。':status(o)==='待审批'?'调度主管决策，客户经理接收抄送。':s.delay_days>=db.threshold?'已达到升级阈值，必须转交调度主管。':pathOf(o).length?'跟进反馈，提交调度主管复核。':'先查替代港口，再根据资质和船期决定是否提请改港。';
 return '<section class="box support">'+heading('待核资料',link('查询规则','go:knowledge/'+o.id))+
 table(['对接方','核对事项','进度'],todos.map(([role,what,progress])=>'<tr><td>'+role+'</td><td>'+what+'</td><td>'+progress+'</td></tr>').join(''))+
 '<details class="basis"><summary>查看 Agent 决策依据</summary><div>'+kv('现场信息',o.node+'拥堵，预计延误 '+s.delay_days+' 天')+kv('交期评估',riskText(s.delivery))+kv('核对规则','RULE-005 / 006 / 011 / 016')+
 kv('处置意见',note)+kv('复核结果','运力与清关时段仍待确认，暂不改订舱')+link('查看来源与图谱','go:knowledge/'+o.id)+'</div></details></section>';
}
function ticket(o){
 const branch=snapshot(o);
 const codes=branch.next;
 const done=status(o)==='已审核';
 const next=codes.includes('A1')&&!pathOf(o).length?'A1':'A3';
 const options=codes.map(code=>{
  const result=snapshot(o,[...pathOf(o),code]).state;
  const desc={A1:'等待运力反馈，保留原路线',A2:result.delay_days>=db.threshold?'达到升级阈值，需人工介入':'保留原路线，24 小时内或收到新观测时复评',A3:'提交调度主管，抄送客户经理'}[code];
  return `<label class="action"><input type="radio" name="action" value="${code}" ${code===next?'checked':''}>
  <div class="grow"><div class="links"><b>${actionName(code)}</b>${code===next&&codes.length>1?'<span class="recommended">建议</span>':''}</div><small>${desc}</small></div>
  <span class="${code==='A2'?'red':'muted'}">延误 ${result.delay_days} 天</span></label>`;
 }).join('');
 return headline(o.node+'拥堵',chooser(o)+(window.reviewUI?.caseLink(o)||'')+button('新建工单','create','btn','plus'))+facts(o)+
 `<div class="two"><div class="stack">
 <div class="noticebar">${icon('clock',18)}<div><b>到港推迟 ${delay(o)} 天</b>　${html(o.note||'港口拥堵，客户交付期限临近。')}${delay(o)>=db.threshold?'已达到人工升级阈值。':''}</div></div>
 <section class="box">${heading('下一步操作',link('比较处置方案','go:simulation/'+o.id))}
 ${options||blank(done?'内部方案已审核，仍需船东确认':'等待调度主管审批')}
 <div class="foot">${button('咨询助手','ask:'+o.id,'btn','chat')}${codes.length?button('确认操作','choose','btn primary'):done?button('查看记录','go:history/'+o.id,'btn primary'):button('查看审批','go:approval','btn primary')}</div></section>
 ${analysisPanel(o)}</div><div class="stack">${checksPanel(o)}<section class="box">${heading('处置记录',link('完整轨迹','go:history/'+o.id))}<div class="pad" style="padding-top:0">${logList(o)}</div></section>
 </div></div>`;
}
function logList(o){
 return work.logs.filter(l=>l.id===o.id).map(l=>`<div class="entry"><div class="bar"><b>${html(l.title)}</b><small>${html(l.time)}</small></div><p>${html(l.note)}</p></div>`).join('')+`<div class="entry"><div class="bar"><b>接收港口通知</b><small>${o.time}</small></div><p>${html(o.node)} · 预计延误 ${o.delay} 天</p></div>`;
}
function commit(code){
 const o=current();
 const row=work.actions[o.id]||{path:[]};
 const priorDelay=delay(o);
 if(['pass','return'].includes(code)){
  if(status(o)!=='待审批')return;
  row.review=code==='pass'?'已审核':'已退回';
  if(code==='return'){row.previous=recordRows(o);row.path=row.path.slice(0,-1);}
 }else{
  if(!snapshot(o).next.includes(code)||status(o)==='已审核')return;
  row.path.push(code);delete row.review;
 }
 work.actions[o.id]=row;
 const title=code==='pass'?'主管内部审核通过':code==='return'?'主管退回':labels[code];
 const note=$('comment').value.trim();
 work.logs.unshift({id:o.id,title,time:new Date().toLocaleString('zh-CN',{hour12:false}),note:note||'已记录',code,days:code==='return'?priorDelay:delay(o)});
 save();$('dialog').close();render();notify(title+' · 已保存');
}
function confirmStep(code){
 const review=['pass','return'].includes(code);
 const title=review?(code==='pass'?'内部审核通过':'退回调整'):actionName(code);
 const o=current();
 const info={A1:'核实替代港运力，等待确认。',A2:'预计延误将增加至 '+(delay(o)+2)+' 天。',A3:'审批人：调度主管　抄送：客户经理',pass:'仅确认内部业务方案。船东危险品审批、申报和订舱均未完成。',return:'退回调度员重新选择方案。'}[code];
 showDialog(title,`<div>${currentRow(o)}${kv('关联工单',o.case)}</div><p>${info}</p><label>${review?'审核意见':'处置备注'}<textarea maxlength="300" class="field" id="comment" placeholder="可填写补充信息"></textarea></label>`,button('取消','close')+button('确认'+(review?'审核':'提交'),'commit:'+code,'btn primary'));
}
function approvalPage(){
 const all=orders().filter(o=>o.case&&(auditState(o)||status(o)==='待审批'));
 return headline('审批中心',tag('模拟审批','grey'))+`<div class="stack">${all.map(o=>`<section class="box">${heading(o.case,badge(o))}
 <div class="facts">${field('运单号',o.id)+field('当前节点',o.node)+field('预计延误',delay(o)+' 天')+field('审批人','调度主管')+field('抄送','客户经理')}</div>
 <div class="pad" style="padding-top:0">${kv('处置路径',pathOf(o).map(actionName).join(' → ')||'已退回')+kv('最近备注',work.logs.find(l=>l.id===o.id)?.note)}</div>
 <div class="foot">${link('工单详情','case:'+o.id)}${status(o)==='待审批'?button('退回','return:'+o.id)+button('内部审核通过','pass:'+o.id,'btn primary'):''}</div></section>`).join('')||`<section class="box">${blank('当前没有审批任务')}<div class="foot">${button('查看异常工单','go:cases','btn primary')}</div></section>`}</div>`;
}
function simulation(o){
 const options=snapshot(o).next;
 const selectable=options.length>0&&auditState(o)!=='已审核';
 const path=selectable?pathOf(o):[];
 const branches=Object.entries(tree(o)).filter(([k])=>k&&k.split('/').length>path.length&&k.split('/').length<=path.length+2&&path.every((code,i)=>k.split('/')[i]===code));
 return headline('世界模型推演',chooser(o)+(window.reviewUI?.caseLink(o,'sim')||'')+button('返回工单','case:'+o.id))+`<div class="stack">
 <section class="box">${heading(o.node+' · '+(selectable?'当前状态':'初始状态'),tag('模拟推演','grey'))}<div class="facts">${field('预计延误',snapshot(o,path).state.delay_days+' 天')+field('交付风险',riskText(snapshot(o,path).state.delivery))+field('升级阈值',db.threshold+' 天')+field('推演深度','1–2 步')+field('运输方式',o.mode)}</div></section>
 <section class="box">${heading('候选动作对比')}${table(['推演路径','延误','替代运力','审批状态','人工介入时点',''],branches.map(([k,v])=>{
 const codes=k.split('/').slice(path.length);
 return `<tr><td>${codes.map(actionName).join(' → ')}</td><td>${v.state.delay_days} 天</td><td>${v.state.alternative_route_status==='checking'?'查询中':'未查询'}</td><td>${v.state.human_approval_status==='pending'?'待审批':'未提交'}</td><td>${v.records.at(-1).rule_results.adoption_requires_approval?'采纳前审批':v.state.human_approval_status==='pending'?'已提交':v.records.at(-1).rule_results.human_escalation_required?'立即转交':'暂不需要'}</td><td>${button('查看步骤','branch:'+k,'text')}</td></tr>`;
 }).join(''))}</section><div id="steps"></div>${matrixPanel()}</div>`;
}
function steps(rows){
 return rows.map(r=>`<div class="entry"><div class="bar"><b>${r.step}　${actionName(r.agent_action.action_id)}</b><small>延误 ${r.state_before.delay_days} → ${r.state_after.delay_days} 天</small></div><p>${r.rule_results.rule_events.map(v=>html(v.split(': ').at(-1))).join('。')}</p></div>`).join('');
}

function docs(o){
 if(page==='evidence')return window.reviewUI.documents();
 return [{title:o.node+'拥堵',id:o.obs||'OBS-001',body:o.note||'港口通知，预计延误 '+o.delay+' 天。',source:'情景观测 · '+o.case},
 ...db.rules.map(r=>({title:r.title,id:r.norm_id,body:r.statement,source:r.evidence+' · '+(db.sources.find(s=>s.source_id===r.evidence)?.title||'待核对来源')+' · '+r.valid_from})),
 ...db.topology.edges.map(e=>({title:[e.from,e.to].map(id=>db.topology.nodes.find(n=>n.node_id===id).name).join(' → '),id:e.edge_id,body:'参考运输时间 '+e.lead_days+' 天',source:'运输链路'})),
 ...orders().filter(t=>t.case&&t.id!==o.id).map(t=>({id:t.case,title:t.node+'拥堵',body:t.origin+' → '+t.dest+'，预计延误 '+delay(t)+' 天。',source:'同类情景'}))];
}
function searchDocs(o,value){
 const q=value.toLowerCase().trim();
 const tokens=q.match(/[a-z\d-]+|[\u4e00-\u9fff]{2,}/g)||[];
 const words=tokens.flatMap(t=>t.length<3||/[a-z]/.test(t)?[t]:Array.from(t.slice(1),(_,i)=>t.slice(i,i+2)));
 return docs(o).map(r=>{
  const all=Object.values(r).join(' ').toLowerCase();
  return {...r,rank:all.includes(q)?100:words.filter(w=>all.includes(w)).length};
 }).filter(r=>r.rank>0).sort((a,b)=>b.rank-a.rank);
}
// The graph is a projection of the current case, action and rule. No separate graph store.
Object.assign(paths,{
 bulletin:'M4 14V8l13-5v16L4 14ZM8 16l2 5H6l-2-7M20 8q3 3 0 6',
 vessel:'M12 3v4M7 9V6h10v3M3 12l9-3 9 3-2 5m-14 0-2-5M12 9v7M2 20q2-3 5 0 2 2 5-1 3 3 5 1 3-3 5 0',
 archive:'M3 5q5-2 9 1 4-3 9-1v14q-5-2-9 1-4-3-9-1V5ZM12 6v14',
 policy:'M12 2 4 5v6q0 7 8 11 8-4 8-11V5L12 2Zm-4 9 3 3 5-6',
 docket:'M3 7a2 2 0 0 1 2-2h5l2 2h7a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2ZM8 12h8M8 16h5'
});
function graphModel(o){
 if(page==='evidence')return window.reviewUI.graph();
 const s=snapshot(o).state,d=s.delivery;
 const applied=pathOf(o).at(-1);
 const code=applied||(s.delay_days>=db.threshold?'A3':'A1');
 const rule=db.rules.find(r=>r.norm_id==='RULE-002');
 const src=db.sources.find(r=>r.source_id===rule.evidence);
 const nodes={
  core:['docket','当前工单',o.node+'拥堵',o.case,o.origin+' → '+o.dest+'　·　'+o.cargo+'　·　'+o.weight.toLocaleString()+' kg','case:'+o.id,'前往工单'],
  port:['vessel','目的港',o.node,'运输节点',o.origin+' → '+o.node+' → '+o.dest+'。到港后衔接清关与内陆运输。','detail:'+o.id,'运单详情'],
  obs:['bulletin','观测','港口通知',o.obs||'OBS-001',(o.note||'目的港出现拥堵。')+' 收到通知时，预计到港推迟 '+o.delay+' 天。','go:history/'+o.id,'处置记录'],
  risk:['clock','交付风险',riskText(d),'合同交期 '+db.contract.delivery_date,'预计送达 '+(d.estimated||'待核实')+'。按当前到港延误、清关及接驳时间估算。','slack','交期计算'],
  action:['route',applied?'最近操作':'建议操作',actionName(code),code,code==='A1'?'先确认运力和替代港作业资质，保留原路线。':code==='A2'?'跟进港口动态，达到阈值后转交调度主管。':status(o)==='已审核'?'内部审核已完成，船东审批仍须单独确认。':'由调度主管决策，抄送客户经理。','go:simulation/'+o.id,'比较方案'],
  rule:['policy','业务规则','改线审批',rule.norm_id,rule.statement,'kgfind:'+rule.norm_id,'查阅规则'],
  source:['archive','规则来源','团队口径',src.source_id,src.title+'。'+(src.assumption||'')+'（团队假设）','kgfind:'+src.source_id,'关联条目']
 };
 return {nodes,edges:graphEdges(applied)};
}
function graphEdges(applied=false){
 return [
  ['obs','port','涉及','M100 222 Q94 68 242 68',138,104],
  ['core','port','发生于','M400 216 Q377 95 242 68',344,116],
  ['obs','core','触发','M100 222 Q249 164 400 216',239,191],
  ['core','risk','影响','M400 216 Q422 95 570 68',459,116],
  ['risk','action','应对','M570 68 Q695 70 700 222',664,109],
  ['core','action',applied?'已选':'建议','M400 216 Q560 164 700 222',563,192],
  ['rule','action','约束','M552 389 Q554 223 700 222',570,297],
  ['source','rule','支撑','M225 389 Q388 448 552 389',387,418],
  ['rule','core','适用','M552 389 Q555 241 400 216',512,276]
 ];
}
function graphMarkup(o){
 const {nodes,edges}=graphModel(o);
 const pos={core:[400,216],port:[242,68],obs:[100,222],risk:[570,68],action:[700,222],rule:[552,389],source:[225,389]};
 const place=(x,y)=>'left:'+x/8+'%;top:'+y/5+'%';
 return '<div class="kg-board" id="kgBoard" role="group" aria-label="工单关系图">'+
 '<svg viewBox="0 0 800 500" preserveAspectRatio="none" aria-hidden="true">'+edges.map(([a,b,,d])=>'<path data-pair="'+a+' '+b+'" d="'+d+'"/>').join('')+'</svg>'+
 edges.map(([a,b,label,,x,y])=>'<span class="kg-edge" data-pair="'+a+' '+b+'" style="'+place(x,y)+'">'+label+'</span>').join('')+
 Object.entries(nodes).map(([key,[ico,type,title]])=>'<button class="kg-node n-'+key+'" data-node="'+key+'" data-do="kgnode:'+key+'" aria-pressed="false" aria-label="'+html(type+'，'+title)+'" style="'+place(...pos[key])+'"><span class="kg-orb">'+icon(ico,26)+'</span><span class="kg-name"><b>'+html(title)+'</b><small>'+html(type)+'</small></span></button>').join('')+'</div>';
}
function focusGraph(key){
 const {nodes,edges}=graphModel(current());
 const connected=new Set([key,...edges.filter(([a,b])=>a===key||b===key).flatMap(e=>e.slice(0,2))]);
 const board=$('kgBoard');
 for(const el of board.querySelectorAll('[data-node]')){
  el.setAttribute('aria-pressed',String(el.dataset.node===key));
  el.classList.toggle('quiet',key!=='core'&&!connected.has(el.dataset.node));
 }
 for(const el of board.querySelectorAll('[data-pair]')){
  const near=el.dataset.pair.split(' ').includes(key);
  el.classList.toggle('near',near);el.classList.toggle('quiet',key!=='core'&&!near);
 }
 const [ico,type,title,ref,body,target,cta]=nodes[key];
 $('kgInfo').innerHTML='<div class="kg-meta"><b>'+html(title)+'</b><small>'+html(ref)+'</small>'+link(cta,target)+'</div><p>'+html(body)+'</p>';
}
function lookup(){
 const q=$('keywords').value.trim();
 const hits=searchDocs(current(),q);
 $('hitCount').textContent=hits.length+' 条';
 $('knowledgeResults').innerHTML=hits.map((r,i)=>'<details class="kg-result" '+(i===0?'open':'')+'><summary><span>'+html(r.id)+'</span><b>'+html(r.title)+'</b>'+icon('down',14)+'</summary><p>'+html(r.body)+'</p><small>'+html(r.source)+'</small></details>').join('')||blank('暂无匹配条目');
}
function knowledge(o, replay=false){
 const controls=chooser(o)+(window.reviewUI?.caseLink(o,'evidence')||'')+button('返回工单','case:'+o.id);
 return (replay?'':headline('知识中心',controls))+
 '<div class="kg-layout"><section class="box kg-stage">'+heading('知识图谱','<div class="kg-controls">'+button('复位','kgnode:core','text')+'<button title="展开图谱" aria-label="展开图谱" data-do="kgfull" aria-pressed="false">'+icon('full',16)+'</button></div>')+
 graphMarkup(o)+'<div id="kgInfo" aria-live="polite"></div></section>'+
 '<section class="box kg-library">'+heading('知识检索','<small id="hitCount"></small>')+
 '<label class="kg-search">'+icon('search',17)+'<input type="search" id="keywords" value="'+(replay?'':'港口拥堵 主管')+'" aria-label="检索知识" placeholder="规则、案例或证据编号"></label>'+
 '<div id="knowledgeResults"></div></section></div>';
}
function historyPage(o){
 const rows=recordRows(o);
 return headline('处置轨迹',chooser(o)+button('工单详情','case:'+o.id))+`<div class="stack">
 <section class="box">${heading(o.case+' · '+o.node,rows.length?'<div class="links">'+button('导出轨迹','jsonl','btn','download')+button('七项评分','go:quality/live','btn primary')+'</div>':'')}<div class="pad" style="padding-top:0">${steps(rows)||blank('尚未执行处置动作')+button('开始处置','case:'+o.id,'btn primary')}</div></section>
 ${work.actions[o.id]?.previous?'<section class="box">'+heading('上次退回的方案')+'<div class="pad">'+steps(work.actions[o.id].previous)+'</div></section>':''}
 <section class="box">${heading('操作日志',button('导出日志','logs','btn','download'))}<div class="pad" style="padding-top:0">${logList(o)}</div></section>
 <section class="box">${heading('参考轨迹 · CASE-PC-001',link('查看参考评分','go:quality/0'))}<div class="pad" style="padding-top:0">${steps(db.groups[0].trajectory)}</div></section></div>`;
}
function liveAudit(){
 const o=current();
 if(!pathOf(o).length)return null;
 const branch=db.variants[o.delay][pathOf(o).join('/')];
 const output=JSON.parse(JSON.stringify(branch.output).replaceAll('OBS-001',o.obs||'OBS-001'));
 output.case_id=o.case;
 return {name:'当前处置',output,trajectory:recordRows(o),
   result:{...branch.evaluation,case_id:o.case,run_id:'SIM-'+o.case}};
}
function selectAudit(idx){
 return db.audit[Number(idx)]||liveAudit()||db.audit[0];
}
function quality(idx){
 const o=current(),live=liveAudit(),audit=selectAudit(idx),r=audit.result;
 const actual=audit.name==='当前处置';
 const role=audit.output.human_escalation;
 const owner=!role.required?'未提交':role.owner==='dispatch_manager'?'调度主管':'客户经理';
 const path=actual?pathOf(o).map(actionName).join(' → '):'查询 → 转人工';
 const explanations=['正确识别目的港拥堵','识别到港延误与交期风险','评估延误并列出替代方案','禁止动作检查','调度主管审批与转交原因','证据编号及有效状态','状态连续性与工具白名单'];
 return headline('质量复核',link('消融实验','go:experiment'))+`<section class="box detail">${heading(actual?o.case+' · '+o.node:'CASE-PC-001 · 参考处置单',tag(actual?'主案例口径 · 模拟复算':'参考样例','grey'))}
 <div class="tools links">${live?button('当前处置','go:quality/live',actual?'btn primary':'btn'):''}${db.audit.map((a,i)=>button(a.name,'go:quality/'+i,a===audit?'btn primary':'btn')).join('')}</div>
 <div class="facts">${field('综合得分',r.total.toFixed(4))+field('硬约束',r.gate?'通过':'否决')+field('审批人',owner)+field('执行步骤',path)+(window.reviewUI?field('案例编号',audit.output.case_id):field('上下文版本',audit.output.context_version))}</div></section>
 <section class="box">${heading('七项指标',button('下载复核单','audit','btn','download'))}${table(['复核项目','复核内容','得分','判定'],Object.values(r.scores).map((v,i)=>`<tr><td>${db.labels[i]}</td><td>${v?explanations[i]:({3:'触发红线 · '+audit.name,4:role.required?'审批角色不符':'尚未提交人工审批',5:'引用 OBS-999 缺失'})[i]}</td><td>${v.toFixed(2)}</td><td>${v===1?tag('通过','ok'):tag('未通过','err')}</td></tr>`).join(''))}</section>`;
}
let imported=null;
function experiment(){
 const rows=imported||db.groups.map(g=>({group:g.group,split:'dev',runs:1,gate_pass_rate:Number(g.result.gate),total:g.result.total,...g.result.scores}));
 const names=['实验组','样本划分','运行次数','硬约束通过率',...db.labels,'综合分'];
 const keys=['group','split','runs','gate_pass_rate',...Object.keys(db.groups[0].result.scores),'total'];
 const cells=rows.map(r=>keys.map((k,i)=>i<3?String(r[k]):i===3?(Number(r[k])*100).toFixed(0)+'%':Number(r[k]).toFixed(k==='total'?4:3)));
 window.exportSummary=()=>csv(imported?'导入结果对比':'接线检查（Mock）',[names,...cells]);
 return headline('消融实验',button('导入汇总表','upload','btn','plus')+button('导出对比','summary','btn primary','download'))+
 `<div class="stack"><section class="box">${heading(imported?'导入结果':'接线检查（Mock），不是真实实验',imported?button('返回接线检查','clearImport','text'):tag('固定 Mock · 1 例','grey'))}
 <div class="pad" style="padding-top:0">${imported?'':`<p class="muted">G0、G3、G5 使用同一份预计算处置单，因此三组同分。此表仅用于核对调用与判分流程。</p>`}</div>
 ${table(names,cells.map(row=>'<tr>'+row.map(c=>'<td>'+html(c)+'</td>').join('')+'</tr>').join(''))}</section>
 ${imported?'':`<section class="box">${heading('运行记录（Mock）',button('下载记录','runs','btn','download'))}${table(['实验组','接入内容','工具调用','轨迹'],db.groups.map((g,i)=>`<tr><td>${g.group}</td><td>${['直接调用','规则与上下文','规则、上下文与前瞻'][i]}</td><td>${g.trajectory[0].tool_calls.join(' · ')||'—'}</td><td>${button('查看','inspect:'+i,'text')}</td></tr>`).join(''))}</section>`}
 ${timingPanel()}<input hidden type="file" accept=".csv" id="upload"></div>`;
}
async function readSummary(file){
 if(!file)return;
 try{
  const [first,...lines]=(await file.text()).trim().split(/\r?\n/);
  const keys=first.split(',');
  const rows=lines.map(line=>Object.fromEntries(line.split(',').map((v,i)=>[keys[i],v])));
  const scores=['total','gate_pass_rate',...Object.keys(db.groups[0].result.scores)];
  if(!rows.length||rows.some(r=>!/^(G[0-5]|MA)$/.test(r.group)||!['dev','test_public','holdout'].includes(r.split)||!/^[1-9]\d*$/.test(r.runs)||scores.some(k=>!r[k]||!(Number(r[k])>=0&&Number(r[k])<=1))))throw Error();
  imported=rows;render();
 }catch{notify('请选用实验脚本生成的 summary.csv')}
}

let messages=[];
function assistant(){
 return headline('调度助手',tag('本地检索','grey')+button('新会话','clearChat','btn','plus'))+
 `<div class="box assistant"><div class="thread" id="thread">
 <div class="answer">当前有 ${orders().filter(o=>o.status!=='已签收').length} 票在途，${active().length} 票待处置，${approvals().length} 票待审批。${link('查看全部运单','go:orders')}</div>
 ${messages.map(m=>`<div class="question">${html(m.q)}</div><div class="answer">${html(m.a)}${m.links.map(([title,url])=>link(title,url)).join('')}</div>`).join('')}</div>
 <div class="suggest">${['查询在途运单','哪些运单有延误？','查看待审批','改订舱由谁审批？'].map((s,i)=>button(s,'prompt:'+i)).join('')}</div>
 <form class="composer row" id="chat"><input aria-label="询问调度助手" placeholder="输入运单号、目的地或运输问题" required maxlength="250" id="question"><button class="btn primary">发送${icon('arrow',16)}</button></form></div>`;
}
function respond(q){
 q=q.trim();if(!q)return;
 let o=orders().find(t=>q.toUpperCase().includes(t.id)||t.case&&q.toUpperCase().includes(t.case));
 const mentions=orders().filter(t=>[t.origin,t.dest,t.node].some(v=>q.includes(v)));
 if(!o&&mentions.length===1)o=mentions[0];
 if(!o&&/这票|该单|当前运单/.test(q))o=find(messages.at(-1)?.id);
 let a,links=[];
 if(o){
  a=`${o.id}　${o.origin} → ${o.dest}\n${o.mode} · ${o.node} · ${status(o)}。${o.status==='已签收'?'签收日期':'计划送达'} ${o.eta}。`;
  if(o.case)a+=`预计延误 ${delay(o)} 天。${status(o)==='待审批'?'调度主管正在审核。':status(o)==='已审核'?'内部方案已审核，订舱尚未确认。':delay(o)>=db.threshold||pathOf(o).length?'建议提交调度主管复核。':'建议查询替代港口，改订舱前需调度主管审批。'}`;
  links.push(['查看运单','detail:'+o.id]);if(o.case)links.push(['查看处置方案','case:'+o.id]);
 }else if(/谁|规定|规则|订舱|法规|依据|RULE|危包|船东|时限|审批人/i.test(q)){
  const hit=searchDocs(current(),q).find(v=>v.id.startsWith('RULE'));
  a=hit?hit.body+'\n'+hit.id+' · '+hit.source:'请在知识中心核对相关规则。';
  links=[['知识中心','go:knowledge']];
 }else{
  let found=mentions;
  if(!found.length){
   if(/待处置/.test(q))found=active();
   else if(/延误|异常|拥堵/.test(q))found=orders().filter(t=>delay(t)>0);
   else if(/审批/.test(q))found=approvals();
   else if(/在途/.test(q))found=orders().filter(v=>v.status!=='已签收');
   else found=orders().filter(t=>q.includes(t.mode)||q.includes(t.cargo)||q.includes(status(t)));
  }
  a=found.length?`共 ${found.length} 票，按运单列表显示。`:'当前没有匹配的运单。可输入运单号、城市、海运、空运或铁路。';
  links=found.map(t=>[t.id+'　'+t.origin+' → '+t.dest+(t.case?'　+'+delay(t)+'天':''),'detail:'+t.id]);
 }
 messages.push({q,a,links,id:o?.id});
 go('assistant');
}
function searchDialog(){
 showDialog('搜索运单',`<input class="field wide" placeholder="运单号、城市、运输方式" id="find" aria-label="搜索运单"><div id="hits"></div>`);
 const update=()=>{
  const rows=orders().filter(o=>matches(o,$('find').value));
  $('hits').innerHTML=rows.map(o=>`<button class="job" data-do="detail:${o.id}"><div>${o.id}　${route(o)}</div>${badge(o)}</button>`).join('')||blank('暂无匹配运单');
 };
 $('find').oninput=update;update();$('find').focus();
}
let page,arg;
if(window.reviewUI)Object.assign(pages,window.reviewUI.pages);
function go(dest){
 $('dialog').close();
 if(location.hash==='#'+dest)render();else location.hash=dest;
}
function render(){
 $('dialog').close();
 document.body.classList.remove('mobile');
 [page,arg]=location.hash.slice(1).split('/');
 if(!Object.hasOwn(pages,page))page='home';
 const selected=find(arg);
 if(selected?.case){work.focus=arg;save()}
 const o=current();
 menu(page);
 const views={home:dashboard,assistant,orders:()=>selected?orderDetail(selected):listPage(page,arg),
  cases:()=>selected?.case?ticket(selected):listPage(page,arg),approval:approvalPage,knowledge:()=>knowledge(o),
  history:()=>historyPage(o),quality:()=>quality(arg),experiment,handoffs:handoffPage,simulation:()=>simulation(o)};
 $('main').innerHTML=window.reviewUI?window.reviewUI.view(page,arg,views):views[page]();
 window.reviewUI?.bind();
 if($('choice'))$('choice').onchange=e=>go(page+'/'+e.target.value);
 if($('query')){$('query').oninput=refreshTable;$('filter').onchange=refreshTable;refreshTable()}
 if($('map')){drawMap();deskRows()}
 if($('keywords')){focusGraph('core');$('keywords').oninput=()=>{lookup();$('knowledgeResults').scrollTop=0};lookup()}
 if($('chat')&&messages.length)requestAnimationFrame(()=>{$('question')?.focus();$('question')?.scrollIntoView({block:'nearest'})});
 if($('chat'))$('chat').onsubmit=e=>{e.preventDefault();respond($('question').value)};
 if(page==='handoffs')bindHandoffs();
 if($('upload'))$('upload').onchange=e=>readSummary(e.target.files[0]);
 window.scrollTo(0,0);
}
const actions={
 traceImport:()=>$('ma-file').click(),traceExport:exportTrace,
 kgnode:focusGraph,
 kgfind:q=>{$('keywords').value=q;lookup();$('knowledgeResults').scrollTop=0;$('keywords').focus();},
 kgfull:()=>{
  const active=document.querySelector('.kg-layout').classList.toggle('expanded');
  const b=document.querySelector('[data-do="kgfull"]');
  b.setAttribute('aria-pressed',String(active));b.title=active?'还原图谱':'展开图谱';b.setAttribute('aria-label',b.title);
  b.innerHTML=icon(active?'close':'full',16);
 },
 desktab:k=>{deskTab=k;deskRows()},
 layer:i=>{
  const b=document.querySelector('[data-do="layer:'+i+'"]');
  const hide=b.getAttribute('aria-pressed')==='true';
  b.setAttribute('aria-pressed',String(!hide));
  document.querySelectorAll('[data-layer="'+i+'"]').forEach(el=>el.style.display=hide?'none':'');
 },
 menu:()=>document.body.classList.toggle(matchMedia('(max-width:1100px)').matches?'mobile':'slim'),
 go,detail:id=>go('orders/'+id),case:id=>go('cases/'+id),close:()=>$('dialog').close(),
 search:searchDialog,create:createCase,zoom:zoomMap,
 inspectplan:i=>{
 const row=db.matrix[Number(i)],s=snapshot(current()).state;
 const reasons=['尚缺替代港资质、有效危包证和船东新批复，先向运营方补齐资料。','剔除当前替代港，改查其他具备作业资质的港口。','当前船期的申报窗口已关闭，重新询问下一可用船期。','暂停采纳，转交单证人员核实新证和适用运输方式。','拒绝沿用旧批复，申请船东重新审批并保留原路线。','三项资料通过，仍需核实运力并完成内部决策。'];
 const next=auditState(current())==='已审核'?'内部已审核，订舱待核实':s.human_approval_status==='pending'?'已提交调度主管':s.delay_days>=db.threshold?'达到阈值，转交调度主管':'保留原路线，跟进反馈';
 showDialog(row.scenario,kv('对照结果',planName(row.plan))+kv('当前工单',next)+'<p class="plan-note">'+reasons[Number(i)]+'</p><p class="muted">对照资料仅用于推演，工单未变更。</p>',button('返回推演','close')+button('进入工单','case:'+current().id,'btn primary'))},
 slack:()=>{const s=snapshot(current()).state,c=db.contract;
 showDialog('交期计算 · '+c.incoterms,kv('原计划到港',db.baseline_eta)+kv('到港推迟',s.delay_days+' 天')+kv('清关前置期',c.customs_lead_time_days+' 天')+kv('内陆接驳期',c.inland_lead_time_days+' 天')+kv('预计送达',s.delivery.estimated)+kv('合同交付日',c.delivery_date)+kv('交期余量',s.delivery.slack_days+' 天')+'<p class="muted">按模拟合同与到港计划估算，未计入额外查验或改订舱耗时。</p>')},
 notice:()=>showDialog('调度待办',[...active(),...approvals()].map(job).join('')||blank('暂无待办')),
 environment:()=>showDialog('工作区设置',`<div>${kv('工作区','航序物流 · 本地仿真')+kv('运行数据','团队主案例与合成运单')+kv('数据日期',db.day)+kv('本机操作',work.logs.length+' 条')+kv('助手','本地关键词检索与规则')+kv('地图','Natural Earth · 线路示意')}</div>`,button('重置本地演练','reset','btn danger')+button('关闭','close')),
 reset:()=>showDialog('重置本地演练','<p>将清除本机新增的案例、处置记录、审批和会话。</p>',button('取消','close')+button('确认重置','clear','btn danger')),
 clear:()=>{work={actions:{},extra:[],logs:[],focus:db.orders[0].id};save();messages=[];imported=null;go('home')},
 choose:()=>confirmStep(document.querySelector('input[name=action]:checked').value),
 pass:id=>{work.focus=id;confirmStep('pass')},return:id=>{work.focus=id;confirmStep('return')},commit,
 branch:k=>showDialog('推演路径',steps(tree(current())[k].records)),
 ask:id=>respond(id),
 prompt:i=>respond(document.querySelectorAll('.suggest button')[Number(i)].textContent),
 clearChat:()=>{messages=[];render()},
 export:()=>csv('运单明细',[['运单号','起运地','目的地','方式','节点','计划送达','预计延误天数','状态'],...($('query')?filtered():orders()).map(o=>[o.id,o.origin,o.dest,o.mode,o.node,o.eta,delay(o),status(o)])]),
 logs:()=>csv('操作日志',[['运单号','时间','操作','备注','预计延误'],...work.logs.filter(l=>l.id===current().id).map(l=>[l.id,l.time,l.title,l.note,l.days])]),
 jsonl:()=>download(current().case+'.jsonl',recordRows(current()).map(r=>JSON.stringify(r)).join('\n')+'\n','application/x-ndjson'),
 audit:()=>download('质量复核.json',JSON.stringify(selectAudit(arg),null,2)),
 summary:()=>window.exportSummary(),runs:()=>download('Mock联调记录.json',JSON.stringify(db.groups,null,2)),
 inspect:i=>showDialog(db.groups[i].group+' · 固定样例',steps(db.groups[i].trajectory)),
 upload:()=>$('upload').click(),clearImport:()=>{imported=null;render()}
};
$('search').innerHTML=icon('search',16)+'<span>搜索运单或目的地</span><kbd>/</kbd>';
for(const [id,k] of Object.entries({menu:'menu',options:'settings',notice:'bell',down:'down'}))$(id).innerHTML=icon(k,id==='down'?13:19);
document.addEventListener('click',e=>{
 const target=e.target.closest('[data-do]');
 if(target){
  const [name,value]=target.dataset.do.split(':');
  actions[name]?.(value);return;
 }
 const row=e.target.closest('[data-open]');
 if(row){const id=row.dataset.open;go((page==='cases'?'cases/':'orders/')+id)}
 if(e.target.closest('.navlink,.brand'))document.body.classList.remove('mobile');
});
document.addEventListener('keydown',e=>{
 if(e.key==='/'&&!e.ctrlKey&&!e.metaKey&&!$('dialog').open&&!e.target.closest('input,textarea,select')){
  e.preventDefault();searchDialog();
 }
 if(e.key==='Escape'){document.body.classList.remove('mobile');if(document.querySelector('.kg-layout.expanded')&&!$('dialog').open)actions.kgfull()}
});
window.addEventListener('hashchange',render);
render();
