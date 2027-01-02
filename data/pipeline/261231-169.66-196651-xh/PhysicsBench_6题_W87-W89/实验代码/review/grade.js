// Only load the archived, trusted IRT routine. Answer files are never evaluated.
'use strict'
const fs = require('node:fs'), path = require('node:path')
const cache = new Map(), store = (k,v)=>cache.set(k,v), load=k=>cache.get(k)
const src = fs.readFileSync(path.join(__dirname,'../engine/base/frozen/grading.js'),'utf8')
if (require('node:crypto').createHash('sha256').update(src).digest('hex') !==
    'b369519d21e07b5d02b8661252d3c30fae3c94cf05d362ee3db3a7035be11ab6') throw Error('grading.js has changed')
eval(src)
const fit=eval(load('newfit')), weights=[15,25,20,25,15]
function score(code) {
  if(typeof code !== 'string' || !/^[012]{10}$/.test(code)) throw Error('invalid marks')
  return [...code].reduce((s,d,i)=>s+Number(d)*weights[i>>1]/4,0)
}
function metric(Y) {
  const obj=fit(Y), valid=!!(Number.isFinite(obj.d) && obj.a>0 && !obj.sep)
  return {...obj, valid, high:valid && obj.d>170, joint:valid && obj.b}
}
// At most 6.25 points for a one-level shift in a 25%-weight subscore.
// Use perturbations only to request an independent review, never as a score.
function sensitive(init) {
  if(!init.valid || Math.abs(init.d-170)<=1) return true
  for (let i=0;i<4;i++) for(const step of [-6.25,6.25]){
    const y=init.Y.slice()
    y[i]=Math.max(0,Math.min(100,y[i]+step))
    const z=metric(y)
    if(!z.valid || init.joint!==z.joint || init.high!==z.high) return true
  }
  return false
}
function grade({first,second=null}) {
  if (first.length!==4) throw Error('expected four independent answers')
  const a=first.map(score), init=metric(a)
  const review = {explore:false, select:!init.valid || Math.abs(init.d-170)<=1,
    joint:sensitive(init), wide:!init.valid || Math.abs(init.d-170)<=1.5, full:true}
  if (second===null) return {init,review}
  if (second.length!==4) throw Error('expected four additional grades')
  const b=second.map(score)
  return {init, review, final:metric(a.map((x,i)=>(x+b[i])/2))}
}
if (require.main===module) {
  const rows=JSON.parse(fs.readFileSync(0,'utf8'))
  process.stdout.write(JSON.stringify(rows.map(grade)))
}
module.exports={grade,metric,score}
