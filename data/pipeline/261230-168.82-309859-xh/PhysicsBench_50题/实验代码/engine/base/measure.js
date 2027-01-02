const fs=require('node:fs'),path=require('node:path')
process.chdir(__dirname)
const cache=new Map()
function store(k,v){cache.set(k,v)}
function load(k){return cache.get(k)}
eval(fs.readFileSync("frozen/grading.js","utf8"))
const fit=eval(load('newfit')),wt=[15,25,20,25,15]
function score(c){
 if(!/^[0-2]{10}$/.test(c))throw Error('code')
 return [...c].reduce((s,v,i)=>s+(+v)*wt[i>>1]/4,0)
}
const rows=JSON.parse(fs.readFileSync('scores.json')).map((x,i)=>{
 if(i!==x.m)throw Error("order")
 let a=score(x.r1),b=score(x.r2)
 return {...x,a,b,rated:(a+b)/2,flag:Math.abs(a-b)>=15||[...x.r1].some((r,j)=>Math.abs(+r- +x.r2[j])===2)}
})
if(rows.length!==4)throw Error("count")
const metrics={}
for(let k of ['a','b','rated']){
 const Y=rows.map(r=>r[k]),o=fit(Y),valid=Number.isFinite(o.d)&&o.a>0&&!o.sep
 metrics[k]={...o,valid,status:o.sep?'分离':Y.every(s=>s===Y[0])?'平坦':!valid?'不可识别或斜率非正':o.d<157||o.d>175?'外推':'锚点内',joint:valid&&o.b,mean:Y.reduce((a,b)=>a+b)/4}
}
fs.writeFileSync('results.json',JSON.stringify({rows,metrics,all:metrics.rated},null,2))
console.log(rows.map(x=>[x.model,x.r1,x.r2,x.a,x.b,x.rated,x.flag]),metrics.rated)
