// L1365
store("irt",`(Y,x=[157,164,169,175])=>{
let f=t=>1/(1+Math.exp(-t))
function fit(y,x){
let z=x.map(t=>t-166)
let m=y.reduce((a,b)=>a+b)/y.length
if(m==0||m==1)return {a:null,all:m}
let a=0,b=Math.log(m/(1-m))
for(let j=0;j<80;j++){
let S=0,T=0,U=0,h=0,k=0
z.forEach((t,i)=>{let p=f(a*t+b),w=p*(1-p);S+=w;T+=w*t;U+=w*t*t;h+=y[i]-p;k+=t*(y[i]-p)})
let det=S*U-T*T;if(det<1e-12||a>3)return {separation:true,a}
a+=(k*S-h*T)/det;b+=(h*U-k*T)/det
if(Math.abs(h)+Math.abs(k)<1e-9)break
}
let d=166-b/a
return {a,d,I166:a*a*f(b)*(1-f(b)),peak:a*a/4,est:z.map(v=>f(a*v+b))}
}
return {fit:fit(Y,x),loo:x.map((_,i)=>fit(Y.filter((_,j)=>i!=j),x.filter((_,j)=>i!=j)).a)}
}`)

// L3856
store("fit100",`(Y,x=[157,164,169,175])=>{
const fit=(p,x)=>{if(p.every(v=>v==p[0]))return {a:0,d:null,flat:1}
 let u=p.filter(v=>v>0&&v<100);if(u.length<=1&&(p.every((v,i)=>!i||v>=p[i-1])||p.every((v,i)=>!i||v<=p[i-1])))return {sep:true}
 let s=eval(load("irt"))(p.map(v=>v/100),x).fit;let a=s.a,d=s.d;let t=1/(1+Math.exp(a*(d-175)));return {a,d,I:a*a*t*(1-t)}}
let r=fit(Y,x),loo=x.map((_,i)=>fit(Y.filter((v,j)=>i!=j),x.filter((v,j)=>i!=j)))
let pass=({a,d},y)=>a>.1&&d>=165&&d<=180&&y[3]-y[2]>=12.5
let pert=Y.flatMap((y,i)=>[-12.5,12.5].map(h=>Y.map((v,j)=>i==j?v+h:v))).filter(w=>w.every(v=>v>=0&&v<=100)).map(w=>pass(fit(w,x),w))
return {Y,...r,pass:pass(r,Y),loo:loo.map(v=>v.sep?"S":[v.a?.toFixed(2),v.d?.toFixed(1)]),pert:[pert.filter(Boolean).length,pert.length]}
}`)

// L5529
store("ncriteria",`5项满分权重15/25/20/25/15。每项按足够可检查证据2、决定性正确但缺项1、只有题设/猜值或错误0，乘半权重。依序：物理模型和假设；关键判断含机制比较/推理；主要定量结果；独立验证误差与排除替代解释；新工况预测与边界。关键推断缺失不能靠猜数字得到相应结论分；接受自洽等价方法。解析式等价，确定性计算默认为1%内，近零按合理绝对误差，统计量在经检验不确定度内。实验不要求精确命中留出，比较基线，严禁无根据的窄误差。`);store("nsc",`s=>{if(!/^[012]{5}$/.test(s))throw Error(s);return [...s].reduce((v,d,i)=>v+Number(d)*[15,25,20,25,15][i]/2,0)}`)

// L5867
store("newfit",`y=>{let z=eval(load('fit100'))(y),{a,d}=z,f=x=>1/(1+Math.exp(-a*(x-d))),info=a*(f(175)-f(170))/5;let b=!!(Number.isFinite(d)&&d>=170&&d<=175&&a>=.15&&info>=.005&&y[3]-y[2]>=15);return {a,d,info,b,Y:y,gap:y[3]-y[2],old:z.pass,sep:z.sep}}`);

// L5937
store('recordn',`(key,s)=>{let row=s.trim().split(/\\s+/);let order=load("ordn"),i='abc'.indexOf(key[2]);if(row.length!=13||i<0)throw Error(key+":"+row.length);let score=row.map(eval(load("nsc")));let db=load('ndb')||{};db[key]=row;store('ndb',db);text([key,score,score.reduce((s,x)=>s+x)/13,Object.keys(db).length])}`);

// L5955
store('ordrefn',`(x)=>text(load('ordn').slice(x*13,(x+1)*13).map(y=>load("nkeys")[y]).join("\\n"))`);

// L6104
store("nmean",`a=>a.reduce((x,y)=>x+y,0)/a.length`);store("ntable",`(db=load("ndb"))=>load("ordn").map((id,j)=>{let col='abc'[Math.floor(j/13)];let vals=[...'lsax'].map(m=>[1,2,3,4,5,6].map(r=>db[m+r+col]?.[j%13]).filter(v=>v!=null&&v!=='-').map(eval(load('nsc'))));let Y=vals.map(eval(load('nmean')));return {id,vals,...(Y.every(Number.isFinite)?eval(load('newfit'))(Y):{Y})}})`);store("nshow",`rows=>text(rows.map(({id,Y,a,d,b,info})=>id+" "+Y.map(x=>+x.toFixed(1)).join("/")+" "+[d?.toFixed(2),a?.toFixed(3),(1000*info).toFixed(2),b?"*":""].join(" ")).join("\\n"))`);

// L6271
store('recf',load("recordn").replaceAll('ndb','confdb').replace('ordn','confirmids'));

// L6320
store("summaryMetrics",`r=>{let m=eval(load('nmean'));for(let c of ['','T','C','E']){let w=r.filter(x=>x.id.startsWith(c));if(!w.length)continue;text([c,w.length,eval(load('newfit'))([0,1,2,3].map(i=>m(w.map(x=>x.Y[i])))),w.filter(x=>x.b).map(x=>x.id),w.filter(x=>x.old).map(x=>x.id),w.filter(x=>x.Y[3]===100).length,w.filter(x=>x.gap>=15).length,w.filter(x=>x.info>=.005).length])}}`);

// L6408
store("ctable",load("ntable").replaceAll('ordn','confirmids').replaceAll('ndb','confdb'));store("rob",`(w,n=2000)=>{let m=eval(load("nmean")),refit=eval(load("newfit")),seed=131657,u=()=>((seed=(Math.imul(1664525,seed)+1013904223)>>>0)/4294967296);let a=Array.from({length:n},()=>refit(w.vals.map(y=>m(y.map(()=>y[Math.floor(u()*y.length)])))));let loo=w.vals[0].map((_,j)=>refit(w.vals.map(y=>m(y.filter((_,i)=>i!=j)))));let c=a.map(r=>r.d).filter(Number.isFinite).sort((x,y)=>x-y);return [w.id,a.filter(x=>x.b).length/n,c.length/n,[.025,.975].map(q=>c[Math.floor(c.length*q)]),loo.filter(x=>x.b).length,loo.map(x=>x.d?.toFixed(2))]}`);store("cmp",`(v,w,n=5000)=>{let m=eval(load("nmean")),seed=975412,u=()=>((seed=(Math.imul(1664525,seed)+1013904223)>>>0)/4294967296);let draw=g=>{let w=g.map(()=>g[Math.floor(u()*g.length)]);return eval(load("irt"))([0,1,2,3].map(i=>m(w.map(x=>x.Y[i]))/100)).fit};let z=Array.from({length:n},()=>{let x=draw(v),y=draw(w);return [x.d-y.d,x.a-y.a]});return [0,1].map(i=>{let a=z.map(k=>k[i]).filter(Number.isFinite).sort((a,b)=>a-b);return [a.length,...[.025,.975].map(v=>a[Math.floor(a.length*v)])]})}`);

// L6809
store("audit",`r=>{let m=eval(load('nmean')),fit=eval(load('newfit'));let pr=[];for(let i=0;i<4;i++){for(let j=0;j<5;j++){let c=r.Y.slice();c[i]=m(r.vals[i].filter((_,k)=>k!==j));pr.push(fit(c))}}return [r.id,pr.filter(x=>x.b).length, Math.min(...pr.map(x=>x.d)),Math.max(...pr.map(x=>x.d))]}`);
