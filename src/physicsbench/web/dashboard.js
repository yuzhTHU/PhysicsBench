"use strict";
const db = JSON.parse(document.getElementById("catalog").textContent);
const el = id => document.getElementById(id);
const escapeHTML = x => String(x ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const h = escapeHTML;
const names = {arxiv:"arXiv", lefttosolve:"Left to Solve", unsolved:"Unsolved Science", manual:"人工文档"};
const views = {overview:"总览", sources:"题源", tasks:"复现题", runs:"测评记录"};
const state = {tab:"overview", query:"", filter:""};
const sourceName = r => names[r] || r;
const byTask = id => db.tasks.find(t => t.id === id);
const dateTime = t => new Date(t).toLocaleString("zh-CN",{timeZone:"Asia/Shanghai",hour12:false,month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit"});
const stateLabel = r => ({error:"运行故障",timeout:"已超时",call_limit:"调用预算用尽",invalid_submission:"提交格式错误"})[r.status] || ((r.total == null ? "待主观评分" : "已评分")+((r.timed_out||r.call_limit_reached)?" · 截止提交":""));
const taskTag = t => h(t.domain + " · " + db.domains[t.domain] + " / " + t.method);
const btn = (kind,id,label) => '<button class="name" data-kind="'+h(kind)+'" data-id="'+h(id)+'">'+h(label)+'</button>';
const showAll = (tab,text) => '<a class="link" href="#'+tab+'">'+text+' →</a>';
const empty = msg => '<p class="empty">'+h(msg)+'</p>';
function table(headers, rows) {
  if (!rows.length) return empty("没有符合条件的记录。");
  return '<div class="scroll"><table class="table"><thead><tr>'+headers.map(v=>'<th scope="col">'+v+'</th>').join("")+'</tr></thead><tbody>'+rows.map(row=>'<tr>'+row.map(v=>'<td>'+v+'</td>').join("")+'</tr>').join("")+'</tbody></table></div>';
}
function runTable(rows) {
  return table(["题目 / 时间","Harness · 基模","客观分","主观分","总分","状态"],rows.map(r=>[
    btn("run",r.id,byTask(r.task)?.title || r.task)+'<br><small>'+h(dateTime(r.started))+'</small>',
    h(r.harness.toUpperCase())+'<br><span class="mono">'+h(r.model)+'</span>',
    r.objective_max != null ? h(r.objective_score+" / "+r.objective_max) : "—",
    r.subjective_score == null ? "—" : h(r.subjective_score+" / "+(100-r.objective_max)),
    '<span class="score">'+h(r.total ?? "—")+'</span>','<span class="flag '+(r.total==null?"warn":"")+'">'+stateLabel(r)+'</span>']));
}
function overview() {
  const counts = Object.keys(names).map(k=>[k,db.sources.filter(r=>r.source===k).length]);
  const max = Math.max(1,...counts.map(x=>x[1]));
  const channels = counts.map(([k,n])=>'<div class="counts"><span>'+h(sourceName(k))+'</span><b>'+n+'</b><span class="track"><i style="width:'+n/max*100+'%"></i></span></div>').join("");
  const tasks = db.tasks.slice(0,3).map(t=>'<button class="mini" data-kind="task" data-id="'+h(t.id)+'"><span class="eyebrow">'+taskTag(t)+'</span><b>'+h(t.title)+'</b><small>'+h(t.scope)+'</small></button>').join("");
  return '<div class="columns"><section class="panel"><div class="heading"><h2>复现题</h2>'+showAll("tasks","查看题库")+'</div>'+ (tasks || empty("暂无公开题包。"))+
    '</section><section class="panel" style="margin:0"><div class="heading"><h2>题源分布</h2>'+showAll("sources","浏览题源")+'</div>'+channels+'</section></div>'+
    '<section class="panel spaced"><div class="heading"><h2>最近测评</h2>'+showAll("runs","全部记录")+'</div>'+runTable(db.runs.slice(0,5))+'</section>';
}
function filterBar(options,placeholder) {
  return '<div class="filters"><input type="search" id="search" aria-label="搜索" placeholder="'+h(placeholder)+'" value="'+h(state.query)+'"><select id="filter" aria-label="筛选"><option value="">全部</option>'+
    options.map(([v,label])=>'<option value="'+h(v)+'"'+(state.filter===v?" selected":"")+'>'+h(label)+'</option>').join("")+'</select></div>';
}
function content() {
  const q = state.query.toLowerCase(), f = state.filter;
  const match = (...fields) => fields.join(" ").toLowerCase().includes(q);
  if (state.tab==="tasks") {
    const rows=db.tasks.filter(t=>(!f||t.domain===f)&&match(t.title,t.scope,t.method,t.domain));
    return rows.length ? '<div class="cards">'+rows.map(t=>'<button class="card" data-kind="task" data-id="'+h(t.id)+'"><span class="eyebrow">'+taskTag(t)+'</span><b>'+h(t.title)+'</b><span class="muted">'+h(t.scope)+'</span><small>客观 '+t.objective+' 分 · 主观 '+(100-t.objective)+' 分</small><span class="rule"><i style="width:'+t.objective+'%"></i></span></button>').join("")+'</div>' : empty("没有符合条件的题目。");
  }
  if (state.tab==="sources") return table(["成果 / 问题","来源","首发或解答日期","证据状态"],db.sources.filter(r=>(!f||r.source===f)&&match(r.title,r.id,r.domain,...r.tags)).map(r=>[btn("source",r.id,r.title),h(sourceName(r.source)),h(r.date),h(({open_solved:"上游标记整题已解",machine_checked_solution:"上游机器核验",preprint:"预印本",provided:"供题文档"})[r.status]||r.status)]));
  return runTable(db.runs.filter(r=>(!f||r.harness===f)&&match(r.model,r.task,byTask(r.task)?.title,r.harness,stateLabel(r))));
}
function render() {
  el("nav").innerHTML=Object.entries(views).map(([key,label])=>'<a href="#'+key+'" class="tab" '+(state.tab===key?'aria-current="page"':'')+'>'+label+'</a>').join("");
  if (state.tab==="overview") {el("page").innerHTML=overview();return;}
  const options = state.tab==="sources"?Object.entries(names):state.tab==="tasks"?Object.entries(db.domains):["codex","cc","dsh"].map(v=>[v,v.toUpperCase()]);
  const explanation={tasks:"打开题目可查看复现范围、输入与提交要求。",sources:"各来源按首次投稿或解答日期采样。候选成果进入题库前须核对原命题与可复现性。",runs:"单次试验以冻结题包评分。主观项待评时保留客观分，运行故障单列。"};
  const latest=new Map();
  for(const r of db.fetches) if(!latest.has(r.source)) latest.set(r.source,r);
  const sync=state.tab==="sources" && latest.size ? '<details><summary>最近采集记录</summary><ul class="sync-list">'+Array.from(latest.values(),r=>'<li>'+h(sourceName(r.source))+' · '+h(dateTime(r.fetched))+' · '+(r.error?'失败，保留上次记录':r.count+' 条候选')+'</li>').join("")+'</ul></details>':'';
  el("page").innerHTML='<section class="panel"><h2>'+views[state.tab]+'</h2><p class="note">'+explanation[state.tab]+'</p>'+filterBar(options,state.tab==="runs"?"搜索题目或基模":"搜索标题或标识")+'<div id="results">'+content()+'</div>'+sync+'</section>';
  el("search").oninput=e=>{state.query=e.target.value;el("results").innerHTML=content();};
  el("filter").onchange=e=>{state.filter=e.target.value;el("results").innerHTML=content();};
}
function safeLink(url) {
  try {const u=new URL(url); if(u.protocol==="https:" || u.protocol==="http:") return '<a href="'+h(u.href)+'" target="_blank" rel="noopener noreferrer">查看原始记录 ↗</a>';} catch {}
  return "";
}
const kv = pairs=>'<dl class="kv">'+pairs.map(([k,v])=>'<dt>'+h(k)+'</dt><dd>'+h(v ?? "—")+'</dd>').join("")+'</dl>';
function detail(kind,id) {
  let title, body;
  if(kind==="task"){
    const t=byTask(id); if(!t)return;
    title=t.title; body=kv([["领域",db.domains[t.domain]],["类型",t.method],["状态",({pilot:"试制",reviewed:"已复核",generated:"机器生成 · 待核对"})[t.stage]],["复现范围",t.scope],["评分",t.objective+" 分客观 / "+(100-t.objective)+" 分主观"]])+'<h3>给 Agent 的题面</h3><div class="doc">'+h(t.problem.split("\n").slice(1).join("\n").trim())+'</div><p>'+safeLink(t.source_url)+'</p>';
    if(db.editorial) body += '<details><summary>模范回答</summary><div class="doc">'+h(t.answer)+'</div></details><details><summary>完整评分标准</summary><div class="doc">'+h(t.rubric)+'</div></details>';
  }else if(kind==="source"){
    const r=db.sources.find(s=>s.id===id); if(!r)return;
    title=r.title; body=kv([["来源",sourceName(r.source)],["日期",r.date],["领域 / 标签",[r.domain,...r.tags].filter(Boolean).join(" · ")],["标识",r.id]])+safeLink(r.url);
  }else{
    const r=db.runs.find(s=>s.id===id); if(!r)return;
    title=byTask(r.task)?.title || r.task; body=kv([["试验",r.id],["运行时间",dateTime(r.started)+"（上海）"],["状态",stateLabel(r)],["Harness",r.harness.toUpperCase()+(r.harness_version?" · "+r.harness_version:"")],["基模",r.model],["耗时",r.seconds+" s"],["接口调用",r.calls],["题包指纹",r.task_version],["客观分",r.objective_max==null?"—":r.objective_score+" / "+r.objective_max],["主观分",r.subjective_score],["裁判",r.judge],["总分",r.total]]);
    if(r.criteria?.length) body += '<h3>逐项得分</h3>'+table(["类别","评分项","得分",...(db.editorial?["判分依据"]:[])],r.criteria.map(c=>[c.group==="objective"?"客观":"主观",h(c.id),h(c.points+" / "+c.maximum),...(db.editorial?[h(c.reason)]:[])]));
    if(db.editorial && r.submission_text) body += '<details><summary>查看提交</summary><div class="doc">'+h(r.submission_text)+'</div></details>';
  }
  el("detail-kind").textContent=({task:"复现题",source:"题源记录",run:"测评记录"})[kind];el("detail-content").innerHTML='<h2>'+h(title)+'</h2>'+body;el("detail").showModal();
}
document.addEventListener("click",e=>{const b=e.target.closest("[data-kind]");if(b)detail(b.dataset.kind,b.dataset.id);});
el("close").onclick=()=>el("detail").close();
el("detail").addEventListener("click",e=>{if(e.target===el("detail")){const b=el("detail").getBoundingClientRect();if(e.clientX<b.left||e.clientX>b.right||e.clientY<b.top||e.clientY>b.bottom)el("detail").close();}});
function route(){const key=location.hash.slice(1); state.tab=Object.hasOwn(views,key)?key:"overview";state.filter="";state.query="";render();}
if(db.window) el("window").textContent="最近采集窗口　"+db.window.join(" — "); else el("window").hidden=true;
el("updated").textContent="数据快照 · "+new Date(db.updated).toLocaleDateString("sv-SE",{timeZone:"Asia/Shanghai"});
if(db.editorial) document.querySelector("footer span:last-child").textContent="本地评阅 · 含参照与评分依据";
const stats=[[db.editorial?"候选成果":"公开候选成果",db.sources.length],["可运行复现题",db.tasks.length],["已提交试验",db.runs.filter(r=>r.status==="submitted").length],["完整评分",db.runs.filter(r=>r.total!=null).length]];
el("metrics").innerHTML=stats.map(([label,n])=>'<div class="metric"><span>'+label+'</span><b>'+n+'</b></div>').join("");
window.addEventListener("hashchange",route);route();
