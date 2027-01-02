// Refit each group from mean model scores using the scoring routine archived with the questions.
const fs=require('fs'), path=require('path'), assert=require('assert');
const root=path.resolve(__dirname,'..'),read=(...p)=>fs.readFileSync(path.join(root,...p),'utf8');
const db=new Map(),store=(k,v)=>db.set(k,v),load=k=>db.get(k);
eval(read("engine","base","frozen","grading.js"));
const fit=eval(load('newfit')),data=JSON.parse(read('records','replay.json'));
assert.equal(data.length,50);
for (let x of data){
 const [w,t]=x.q.split('/');
 const q=JSON.parse(read(w,'config.json'))[t];
 x.branch=q.branch;
 x.clean=[0,1,2,3].every(i=>{
    const f=[w,'jobs','Solve'+i+t];
    return JSON.parse(read(...f,'job.json')).rc===0 && fs.existsSync(path.join(root,...f,'output','answer.txt')) && Buffer.byteLength(read(...f,'output','answer.txt'))>=500
 });
 assert(Math.abs(fit(x.y).d-x.d)<1e-9);
}
const groups=[];
for(const [i,label] of ['成功率','同相幅度','正交幅度','全部','四档完整交卷'].entries()){
 const rows=data.filter(a=>i===3||(i===4&&a.clean)||a.branch===i);
 const mean=k=>rows.reduce((s,x)=>s+x.y[k],0)/rows.length;
 const z=fit([0,1,2,3].map(mean));
 groups.push({label,n:rows.length,meanEDI:rows.reduce((s,x)=>s+x.d,0)/rows.length,high:rows.filter(x=>x.d>=170&&x.d<=175).length,joint:rows.filter(x=>x.joint).length,...z});
}
console.log(JSON.stringify(groups,null,2))
