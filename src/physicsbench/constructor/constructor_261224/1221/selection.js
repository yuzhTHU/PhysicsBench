// L6257
let initial=eval(load("ntable"))(Object.fromEntries(Object.entries(load('ndb')).filter(([k])=>k[1]=='1')));store('initial',initial);text(load('nshow'));eval(load('nshow'))(initial);let ix=initial.slice().sort((a,b)=>b.d-a.d).slice(0,13).map(v=>v.id);store('confirmids',ix);
