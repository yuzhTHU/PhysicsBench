const fs=require('fs'),t=JSON.parse(fs.readFileSync(0,'utf8'));const analyze=(input,src)=>{
 const db=new Map(),store=(k,v)=>db.set(k,v),load=k=>db.get(k);eval(src);
 const fit=eval(load('newfit')),sum=x=>x.reduce((a,b)=>a+b,0),avg=x=>sum(x)/x.length, hi=r=>r.d>170,abs=Math.abs,wt=[15,25,20,25,15],s=x=>[...x].reduce((n,c,j)=>n+wt[j>>1]*c/4,0);
 const quant=(v,p)=>[...v].sort((a,b)=>a-b)[Math.max(0,Math.ceil(v.length*p)-1)];
 const Q=input.map(([id,rs,d,j,flag,cost])=>{
  if(rs.some(r=>s(r[0])!=r[2]||s(r[1])!=r[3]))throw Error(id+' scores')
  let base=fit(rs.map(r=>(r[2]+r[3])/2)), opts=Array.from({length:16},(_,m)=>fit(rs.map((r,i)=>r[2+((m>>i)&1)])));
  if(![base,...opts].every(v=>v.a>0&&!v.sep&&Number.isFinite(v.d)))throw Error(id+' invalid')
  if(abs(base.d-d)>1e-7||base.b!=!!j)throw Error(id+' fit '+[base.d,d,base.b,j])
  return {id,rs,base,opts,flag,cost}
 })
 const scores=rs=>{const v=rs.map(r=>abs(r[2]-r[3]));return {n:rs.length,mean:avg(v),bias:avg(rs.map(r=>r[2]-r[3])),median:quant(v,.5),p95:quant(v,.95),max:Math.max(...v),same:v.filter(x=>!x).length,identical:rs.filter(r=>r[0]===r[1]).length,small:v.filter(x=>x<=5).length,ge10:v.filter(x=>x>=10).length,flag:rs.filter(r=>abs(r[2]-r[3])>=15||[...r[0]].some((x,j)=>abs(x-r[1][j])==2)).length}}
 const m=(qs,fn)=>{let z=qs.flatMap(q=>fn(q).map(y=>({y,q}))),v=z.map(({y,q})=>abs(y.d-q.base.d)),count=f=>z.filter(({y,q})=>f(y,q)).length*qs.length/z.length
 return {avg:avg(z.map(x=>x.y.d)),pooled:fit([0,1,2,3].map(k=>avg(z.map(x=>x.y.Y[k])))).d,mae:avg(v),med:quant(v,.5),p95:quant(v,.95),max:Math.max(...v),over1:count((y,q)=>abs(y.d-q.base.d)>=1),high:count(hi),joint:count(y=>y.b),changed:count((y,q)=>hi(y)!=hi(q.base)),in:count((y,q)=>hi(y)&&!hi(q.base)),out:count((y,q)=>!hi(y)&&hi(q.base)),swapJoint:count((y,q)=>y.b!=q.base.b)}}
 const summary=qs=>({n:qs.length,base:m(qs,q=>[q.base]),A:m(qs,q=>[q.opts[0]]),B:m(qs,q=>[q.opts[15]]),rand:m(qs,q=>q.opts),mixed:qs.filter(q=>q.opts.some(z=>hi(z)!=hi(q.base))).map(q=>q.id),riskjoint:qs.filter(q=>q.opts.some(z=>z.b!=q.base.b)).length})
 const by=Q.map(q=>{const v=q.opts.map(r=>r.d);return {q:q.id,flag:q.flag,base:q.base.d,a:v[0],b:v[15],lo:Math.min(...v),up:Math.max(...v),n:v.filter(x=>x>170).length,joint:q.base.b,jn:q.opts.filter(x=>x.b).length,mae:avg(v.map(x=>abs(x-q.base.d)))}})
 const bands=[.25,.5,.75,1,1.5].map(w=>({w,regrade:sum(Q.map(q=>q.opts.filter(x=>abs(x.d-170)<=w).length/16)), ...m(Q,q=>q.opts.map(x=>abs(x.d-170)<=w?q.base:x))}))
 const D=Q.map(q=>q.opts.map(z=>z.d)),expected=avg(D.map(avg)),sd=Math.sqrt(sum(D.map(ds=>avg(ds.map(x=>(x-avg(ds))**2)))))/Q.length
 let seed=734950,random=()=>{seed^=seed<<13;seed^=seed>>>17;seed^=seed<<5;return seed>>>28};
 const sim=Array.from({length:100000},()=>avg(D.map(v=>v[random()])))
 const rs=Q.flatMap(x=>x.rs)
 return {grid:Q.map(q=>q.opts.map(r=>r.d)),score:scores(rs),per:[0,1,2,3].map(i=>scores(Q.map(q=>q.rs[i]))),all:summary(Q),clean:summary(Q.filter(x=>!x.flag)),sd,range:[quant(sim,.025),quant(sim,.975)],bands,by,cost:[0,1].map(i=>sum(Q.map(x=>x.cost[i])))}
};console.log(JSON.stringify(analyze(t.input,t.src)))
