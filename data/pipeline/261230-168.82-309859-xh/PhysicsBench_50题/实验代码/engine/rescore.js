// Offline replay with the frozen estimator. Never reads or evaluates solver code.
const fs = require('fs'), path=require('path'), assert=require('assert');
const db=new Map(),store=(k,v)=>db.set(k,v),load=k=>db.get(k);
const root=path.resolve(__dirname,'..');
const f=(...p)=>fs.readFileSync(path.join(root,...p),'utf8');
eval(f('engine/base/frozen/grading.js'));
const fit=eval(load('newfit')), wt=[15,25,20,25,15];
const grade=c=>{assert(/^[012]{10}$/.test(c));return Array.from(c,(s,j)=>Number(s)*wt[j>>1]/4).reduce((x,y)=>x+y,0)};
const out=[];
for (const w of fs.readdirSync(root).filter(k=>/^W\d+$/.test(k)).sort()){
 for (const t of ['A','B']){
  if(!fs.existsSync(path.join(root,w,t,'results.json')))continue;
  const rs=JSON.parse(f(w,t,'results.json')), labels=JSON.parse(f(w,t,'anon.json'));
  const y=[0,0,0,0],inds=new Set();
  for(const [j,l] of Object.entries(labels)){
   const [a,r]=f(w,'jobs',j,'output','marks.tsv').trim().split('\t');
   assert.equal(a,l.blind);assert.equal(rs.rows[l.m]['r'+l.g],r);
   inds.add(l.m+'_'+l.g);
   const s=grade(r);assert.equal(s,rs.rows[l.m][l.g==1?'a':'b']);
   y[l.m]+=s/2;
  }
  assert.equal(inds.size,8);assert.deepStrictEqual(y,rs.all.Y);
  const z=fit(y),ok=Number.isFinite(z.d)&&z.a>0&&!z.sep;
  assert.equal(ok,rs.all.valid);
  if(ok)assert(Math.abs(z.d-rs.all.d)<1e-10);
  assert.equal(ok&&z.b,rs.all.joint);
  out.push({q:w+'/'+t,y,d:ok?z.d:null,joint:ok&&z.b,pair:fs.existsSync(path.join(root,w,'decision.json'))})
 }
}
fs.writeFileSync(path.join(root,'records/replay.json'),JSON.stringify(out,null,1));
console.log('replay',out.length,'matched, unpaired',out.filter(r=>!r.pair).map(x=>x.q))
