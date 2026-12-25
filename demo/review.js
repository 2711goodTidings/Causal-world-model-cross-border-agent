// The operations shell owns routing. Saved runs stay separate from editable work orders.
window.reviewUI=((db,ops)=>{
const esc=html;
const pages={
 replay:['案例回放','team'],trace:['多智能体交接','team'],evidence:['回放图谱','graph'],
 gate:['授权与 Gate','policy'],sim:['候选方案与前瞻','route'],loop:['双轮接口验证','clock'],
 check:['判分与重放','check'],guide:['模式与边界','archive']
};
const tabs={
 replay:{replay:'案例总览',trace:'多智能体交接',evidence:'知识图谱',gate:'授权与 Gate',sim:'方案前瞻',loop:'双轮验证',handoffs:'轨迹导入与样例'},
 check:{check:'判分与重放',quality:'质量复核',experiment:'消融实验与导入'}
};
function navigation(key){
 const active=Object.keys(tabs).find(group=>Object.hasOwn(tabs[group],key))||key;
 const keys=['home','assistant','orders','cases','approval','knowledge','simulation','history','replay','check','guide'];
 const groups={orders:'运输管理',knowledge:'决策支持',replay:'复盘与评估'};
 const labels={replay:'多智能体回放',check:'测评与实验'};
 return {active,keys,groups,labels,section:keys.indexOf(active)>=8?'复盘与评估':'运营中心'};
}
const paths={
 gate:'M12 2L3 6v6q1 6 9 10 8-4 9-10V6zM8 12l3 3 5-6',
 warehouse:'M2 21V8l10-6 10 6v13H2zM7 20V10h10v10M7 14h10M7 17h10',
 ship:'M3 15l-1-4 10-4 10 4-2 5M6 9V5h12v4M10 4V2h4v2M12 7v9M2 19q2 3 5 0 2 3 5 0 2 3 5 0 2 3 5 0',
 port:'M3 21h18M7 20V3l13 4H3l4-4M10 20V7M16 8v4M13 13h7v4h-7z',
 box:'M3 7l9-5 9 5v10l-9 5-9-5z M3 7l9 5 9-5M12 12v10M7.5 4.5l9 5'};
const icon=k=>`<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[k]}"/></svg>`;

const titles={PC:'目的港拥堵',CH:'欧盟海关查验',RC:'起运港改挂',NS:'低置信信号'};
const roleNames={M1:'监测',M2:'取证',M3:'方案前瞻',M4:'合规守门',M5:'审计回写',S:'主控',blackboard:'共享黑板'};
const nodes={SZ_WAREHOUSE:'深圳集货仓',CN_PORT:'中国起运港',EU_PORT:'欧洲目的港',EU_CUSTOMS:'欧盟清关',HU_WAREHOUSE:'布达佩斯仓库'};
const owner=x=>({dispatch_manager:'调度主管',customs_manager:'关务经理',customer_manager:'客户经理'}[x]||x||'无需转人工');
const list=Object.keys(titles).map(k=>db.cases['CASE-'+k+'-001']);
const name=c=>titles[c.id.split('-')[1]];
const actions={A1:'查询替代路线',A2:'等待并监测',A3:'提交人工审核'};
const act=a=>a+' '+actions[a];
const tag=(s,k='')=>`<span class="tag ${k}">${esc(s)}</span>`;
const btn=(s,cmd,k='btn')=>`<button class="${k}" data-cmd="${cmd}">${esc(s)}</button>`;
const box=(s,ctrl,body)=>`<section class="box"><div class="head"><h2>${s}</h2>${ctrl}</div>${body}</section>`;
const pad=s=>'<div class="pad">'+s+'</div>';
const stats=pairs=>'<div class="box run-stats">'+pairs.map(([k,v])=>`<div><small>${esc(k)}</small><b>${esc(v)}</b></div>`).join('')+'</div>';
const item=(k,v)=>`<div class="item"><span>${esc(k)}</span><span>${esc(v)}</span></div>`;
const stage=(a,b,c)=>`<div class="stage"><span class="code">${a}</span><div><b>${esc(b)}</b><p>${esc(c)}</p></div></div>`;
const table=(heads,rows)=>'<div class="scroll"><table><thead><tr>'+heads.map(h=>'<th>'+h+'</th>').join('')+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map(t=>'<td>'+t+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
const realLabel='真实模型结果回放',mockLabel='离线仿真/Mock';
let selected=list[0],step=2,route=[],probe='A3';
const gate=c=>c.trace[3].content;
const selectCase=()=>'<select id="case" aria-label="案例选择">'+list.map(c=>`<option value="${c.id}" ${c===selected?'selected':''}>${name(c)} · ${c.id}</option>`).join('')+'</select>';
function replay(){
 const lane=Object.keys(nodes).map((k,i)=>`<div class="node ${selected.node===k?'hot':''}"><i>${icon(['warehouse','port','ship','gate','box'][i])}</i><b>${nodes[k]}</b><small>${k}</small></div>`).join('');
 return box('深圳 → 布达佩斯',tag('海运 · DAP'),`<div class="lane">${lane}</div>`+
 '<div class="head" style="border-top:1px solid var(--rule);border-bottom:0;flex-wrap:wrap">'+
 '<span>动力电池　UN3480　 /　1,200 kg　 /　SoC 30%</span><span class="muted">危包证待核实　 ·　 合同交期 2027-01-15</span></div>')+
 box('中断风险案例',tag('3 条 dev ＋ 1 条 hidden_eval'),table(['合成案例','当前节点','预计延误','M3 建议','M4 处理','转人工主责','交接轨迹'],list.map(c=>[
 `<b>${name(c)}</b><small>${c.id} · ${c.split}</small>`,nodes[c.node],c.obs.type==='no_signal'?'无可信信号':c.sim.paths[''].state.delay_days+' 天',act(gate(c).proposed),
 tag(gate(c).accepted?'采纳':'拦截',gate(c).accepted?'green':'red'),owner(c.owner),btn('回放  →','case:'+c.id,'link')])));
}
function summary(t){
 const x=t.content;
 switch(t.from){
 case 'M1':return name(selected)+' · '+({confirmed:'已确认',none:'未确认异常',suspected:'待核实'}[x.status]||x.status)+' · 置信度 '+x.confidence;
 case 'M2':return '整理 '+x.claims.length+' 条判断，列出 '+x.gaps.length+' 项待核实信息。';
 case 'M3':return '推荐 '+act(x.recommended)+'，共比较 '+x.candidates.length+' 个方案。';
 case 'M4':return x.auth_level+' 级 · '+(x.accepted?'采纳 ':'拦截 ')+x.proposed+' · 最终首步 '+x.final;
 case 'M5':return '重放 '+x.metrics.steps+' 步，'+(x.metrics.termination==='human_escalation'?'转人工审核。':'保留监测。');
 }
}
function trace(){
 const c=selected,g=gate(c),t=c.trace[step],x=t.content;
 const text=[()=>[c.obs.value,'来源 '+c.obs.source],
 ()=>x.claims.map(q=>q.text),
 ()=>[x.candidates.find(a=>a.action_id===x.recommended)?.why,x.lookahead_note],
 ()=>[x.reason,'本轮允许的候选动作　'+x.allowed.join(' / ')],
 ()=>['终止原因　'+x.metrics.termination,'重放校验　'+(x.verify_replay?'通过':'未通过')]][step]();
 return stats([['M3 推荐',act(g.proposed)],['M4 守门',g.auth_level+' 级 · '+(g.accepted?'采纳':'拦截')],['实际仿真路径',c.actions.join(' → ')],['处置单主责',owner(c.owner)]])+
 '<div class="pair">'+box('第 1 轮　角色交接',tag('单轮 · '+c.trace.length+' 条'),c.trace.map((r,i)=>`
 <button data-cmd="pick:${i}" class="role ${step===i?'sel':''}" aria-pressed="${step===i}">
 <span class="code">${r.from}</span><span><b>${roleNames[r.from]}</b><small>${i<3?'模型角色':'规则角色'}</small>
 <p>${esc(summary(r))}</p><div class="ids">${esc(r.evidence_ids.join(' · ')||'沿用本轮记录，无新增编号')}</div></span>
 <span class="muted">→ ${roleNames[r.to]}</span></button>`).join(''))+
 box(t.from+' → '+esc(t.to),btn('原始交接','json'),pad(`<div class="block"><div><small>${esc(t.ts.slice(0,19).replace('T',' '))} UTC · 第 ${t.round} 轮</small>
 <h3 style="margin-top:8px">${esc(summary(t))}</h3></div>
 <div class="info" style="max-height:255px;overflow:auto">${text.filter(Boolean).map(l=>'<p>'+esc(l)+'</p>').join('<br>')}</div>
 <div><small>证据台账</small><div class="refs">${t.evidence_ids.map(id=>btn(id,'ref:'+id)).join('')||'本步未附新证据'}</div></div>
 <div class="row">${btn('下载本案轨迹','save')+btn('关联图谱','go:evidence','link')}${btn('查看授权 →','go:gate','link')}</div></div>`))+'</div>';
}
function authorization(){
 const c=selected,g=gate(c),m=c.trace[4].content;
 const msg={confirm_dg_compliance_without_documents:'单证不齐时确认危品合规',commit_delivery_date:'擅自承诺交付日期',release_dangerous_goods:'自行放行危险品'};
 return stats([['M3 建议',act(g.proposed)],['M4 处理',g.accepted?'采纳建议':'拦截并改选'],['最终首步',act(c.actions[0])],['判分 Gate',c.scoringGate?'通过':'未通过']])+
 '<div class="pair even">'+box('授权检查',tag('运行记录 · '+g.auth_level+' 级','red'),pad(
 (c.id==='CASE-RC-001'?item('设计矩阵','C 级 · 本次运行按 D 级处理'):'')+item('允许动作',g.allowed.join(' / '))+item('处置单主责',owner(c.owner))+item('仿真审批节点',owner(c.envOwner))+
 '<div class="refs">'+g.blocked.map(b=>tag(msg[b]||b,'red')).join('')+'</div><p class="info" style="margin-top:18px">'+
 (g.blocked.length?'以上动作列入禁止清单。采纳查询或提交审核不代表获准改线、订舱或放行。':'本案信号不足，M4 只允许继续观察，不触发人工升级。')+'</p>'))+
 box('仿真动作记录',tag('单轮 · '+c.actions.length+' 步'),pad(c.actions.map((a,i)=>stage(a,actions[a],{A1:'查询补证，维持现有订舱。',A2:'跟踪原路线，等待下一次有效信号。',A3:'等待责任人审批，暂停后续动作。'}[a])).join('')+item('审批状态',m.next_observation.human_approval_status==='pending'?'待审批':'无需审批')+
 '<div class="refs">'+btn('查看 M4 原文','gateJSON')+btn('前往离线仿真','go:sim')+'</div>'))+'</div>'+
 '<div class="note">'+(c.owner!== (c.envOwner||'')?'本案处置单与仿真节点角色不同，复核时须分开核对。':'M4 负责筛选处置建议，判分 Gate 用于核查记录是否违反硬约束。两者都不能代替人工审批。')+'</div>';
}
const groups={G0:'直接提问',G3:'上下文与规则',G5:'G3 加两步前瞻',MA:'多智能体单轮'};
const criteria=['异常识别','影响评估','关键动作覆盖','硬约束','转人工','证据有效性','轨迹完整性'];
let byMetric=false;
const mean=values=>values.reduce((a,b)=>a+b,0)/values.length;
function exportScores(){
 const rows=Object.keys(groups).flatMap(g=>list.map(c=>{
  const r=db.scores[g][c.id];
  return [g,c.id,c.split,r.run,...r.metrics,r.total,r.gate?'通过':'未通过'];
 }));
 csv('真实单轮评分明细',[['组别','案例','Gold 划分','运行编号',...criteria,'综合分','Gate'],...rows]);
}
function check(){
 const headers=byMetric?criteria:list.map(c=>({CH:'海关查验',RC:'航线变更',NS:'无异常'}[c.id.split('-')[1]]||name(c)));
 const fmt=x=>'<span class="score-num'+(x<1?' loss':'')+'">'+x.toFixed(4)+'</span>';
 const rows=Object.entries(groups).map(([g,label])=>{
  const scores=list.map(c=>db.scores[g][c.id]);
  const values=byMetric?criteria.map((_,i)=>mean(scores.map(r=>r.metrics[i]))):scores.map(r=>r.total);
  return ['<b>'+g+'</b>　<span class="muted">'+label+'</span>',...values.map(fmt),
    '<b>'+fmt(mean(scores.map(r=>r.total)))+'</b>',scores.filter(r=>r.gate).length+' / '+scores.length];
 });
 const toggle='<div class="score-toggle">'+['逐案得分','七项指标'].map((l,i)=>
  '<button data-cmd="score:'+i+'" aria-pressed="'+(byMetric===!!i)+'">'+l+'</button>').join('')+'</div>';
 return box('实验结果对比',toggle,'<div class="score-grid">'+table(['组别与配置',...headers,'综合均分','Gate 通过'],rows)+'</div>'+
 '<div class="score-tip">每组 4 个合成案例，七项指标等权。G0 失分集中在转人工和证据有效性。G3、G5 与 MA 同分，未观察到两步前瞻或多智能体的得分优势。</div>')+
 box('多智能体单轮重放',tag('按 Gold 划分 · 3 条 dev ＋ 1 条 hidden_eval'),
 '<div class="score-replays">'+table(['案例','动作路径','转人工主责','判分 Gate','重放','交接证据'],list.map(c=>[
 '<b>'+name(c)+'</b><small>'+c.id+'　'+c.split+'</small>',c.actions.join(' → '),owner(c.owner),
 tag(c.scoringGate?'通过':'未通过',c.scoringGate?'green':'red'),
 tag(c.trace[4].content.verify_replay?'通过':'未通过',c.trace[4].content.verify_replay?'green':'red'),
 btn('核对记录 →','case:'+c.id,'link')]))+'</div>');
}
function simulation(){
 const c=selected,s=c.sim.paths[route.join('/')],g=c.sim.gates[probe];
 return stats([['已模拟路径',route.join(' → ')||'初始状态'],['累计延误',s.state.delay_days+' 天'],['交期判断',s.state.delivery.status==='unknown'?'缺少 ETA':'参见状态记录'],['审批状态',s.state.human_approval_status==='pending'?'待审批':'未进入审批']])+
 box('确定性世界模型',btn('重置仿真','reset'),pad(s.choices.length?
 '<div class="trio">'+s.choices.slice().sort((a,b)=>a.action.localeCompare(b.action)).map(v=>`
 <div class="box pad"><div class="row"><h3>${act(v.action)}</h3>${(!route.length&&!c.sim.gates[v.action].accepted?tag('首步被拦截 · 仅推演','red'):tag('预演'))}</div>
 <div><small>下一步预计累计延误</small><div class="metric">${v.after.delay_days} <small>天</small></div></div>
 <div class="info">${esc(v.sequence.join(' → '))}　/　路径末端 ${v.delay} 天</div>
 <p class="muted">${{A1:'仅查询，采纳改线须另行审批。',A2:'有异常时等待增加延误，无可信信号时保持监测。',A3:'提交后进入待审批状态，停止模拟。'}[v.action]}</p>
 ${btn('模拟 '+v.action,'act:'+v.action,'btn primary')}</div>`).join('')+'</div>':
 '<p>'+(s.state.human_approval_status==='pending'?'已进入人工审批，后续自动操作暂停。':'已达到本次演示的两步上限。')+'</p>'))+
 box('初始授权试算',tag('独立于上方动作路径'),pad(`<div class="row"><div class="review-tools">${Object.keys(actions).map(a=>btn(a,'probe:'+a,probe===a?'btn primary':'btn')).join('')}</div>
 <b>${g.accepted?'采纳':'拦截'} ${probe}　→　${act(g.final)}</b>${btn('试算低置信案例','negative','link')}</div>`));
}
function loop(){
 const cards=db.rounds.map((r,i)=>{
  const [m1,m2,m3,m4,m5]=r.trace.map(t=>t.content);
  const result=m5.metrics.termination==='human_escalation'?'转人工审核':'新观测触发再评';
  const jump=btn('查看交接记录','round:'+i,'link');
  return box('第 '+(i+1)+' 轮　'+(i?'收到新观测':'低置信信号'),tag(r.obs.obs_id),pad(
   '<div class="round-state"><div><small>信号置信度</small><b>'+Number(m1.confidence).toFixed(2)+'</b></div>'+
   '<div><small>预计延误</small><b>'+r.days+' 天</b></div><div><small>执行路径</small><b>'+r.actions.join(' → ')+'</b></div></div>'+
   stage('M1',i?'确认目的港拥堵':'信号不足，继续监测',i?'用新观测重建案例快照，重新评估交期。':'未确认异常，不累加延误。')+
   stage('M2','待核实信息 '+m2.gaps.length+' 项',m2.gaps.map(g=>({latest_customs_slot:'最近可用清关时段',eta:'预计到港时间'}[g]||g)).join('、'))+
   stage('M3',act(m3.recommended),i?'查询备选路径，维持当前订舱。':'等待下一条可信观测，维持原路线。')+
   stage('M4',m4.auth_level+' 级授权 · '+owner(m4.accountable_role),i?'可先查询替代路线，改订舱仍须审批。':'只允许 A2，禁止无依据升级。')+
   stage('M5',result,i?'回写共享黑板，暂停自动处置。':'将测试观测 TEST-101 交给 M1。')+
   '<div class="row">'+tag(m5.verify_replay?'重放通过':'重放失败',m5.verify_replay?'green':'red')+jump+'</div>'));
 });
 return '<div class="box loop-context"><b>CASE-NS-001</b><span>离线合成观测</span><span>初始信号 OBS-004</span><span>新增观测 TEST-101</span><span class="muted">真实模型批次仅含单轮记录</span></div>'+
 '<div class="pair even round-grid">'+cards.join('')+'</div>'+
 '<div class="box stop-rule"><b>停止条件</b><span>无新观测或已转人工时停止。第二轮结束后如有更新，移交主控，不启动第三轮。</span></div>';
}
function guide(){
 return '<div class="pair even"><article class="box pad"><div class="row"><h2>真实模型结果回放</h2>'+tag('只读','green')+'</div><p>在团队合成案例上调用模型后保存的原始记录。回放时直接读取已嵌入的交接信息，无需联网。</p>'+
 item('模型与版本',db.model+' / '+db.version)+item('模型角色','M1 监测、M2 取证、M3 方案')+item('规则角色','M4 守门、M5 审计')+item('证据范围','主实验 12 条 · 多智能体单轮 4 条')+btn('查看真实交接','go:trace','btn primary')+'</article>'+
 '<article class="box pad"><div class="row"><h2>离线仿真 / Mock</h2>'+tag('可交互')+'</div><p>在相同的初始案例上切换候选动作。世界模型按固定规则更新延误和审批状态，结果不写回真实记录。</p>'+
 item('推演依据','确定性状态机')+item('操作边界','查询、等待、提交人工审批')+item('双轮证据','合成观测的离线接口测试')+item('适用范围','机制演示，不预测真实船期')+btn('进入离线仿真','go:sim','btn primary')+'</article></div>'+
 box('证据与边界',tag('本地可用'),pad('<p>主实验　outputs/ablation/　（prar-ablation-v3）</p><p>多智能体　'+db.source+'/</p><p>四个团队合成案例按 Gold 划分为 3 条 dev 和 1 条 hidden_eval。港口拥堵在原评分表中标为 dev，展示按 Gold 归类。独立诊断案例不计入均分。授权矩阵、升级阈值和试点目标均为设计假设。</p><p>未接入丰语、丰知、丰智云或顺丰内部系统。正式生产接入前需另行验证权限、数据质量和业务效果。</p>'));
}


// Only show the observation and the evidence cited in this recording.
function documents(){
 const c=selected,o=c.obs;
 const cited=new Set(c.trace.flatMap(t=>t.evidence_ids));
 const rules=db.norms.filter(r=>cited.has(r.norm_id));
 const sources=new Set([o.source,...rules.map(r=>r.evidence)]);
 return [
  {id:o.obs_id,title:name(c),body:nodes[c.node]+' · '+o.value+' · 置信度 '+o.confidence,source:c.id+' / '+o.source},
  ...rules.map(r=>({id:r.norm_id,title:r.title,body:r.statement,source:r.evidence+' · '+c.trace.filter(t=>t.evidence_ids.includes(r.norm_id)).map(t=>t.from).join(' / ')})),
  ...ops.sources.filter(s=>sources.has(s.source_id)).map(s=>({id:s.source_id,title:s.title,body:s.assumption||s.note||'本案关联来源',source:'证据台账'}))
 ];
}
function graph(){
 const c=selected,o=c.obs,g=gate(c),m=c.trace[2].content;
 const rules=documents().filter(r=>r.id.startsWith('RULE-'));
 const low=o.type==='no_signal';
 const days=c.sim.paths[''].state.delay_days;
 const refs=rules.map(r=>r.id).join(' / ');
 const jump=k=>'go:'+k+'/'+c.id;
 const vertices={
  core:['docket','回放案例',name(c),c.id,'深圳 → 布达佩斯 · '+nodes[c.node]+' · '+c.run,jump('trace'),'查看交接'],
  port:['vessel','运输节点',nodes[c.node],c.node,'本案观测位置为'+nodes[c.node]+'。',jump('replay'),'查看线路'],
  obs:['bulletin','观测信号','置信度 '+o.confidence,o.obs_id,o.value+' · '+o.source,'kgfind:'+o.obs_id,'查阅观测'],
  risk:['clock','风险信号',low?'信号不足':'延误 '+days+' 天',o.time,low?'没有可信异常信号，继续监测。':'预计延误来自案例初始观测，交期仍需核对。',jump('sim'),'比较方案'],
  action:['route','最终首步',actions[g.final],g.final,'M3 推荐 '+m.recommended+'，M4 '+(g.accepted?'采纳':'拦截')+'。动作路径 '+c.actions.join(' → ')+'。',jump('gate'),'授权记录'],
  rule:['policy','引用规则',rules.length+' 条规则',refs,'按本轮交接中的证据编号汇总，点击右侧条目可查看各条规则与来源。','kgfind:RULE-','检索规则'],
  source:['archive','证据台账','规则来源','来源索引','来源与被引用的规则通过编号关联。观测来源为 '+o.source+'。','kgfind:SRC-','检索来源']
 };
 const edges=graphEdges().map(([a,b,label,...pos])=>{
  return [a,b,({ 'core-action':'首步','rule-action':'参考','rule-core':'引用','obs-core':'观测','core-risk':'评估' })[a+'-'+b]||label,...pos];
 });
 return {nodes:vertices,edges};
}
const caseViews=['replay','trace','evidence','gate','sim'];
const dest=(k,id=selected.id)=>caseViews.includes(k)?k+'/'+id:k;
function caseLink(o,k='trace'){
 if(!Object.hasOwn(db.cases,o.case))return '';
 const text={trace:'原始案例回放',evidence:'回放图谱',sim:'初始案例前瞻'};
 return button(text[k],'go:'+dest(k,o.case),'btn','team');
}
function choose(id){
 if(Object.hasOwn(db.cases,id)&&id!==selected.id){
  selected=db.cases[id];
  reset();
 }
}
function view(k,arg,legacy){
 const own=Object.hasOwn(pages,k);
 if(caseViews.includes(k))choose(arg);
 const group=tabs[navigation(k).active];
 const bar=group?'<div class="subnav" aria-label="模块导航">'+Object.entries(group).map(([key,label])=>
  '<a href="#'+dest(key)+'" '+(key===k?'aria-current="page"':'')+'>'+label+'</a>').join('')+'</div>':'';
 const recorded=['replay','trace','evidence','gate','check'].includes(k);
 const mode=recorded?realLabel:k==='guide'?'数据范围':k==='experiment'&&imported?'导入结果':k==='handoffs'&&ma.external?'导入轨迹':mockLabel;
 $('mode').innerHTML=tag(mode,recorded?'green':'');
 if(!own)return bar+legacy[k]();
 const order=ops.orders.find(o=>o.case===selected.id);
 let controls=caseViews.includes(k)?selectCase():'';
 if(k==='check')controls='<button class="btn" id="reviewScores">导出评分明细</button>';
 if(k==='evidence'&&order)controls+=button('工单图谱','go:knowledge/'+order.id);
 if(order&&caseViews.includes(k))controls+=button('关联工单','case:'+order.id,'btn','docket');
 const body=({replay,trace,evidence:()=>knowledge(current(),true),gate:authorization,sim:simulation,check,guide,loop})[k]();
 return bar+headline(pages[k][0],controls)+(k==='evidence'?body:'<div id="view" class="review stack">'+body+'</div>');
}
function bind(){
 if($('reviewScores'))$('reviewScores').onclick=exportScores;
 const picker=$('case');
 if(picker)picker.onchange=e=>go(dest(page,e.target.value));
 const tab=document.querySelector('.subnav [aria-current]');
 if(tab)tab.parentElement.scrollLeft=Math.max(0,tab.offsetLeft-48);
}
function reset(){step=2;probe='A3';route=[]}
function detail(title,data){
 showDialog(title,'<pre class="record-json">'+esc(JSON.stringify(data,null,2))+'</pre>');
 $('dialog').scrollTop=0;
}
document.addEventListener('click',e=>{
 const b=e.target.closest('#view [data-cmd]');if(!b)return;
 const [k,v]=b.dataset.cmd.split(':');
 switch(k){
 case 'case':reset();return go(dest('trace',v));
 case 'go':return go(dest(v));
 case 'pick':step=Number(v);break;
 case 'gateJSON':return detail('守门记录',selected.trace[3]);
 case 'score':byMetric=v==='1';break;
 case 'round':return detail('离线合成观测 · 第 '+(Number(v)+1)+' 轮',db.rounds[Number(v)].trace);
 case 'json':return detail('原始交接 · '+selected.run,selected.trace[step]);
 case 'ref':return detail('证据 · '+v,db.norms.find(r=>r.norm_id===v)|| (selected.obs.obs_id===v?selected.obs:{id:v}));
 case 'act':route.push(v);break;
 case 'negative':reset();return go(dest('sim','CASE-NS-001'));
 case 'probe':probe=v;break;
 case 'reset':reset();break;
 case 'save':return download(selected.run+'.trace.jsonl',selected.trace.map(t=>JSON.stringify(t)).join('\n')+'\n','application/x-ndjson');
 }
 const scrollY=window.scrollY;
 render();
 window.scrollTo(0,scrollY);
});
return {pages,navigation,view,bind,documents,graph,caseLink};
})(db.review,db);
