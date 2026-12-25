'use strict';
const $=id=>document.getElementById(id);
const db=JSON.parse($('db').textContent);
const paths={
 team:'M9 3h6v5H9zM2 16h7v5H2zM15 16h7v5h-7zM12 8v4M5.5 16v-4h13v4',
 home:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
 box:'M3 7l9-5 9 5v10l-9 5-9-5z M3 7l9 5 9-5M12 12v10M7.5 4.5l9 5',
 ship:'M2 19q2 3 5 0 2 3 5 0 2 3 5 0 2 3 5 0 M5 16l-2-5 9-3 9 3-2 5M6 10V5h12v5M10 5V2h4v3M12 8v8',
 plane:'M2 13l8-4 1-6q1-2 2 0l1 6 8 4v2l-8-1v4l3 2v1l-5-1-5 1v-1l3-2v-4l-8 1z',
 train:'M5 15V5q0-3 7-3t7 3v10q0 3-3 3H8q-3 0-3-3M5 10h14M9 14h.2M15 14h.2M9 18l-3 4M15 18l3 4M12 3v7',
 arrow:'M3 12h18m-5-5 5 5-5 5',right:'M9 5l7 7-7 7',down:'M6 9l6 6 6-6',
 menu:'M3 5h18v14H3zM9 5v14',search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0M15 15l6 6',
 alert:'M10.3 4q1.7-3 3.4 0l8.2 14q1 2-1 2H3.1q-2 0-1-2zM12 9v4m0 3h.1',
 check:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M8 12l3 3 5-6',
 approve:'M8 4H4v17h16V4h-4M9 2h6v5H9zM8 13l3 3 5-5',
 graph:'M10 2h4v5h-4zM3 17h5v5H3zM16 17h5v5h-5zM12 7v5M5 17v-5h14v5',
 chat:'M5 4h14q2 0 2 2v10q0 2-2 2H9l-6 4V6q0-2 2-2M8 9h8M8 13h5',
 clock:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v6l4 2',
 bars:'M3 3v18h18M8 16v-4M13 16V5M18 16V9',
 bell:'M4 17h16l-2-4V9a6 6 0 0 0-12 0v4zM10 21q2 2 4 0M12 3V2',
 download:'M4 16v5h16v-5M12 3v12M7 10l5 5 5-5',plus:'M5 12h14M12 5v14',minus:'M5 12h14',close:'M5 5l14 14M19 5 5 19',
 full:'M4 9V4h5M15 4h5v5M4 15v5h5M15 20h5v-5',
 calendar:'M3 5h18v16H3zM3 10h18M8 3v4M16 3v4',
 route:'M4 7h12l-3-3M20 17H8l3 3M4 7a5 5 0 0 0 4 10M20 17a5 5 0 0 0-4-10',
 settings:'M3 6h4m4 0h10M3 18h10m4 0h4M7 4h4v4H7zM13 16h4v4h-4z'
};
function icon(key,size=18){
 return `<svg aria-hidden="true" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[key]}"/></svg>`;
}
const pages={home:['工作台','home'],assistant:['调度助手','chat'],orders:['运单管理','box'],cases:['异常处置','alert'],approval:['审批中心','approve'],knowledge:['知识中心','graph'],simulation:['世界模型','route'],handoffs:['多智能体分工','team'],history:['处置轨迹','clock'],quality:['质量复核','check'],experiment:['消融实验','bars']};
const labels={A1:'查询替代港口',A2:'继续等待',A3:'提交人工审批'};
const html=v=>String(v??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'","&#39;");
const saveKey='hangxu.ops.20261220.1';
let work={actions:{},extra:[],logs:[],focus:db.orders[0].id};
try {const saved=JSON.parse(localStorage.getItem(saveKey));if(saved?.actions&&saved.extra&&saved.logs)work=saved}catch{}
let timer;
function notify(text){
 $('toast').textContent=text;
 clearTimeout(timer);
 timer=setTimeout(()=>$('toast').textContent='',3000);
}
function save(){
 try{localStorage.setItem(saveKey,JSON.stringify(work))}
 catch{notify('浏览器存储不可用，本次操作仅在当前页面保留')}
}
const orders=()=>[...work.extra,...db.orders];
const find=id=>orders().find(o=>o.id===id);
const current=()=>find(work.focus)||db.orders[0];
const pathOf=o=>work.actions[o.id]?.path||[];
const tree=o=>o.tree||db.variants[o.delay];
function snapshot(o,path=pathOf(o)){return tree(o)[path.join('/')]}
const auditState=o=>work.actions[o.id]?.review;
function status(o){
 if(!o.case)return o.status;
 if(auditState(o))return auditState(o);
 if(pathOf(o).includes('A3'))return '待审批';
 return pathOf(o).length?'处理中':'待处置';
}
const active=()=>orders().filter(o=>['待处置','处理中','已退回'].includes(status(o)));
const approvals=()=>orders().filter(o=>status(o)==='待审批');
const delay=o=>o.case?snapshot(o).state.delay_days:0;
const route=o=>`<span class="route">${html(o.origin)}${icon('arrow',16)}${html(o.dest)}</span>`;
const tag=(text,cls='')=>`<span class="pill ${cls}">${html(text)}</span>`;
function badge(o){
 const name=status(o);
 return tag(name,({'已签收':'ok','已审核':'ok','待处置':'err','已退回':'err','处理中':'warn','待审批':'warn','清关中':'grey'})[name]);
}
const button=(name,action,cls='btn',symbol='')=>`<button class="${cls}" data-do="${action}">${symbol?icon(symbol,16):''}${html(name)}</button>`;
const link=(text,action)=>`<button class="text" data-do="${action}">${html(text)}${icon('right',13)}</button>`;
const blank=text=>`<div class="empty">${html(text)}</div>`;
const headline=(name,controls='')=>`<div class="title"><h1>${html(name)}</h1><div class="links">${controls}</div></div>`;
const heading=(name,controls='')=>`<div class="head"><h2>${html(name)}</h2>${controls}</div>`;
const kv=(k,v)=>`<div class="kv"><span>${html(k)}</span><span>${html(v)}</span></div>`;
const field=(k,v)=>`<div><small>${html(k)}</small><span>${html(v)}</span></div>`;
function table(cols,rows){
 return `<div class="scroll"><table><thead><tr>${cols.map(c=>`<th>${html(c)}</th>`).join('')}</tr></thead><tbody>${rows}</tbody></table></div>`;
}
function showDialog(title,body,footer=''){
 $('dialog').innerHTML=heading(title,'<button aria-label="关闭" class="icon" data-do="close">'+icon('close')+'</button>')+`<div class="pad stack">${body}</div>`+(footer?`<div class="foot">${footer}</div>`:'');
 if(!$('dialog').open)$('dialog').showModal();
}
function download(name,content,mime='application/json'){
 const url=URL.createObjectURL(new Blob([content],{type:mime}));
 const anchor=document.createElement('a');
 anchor.download=name;anchor.href=url;anchor.click();setTimeout(()=>URL.revokeObjectURL(url),3000);
}
function csv(name,rows){
 const lines=rows.map(row=>row.map(value=>{
  const str=String(value??'').replace(/^[=+@\-\t\r]/,m=>"'"+m);
  return '"'+str.replaceAll('"','""')+'"';
 }).join(','));
 download(name+'.csv','\uFEFF'+lines.join('\r\n'),'text/csv;charset=utf-8');
}
function menu(page){
 const counts={cases:active().length,approval:approvals().length};
 const layout=window.reviewUI?.navigation(page);
 const entries=layout?layout.keys.map(k=>[k,[layout.labels[k]||pages[k][0],pages[k][1]]]):Object.entries(pages);
 $('nav').innerHTML=entries.map(([key,[name,symbol]])=>{
  const group=layout?layout.groups[key]:{orders:'运输管理',knowledge:'知识与评估'}[key];
  return (group?`<div class="navhead">${group}</div>`:'')+`<a href="#${key}" class="navlink ${key===(layout?.active||page)?'current':''}" aria-label="${name}" title="${name}">${icon(symbol,19)}<span>${name}</span>${counts[key]?`<b class="counter">${counts[key]}</b>`:''}</a>`;
 }).join('');
 $('crumbs').innerHTML=`<span class="muted">${layout?.section||'运营中心'}</span>${icon('right',14)}${pages[page][0]}`;
 $('notice').classList.toggle('mark',!!(counts.cases+counts.approval));
 document.title=pages[page][0]+' · 航序物流';
}
function matches(o,q){
 return [o.id,o.case,o.node,o.origin,o.dest,o.cargo,o.mode,status(o)].join(' ').toLowerCase().includes(q.toLowerCase().trim());
}
function listTable(items){
 if(!items.length)return blank('暂无匹配运单');
 return table(['运单号','运输线路','方式','当前节点','计划送达','状态','操作'],items.map(o=>
 `<tr data-open="${o.id}"><td>${button(o.id,'detail:'+o.id,'text idlink')}</td><td>${route(o)}</td><td><span class="modeinline">${icon(modes.find(m=>m[0]===o.mode)?.[2]||"box",15)}${o.mode}</span></td><td>${html(o.node)}</td><td>${o.eta} ${delay(o)?`<small class="red">+${delay(o)}天</small>`:''}</td><td>${badge(o)}</td><td>${link(o.case?'查看工单':'详情',o.case?'case:'+o.id:'detail:'+o.id)}</td></tr>`).join(''));
}
function job(o){
 const waiting=status(o)==='待审批';
 return '<button class="job" data-do="case:'+o.id+'"><div><div class="bar"><b>'+html(o.node)+'拥堵</b><span class="lateness">'+(waiting?'待审批':'+'+delay(o)+' 天')+'</span></div>'+
 '<div class="bar jobmeta"><span>'+route(o)+'</span><small>'+html(o.time)+'</small></div></div></button>';
}
let deskTab='all';
function deskRows(){
 const data=orders().filter(o=>deskTab==='all'||(deskTab==='risk'?o.case:o.mode===deskTab));
 $('deskRows').innerHTML=listTable(data.slice(0,6));
 document.querySelectorAll('[data-desk]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.desk===deskTab));
}
function dashboard(){
 const all=orders();
 const todo=[...active(),...approvals()].sort((a,b)=>delay(b)-delay(a));
 const traffic=modes.map(([name,color,key])=>({name,color,key,n:all.filter(t=>t.mode===name).length}));
 const stats=[['在途',all.filter(o=>o.status!=='已签收').length,'orders/moving'],['待处置',active().length,'cases/active'],['待审批',approvals().length,'approval'],['已签收',all.filter(o=>o.status==='已签收').length,'orders/done']];
 return headline('运输概览',(window.reviewUI?button('案例回放','go:replay','btn','team'):'')+'<span class="stamp">'+icon('calendar',15)+db.day.replaceAll('-',' / ')+'</span>'+button('导出运单','export','btn','download')+button('新建工单','create','btn primary','plus'))+
 '<section class="box numbers"><button class="loadtotal" data-do="go:orders/all"><span>全部运单</span><strong>'+all.length+'</strong><small>票</small></button>'+
 '<div class="splitmeter"><div class="meter">'+traffic.map(t=>'<i style="background:'+t.color+';width:'+t.n/all.length*100+'%"></i>').join('')+'</div><div class="bar">'+traffic.map(t=>'<button data-do="go:orders/'+t.key+'"><i style="background:'+t.color+'"></i>'+t.name+' <b>'+t.n+'</b></button>').join('')+'</div></div>'+
 stats.map(([label,n,dest])=>'<button class="quantity" data-do="go:'+dest+'"><span>'+label+'</span><strong class="'+(label==='待处置'&&n?'risknum':'')+'">'+n+'</strong></button>').join('')+'</section>'+
 '<div class="overview"><section class="box mapbox">'+heading('干线分布','<div class="legend">'+modes.map(([name,color],i)=>'<button aria-pressed="true" data-do="layer:'+i+'" title="切换'+name+'线路"><i style="color:'+color+'"></i>'+name+'</button>').join('')+'</div>')+
 '<div class="map" id="map"><div id="maplayer" class="maplayer"></div>'+
 '<div class="mapbuttons">'+[['plus','放大'],['minus','缩小'],['full','重置视野']].map(([k,v])=>'<button aria-label="'+v+'" data-do="zoom:'+k+'">'+icon(k,15)+'</button>').join('')+'</div>'+
 '<div class="mapcaption">线路示意　·　Natural Earth</div></div></section>'+
 '<section class="box todo">'+heading('优先跟进',link('全部工单','go:cases'))+(todo.slice(0,3).map(job).join('')||blank('当前待办已清空'))+'</section></div>'+
 '<section class="box deskbox"><div class="head"><h2>运单动态</h2><div class="desktabs">'+[['all','全部'],['risk','关联工单'],['海运','海运'],['空运','空运'],['铁路','铁路']].map(([k,v])=>'<button data-desk="'+k+'" data-do="desktab:'+k+'">'+v+'</button>').join('')+'</div>'+link('查看全部','go:orders')+'</div><div id="deskRows"></div></section>';
}
const modes=[['海运','#d42132','ship'],['空运','#303238','plane'],['铁路','#777d85','train']];
let zoom=1,offset=[0,0];
function zoomMap(cmd){
 const map=$('map');
 if(!map)return;
 const old=zoom;
 zoom=cmd==='full'?1:Math.min(3,Math.max(1,zoom+(cmd==='plus'?.5:cmd==='minus'?-.5:0)));
 [map.clientWidth,map.clientHeight].forEach((d,i)=>{
  const p=(offset[i]-d/2)*zoom/old+d/2;
  offset[i]=Math.min(0,Math.max(p,d*(1-zoom)));
 });
 $('maplayer').style.transform=`translate(${offset[0]}px,${offset[1]}px) scale(${zoom})`;
}
function drawMap(){
 const map=$('map');
 const coast=$('coast').content.querySelector('path').getAttribute('d');
 const routes=['M792 255 Q814 292 762 347 L735 377 L732 383 L728 383 L721 381 L714 376 L695 356 L676 349 L589 356 L568 350 L488 323 L417 325 L383 319 L368 315 L351 283 L343 260 L303 210 L302 202 L286 197 L219 183 L196 173 L174 169 L160 162 L131 157 L110 162 L82 173 L73 174 L63 173 L50 168 L47 142 L46 125 L71 94 L107 92 L117 84 L131 78 L135 77','M836 203 Q534 -18 160 90','M761 183 L659 139 L570 125 L468 92 L350 72 L241 85 L168 79'];
 const pos=(x,y)=>`left:${x/9.6}%;top:${y/4.32}%`;
 const labels=[[135,77,'鹿特丹',-30,-18],[168,79,'汉堡',28,-11],[160,90,'法兰克福',6,21],[792,255,'深圳',22,14],[836,203,'上海',21,0],[761,183,'西安',-9,-17]];
 $('maplayer').innerHTML=`<svg class="chart" preserveAspectRatio="none" viewBox="0 0 960 432"><path class="coast" d="${coast}"/>${routes.map((r,i)=>`<path class="routeline" data-layer="${i}" d="${r}" stroke="${modes[i][1]}" ${i===1?'stroke-dasharray="5 5"':''}/>`).join('')}</svg>`+
 labels.map(([x,y,n,dx,dy],i)=>`<span data-layer="${[0,2,1,0,1,2][i]}" class="port ${i===0?'hot':''}" style="${pos(x,y)}"></span><span class="place" data-layer="${[0,2,1,0,1,2][i]}" style="${pos(x,y)};margin:${dy}px 0 0 ${dx}px">${n}</span>`).join('')+
 [[410,324],[508,64],[571,125]].map(([x,y],i)=>`<button title="查看${modes[i][0]}运单" aria-label="查看${modes[i][0]}运单" class="vehicle" data-layer="${i}" style="${pos(x,y)};background:${modes[i][1]}" data-do="go:orders/${modes[i][2]}">${icon(modes[i][2],16)}</button>`).join('')+
 [[395,179,'中亚'],[738,220,'中国'],[151,285,'非洲'],[542,389,'印度洋'],[243,127,'欧洲']].map(([x,y,n])=>`<span class="land" style="${pos(x,y)}">${n}</span>`).join('');
 zoom=1;offset=[0,0];let origin;
 map.onpointerdown=e=>{if(e.target.closest('button')||zoom===1)return;origin=[e.clientX-offset[0],e.clientY-offset[1]];map.setPointerCapture(e.pointerId);map.classList.add('drag')};
 map.onpointermove=e=>{if(origin){offset=[e.clientX-origin[0],e.clientY-origin[1]];zoomMap('drag')}};
 map.onlostpointercapture=()=>{origin=null;map.classList.remove('drag')};
}
function listPage(page,key){
 const cases=page==='cases';
 const filters=cases?{all:'全部工单',active:'待处置',wait:'待审批',review:'已审核'}:{all:'全部运单',moving:'在途运单',done:'已签收',ship:'海运',plane:'空运',train:'铁路'};
 return headline(pages[page][0],cases?button('新建案例','create','btn primary','plus'):button('导出运单','export','btn','download'))+
 `<section class="box"><div class="tools links"><input class="field" id="query" aria-label="筛选" placeholder="运单号、城市或节点"><select aria-label="选择筛选条件" id="filter">${Object.entries(filters).map(([k,v])=>`<option value="${k}" ${k===key?'selected':''}>${v}</option>`).join('')}</select><span class="grow"></span><small id="count"></small></div><div id="rows"></div></section>`;
}
function filtered(){
 const f=$('filter').value;
 return orders().filter(o=>{
  if(page==='cases'&&!o.case)return false;
  if(!matches(o,$('query').value))return false;
  if(f==='moving')return o.status!=='已签收';
  if(f==='done')return o.status==='已签收';
  if(f==='active')return active().includes(o);
  if(f==='wait')return approvals().includes(o);
  if(f==='review')return status(o)==='已审核';
  return f==='all'||modes.some(([name,,key])=>key===f&&name===o.mode);
 });
}
function refreshTable(){
 const rows=filtered();
 $('rows').innerHTML=listTable(rows);
 $('count').textContent='共 '+rows.length+' 条';
}
