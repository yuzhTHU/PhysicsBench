// L5803
let cases=load('nids').map((id,i)=>{let cr=['照录数值无证据','原解全保留','只保留完整建模和关键定性推理，无定量、验证、预测','原解全保留用'+al[i]+'同步变换','根据'+b[i]+'重写，未留独立正确依据'];let ix=[0,1,2,3,4].map(x=>(x*(1+(i%4))+i)%5);return [id,ix.map(x=>cr[x]),ix.map(x=>[0,100,40,100,0][x])]});store('nca',cases);text([al.length,b.length]);
