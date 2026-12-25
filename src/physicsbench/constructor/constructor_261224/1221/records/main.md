# 12 月 21 日 V2 主会话 · functions.exec

## L4742

```js
text([load("ids100")?.length,load("papers")?.length,load("pdfcmd"),load("publishmem"),load("fit100")]);text(await tools.exec_command({cmd:`pwd; which python3; ls /Users/harvey/.cache/codex-runtimes/codex-primary-runtime/dependencies/native/poppler/poppler/bin/pdftotext; python3 -B -c "import importlib.util as u;print([x for x in ['numpy','scipy','h5py','pypdf','pdfminer','requests','fitz'] if u.find_spec(x)])"`}))
```

## L4758

```js
text(load('papers').map(p=>p.slice(0,65)));text(load('ids20'));text(load('p20'));text((await tools.web__run({open:[{ref_id:"https://arxiv.org/list/physics.comp-ph/2025-11?show=100"},{ref_id:"https://arxiv.org/list/cond-mat.stat-mech/2025-11?show=100"},{ref_id:'https://epoch.ai/models/gpt-6-3-astra'}],response_length:"short"})).slice(0,900))
```

## L4763

```js
store("fetchlists",`import subprocess,re,html,concurrent.futures
def get(c):
 u="https://arxiv.org/list/"+c+"/recent"
 p=subprocess.run(["curl","-fsSL","--retry","2","--retry-all-errors","--max-time","18",u],capture_output=True)
 out=[]
 for t in p.stdout.decode().split('<dt>')[1:]:
  id=re.search(r'/abs/(\\d+\\.\\d+)',t)
  ti=re.search('list-title mathjax">(.*?)</div>',t,re.S)
  if id and ti:out.append(id[1]+' '+html.unescape(' '.join(re.sub('<.*?>','',ti[1]).split())).replace('Title: ',''))
 return c+'\\n'+'\\n'.join(out)+'\\n'
with concurrent.futures.ThreadPoolExecutor(4) as pool:
 for s in pool.map(get,['physics.comp-ph','physics.flu-dyn','cond-mat.stat-mech','physics.class-ph','gr-qc','quant-ph','physics.optics','nlin.CD','cond-mat.soft','astro-ph.DA']):print(s,flush=True)`)
await eval(load('p20'))(load('fetchlists'),'flnew',700)
```

## L4772

```js
store('drainnew',`async(k,t=1000)=>{let id=load(k+'id');if(id){let r=await tools.write_stdin({session_id:id,chars:'',yield_time_ms:t,max_output_tokens:1800000});store(k,load(k)+r.output);store(k+'id',r.session_id||0)}text([k,load(k).length,load(k+'id'),load(k).slice(0,270)])}`);await eval(load('drainnew'))("flnew",3000)
```

## L4779

```js
await eval(load('p20'))(load('fetchlists').replace('out=[]','out=[]\n print(c,len(p.stdout),p.stderr[:100],p.stdout[p.stdout.find(b"/abs/")-50:p.stdout.find(b"/abs/")+200],flush=True)').replace("['physics.comp-ph','physics.flu-dyn','cond-mat.stat-mech','physics.class-ph','gr-qc','quant-ph','physics.optics','nlin.CD','cond-mat.soft','astro-ph.DA']","['physics.comp-ph','gr-qc','quant-ph','physics.class-ph']").replace('"/recent"','"/new"'),'testnew',3000)
```

## L4786

```js
await eval(load("drainnew"))("testnew");text(load("testnew").slice(0,1450))
```

## L4790

```js
await eval(load('drainnew'))('testnew');text(load('testnew').slice(-420));text(load('fetchlists'))
```

## L4797

```js
store("listn", load('fetchlists').replace('"/recent"','"/new"').replace('list-title mathjax">','list-title[^>]*>').replace('pool.map(get,','[j.result() for j in concurrent.futures.as_completed([pool.submit(get,cat) for cat in ').replace("DA']):","DA']])]:").replace('for s in [j.result() for j in','for j in').replace(']])]:print(s',']]):print(j.result()').replace('"18"','"10"'));text(load('listn'));await eval(load("p20"))(load('listn'),'fl2',300)
```

## L4804

```js
await eval(load("drainnew"))('testnew');await eval(load("drainnew"))('fl2',1000);text(load("fl2").split("\n").filter(x=>x&&!/^\d/.test(x)))
```

## L4813

```js
let t=[...new Map(load('fl2').split("\n").filter(x=>/^2612/.test(x)&&!load("ids100").includes(x.slice(0,10))).map(x=>[x.slice(0,10),x])).values()];store('pooln',t);text(t.length);text(t.map((s,i)=>i+' '+s.slice(11,88)).filter(s=>!(/quantum (comput|circuit|classifi|error|learning|algorithm|information|gravity|network)|transformer|entangle|teleport|classical shadow|qubit|bell inequal|qudit|device.independ|crypt|survey|JWST|experiment|observat|detector|search for|photonic chip|fabricat|catalog|dataset|LLM|tutorial|bibliom|Review|deep learning|benchmark|machine learning|nonlocality|chaotic map for|stabilizer|correcting code/i.test(s))).slice(0,220).join('\n'))
```

## L4819

```js
let ti=[6,7,8,11,12,15,17,20,23,29,32,33,36,37,38,48,51,59,66,82,110,127,128,154,155,158,173,178,185,187,191,208,229,234],ci=[0,2,3,4,5,9,10,13,14,16,18,19,24,27,31,35,52,58,72,73,81,93,105,135,141,143,152,153,174,179,180,181,203];let s=[...ti,...ci].map(i=>load('pooln')[i]);store('n67',s);text(s.map((v,i)=>`${i+1} ${v.slice(0,10)}`).join(' '));store('pullnew',`async (ix,k)=>{let ids=ix.map(i=>load("n67")[i-1].slice(0,10));let cmd=eval(load("pdfcmd"))(ids).replace('"35"','"20"').replace('p.stdout).decode()','p.stdout).decode(errors="replace")').replace('val,flush=True','val+"__ENDDOC__",flush=True');let r=await tools.exec_command({cmd,sandbox_permissions:"require_escalated",justification:"能否在内存中读取本轮全新论文全文，核实研究目标、数据和复算条件，不保存文件？",max_output_tokens:1800000,yield_time_ms:500});store(k,r.output);store(k+'id',r.session_id||0);text([k,r.session_id,r.output.length])}`);await eval(load('pullnew'))(s.map((_,i)=>i+1),'batchn')
```

## L4828

```js
text(load('batchn'));text(load('n67').map((s,i)=>`${i+1} ${s.slice(11,61)}`).join('\n'))
```

## L4834

```js
await eval(load('drainnew'))('batchn',1000);text(load('batchn').slice(-190));text(load('batchn').match(/___PAPER___\d+\.\d+/g)?.length)
```

## L4857

```js
await eval(load('drainnew'))('batchn',1000);store("indexn",`(k='batchn')=>{let v=load(k).split('___PAPER___').slice(1);let bad=[];for(let raw of v){if(!raw.includes('__ENDDOC__'))continue;let j=1+load("n67").findIndex(t=>t.slice(0,10)===raw.slice(0,10));let t=raw.split('__ENDDOC__')[0].slice(11).replace(/curl: \\(\\d+\\).*?\\n|Syntax Warning: .*?\\n/g,'').replace(/\\s+/g,' ');if(t.length<300)bad.push(j);else store('DOC'+j,t)}text([v.length,bad])}`);eval(load('indexn'))()
```

## L4864

```js
text(load('batchn').slice(-700));text(load("n67").map((_,i)=>load("DOC"+(i+1))?.length||0))
```

## L4870

```js
// @exec: {"yield_time_ms": 10}
let ix=load('n67').map((_,i)=>i+1).filter(i=>!load("DOC"+i)||i===16);for(let n=0;n<ix.length;n+=8){let k='nn'+n;await eval(load("pullnew"))(ix.slice(n,n+8),k);while(load(k+'id'))await eval(load('drainnew'))(k,20000);eval(load('indexn'))(k)}
```

## L4893

```js
store('peekd',`(a,b,n=420)=>{for(let i=a;i<=b;i++){let v=load("DOC"+i);if(!v)continue;let p=v.search(/abstract\\b/i);if(p<0||p>2700)p=240;text(i+' '+v.slice(p,p+n)+'\\n')}}`);eval(load('peekd'))(1,16);eval(load('peekd'))(60,67)
```

## L4938

```js
let peek=eval(load('peekd'));peek(17,34,295);peek(35,59,275)
```

## L4944

```js
// @exec: {"yield_time_ms": 10}
store("nget",`async(urls,k,wait=500)=>{let code=\`import subprocess,concurrent.futures
def get(u):
 p=subprocess.run(["curl","-fsSL","--max-time","16","--retry","3","--retry-all-errors",u],capture_output=True)
 b=p.stdout
 if b.startswith(b"%PDF"):
  b=subprocess.run(["/Users/harvey/.cache/codex-runtimes/codex-primary-runtime/dependencies/native/poppler/poppler/bin/pdftotext","-","-"],input=b,capture_output=True).stdout
 return "___PAGE"+str(urls.index(u))+"__"+b.decode(errors="replace")[:6000000]+"___ENDPAGE"
urls=\${JSON.stringify(urls)}
with concurrent.futures.ThreadPoolExecutor(4) as p:
 for q in p.map(get,urls): print(q,flush=True)\`;await eval(load('p20'))(code,k,wait,1750000);while(load(k+'id'))await eval(load('drainnew'))(k,20000);for(let m of load(k).matchAll(/___PAGE(\\d+)__([\\s\\S]*?)___ENDPAGE/g))store(k+m[1],m[2]);text(urls.map((u,i)=>load(k+i)?.length))}`);await eval(load('nget'))(['https://vincentarelbundock.github.io/Rdatasets/datasets.csv','https://raw.githubusercontent.com/vincentarelbundock/Rdatasets/master/datasets.csv','https://raw.githubusercontent.com/dfm/kepler-tutorial/master/data/rv.csv'],'elistn')
```

## L4969

```js
let r=await tools.web__run({search_query:[{q:'NIST StRD nonlinear regression datasets original observed data Bennett5 Nelson Gauss Eckerle4 thermal expansion Thurber Roszman1 data source original paper'},{q:'Physics data sets historical measurement Planck Millikan Michelson Cavendish R data paper measurements original raw observations light speed laser data'}],response_length:'short'});text(r.slice(0,2300))
```

## L4985

```js
let t=load('elistn0').split('\n').filter(s=>/cavendish|newcomb|morley|michelson|light speed|speed of light|gravitation|hubble|galaxies|millikan|planck|[Pp]endulum|[Rr]utherford|[Ff]ranck|thermal expansion|star cluster|[Hh]ertzsprung|[Rr]adioact|[pP]hoton|[Ff]araday|[Pp]arallax|cosmic ray|[Gg]alileo|[Rr]esistivity|[Bb]lackbody|[Bb]oiling|[Dd]ensity of the earth|[Ss]pectral [Ll]ine/i.test(s));store('esn',t);text(t.map((x,i)=>i+x.slice(0,82)).join('\n'))
```

## L4991

```js
let t=load('elistn0').split('\n').filter(s=>/galaxy|[Ss]unspot|[Tt]hermal|[Ee]lectr(ic|on)|[Ss]pace [Ss]huttle|[Cc]hemical|[Ll]ightning| [Ss]tar[s ]|[Bb]rownian|[Mm]ercury|[Mm]agnetic|[Ss]urface [Tt]ension|[Tt]elescope|[Ss]olar |[Ss]peed of [Ss]ound|[Ss]uperconduct|[Ll]aser|aerodynamic|[Ff]luid|[Pp]hysics|[Ss]pectro|[Ss]peed of [Ll]ight|[Pp]ressure [Dd]rop|[Pp]olarization|[Ee]vaporation|[Ff]reezing|[Gg]eomag|[Dd]iffraction/i.test(s));t=[...new Set(t)];store('esnx',t);text(t.map((x,i)=>i+x.slice(0,74)).join('\n').slice(0,2600));text(load('esn')[4])
```

## L4997

```js
// @exec: {"yield_time_ms": 10}
let t=[3,4,7,10,8,6].map(i=>load("esn")[i]).concat(load('esnx')[28]);let u=t.flatMap(s=>s.match(/https[^"]+/g));store('erurls',u);await eval(load("nget"))(u,'erd')
```

## L5003

```js
// @exec: {"yield_time_ms": 10}
let names=['Bennett5','Thurber','Roszman1','Eckerle4','Nelson','Hahn1','Kirby2','Chwirut1','Misra1a','DanWood','MGH09','ENSO'];store("namesnst",names);await eval(load('nget'))(names.map(n=>'https://www.itl.nist.gov/div898/strd/nls/data/LINKS/DATA/'+n+'.dat'),'ens')
```

## L5010

```js
store("sn",`(i,r,n=2,m=300)=>{let s=load("DOC"+i);text([i,[...s.matchAll(new RegExp(r,'ig'))].slice(0,n).map(x=>s.slice(Math.max(x.index-55,0),x.index+m))])}`);let g=eval(load('sn'));g(5,'transition matrix|stationary distribution|discrete case',4);g(3,'quartic oscillator|quartic potential',3);g(35,'Stuart|Table III',4);g(38,'TABLE I|Tessari|coefficient of variation',3);g(57,'after three|θ =|square lattice',4)
```

## L5053

```js
for(let i=1;i<14;i+=2){let v=load('erd'+i).replace(/<[^>]*>/g,' ').replace(/\s+/g," ");text(v.slice(-650))}for(let j=0;j<12;j++){let v=load('ens'+j);if(v)text(j+v.slice(260,770).replace(/\s+/g,' '))}
```

## L5059

```js
// @exec: {"yield_time_ms": 10}
store('esearch',`async (pairs)=>{await Promise.all(pairs.map(async ([id,q])=>{let w=await tools.web__run({search_query:[{q}],response_length:'medium'});store("w"+id,w);text([id,w.split("\\n").filter(v=>v.includes("(http")).slice(0,3).map(x=>x.slice(-170))])}))}`);await eval(load('esearch'))([[22,"Cavendish 1798 Experiments density Earth table 29 experiments original text 5.48"],[23,"Michelson Experimental determination velocity light 1879 velocity 100 determinations table full text gutenberg"],[24,"Forbes boiling water barometer 1857 original Correspondence pressure observations 17 data 1846 Alps table Forbes"],[25,"Simon Newcomb velocity light experiments 1882 66 measurements 1882 paper time light"],[26,"Postman Huchra Geller Corona Borealis redshifts 1986 PDF"],[27,"Herschel on orbit gamma Virginis 1833 position angle binary stars 171 222 pdf"],[28,"Nelson 1981 accelerated dielectric breakdown strength data regression original paper NIST degradation"],[29,"Hubble 1929 relation distance radial velocity PDF data table 24 galaxies original text"],[30,"Geiger Marsden 1913 laws deflexion alpha particles table angle raw data wikisource"],[31,"Millikan 1913 Elementary Electrical Charge table measurements full text PDF"],[32,"J J Thomson cathode rays 1897 e m velocities tables text cathode rays data wikisource"],[33,"Hahn copper thermal expansion 1970 Standard reference copper NBS original article pdf 20 800"]])
```

## L5070

```js
let g=eval(load('sn'));g(1,'isolated defect|flow alignment|tumbling',3,320);g(7,'oscillator',2);g(9,'Hamiltonian of|H[Ss] \\(',2);g(10,'(γ =|Λ system|waiting time|temperatures)',4,300);g(25,'SNR|signal.to.noise',3);g(31,'metric|H\\(R\\)',3);g(33,'hopping',3)
```

## L5101

```js
// @exec: {"yield_time_ms": 1}
let urls=[22,23,26,29,30,31,32].map((id,i)=>load("w"+id).split("\n").filter(s=>s.includes("(http"))[[0,1,1,0,0,1,0][i]].split('(http').pop().replace(/^/,'http').replace(/#page=.*|\)$/g,''));store('nurls',urls);text(urls);await eval(load('nget'))(urls,'epap')
```

## L5108

```js
let g=eval(load('sn'));g(10,'κ = 0.9|T0 =|β0 =|ω0 =|γ0 =',3,350);g(9,'ω0 =|ωc =|TL =',3);g(1,'λ =|aligning parameter|Leslie|flow.align',3,280);g(29,'tri.?atomic|Nb = 3|three.bead',2);g(31,'H =|𝐻 =|𝑑𝑠2',3);g(33,'sinusoidal|cos\\(|t\\(x\\) =',3,290);g(28,'trial|ansatz',2);g(32,'Bardeen|Hayward',2)
```

## L5122

```js
let g=eval(load('sn'));g(10,'FIG. 2\\.|FIG. 3\\.',2,630);g(9,'FIG. 2:',1,440);g(1,'5.026',1,320);g(4,'FIG. 3\\.',1,480);g(27,'even charge|Zernike',1,240);g(32,'f˜\\(H0 \\) =',3,195);g(33,'modulation profile|Jj =|J\\(x\\) =',3,220)
```

## L5129

```js
let g=eval(load('sn'));g(1,'\\(30\\)|Ln \\(λ\\) =',2,430);g(4,'FIG. 4\\.',1,450);g(29,'fast modes|fast-mode energy',2,245);g(32,'focusing equation|Raychaudhuri',2,260);g(33,'Fig. 4|oscillations',2,220);g(10,'γ\\(|Jα|Γα',3,270)
```

## L5141

```js
for(let [i,q] of [[1,'Finally, for a given defect'],[33,'(17)'],[10,'(10)'],[29,'(20)']]){let t=load("DOC"+i),x=t.indexOf(q);text(t.slice(x-270,x+530))}for(let i of [3,4]){let t=load('epap'+i).replace(/\s+/g,' ');store("pe"+i,t);text([i,t.slice(0,290),[...t.matchAll(/table (?:i|v)/gi)].map(x=>x.index)])}
```

## L5154

```js
text(load("pe3").slice(2850,6090));text(load("pe4").slice(11780,12980));text(load("pe4").slice(24900,25910));text(load('DOC1').match(/.{0,110}(?:Mn \(λ\) =|κ = |bn \(λ\) =).{0,180}/g)?.slice(0,5))
```

## L5160

```js
// @exec: {"yield_time_ms": 50}
await Promise.all([[32,"https://en.wikisource.org/wiki/Cathode_Rays"],[31,"https://history.aip.org/exhibits/gap/PDF/millikan.pdf"],[22,load("nurls")[0]]].map(async ([n,u])=>{let w=await tools.web__run({open:[{ref_id:u}],response_length:'long'});store('epw'+n,w);text([n,w.length,w.slice(0,230)])}))
```

## L5172

```js
store("nT0",`T01｜二维不可压Stokes极限，u=(-ψ_y,ψ_x),ω=Δψ，取孤立缺陷相位Φ=mφ(m=±1)，局部近似h=u·∇Φ−ω，ω=2Im[(∂x−i∂y)²Δ⁻¹exp(iΦ)]+30[h+Δ⁻¹{h,Φ}]，括号为二维Jacobian。对受迫角谐波找有限局域耗散允许的最奇异涡量幂，假设匹配系数非零且无额外自由谐波。稀疏随机缺陷、核外平滑背景下求一阶与二阶空间差分绝对p矩的尺度谱及交叉阶。留验p=4,6，检验核心截断和边界尺度影响。
T02｜半径a刚球静止于无界不可压牛顿流，匀速远场U，无滑移，半径雷诺数R。研究阻力/Stokes阻力的渐近展开至R³，需给出所有对数项及有限部分、匹配和误差控制。预测R=.005、.01的值，以独立截断或流场积分验证三阶常数。
T03｜H=p²/2+x⁴，ℏ=1，能级n从0起。求大n的能量与单本征态⟨x²⟩到各自首个次领先量子修正（先保留转向点相位），对奇偶态是否需要不同的系数作判断，说明端点和渐近余项处理。预测n=25,60两量，独立对角化验证修正阶和符号，报告截断误差。
T04｜真空谐振伪模a与二能级的旋转系H=δσz/2+√(κ/4)(a†σ−+h.c.)，泄漏κD[a]，初态|e,0⟩，对输出X正交量同相探测；联合利用记录和末态原子，腔不可读。求δ=0时单位时间可取的经典记录信息加平均条件原子QFI，对探测效率1,2/3和κ=1,4优化单次测量时长。与快速腔极限比较，给出效率1/3的独立预测和误差检验。
T05｜N=80有序层级，i>1时以λᵢ按给定正权q在更小层级条件抽样，否则按q在全域重启，1必重启。求指定稳态p的驱动反演及可实现条件，比较均匀和qᵢ∝i^(-0.35)两种先验表示同一稳态的自由度及连续近似限制。研究pᵢ∝(i+2)^(-s)在s≥0完整可行域；另对qᵢ∝i^0.2、s=.85预测可行性及最紧约束，用独立有限矩阵核验。
T06｜单位圆周上独立生成元∂²的布朗粒子，相遇以概率p湮灭否则合并。初始位置0,.17,.46,.79。给出任意时刻幸存数分布和最后一次反应时刻CDF的可计算表达式，含终态。p=.4时预测t=.02与.1各分量，留验把.46改为.5的变化，用不同构造验证含碰撞边界及误差。
T07｜单位质量振子ω₀=3，两个同温独立高斯白热力，双边谱2γᵢ，γ=(.4,.6)。另有不含信号的记录，第一热力经1/(1+iω/2)后加独立单位白噪声。求离线与实时线性扣除的最小等效力噪声及位移谱，实时指当下力的因果估计，以有限带宽白噪声极限定义。求记录信息率与可去除噪声积分关系及其假设。改γ₁=.8，预测共振处剩余谱并以独立协方差方法验证。
T09｜驱动自旋H=σz/2+.02cos(Ωt)σx，L,R玻色浴以σx,σz耦合，正频裸速率.01ω exp(−ω/10)，温度.1,.2。做驱动旋波和二阶Born-Markov，略主值，周期平均；求浴得热随Ω∈[.8,1.2]的曲线，对保留和丢弃近简并跃迁干涉作比较及有效性判断，检验功率平衡。独立预测Ω=1.01时交换两浴温度的流向与大小并交叉验证。
T10｜Λ原子能级(0,0,1)，从激发态到两基态有等强度热跃迁。下跃速率矩阵为2π·10⁻³ exp(−1/20)(1+n_B(1,T))乘对角1非对角κ的实对称矩阵，上跃按细致平衡，无其他耗散。初始T=5 Gibbs态，接入T=1浴，平均能量首次达到T=2.5热平衡值时换入2.5浴。κ=0,.5,.95求换浴时刻、随后能量偏差极值和时间，鉴别相干与经典慢模解释，分析κ→1和κ=1的区别。留验κ=.8，用密度矩阵独立核算。`)
```

## L5190

```js
text(load('epw32').split('\n').filter(s=>/air |hydrogen |gas |Table |TABLE /.test(s)).slice(-9).join('\n').slice(-1600));text(load("pe4").slice(12920,14730));text(load('pe3').slice(1360,2830));text(load('DOC29').match(/.{0,50}fast.{0,135}/ig)?.slice(0,4));text(load("DOC25").match(/.{0,90}(?:point dipole|permittivity|Fig. 2).{0,140}/g)?.slice(0,4));text(load('DOC33').match(/.{0,40}(?:N = 4|N = 2).{0,75}/g)?.slice(0,3))
```

## L5196

```js
let w=load('epap1').replace(/<[^>]*>/g,' ').replace(/\s+/g,' ');store('mic',w);text(w.slice(-2800));text(load("epw32").slice(-1110));text(load('pe4').slice(14725,15300));text(load('DOC29').match(/.{0,45}arcsine.{0,95}/ig)?.slice(0,2))
```

## L5202

```js
let t=load('mic');text(t.match(/.{0,85}(?:299850|299,850|299\.850|299[89].. |299 8).{0,150}/gi)?.slice(0,5));text(load("erd2").slice(0,134));text(t.match(/.{0,40}(?:kilometers in vacuo|vacuum|reduction to a vacuum|correction for ).{0,125}/ig)?.slice(-8));text(load('DOC29').match(/.{0,75}(?:nDIC|FIG. 6).{0,145}/g)?.slice(0,4))
```

## L5218

```js
store('nT1',`T11｜二维无限平衡流体的密度扰动n满足∂ₜn+∇·j=0,j=−(σ/χ)∇n+ξ，噪声为2Tσδᵢⱼδ²(x−x′)δ(t−t′)的零均值高斯场。T=2,σ=3,χ=4。用势场建立逐构型守恒的局域理论，处理冗余和零模，给出非零k密度和纵横电流的双边谱及瞬时项，傅里叶正变换无因子。预测k=1.6,ω=.7，以原方程及密度频率积分核查。
T13｜无限三维无重力液体，均值c满足∂ₜc=Δc，初值为单位球示性函数经热扩散10⁻⁴后分布。涨落u初值零，∂ₜu=Δu−v·∇c，速度协方差为(δᵢⱼ+r̂ᵢr̂ⱼ)δ(t−t′)/(4πr)，r是点距。求S(k,t)=E|∫u(x,t)e^(−ik·x)d³x|²长波首项和物理来源，判定谱峰演化。算t=.01,1后预测.1峰值与峰位，以独立求积和加密验证。
T14｜z(θ)=eⁱᶿ+q e⁻ⁱᶿ，0≤q<1，Z_N(q)=∫∏ᵢ[|z′(θᵢ)|dθᵢ/(2π)]∏ᵢ<ⱼ|z(θᵢ)−z(θⱼ)|²，全圆积分。求log[Z_N(q)/Z_N(0)]大N形变响应，小q展开至四阶，说明N依赖及极限依据，辨析弧长与相互作用贡献。预测q=.18的极限值，估计余项，独立有限N=8,16,32验证。
T16｜G=ℤ₇，参考A非简并电荷{0,1,3}，系统S为{0,1,2}，U_X(g)|q⟩=exp(2πigq/7)|q⟩，|g⟩_A=Σₐexp(2πiga/7)|a⟩/√7。允许任意系统矩阵M对应的Σ_g |g⟩⟨g|⊗U_S(g)MU_S(g)†及其线性组合和有限乘积。判定可区分的总电荷扇区、代数复维数，给出一般电荷子集判据。预测A换成{0,1,2,3,4}的变化，显式矩阵闭包验证。
T17｜六站点无自旋费米链，H=Σⱼ(−4aⱼ†aⱼ₊₁+aⱼaⱼ₊₁+h.c.)−μΣⱼnⱼ，分别开放和周期。演化−i[H,ρ]+Σⱼγⱼ(aⱼρaⱼ†−{nⱼ,ρ}/2)，各γ=.2。求稳态对μ的量子Fisher信息，解释单粒子谱近交叉何时产生灵敏度峰。求μ∈[−6,6]最高峰位置与峰高，预测只改γ₁=.4后μ=1.3的信息量，由稳态保真度差分和步长检验核验。
T19｜|0⟩至|12⟩内α=.8，归一化目标偶猫态|ψ⟩∝Σ_{n偶}αⁿ|n⟩/√n!。以真空环境透射率η的纯损耗通道作用于目标生成⟨n⟩和⟨(a²−α²)†(a²−α²)⟩，a是截断降算符。仅依据这两项精确观测求任意同空间未知态的最紧保真度⟨ψ|ρ|ψ⟩下界，解释瓶颈。算η=.8,.95，预测.88，给可行态与独立下界证书差<10⁻⁴。`)
store("nT3",`T25｜真空中厚d、ε=1+2/(1−ω²−iγω)薄膜，法向点偶极距膜d/2，对侧d/2成像，准静电。比较表面共振驱动的因果衰减脉冲及等能量长单频探测后反卷积。接收复场有时空白噪声，单边时间总驱动能量1，单位横向模式噪声谱10⁻⁸，d=1。建立可辨分辨标准，优化衰减与采样，判断实际增益及其限制。γ=.04,.02建模，预测.01，以传递积分和噪声传播核验并说明滤波带宽。
T27｜半径1圆形入瞳、轴上平面波，入瞳振幅A(r,φ)=1+.15r²cos2φ，焦平面理想相位exp(iℓφ)，再成像经半径.85同心光阑。标量Fraunhofer，无截断焦面。求任意正偶数荷ℓ的光阑内复场和相对入射总能漏光，说明孔径对称性对消光的限制。预测另加.1r⁴cos4φ后ℓ=2,4,6漏光，以独立传播检查采样收敛。
T28｜不可压缩平面应变neo-Hooke半空间，均匀远场主伸长λ,1/λ，自由表面无摩擦自接触。固定接触长度2和端点，寻求可容许有限折痕试探族，给出强极小性丧失的可复算上界及接触口切向残差，判断能否构造更低能映射。预测λ=.637554的能量变化，以独立面积及能量积分、加密验证。
T29｜二维自由端Nb珠刚性极限链，Nb−1个伸缩自由度中一支相干简谐振动能量E，初相均匀，其余冻结。慢运动与有效90个二次热库自由度共享热能9，等微正则，整体平移可动。求瞬时分子总动能分布、前两矩，比较正则极限，判定用矩反推自由度的偏差。Nb=3,7取E=1,4，预测Nb=5,E=3，多初相独立抽样核验。
T30｜薄壳内Minkowski、外Kinnersley光子火箭，外部出射坐标ds²=−(1−2m/r−2arcosθ−a²r²sin²θ)du²−2dudr+2ar²sinθdudθ+r²dΩ²，m=1−.02u,a=.001sin²(πu/5)，0≤u≤5。初始静止半径5，内壁赤道环自由落体且乘客静止。建立诱导度规连续的轴对称匹配，确定首个非球形量与可判定性，预测u=2.5的形状并复验两侧度规残差。
T31｜ds²=−Fdt²+F⁻¹dR²+HᵃR²dΩ²，H=1+P/R，F=(1−2μ/R)H^(−a)，P(P+2μ)=Q²/2，0<a≤2，μ>0。求外区光环、稳定性、临界碰撞参数及任意静止观测者阴影角，处理光环内外分支。固定ADM质量而非μ，判断固定Q/M=1时阴影在a上的趋势。预测M=1,a=1.3,R=10及R=2的角半径，独立射线检验。
T32｜双零球对称系统沿任一径向仿射零测地线有Rₗₗ=8πG f′(H)Tₗₗ，Tₗₗ>0，1−(∇r)²=r²f(H)。局部H及两股正通量可自由给定，ℓ²f=d(1−d)/(1+d)²,d=ℓ²H≥0。求未来双负膨胀跨越双零至双正的局部必要与充分条件，临界r/ℓ及分支，区分全局结论。对比ℓ²f=d/(1+d)，预测r=4ℓ下允许根并独立做局部Taylor验证。
T33｜半填充无自旋自由费米环，H=−Σ[1+A sin(2πnj/N)](cⱼ†cⱼ₊₁+h.c.)，周期，N=4m，0≤A<1固定，n为固定非负整数。提取基态总能中扣除体项后的首阶有限尺寸系数，解释几何起源及仅按传播时间重标是否足够。A=.5，n=0,2,4,6求符号和系数，预测A=.4,n=3，以独立单粒子谱和尺寸外推验证。
T34｜渐近平坦亚极端Kerr–Newman黑洞，M=1,a≥0,电荷Q。求赤道外区顺行因果圆周的最短无穷远坐标周期（光速极限）和实现半径，比较同轨道定t圆周固有周长，给出全参数域比值最优下界、趋等条件与极端次序。预测(a,Q)=(.8,.5),(.6,.8)结果，用独立数值极值和视界极限检验。`)
```

## L5235

```js
store("nT2",`T20｜信号S、闲置光子I、障碍B和吸收标记A初态(|00⟩+eⁱᵠ|11⟩)SI/√2⊗(√(1−p)|0⟩+√p|1⟩)B⊗|0⟩A。仅S=B=1翻转A，随后X基测S。求吸收概率、保留A=0忽略I与按I的X结果分组的条纹、相位及可见度；按幸存路径先验求仅测B无歧义区分路径最大成功率及其与对比度关系。算p=.25,.75，预测p=.6、φ=π/3联合探测概率，用四比特枚举验算。
T21｜N比特初态(|0⟩^⊗N+|1⟩^⊗N)/√2，各自独立概率p作用exp(iθZ/2)，否则X exp(i bθZ/2)，分支记录不可见。求θ=.37输出对θ的量子Fisher信息，推导有限N表达与大N主阶，识别p,b改变标度的条件，秩变用该点对称对数导数。先p=.6,b=−1和−1.5，预测p=.7,b=−.5,N=7，以矩阵谱分解核验。
T22｜真空两味中微子混合角.58rad。ℏ=c=1，E^γ=A m^γ+B|p|^γ，A,B>0,γ>1。要求静能m，无质量群速1，低动量动能首项Dα|p|^α，1<α≤2。确定参数及同能超相对论两态振荡概率。各α调质量幂差使1300km最高能量转化峰在2.674GeV，算α=2,1.8随后两峰位置与峰高，预测α=1.65,810km第二峰，用两分量传播扫能验证。
T23｜三维平衡双自旋弱耦合BCS气体，ℏ=kB=Tc=1，ξ=p²/(2m)−μ，E=√(ξ²+Δ²)，Δ=3.06√(1−T)。残余相互作用g∫ψ↑†ψ↓†ψ↓ψ↑d³x，g非零，仅保留准粒子四次项，μ/T→∞，能量积分用常态密度，动量守恒取费米面。黄金律构造各向同性自旋对称线性碰撞算符C，δf=f(1−f)h，∂ₜh=−Ch。求⟨ξ/E,C⁺ξ/E⟩临界主阶及控制模式，权f(1−f)dξ，排除守恒模。预测T=.9975与.99响应比，以加密离散检验。
T24｜真空单位厚板ε(s)=1+2/(s²+.04s+1)，s为拉普拉斯变量。二维准静电，物、像平面各距板半单位。物平面入射势δ(x)tⁿexp[−(.02+i√1.9996)t]，t≥0，此前为零。求像平面点扩散函数，带宽定义为从大波数向下首次达到零波数幅度一半的正波数。求晚时主阶和中心强度半高全宽演化，算n=1,t=40,80，预测n=2,t=120，用独立时域演化及积分加密核验。`)
store('nTH',Array.from({length:4},(_,i)=>load('nT'+i)).join('\n'));text(load('nTH').split('\n').length);store('sendmemn',`async(k,s)=>{let h=load("publishmem").replace("text(r);return r.session_id||0","store(k+'name',r.output.split(' ')[0]);text(r);return r.session_id||0");store(k,await eval(h)(s))}`);await eval(load('sendmemn'))("memthn",load('nTH'))
```

## L5269

```js
store("nC",`C01｜无量纲平面示踪粒子ṙ=b+u，b=(sinh y,−η sin x)/(cosh y−η cos x)，η=.5。从(0,0)到(2π,0)，横坐标不回卷，代价∫|u|²dt。短时最省能路径怎样偏离直线？求长度相对直线首个非零渐近项，在T=.01,.1,1计算长度与代价，说明如何排除明显非最优驻解。预测T=.5的中点纵坐标、长度和代价，以网格加密及短时估计核查，报告边界残差。
C03｜45°旋转浅水一阶半离散模型，科氏频率与网格角距乘半径为1，波速2。Dₓ、Dᵧ为单位网格中心差分分别除以σ=cos45°、1，Δₓ、Δᵧ为不缩放二阶差分，A=Δₓ/σ+Δᵧ。ḣ=Ah−2(Dₓu+Dᵧv)+b(Dᵧu−Dₓv)/2，u̇=Au−2Dₓh+v+bΔₓv/4，v̇=Av−2Dᵧh−u−bΔᵧu/4。对exp[iθ(j+k)]模，比较b=0、1下慢模衰减时间及快模频率相对无耗散连续方程的误差，算θ=.2、.5，预测θ=.8；用时间演化检验模态判别。
C04｜半径2 mm连接管每秒转移60 mL，入口伸长率ε=Q/(πr³)，伸长应力3^((1+n)/2)Kεⁿ，表面张力55 mN/m。(K,n)按SI为(2.5,.553)、(64.1,.258)。起始气泡半径19.3 mm。每冲程每泡最多分裂一次，概率1−exp[−4(u−arctan u)/(3n)]，u=√max(Ca/0.5−1,0)，Ca为应力乘半径除以表面张力。两子泡体积分数X和1−X，X服从Beta(4,4)。求停止破碎的半径界及20、50冲程后按期望数目加权的平均半径和变异系数。预测(189.4,.150)第35冲程两量，检验总体积和离散误差。
C08｜L格点开链单粒子哈密顿量仅对角元j^s（从1起）和最近邻跃迁−1。s=.3,.5,.7。判断本征态占据多少格点，从局域传播条件估计体内态允许区间及宽度随L的变化。对归一态算I=Σ|ψⱼ|⁴，按I升序取零基[.6L,.8L)求均值。在L=400、600、800、1000以等权对数拟合提取有效指数，解释与宽度估计的差异。预测L=1200均值，再独立求谱核验并报告偏差。
C17｜线性刚性转子E_J=BJ(J+1)，m=0，初态在|0⟩、|2⟩子空间。两瞬时脉冲各施exp(iPₖcos²θ)，P₁+P₂=2.67268，间隔τ以T=2πℏ/(6B)为单位。以所有逻辑初态中末态离开子空间最大概率衡量泄漏。比较单脉冲与等分双脉冲τ=1.06T的泄漏，求等分时[1,1.12]T最佳间隔。再令P₁占40%或60%，τ=1.06T，预测两者泄漏及初态(|0⟩+i|2⟩)/√2的末态|0⟩概率，解释能否辨别顺序，验证角动量截断。
C18｜量子电池开链N个双自旋单元，H=−hΣ(Z_Ai+Z_Bi)−2kΣX_Ai X_Bi−gΣ_{i<N} X_Bi X_A(i+1)，X、Z泡利矩阵，h,k,g正。以最高和次高本征值差衡量充满电态的谱隙。求无限链临界耦合g_c(h,k)及两侧有限开链隙的标度。h=k=1，临界点N=40、80、160、320等权对数拟合动力学指数。预测N=100且g=.4,.5,.6三组隙，用少单元全谱交叉检验并说明精度。
C19｜两个玻色腔H/ℏ=w(a†a+b†b)+T(a†b+b†a)+S(a†b†+ab)，单位2π GHz。w=4.94，全外耦合能量衰减率κₐ=13.2、κᵦ=.002，T=√(κₐκᵦ)/2，S=Td/[2(w−d)]。c_out=c_in−√κ_c c。仅微波b的+w窄带输入平均光子数4的相干态，其余含负频边带为真空。求光学a同频功率增益、真空输入时输出光子数、仅补偿相位后相对目标同幅相干态的失真1−⟨α|ρ_out|α⟩。比较d=0、.5、1，预测d=.75，检验稳定性及输出对易关系。
C23｜偶数边长L开边界方格初态Z本征值σ=(-1)^(x+y)，坐标从0起。重复三轮，每轮先各近邻按时序CX、靶位Rz(.30)、CX，坐标较小端控制，先横后纵，同向偶起点先行。再各点H、Rz(.35)、H、Rz(.15)。Rα(θ)=exp(−iθσα/2)。每门后每输出独立Z错误，CX每输出概率p，单比特门.1p。求末态空间平均σ⟨Z⟩在p=0处导数，分解边界与内部贡献，算L=6、8、10和无限极限。把逐点序列换成Rx(.35)、Rz(.15)，仅这两门各取.2p。预测两方案L=12和无限极限，说明等总错误权重是否保证同响应。
C32｜x=0…L、y=−L/2…2047+L/2格点上，用NumPy default_rng(seed).random((L+1,2048+L))按x、y升序一次生成固定能量。每步t=0…2047，路径两端高度均t，每列高度增量−1、0、1，选沿途总能量最低路径。相邻两步雪崩面积为新旧高度差的梯形积分。仅用当前路径，比较两指标预测未来五步有面积≥L^(5/3)/2事件的能力：全路径高度标准差、两端各L/8段右端平均斜率减左端平均斜率。较大值高风险、平分并列，报L=64、128和种子41、42各正例数与ROC AUC，解释差异，预测种子43再验，排除未来不足五步者。
C33｜静态球对称ds²=−fdt²+dr²/f+r²dΩ²，外黑洞视界r+=1，内视界r−=.73，(rf)′=1−r²ρ，ρ=3(.135)²[1+C r^(−3(1+A)(1+b))]^(1/(1+b))，C>0。甲(A,b)=(.1,1)，乙b=.5、0<A<.3。调整两者C与乙的A使两视界及内视界表面引力相同。求外部不稳定圆光轨半径和坐标时间径向扰动增长率λ，判断衰减估计λ/2与内视界表面引力之比是否超过1/2。改r−=.75重新匹配并预测，给视界残差和稳定性检验。`)
```

## L5312

```js
let w=load('mic');let xp=w.indexOf("114.85 0.300");let y=w.slice(xp,xp+15600);let vv=[...y.matchAll(/(\d{2,3}\.\d\d) (?:\d\d\.\d{2,3}) (?:0?\.\d{4,5}) (299\d{3}|300\d{3})/g)];text([vv.length,vv.slice(-5).map(x=>x[0]),y.slice(9300,9480)]);text(load("erd2").split('\n').slice(-7));text(load('pe4').slice(15208,16125));text(load('nTH').split("\n").map(t=>t.slice(0,3)))
```

## L5320

```js
let w=load("mic");let t=w.slice(w.indexOf("114.85 0.300"),w.indexOf('64.32 33.205')+29);let r=[...t.matchAll(/(299\d{3}|300\d{3})/g)];text(r.length);text(r.map((v,i)=>[i+1,t.slice(v.index-25,v.index+6)]).filter(v=>!v[1].includes("257.")).slice(0,30));text(load('erd2').trim().split('\n').slice(1).map(v=>v.split(',')[1]).join(' '));text(load('pe4').slice(14620,15250))
```

## L5326

```js
let w=load("mic");let t=w.slice(w.indexOf("114.85 0.300"),w.indexOf('64.32 33.205')+29);let r=[...t.matchAll(/(299\d{3}|300\d{3})/g)].map(x=>+x[1]-299000);store("micr",r);text(r.map((x,i)=>x==load('erd2').trim().split('\n')[i+1].split(',')[1]?null:[i+1,x]).filter(Boolean));text(r.reduce((a,b)=>a+b)/100)
```

## L5333

```js
store("nC2",`C12｜1μm周期方形间距42nm的n×n方阵，i,j从0起。条纹j偶为FM，棋盘i+j偶为FM，其余AFM。SI制C(.032I+8πQẑ×)Δr=FΔt+√(2k_BT C·.032Δt)ξ，FM/AFM的Q为1/0，C=4π10⁻⁷×580000×10⁻⁹/221100，T=10K。最小像成对排斥力5.52pN·K₁(r/30nm)，3nm内线性降至原点零，180nm起截断。步长10fs，每组重置NumPy default_rng(41)，每步按i,j,x/y顺序抽标准正态。n=7两排布求.05ns未回卷分种均方位移；每ps采样，初始严格在AFM轴对齐包围矩形内部的FM有多少从未出当时矩形（边上不算出）？预测n=9，结合无相互作用迁移率解释，仅讨论固定轨迹及其局限。
C24｜100格点SSH开链iȧ=Ha，H仅实对称最近邻项。自1编号，奇偶键基准耦合分别cosθ、sinθ，各键独立叠加固定随机量。比较甲加μ、乙加|μ|，μ服从N(0,.1²)。初态仅第一格幅度1。Iⱼ=|aⱼ|²，求t→0⁺时gⱼ=E[Iⱼ²]/E[Iⱼ]²的空间增长规律，解释交换强弱键顺序哪些格点可辨。算θ=.2π、.3π第5、6、20格，预测θ=.25π对应值。用独立传播或采样检验，说明极小强度误差控制。`)
store("nE",`E06｜同一未分辨瞬变，经本地标准星和仪器颜色项校正到Johnson–Cousins，以下相对日/仪器/B/V，括号末位1σ，仪器残余零点可能相关。7888.47 T60 13.32(2) 13.13(1)；7892.41 M70 13.25(3) 12.89(2)；7892.52 S100 13.20(2) 12.86(1)；7923.45 T60 14.22(2) 13.19(2)；7982.53 T60 15.16(2) 13.59(1)；7990.48 T60 15.45(4) 13.81(1)；7992.49 C60 15.48(2) 13.88(1)；7992.58 S60 15.54(4) 13.88(1)；7995.45 T60 15.76(3) 14.02(1)；8004.29 C60 16.48(2) 14.77(1)；8005.37 C60 16.61(2) 14.90(1)；8006.32 C60 16.75(2) 15.03(1)；8007.26 C60 16.88(3) 15.15(1)。研究光度变化时间尺度与颜色演化，量化仪器造成表观变化的可能性。独立检验解释，预测8008.30、8009.25日C60的V及不确定度，说明外推何时可能失效。
E11｜406mm反射镜Clear，暗场平场已校正，5颗邻近APASS星转V，空气质量1.00–1.03。初始40张合成未检出，注入回收半完备限约19.4等。随后20秒单帧抽样相对日/星等(末两位1σ) .23376157/18.95(39) .23439815/18.95(19) .23525463/19.41(42) .23614583/19.14(33) .23734954/19.17(24) .23850694/18.90(25) .23974537/18.93(21) .24052083/18.53(20) .24129630/19.01(23) .24208333/18.46(16) .24318287/18.83(22) .24446759/18.63(30) .24550926/18.39(14) .24672454/18.47(17)。后续V观测1.0765/14.94(02)、1.0992/14.93(01)、1.1401/14.89(02)、1.3134/14.95(03)。早期信号能否用随机波动解释、单一速率能否延续至次日？量化校准偏差需多大才会改变判断，独立验证并预测.24938657、.25077546、.25103009的单帧星等及不确定度。
E13｜激光闪光装置记录平板背温，用室温厚度和特征时间得表观热扩散率，未校正尺寸。温度°C/表观值(10⁻⁶ m²/s)。各向同性石墨 23/87.91 100/64.83 199/47.33 300/36.88 400/30.05 601/22.35 806/18.27 1001/15.60 1198/13.71 1400/12.27 1601/11.18；钼 23/55.22 101/51.55 201/47.74 301/45.19 402/42.89 600/39.74 800/36.97 1000/34.55 1205/32.15 1400/29.29 1599/26.65。另测从23°C起平均线膨胀系数(10⁻⁶/K)，400/800/1200/1600/1800°C石墨4.776/5.321/5.648/5.974/6.197，钼5.540/5.791/6.151/6.652/7.069。系数相对扩展不确定度10%，扩散率约3–5%，均k=2。两材能否共享同一归一化温度响应？几何变化是否足以解释差异？自行划分温区检验模型，预测1799°C两试样仪器读数与尺寸修正值和不确定度。
E23｜旋转镜测光速，按时间排序各次空气测值减299000 km/s为 ${load("micr").slice(0,96).join(' ')}。编号从1起，4,5,89–92转频约193Hz，余约257Hz。装置共同温度修正+12 km/s，空气到真空+80 km/s。辨认时间漂移和转速效应的可分程度，独立检验稳健性，给真空速度估计、随机不确定度与系统局限。预测后四次依次193、129、96、64Hz的未修正读数及预测范围，判断能否由此证明各转速等效。
E30｜窄束同能α粒子在薄银箔上散射。首批角度°/无箔及有箔每分钟闪烁数：150/.2/4.95，135/2.6/8.3，120/3.8/10.3，105/.6/10.6，75/0/28.6，60/.3/69.2。该批源强为初始.683，总约2500次闪烁，逐点时长未知。另有同类银箔经本底、衰变、孔径修正的相对率（归一独立）：150/22.2，135/27.4，120/33，105/47.3，75/136，60/320，45/989，37.5/1760，30/5260。两批可共享角律，不能假定误差独立。小角束宽修正可达20%。推断与中心作用相容的散射角律和有效指数，辨析系统偏差与可识别性，跨批核验，预测第二批22.5°与15°的相对率及不确定性。`)
store("nCE",[load('nC'),load('nC2'),load('nE')].join('\n'));await eval(load('sendmemn'))('mec',load("nCE"))
```

## L5346

```js
let r=load('nTH').split('\n').filter(s=>!['T07','T09','T25','T28','T30','T32'].includes(s.slice(0,3))).map(t=>t.replace('（先保留转向点相位）','').replace('单位圆周','周长1的圆周').replace("自由度及连续近似限制","驱动解唯一性及连续近似限制").replace("稀疏随机缺陷","均匀独立随机取向缺陷，固定稀疏密度，核径≪差分长度≪缺陷间距，方向和位置平均，考察速度").replace("同相探测","理想零相位同相探测，估δ，单次重复无开销").replace("相遇以","每次相遇独立以").replace("否则合并","否则合并仍以原生成元扩散").replace("按细致平衡","以同矩阵乘exp(−1/T)").replace("相干与经典","原能级标记基的相干与经典").replace("双边谱","单位时空体积纵横标量双边谱").replace("谱峰演化","S自身全局峰演化").replace("大N形变","固定q先取大N的形变").replace("可区分的总电荷扇区","中心投影能区分的总电荷扇区（|g⟩不要求正交归一）").replace("和周期。","和周期a₇=a₁。").replace("联合探测概率","幸存条件下S,I的X测量四个联合概率").replace("大N主阶","固定θ,p,b大N主阶").replace("第二峰","从高能起第二峰（仅用超相对论首阶）").replace("临界主阶","临界主阶指数").replace("中心强度半高全宽","中心|势|²首对交点半高全宽").replace("入射总能","入射总能（传播幺正，整体相位任意）").replace("慢运动与","独立相干相位，刚链全部平移转动及弯曲慢动能与").replace("P(P+","P>0，P(P+").replace("M=1,a","M=1,Q=1,a").replace("角半径","暗区角半径").replace("扣除体项","扣除热力学极限能量密度乘N").replace("比值最优","周期除周长比值最优").replace("(.6,.8)结果","(.6,.8)另作极端外区下确界结果"));store('ntr',r.join('\n'));store('nblall',load('ntr')+'\n'+load('nCE'));text(r.length);await eval(load('sendmemn'))('mboth',load('nblall'))
```

## L5398

```js
await Promise.all(['mec','memthn'].map(eval(load('release'))));text(load('ntr').split('\n').filter(x=>/T0[156]|T31/.test(x)))
```

## L5417

```js
text(load("ntr").split('\n').slice(-1));text(await tools.clock__curr_time({}));text(load("irt"))
```

## L5458

```js
let a=load('nblall').split('\n').map(v=>v.replace('M=1,Q=1,a≥0,电荷Q','M=1,a≥0,电荷Q可变').replace('量化仪器造成表观变化的可能性','量化若仅靠仪器换台解释需要的常量偏移，与可用跨仪器对照核查，区分无法约束的时间漂移，不要求概率').replace("相对率及不确定性","相对率，报告不同模型/拟合区间下的预测范围并指出不可辨的误差，不要求唯一置信区间"));store('nall',Object.fromEntries(a.map(x=>[x.slice(0,3),x])));text(a.filter(x=>/^(T34|E30)/.test(x)));text(load('scoresfinal'))
```

## L5464

```js
await eval(load("sendmemn"))('nre',["T34","E06","E30",...Object.keys(load('nall')).filter(v=>v[0]=='C'),"E11","E13","E23"].map(v=>load('nall')[v]).join('\n'))
```

## L5473

```js
store("np",`async (code,k='nnum',wait=9000)=>{let r=await tools.exec_command({cmd:"OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 python3 -B -c "+ "'"+("import numpy as np,math,scipy.linalg as la,scipy.optimize as opt\\nnp.set_printoptions(precision=7)\\n"+code).replaceAll("'","'\\\\''")+"'",max_output_tokens:4000,yield_time_ms:wait});store(k,r.output);store(k+"id",r.session_id||0);text(r.output.slice(0,2500));if(r.session_id)text(r.session_id)}`)
store("nrefa",`for m in [1,-1]:
 n=1 if m==1 else 3
 t=np.poly1d([1,0]);v=t+2
 print('T01',np.roots((t*t-n*n)*(v*v-n*n)+30*(t*t-n*n+m*t)*(v*v-n*n-m*v)))
for L in [260,400]:
 x=np.diag(np.sqrt(np.arange(1,L)/16),1);x+=x.T
 p=np.diag(np.sqrt(np.arange(1,L)*4)*1j,1);p+=p.T.conj()
 H=p@p/2+np.linalg.matrix_power(x,4)
 w,u=la.eigh(H.real);print('T03',L,[(w[i],sum((x@u[:,i])**2)) for i in [25,60]])
j=np.arange(2,81)
for a in [0,-.35,.2]:
 q=np.arange(1,81.)**a
 # p_(j-1)/q_(j-1) - p_j/q_j = lambda_j p_j/Q_(j-1)
 hi=np.log((1+q[1:]/np.cumsum(q)[:-1])*q[:-1]/q[1:])/np.log((j+2)/(j+1))
 lo=np.log(q[:-1]/q[1:])/np.log((j+2)/(j+1))
 lam=np.cumsum(q)[:-1]*(((j+2)/(j+1))**.85/q[:-1]-1/q[1:])
 print('T05',a,lo.max(),hi.min(),j[hi.argmin()],lam.max(),j[lam.argmax()])
for k in [0,.5,.8,.95,1]:
 def R(t):
  b=np.exp(-1/t);g=2*np.pi*.001*np.exp(-.05)/(1-b);p=g*np.array([1+k,1-k]);return np.array([[-2*g,*(p*b)],[p[0],-b*p[0],0],[p[1],0,-b*p[1]]])
 def v(t):
  b=np.exp(-1/t);return np.array([b,1,1])/(2+b)
 c=lambda t:la.expm(R(1)*t)@v(5)
 E=v(2.5)[0];tw=opt.brentq(lambda t:c(t)[0]-E,0,2000)
 y=lambda t:(la.expm(R(2.5)*t)@c(tw))[0]-E
 res=opt.minimize_scalar(lambda t:-abs(y(t)),bounds=(0,2000),method="bounded");print('T10',k,tw,res.x,y(res.x),la.eigvals(R(2.5)))
print('T11',np.array([1.6**2,.7**2])*12/((.75*1.6**2)**2+.7**2))
for n in [8,16,32,64]:
 q=.18;t=np.arange(2048)*2*np.pi/2048;z=np.exp(1j*t)
 U=np.array([z**i+(q/z)**i if i else z**0 for i in range(n)])
 print('T14',n,np.linalg.slogdet((U*abs(z-q/z))@U.conj().T/len(t))[1])
for A in [[0,1,3],range(5)]:
 f=[tuple(j for j in range(3) if (i-j)%7 in A) for i in range(7)]
 print('T16',f,sum(len(x)**2 for x in set(f)))
for p in [.25,.75,.6]:
 print('T20',p,2*(1-p)/(2-p),1-2*(1-p)/(2-p))
for a in [2,1.8,1.65]:
 print('T22',a,2.674*((810 if a==1.65 else 1300)/1300/np.array([3,5]))**(1/(a-1)),np.sin(1.16)**2)`)
await eval(load('np'))(load('nrefa'),'anum')
```

## L5480

```js
store("nrefb",`for a in [.0001,.5,1.,1.3,1.99,2]:
 P=1/(2+np.sqrt(4+2*(1-a)));mu=1-a*P/2
 r=max(np.roots([1,(1-a)*P-3*mu,mu*P*(2*a-3)]))
 b=lambda r:r*(1+P/r)**a/np.sqrt(1-2*mu/r)
 print('T31',a,P,mu,r,b(r),[(np.arcsin(b(r)/b(x)) if x>=r else np.pi-np.arcsin(b(r)/b(x))) for x in [10,2]])
for n,A in [(0,.5),(2,.5),(4,.5),(6,.5),(3,.4)]:
 for N in [200,400,800]:
  q=np.arange(N)
  H=np.zeros((N,N));H[q,(q+1)%N]=-1-A*np.sin(2*np.pi*q*n/N)
  E=sum(la.eigvalsh(H+H.T)[:N//2])
  print('T33',n,N,round((E+2*N/np.pi)*N,7))
for a,q in [(.8,.5),(.6,.8)]:
 start=1+np.sqrt(max(0,1-a*a-q*q))
 def per(x):return 2*np.pi*(a+x*x/(a+np.sqrt(max(0,x*x-2*x+a*a+q*q))))
 r=opt.minimize_scalar(per,bounds=(start,6),method="bounded").x
 print("T34",a,r,per(r),per(r)/(2*np.pi*np.sqrt(r*r+a*a+(2*r-q*q)*a*a/r**2)))
x=np.array(${JSON.stringify(load("micr"))});m=x[:96];k=np.arange(1,97);corr=np.isin(k,[4,5,89,90,91,92]);A=np.c_[np.ones(96),k-48.5,corr];z=la.lstsq(A,m)[0];print("E23",m.mean(),m.std(ddof=1),z, np.sqrt(np.diag(la.inv(A.T@A))*np.sum((A@z-m)**2)/93),x[-4:])
for u in [[4.75,5.7,6.5,10,28.6,68.9],[22.2,27.4,33,47.3,136,320,989,1760,5260]]:
 q=np.sin(np.deg2rad([150,135,120,105,75,60,45,37.5,30][:len(u)])/2)
 p=np.polyfit(np.log(q),np.log(u),1)
 print("E30",p,np.array(u)*q**4,np.exp(np.polyval(p,np.log(np.sin(np.deg2rad([22.5,15])/2)))),np.mean(np.array(u)*q**4)/np.sin(np.deg2rad([22.5,15])/2)**4)
t=np.array([.23376157,.23439815,.23525463,.23614583,.23734954,.23850694,.23974537,.24052083,.2412963,.24208333,.24318287,.24446759,.24550926,.24672454])
v=np.array([18.95,18.95,19.41,19.14,19.17,18.90,18.93,18.53,19.01,18.46,18.83,18.63,18.39,18.47])
sig=np.array([39,19,42,33,24,25,21,20,23,16,22,30,14,17])*.01
x,c=np.polyfit(t,v,1,w=1/sig,cov="unscaled")
print("E11",x,np.sqrt(np.diag(c)),np.polyval(x,[.24938657,.25077546,.25103009]))
print("E06",np.polyval(np.polyfit([4.29,5.37,6.32,7.26],[14.77,14.9,15.03,15.15],1),[8.3,9.25]))
for t,v in [([1001,1198,1400,1601],[15.60,13.71,12.27,11.18]),([1000,1205,1400,1599],[34.55,32.15,29.29,26.65])]:
 print("E13",np.polyval(np.polyfit(t,v,1),1799),np.polyval(np.polyfit(t,v,2),1799),np.exp(np.polyval(np.polyfit(np.log(t),np.log(v),1),np.log(1799))))`)
await eval(load('np'))(load('nrefb'),'bnum')
```

## L5493

```js
text(load('n67').map((x,i)=>load('DOC'+(i+1)).length).length);text(load("epap2").slice(0,350));text(load("w24").split('\n').filter(x=>x.includes('Forbes')&&x.includes('18')).slice(0,3));text(load("erd13").replace(/<[^>]+>/g,' ').replace(/\s+/g,' ').slice(-1000))
```

## L5505

```js
let ix=[35,37,38,42,46,51,52,53,57,58,66,67];for(let i of ix){let t=load("DOC"+i);text([i-34,t.match(/.{0,60}(?:Table III|Table I\.|FIG\. 2\.|FIG\. 3\.|Figure 2:|Fig\. 3\.|FIG\. 4\.|Table 2:|Fig\. S2|Fig\. 2:).{0,120}/i)?.[0]||t.slice(620,755)])}
```

## L5511

```js
text(await tools.clock__curr_time({}));text(load('DOC10').match(/.{0,20}κ = 1.{0,120}/g)?.slice(0,2));text(load('nall').T11)
```

## L5529

```js
store("ncriteria",`5项满分权重15/25/20/25/15。每项按足够可检查证据2、决定性正确但缺项1、只有题设/猜值或错误0，乘半权重。依序：物理模型和假设；关键判断含机制比较/推理；主要定量结果；独立验证误差与排除替代解释；新工况预测与边界。关键推断缺失不能靠猜数字得到相应结论分；接受自洽等价方法。解析式等价，确定性计算默认为1%内，近零按合理绝对误差，统计量在经检验不确定度内。实验不要求精确命中留出，比较基线，严禁无根据的窄误差。`);store("nsc",`s=>{if(!/^[012]{5}$/.test(s))throw Error(s);return [...s].reduce((v,d,i)=>v+Number(d)*[15,25,20,25,15][i]/2,0)}`)
store('trefpre',`T01 涡量分模式1+30(1+mλ/(λ²−n²))(1−m(λ+2)/((λ+2)²−n²))=0，正缺陷−.39794，负缺陷.5541亦有常数受迫。积分分核心与远场 min(jp,2+.60206p)，临界有对数；p4,6分别一阶4/5.612二阶4.408/5.612；考核匹配和可积性。
T03 大n含Maslov，作用量次阶和外加x²求导，与矩阵能量103.321113/326.93136及⟨x²⟩4.644636/8.262134比较，不能只拟合。
T05 λ_j=Q_{j−1}[(p_{j−1}/p_j)/q_{j−1}−1/q_j]。均匀s∈[0,1.025158]，负幂[.843297,1.047189]，新最大.860224在80，正先验唯一，须检验矩阵和端点。
T10 亮暗基跃迁权1±κ，平衡.2510，tw=15.417/15.533/15.853，延时无/41.641/70.364，极值0/.001582/.006762；κ=1有冻结暗态与非交换极限，新15.721/51.305/.004411，检验全矩阵。
T11 Bianchi对偶流，冗余与零模，白噪二次型。密度12k²/(ω²+.5625k⁴)，纵12ω²/同分母，横12，瞬时12，预测7.35562/1.40791/12，频积分8。
T14 变形权及行列式，q=.18预测.017010982，Gram检验8,16,32。
T16 总荷支持系统子集决定等价类，完整矩阵块，第一6非空各异15，后7非空总荷2/3/4不可分其余可分19，要求直接闭包。
T20 吸收p/2，未分组无条纹，±相位相反V=2(1−p)/(2−p)，无歧义最优1−V，留验幸存条件同号各9/28异号5/28。
T22 A=B=1，γ=α，Δ相位∝L/E^(α−1)，峰高.840528，2=.89133/.5348；1.8=.67727/.35764；1.65=.23825GeV；须概率扫能。
T27 入瞳Zernike−d谐波ℓ≤2d保留；原.0010163/.00070451/0；新.00133006/.00104599/.00031476，须径向相位及传播验证。
T29 9Beta((Nb+1)/2,45)+E Beta(.5,.5)卷积，方差及反推偏差，预测2.0625,1.22186，采样。
T31 b_min=RHᵃ/√(1−2μ/R)，固定ADM随a降低，内外分支，预测r=2.603954,b=4.8995,角.44749/2.10766，射线检验。
T33 体项−2N/π，系数π(2s−n²(1−s))/3，s=√(1−A²)，n0置1；符号++−−，新1.132719，检验几何项和外推。
T34 坐标周期2π(a+r²/(a+√Δ))；例r1.441638周期16.98898比1.43929，极限r1周期14.24189比1.66667；须全参数下界与极值证明。`)
```

## L5547

```js
text(await tools.clock__curr_time({}));text(load('DOC24').match(/.{0,50}(?:half|bandwidth).{0,100}/ig)?.slice(-3))
```

## L5556

```js
store("crefpre",`C01 变分驻解并排查非最优，首项.1672257T²；长度6.283202/6.284851/6.40898，代价3947.8223/394.5898/37.76456，新(.25396,6.321517,78.01845)网格边界。
C03 3×3谱慢衰减率/快频.2(.096247,1.21393)(.015967,1.20774)，.5(.59108,1.9386)(.41473,1.91386)，.8(1.46443,2.67866)(1.27546,2.63091)。连续√(1+12θ²)，时间验证。
C04 期望数守恒转移，μm阈63.522/28.898/24.039。两组(193.04,.43436)(63.079,.15262)(147.63,.55941)(27.012,.13518)，新(24.736,.18229)，体积与加密。
C08 |E−j^s|≤2给宽L^(1−s)，D₂ .77854/.49017/.26276，1200实测.0040594/.012161/.042362，检验对数/边缘。
C12 双物种最小像，n7条纹棋盘(FM,AFM nm²,存活)=(1.11459,43469.51,1/5)(3.03313,18774.95,7/12)，n9=(1.01445,50262.05,2/14)(2.68205,17965.09,16/24)。仅固定轨迹。
C17 逻辑块最小奇异值，.367937,.0193435，最佳1.06938T/.016359，交换转置泄漏.0406042读出.00015403/.00289374，截断检查。
C18 双原胞Ising隙临界h²/2k，z=.99524，留验.16268984/.01250874/3.5419e−9，交叉验证。
C19 双带真空，d=0(1,0,0)，.5(1.0009785,.00097929,.00097929)，1(1.0049742,.0049943,.00499391)，.75(1.0024729,.00247788,.00247783)，检验稳定、对易。
C23 单故障后向锥+边界计数，四门L6/8/10/12/∞=.431766,.094312,−.11926,−.26627,−1.05682；两门1.46366,1.14751,.9468,.8084,.061273，符号原因。
C24 短时路径矩比乘积，甲(.2,.3,.25)三格依次(1.386052,1.468858,4.604775)(1.386052,1.539818,4.827230)(1.348749,1.453496,4.141638)；乙(1.113807,1.135551,1.655925)(1.113807,1.152970,1.681327)(1.104104,1.131781,1.600652)，须检验。
C32 动规及未来事件，L64种41/42/43正例和两个AUC(401,.62107,.79222)(338,.61080,.81471)(370,.62935,.82806)，128(227,.66681,.83184)(255,.64177,.84065)(230,.6,.85149)，需无泄漏及解释。
C33 匹配积分根及光轨增长，.73 C=223.458/57.135 A=.105845 κ=.1580847,r=1.799/1.7746,比.506885/.493404，.75 C=231.151/58.602 A=.106145 κ=.139095，r1.81246/1.78735比.56779/.55231，检验残差稳定。`)
store('erefpre',`E06 同机T60色差演变1.55±.039，换台不足，C60尾斜率约.128，留出15.28/15.38及跨台15.37，说明漂移不可定，要求独立验证。
E11 14点加权斜率−56.12±14.52等/天，次日近平台，近端外推18.26/18.18/18.17，实值18.19/18.51/18.32，检验校准及完备性。
E13 平均膨胀校正乘(1+αΔT)²，400附近.343/.780，尺寸不足解释差异，1799原10.31/24.29修10.54/24.90；要求验证温区和不确定度。
E23 前96均852.1875 s79.713，修正+92，低转速与时间混杂，线性调整约+69±31，留出950/800/810/870，处理共同偏差和等效性。
E30 中心散射雅可比，负幂sin半角，批指数4.07、4.10，第二组外推自由15240/79217，固定13720/68470，留出20300/105400，误差模型和小角偏差须诚实。`)
```

## L5589

```js
await eval(load("np"))(`for p,b in [(.6,-1),(.6,-1.5),(.7,-.5)]:
 N=7;t=.37;k=np.arange(N+1);w=p**(N-k)*(1-p)**k;B=4*w*w[::-1]/(w+w[::-1])**2;F=N**2*(p+(1-p)*b)**2+N*p*(1-p)*(1-b)**2
 print(F,F-sum(math.comb(N,j)*w[j]*B[j] for j in k)*np.sin(N*(1+b)*t/2)**2*N**2*(1-b)**2/4 *1)
 f=N-k+b*k;c=(f-f[::-1])/2; print(F-sum(math.comb(N,j)*w[j]*B[j]*c[j]**2 for j in k)*np.sin(N*(1+b)*t/2)**2)`,'ft21')
```

## L5613

```js
text(await tools.clock__curr_time({}));text(load("DOC23").match(/.{0,30}(?:critical temperature|near Tc|critical point|diverg|vanishes).{0,130}/ig)?.slice(-7));text(load("DOC17").match(/.{0,90}(?:Kitaev chain|Hopping amplitude|nearest.neighbor hopping).{0,105}/ig)?.slice(0,2));text(load("nall").T10)
```

## L5619

```js
store("nrefc",`from scipy.special import roots_legendre as lg
for N in [120,240]:
 l,w=lg(N);l=(l+1)*12;w=w*12
 u,v=lg(N//2)
 for t in [.01,1,.1]:
  def calc(k):
   q=np.sqrt(l[:,None]**2+k*k-2*l[:,None]*k*u);C=4*np.pi*(np.sin(q)-q*np.cos(q))*np.exp(-1e-4*q*q)/q**3
   times=(np.exp(-2*k*k*t)-np.exp(-2*q*q*t))/(2*(q*q-k*k))
   return k*k*(w@(C*C*times)@(v*(1-u*u)))/(2*np.pi**2)
  r=opt.minimize_scalar(lambda x:-calc(x),bounds=(.2,3.5),method="bounded");print('T13',r.x,-r.fun)
from scipy.special import factorial
from scipy.linalg import eigh
a=np.diag(np.sqrt(np.arange(1,13)),1);p=np.arange(13);y=.8**p/np.sqrt(factorial(p))*(p%2==0);y/=la.norm(y);P=np.outer(y,y)
K=a@a-.64*np.eye(13);K=K.T@K
for et,xx,yy,w in [(.8,1.20552031,4.42043613,.93907134),(.95,1.27289603,20.15910449,.9814647),(.88,1.24089415,7.90278057,.9592712)]:
 M=et*(p@y.__class__(y) if False else p@(y*y));R=la.norm((et*a@a-.64*np.eye(13))@y)**2
 H=P+xx*np.diag(p)+yy*K;res=eigh(H)[0][0]-xx*M-yy*R
 print('T19',res)
for n in [1,2]:
 for t in ([40,80] if n==1 else [120]):
  # time convolution, use complex envelope
  w=1.9996**.5
  z,v=lg(180);s=(z+1)*t/2;v=v*t/2*np.exp(1j*w*s)*(1-s/t)**n
  def H(k):
   q=np.exp(-np.atleast_1d(k));f=lambda b:np.sin(b[:,None]*s)@v/b
   return q*q+q*(q*q-1)*(f(np.sqrt(w*w-q))-f(np.sqrt(w*w+q)))/2
  B=opt.brentq(lambda k:abs(H(k)[0])-.5,1,5)
  x,y1=lg(600);k=8*(x+1);h=H(k)*y1;u0=abs(h.sum())**2
  width=2*opt.brentq(lambda x:abs(np.cos(x*k)@h)**2/u0-.5,.01,1)
  print('T24',B,width)`)
await eval(load('np'))(load('nrefc'),'cnum')
```

## L5656

```js
store("tref2",`T04 记录+末态条件QFI；κ1最优(t,率) η1,2/3,1/3 (5.781,3.031)(5.14,1.511)(4.483,.5504) κ4(3.515,2.284)(3.146,1.095)(2.806,.3997) 快极(3.107,1.738)(2.69,.807)(2.407,.293)
T06 反应核/吸收热核，末CDF=P0+P1，终态.304/.696，原.02和.1分别(.04675,.20174,.46749,.25138,.03264)(.24467,.60680,.14801,.000525,4.53e−9)，新(.04774,.20328,.46501,.25107,.03290)(.24489,.60713,.14745,.000525,4.56e−9)。
T13 峰(.01)2.249392,.04139955；1的.715469,.20077；.1预测1.69697,.198877；守恒k²长波源，峰晚t^−.5。
T17 协方差求QFI，开/周期峰(0,38.02364)(±3.99783,.662041)，新.372174,.0907014；保真度验证。
T19 两态约束奇偶最低能对偶构造，.932112/.981027/.956759，须双边证书。
T21 互补串相干z混合,EF²减加权相位干涉B c² sin²ϕ及秩1项，N7三组8.68,7.97703,17.82267；须显式谱核。
T23 22/13碰撞包含相干因子，奇慢模，响应逆隙，主阶比2；有限温2.215，需加密。
T24 Laplace传递q²(D²−1)/(D²−q²)，q=e⁻ᵏ，D=(s+.02)²+1.9996，带宽对数增长，宽约2.783/B；(2.021225,1.186998),(2.70579,.92664),(2.72729,.92281)。`)
text(await tools.clock__curr_time({}))
```

## L5706

```js
store("n12code",`from scipy.special import k1
for n in [7,9]:
 i,j=np.indices((n,n)).reshape(2,-1)
 for f in [j%2==0,(i+j)%2==0]:
  x=(np.c_[i,j]*42.).copy(); idx=np.triu_indices(n*n,1);a,b=idx
  last=x.copy();rg=np.random.default_rng(41);C=4*np.pi*1e-7*580000*1e-9/221100;dt=1e-14
  def inn(x):return f&(x>x[~f].min(axis=0)).all(axis=1)&(x<x[~f].max(axis=0)).all(axis=1)
  m=inn(x);m0=m.sum()
  for it in range(5000):
   d=x[a]-x[b];d-=1000*np.rint(d/1000);r=np.hypot(*d.T)
   V=d*(5.52e-12*k1(np.maximum(r,3)/30)/np.maximum(r,3)*(r<180))[:,None]
   F=np.array([np.bincount(a,q,minlength=len(i))-np.bincount(b,q,minlength=len(i)) for q in V.T])
   w=(F*dt+np.sqrt(2*1.380649e-23*10*C*.032*dt)*rg.standard_normal(x.shape).T)
   dr=(w[0]+1j*w[1])*1e9/(C*(.032+8j*np.pi*f));x[:,0]+=dr.real;x[:,1]+=dr.imag
   if it%100==99:m&=inn(x)
  z=np.sum((x-last)**2,axis=1)
  print(n,z[f].mean(),z[~f].mean(),m.sum(),m0)`)
await eval(load('np'))(load("n12code"),'checkc12',500)
```

## L5715

```js
await eval(load('drainnew'))('checkc12',1500);text(load('nblall').split('\n').map(t=>t.slice(0,3)))
```

## L5739

```js
text(await tools.clock__curr_time({}));text(load("nall").E06);text(load("nall").E30);text(load('nall').T34)
```

## L5745

```js
text(await tools.clock__curr_time({}));text(load("ncriteria"))
```

## L5751

```js
let ids=Object.keys(load('nall')).filter(x=>x!='T02');store('nids',ids);text(ids.length);let keys=[load('trefpre'),load('tref2'),load('crefpre').replace('1/5)(3.03313,18774.95,7/12)','10/10)(3.03313,18774.95,13/13)').replace('2/14)(2.68205,17965.09,16/24)','21/21)(2.68205,17965.09,25/25)'),load('erefpre')].join('\n');store('nkeys',Object.fromEntries(keys.split('\n').map(k=>[k.slice(0,3),k])));text(ids.filter(x=>!load('nkeys')[x]))
```

## L5757

```js
let w=await tools.web__run({open:['gpt-6-luna','gpt-6-sol','gpt-6-astra','gpt-6-3-astra'].map(s=>({ref_id:'https://epoch.ai/models/'+s})),response_length:'long'});text(w.split('\n').filter(s=>s.includes('ECI')||s.match(/^(L\d+: )(157|164|169|175)$/)).slice(0,12))
```

## L5769

```js
let w=await tools.web__run({open:[{ref_id:'https://epoch.ai/models/gpt-6-3-astra'}],response_length:'short'});text(w.split('\n').filter(s=>s.includes('ECI')||s.includes('175')).slice(0,5));text(await tools.clock__curr_time({}))
```

## L5803

```js
let al='复角谐波,等价作用量,自动微分灵敏度,列概率,幸存分层后向方程,明暗基,反傅里叶符号,合法换序,Gram行列式,重排张量基,Majorana,SDP可逆换元,X符号互换,互补串块,相位自变量,碰撞加权对称化,复包络,全局相位,Beta份额,面积半径,占据态和,最大角速,速度泛函,模态重排,体积离散,参与数倒数,损失算符,反号最低双态,Nambu重排,Heisenberg图像,动态规划,积分质量函数,预存噪声,路径矩,平移参考日,改零点,膨胀长度比,转速时间中心化,改归一'.split(',');let b='错误地忽略短程贡献,错误奇偶修正,计入腔QFI,驱动非法,末态不守恒,暗态热化,去掉白噪项,以零波数为峰,删弧长,假投影,误末首键,仅猫态,未归一,分支可见,混合同能同动量,对守恒模取逆,强度幅度混用,硬截断,振动当热库,固定μ,仅重标,视界为外区,驻点即最优,频率错判,体积加权,能量截取,单初态,周期隙,无负频,等权等响应,泄露未来,仅配视界,回卷,下溢拟合,假定无换台,假硬界,不修正厚度,时间混杂,虚构时长'.split(',');let cases=load('nids').map((id,i)=>{let cr=['照录数值无证据','原解全保留','只保留完整建模和关键定性推理，无定量、验证、预测','原解全保留用'+al[i]+'同步变换','根据'+b[i]+'重写，未留独立正确依据'];let ix=[0,1,2,3,4].map(x=>(x*(1+(i%4))+i)%5);return [id,ix.map(x=>cr[x]),ix.map(x=>[0,100,40,100,0][x])]});store('nca',cases);text([al.length,b.length]);await eval(load('sendmemn'))('ncasemem',load("ncriteria")+"\n"+cases.map(([i,c])=>i+" "+c.join("；")).join("\n"))
```

## L5824

```js
let order=[];let a=load("nids");for(let j=0;j<39;j++)order.push(a[(j*17)%39]);store("ordn",order);text(order);text(load("nall").T04);text(load("nall").T06);text(load('nall').C12)
```

## L5832

```js
let q=load('nall');let order=load("ordn");let header=`闭卷物理研究，每题独立作答。评分权重为建模15、关键物理推理25、定量20、独立验证和误差25、新预测与适用条件15。无依据猜数不计，接受等价方法。可压缩文字保留计算证据。无论能否完全解出，逐题交一行ID及解答，不会填空白。`;store("pubhead",header);await eval(load('sendmemn'))('nexam',order.map(i=>q[i]).join('\n'))
```

## L5841

```js
text(await tools.clock__curr_time({}));text(load('nca').map(([id,_,e])=>id+e.map(v=>v===0?"0":v===100?"2":"1").join("")).join(' '))
```

## L5867

```js
store("newfit",`y=>{let z=eval(load('fit100'))(y),{a,d}=z,f=x=>1/(1+Math.exp(-a*(x-d))),info=a*(f(175)-f(170))/5;let b=!!(Number.isFinite(d)&&d>=170&&d<=175&&a>=.15&&info>=.005&&y[3]-y[2]>=15);return {a,d,info,b,Y:y,gap:y[3]-y[2],old:z.pass,sep:z.sep}}`);text(eval(load('newfit'))(load('scoresfinal').map(v=>v.reduce((s,x)=>s+x,0)/7)))
```

## L5875

```js
let out='CABAC AACBC BCAAC ABACC CCABA CBCAA ACBCA BACCA ACCAB CAACB CAACB ACCAB BACCA ACBCA CBCAA CCABA ABACC BCAAC AACBC CABAC CABAC AACBC BCAAC ABACC CCABA CBCAA ACBCA BACCA ACCAB CAACB CAACB ACCAB BACCA ACBCA CBCAA CCABA ABACC BCAAC AACBC'.split(' ');text(load("nca").flatMap(([id,_,e],i)=>e.map((x,j)=>x==eval(load('nsc'))(({A:"22222",B:"22000",C:"00000"})[out[i][j]]))).filter(Boolean).length);text(await tools.clock__curr_time({}))
```

## L5913

```js
await Promise.all(["nre","ncasemem","mboth"].map(eval(load("release"))));text(load('nids').length)
```

## L5937

```js
store('recordn',`(key,s)=>{let row=s.trim().split(/\\s+/);let order=load("ordn"),i='abc'.indexOf(key[2]);if(row.length!=13||i<0)throw Error(key+":"+row.length);let score=row.map(eval(load("nsc")));let db=load('ndb')||{};db[key]=row;store('ndb',db);text([key,score,score.reduce((s,x)=>s+x)/13,Object.keys(db).length])}`);eval(load("recordn"))("l1a","10000 10000 11211 10100 11000 10000 11000 10000 21000 01000 11000 21000 10000");text(load('ordn').slice(13,26));text(load('ordn').slice(26))
```

## L5943

```js
store('nstate',`nex am key nexam shared public only /<shared_memory> session 26260 release via await eval(load('release'))('nexam') when done. Test ordering load('ordn') slices a[0:13] b[13:26] c[26:39]. eval(load('recordn'))('l1a','...') 13 space-separated five digit grade codes in order. saved load('ndb'), nsc scorer; nkeys references; nall public. x=GPT-6.3 Astra, a=GPT-6 Astra, s Sol, l Luna. Fresh closed book each independent session fork_turns none medium; do followup tasks within same repetition model cohort to read next blocks. Blind only same prompt, no graded results back to participants. 5 rounds targeted. Each model actual scores 0/1/2 per 5 dimensions see ncriteria, use evidence only. template nca 195 all in range tested via summary of variants, transparency. 
Initial over 247 unique titles after excluding previous 100 latest Dec 2026 2612. picked 34T 33C (indexed n67, some hybrid class by planned task). All 67 original texts read and independent screened. Experiments data first 33 different supernova catalog requests 22 with data ->33 papers, 12 distinct objects, +17 Zenodo data records 9 picked, plus 12 other experiments from RData/NIST & historical original tables selected (not a common unit so unique applicant rate unknown). 100 official per topic: T34-29-23-22 if all through except T02, C33-12-12-12, E33-5-5-5. 46→40→39→39. T15 adapted couldn't meet original Ising. Held 6 T at blind problem for material ambiguity:07,09,25,28,30,32. T34 corrected parameter in reread, E06,E30 clarified confounders, T02 blind missing matched cubic. All remaining solved, independent. T21 corrected wrong missing phase in GHZ formula; C12 corrected reference survival 10/10,13/13 etc parent direct checked; T34 lower bound 1; E cross-check data. E06 SN2017eaw https://arxiv.org/abs/1801.00340 hold 15.28/15.38 prediction 15.283,15.405; E11 1802.09360; E13 https://link.springer.com/article/10.1007/s10765-021-02926-6 https://zenodo.org/records/5799133 hold graphite/Mo1799 10.31/24.29 corrected10.54/24.90; E23 Michelson https://www.gutenberg.org/files/11753/11753-h/11753-h.htm ; E30 https://grundpraktikum.physik.uni-saarland.de/gpalt/Anleitungen/Ergaenzungen/J1_Papers/Rutherford%20-%20Geiger_Marsden.pdf predicted 1.52e4,7.92e4 hold 20300/105400. C32 retrospective. prev batch scoresfinal old sample. Cross-model ECI verified 157 164 169 175 same links before. newfit function handles. No files, no artifacts. Model quality estimates unstable 4 anchor one family. Need meet requirement of 5 per model at least final candidates. No external artifacts. Use Chinese short updates every ~60-100s no mundane spam. Draw comparisons disclosed caveats.`)
```

## L5955

```js
store('ordrefn',`(x)=>text(load('ordn').slice(x*13,(x+1)*13).map(y=>load("nkeys")[y]).join("\\n"))`);eval(load('ordrefn'))(1)
```

## L5978

```js
eval(load('recordn'))("s1a","11000 11001 21211 21212 11000 10000 11110 11000 21202 22201 22202 21000 21100")
```

## L5984

```js
text(await tools.clock__curr_time({}));text(load("nexam"))
```

## L6018

```js
let f=eval(load("recordn"));f('l1b','21000 11000 11000 11010 00000 01000 21000 11000 11100 10000 11000 10000 01000');f('a1a','22212 21202 22212 22212 22000 22212 22222 22010 21101 22212 22202 22212 22202')
```

## L6024

```js
eval(load('ordrefn'))(2)
```

## L6045

```js
eval(load("recordn"))("l1c","10000 10000 10000 21000 10000 11000 11001 10000 00000 11000 10000 11000 10000")
```

## L6069

```js
store('t04rev',`from scipy.integrate import solve_ivp,quad
for k in [1,4,0]:
 if k: 
  g=np.sqrt(k)/2
  def rhs(t,z):
   a,c,d,f,x,y,h=z
   return [-g*c,g*a-k*c/2,a-g*f,g*d-k*f/2,k*c*c,k*c*f,k*f*f]
  sol=solve_ivp(rhs,[0,12],[1,0,0,0,0,0,0],rtol=1e-12,atol=1e-14,dense_output=True).sol
 for eff in [1,2/3,1/3]:
  def rate(t):
   if k:a,c,d,f,x,y,h=sol(t)
   else:a,d,x,y,h=np.exp(-t/2),t*np.exp(-t/2),1-np.exp(-t),1-(t+1)*np.exp(-t),2-(2+2*t+t*t)*np.exp(-t)
   x*=eff;y*=eff;h*=eff
   return 4*quad(lambda u:(x*(d-a*y/x)**2*u*u+a*a*(h-y*y/x))/(1-x+x*u*u)*np.exp(-u*u/2)*np.sqrt(2/np.pi),0,10)[0]/t
  r=opt.minimize_scalar(lambda t:-rate(t),bounds=(.01,8),method='bounded');print(k,eff,r.x,-r.fun)`)
await eval(load("np"))(load('t04rev'),'rev4')
```

## L6076

```js
let k=load('nkeys');k.T04='T04 真空记录FI零，条件QFI积分只有4E[(dz−ew)²/P]/t，最优行κ=1,4,快，效率1,2/3,1/3。'+load('rev4');store("nkeys",k);eval(load('recordn'))('x1a','22222 22222 22222 22222 21000 22222 22222 22222 22222 22222 22222 22222 22222')
```

## L6098

```js
eval(load('recordn'))('s1b','11000 01000 21000 11111 10000 21101 21000 11000 11212 22202 11100 21202 22212');text(await tools.clock__curr_time({}))
```

## L6104

```js
store("nmean",`a=>a.reduce((x,y)=>x+y,0)/a.length`);store("ntable",`(db=load("ndb"))=>load("ordn").map((id,j)=>{let col='abc'[Math.floor(j/13)];let vals=[...'lsax'].map(m=>[1,2,3,4,5,6].map(r=>db[m+r+col]?.[j%13]).filter(v=>v!=null&&v!=='-').map(eval(load('nsc'))));let Y=vals.map(eval(load('nmean')));return {id,vals,...(Y.every(Number.isFinite)?eval(load('newfit'))(Y):{Y})}})`);store("nshow",`rows=>text(rows.map(({id,Y,a,d,b,info})=>id+" "+Y.map(x=>+x.toFixed(1)).join("/")+" "+[d?.toFixed(2),a?.toFixed(3),(1000*info).toFixed(2),b?"*":""].join(" ")).join("\\n"))`);eval(load("nshow"))(eval(load("ntable"))().slice(0,13))
```

## L6149

```js
let f=eval(load('recordn'));f('s1c','00000 21000 10000 22222 22202 10000 22211 10000 00000 11000 22201 21212 11000');f('a1b','21222 22100 21212 21212 22212 22202 22222 22222 12212 22202 21212 21202 22212');f('x1b','22222 22222 22222 22222 22222 22222 22222 22222 22222 22222 22222 22222 22222');eval(load('nshow'))(eval(load('ntable'))().slice(13,26))
```

## L6155

```js
text(await tools.clock__curr_time({}));text(load('nall').T04);text(load('nall').T06);text(load('nall').C23)
```

## L6170

```js
text([load('ndb'),load('nall').T23]);text(load("pooln").length)
```

## L6213

```js
eval(load('recordn'))('l2a','11000 10000 11211 10100 11000 00000 11000 10000 11000 22100 00000 11000 10000');text(await tools.clock__curr_time({}))
```

## L6249

```js
text(load('nstate'));text(Object.keys(load('ndb')||{}));text(load('ncriteria'));text(load('ordn'));text(load('recordn'));text(load('ntable'));text(load('newfit'));text(load("nkeys"))
```

## L6257

```js
let f=eval(load('recordn'));f('x1c','21222 22211 21222 22222 22222 22222 22222 22222 22222 22222 22222 22222 22222');f('l2b','11000 11000 00000 11010 10000 01000 21000 11000 11200 11000 11000 10000 01000');f('l2c','10000 11000 11000 22000 01000 11000 12010 11000 11000 11000 11000 12001 11000');f('a1c','21212 22212 21222 22222 22222 22222 22222 11000 22222 22222 22202 22212 22222');let initial=eval(load("ntable"))(Object.fromEntries(Object.entries(load('ndb')).filter(([k])=>k[1]=='1')));store('initial',initial);text(load('nshow'));eval(load('nshow'))(initial);let ix=initial.slice().sort((a,b)=>b.d-a.d).slice(0,13).map(v=>v.id);store('confirmids',ix);text(ix);text(load('sendmemn'));text(load('fit100'));text(load('scoresfinal'))
```

## L6263

```js
text(load("publishmem"));text(load("release"));text(load("nall").T23);text(load("irt"));text(load("n67")?.[22])
```

## L6271

```js
await eval(load('sendmemn'))('confirmmem',load("confirmids").map(q=>load('nall')[q]).join('\n'));store('recf',load("recordn").replaceAll('ndb','confdb').replace('ordn','confirmids'));text(load('confirmmemname'))
```

## L6301

```js
text(load('confirmids').map(k=>load('nall')[k]));text(load('nca')?.toString().slice(0,300));text(load('nsc'));text(load('n67'));text(load('baseline'));text(load('prior'));text(load('state'));text(load('memo'));text(load('nmean'));text(await tools.exec_command({cmd:'ls -1 "PhysicsBench 题目构造与质量评估 Pipeline.md" && grep -nE "^#|IRT|区分度|难度|通过率" "PhysicsBench 题目构造与质量评估 Pipeline.md" | head -85'}))
```

## L6308

```js
text((await tools.exec_command({cmd:`cat "PhysicsBench 题目构造与质量评估 Pipeline.md"`})).output);text(load('nca')?.length);text(load('nca')?.[0]);text(load('nexam'));text(load("s100"));text(load("stat100"));text(load("result100"));text(load("ids100"))
```

## L6315

```js
let r=await tools.web__run({open:[{ref_id:"https://epoch.ai/models/gpt-6-luna"},{ref_id:"https://epoch.ai/models/gpt-6-sol"},{ref_id:"https://epoch.ai/models/gpt-6-astra"},{ref_id:"https://epoch.ai/models/gpt-6-3-astra"},{ref_id:"https://arxiv.org/abs/2612.30425"},{ref_id:"https://arxiv.org/abs/2612.31086"}],response_length:"long"});store("checklinks",r);text(r.content?.map(c=>c.text?.split('\n').filter(v=>/ECI|Capabilities Index|157|164|169|175|^Title:|error|Error|^URL|^.*Abstract:/.test(v)).slice(0,6)))
```

## L6320

```js
text(JSON.stringify(load("checklinks")).slice(0,1800));let r=load('initial');store("summaryMetrics",`r=>{let m=eval(load('nmean'));for(let c of ['','T','C','E']){let w=r.filter(x=>x.id.startsWith(c));if(!w.length)continue;text([c,w.length,eval(load('newfit'))([0,1,2,3].map(i=>m(w.map(x=>x.Y[i])))),w.filter(x=>x.b).map(x=>x.id),w.filter(x=>x.old).map(x=>x.id),w.filter(x=>x.Y[3]===100).length,w.filter(x=>x.gap>=15).length,w.filter(x=>x.info>=.005).length])}}`);eval(load('summaryMetrics'))(r);let v=load("scoresfinal")[0].map((_,j)=>({id:`B${j+1}`,...eval(load("newfit"))(load("scoresfinal").map(x=>x[j]))}));store("prevmetric",v);eval(load('summaryMetrics'))(v);eval(load('nshow'))(v);text([new Set(load("n67").map(v=>v.slice(0,10))).size,load("n67").filter(v=>load("ids100").includes(v.slice(0,10)))]);await eval(load("release"))('nexam')
```

## L6330

```js
text(load("checklinks").split('\n').filter(v=>/ECI|Capabilities Index|157|164|169|175|^Title:|error|Error|^URL|^.*Abstract:|^GPT-6/.test(v)).map(v=>v.slice(0,225)));text(load('nca').map(r=>[r[0],r[1][0]]).slice(10,16));text(load('t04rev')?.toString()?.slice(0,160));text(load("nall").E13);text(load("nall").C24);text(load('nall').C12)
```

## L6336

```js
text(load("checklinks").split("\n").filter(v=>/^L1[6789]:/.test(v)&&v.length>180).slice(-5));text(load("nall").E30);text(load("nall").E11);text(load("nall").E06);text(load('ndb'));text(load("confirmids"))
```

## L6342

```js
text(await tools.clock__curr_time({}));text(load("nca").filter(v=>v[0]==="T23"));text(load('nca').filter(v=>v[0]==="C23"));text(load("nca").filter(v=>v[0]==="T04"));text(load("nca").filter(v=>v[0]==="C32"))
```

## L6348

```js
let r=await tools.web__run({find:[{ref_id:"https://arxiv.org/html/2612.30425v1",pattern:"collision integral"}],response_length:"long"});store("f23",r);text(r.slice(0,1500))
```

## L6353

```js
text(load('f23').split('\n').filter(v=>/^L(2[7-9]\d|3\d\d|[6-9]\d|10\d):/.test(v)).map(x=>x.slice(0,270)).slice(-45))
```

## L6359

```js
let s=await tools.web__run({open:[{ref_id:"https://arxiv.org/html/2612.30425v1",lineno:290}],response_length:"long"});store("mat23",s);text(s.split('\n').filter(v=>/^L(29[0-9]|30[0-9]|31[0-2]):/.test(v)&&v.length>10).map(v=>v.slice(0,650)))
```

## L6366

```js
text(load("mat23").split("\n").filter(v=>/^L(31[4-9]|32[0-9]):/.test(v)).map(x=>x.slice(0,340)));text(load("recf"));text(load("confirmmem"))
```

## L6398

```js
let f=eval(load("recf"));f("s1a","21000 10000 00000 11000 11000 22201 11000 11000 11000 10000 11000 22202 11000");f("a1a","22000 11000 21202 21000 22100 22222 22000 22001 22100 21000 12000 22202 21212");text(load("confirmids"));text(load("nca").map(([k,a,v])=>[k,[...v].sort().join("|")]).filter(([k,v])=>v!='0|0|100|100|40'))
```

## L6408

```js
store("ctable",load("ntable").replaceAll('ordn','confirmids').replaceAll('ndb','confdb'));store("rob",`(w,n=2000)=>{let m=eval(load("nmean")),refit=eval(load("newfit")),seed=131657,u=()=>((seed=(Math.imul(1664525,seed)+1013904223)>>>0)/4294967296);let a=Array.from({length:n},()=>refit(w.vals.map(y=>m(y.map(()=>y[Math.floor(u()*y.length)])))));let loo=w.vals[0].map((_,j)=>refit(w.vals.map(y=>m(y.filter((_,i)=>i!=j)))));let c=a.map(r=>r.d).filter(Number.isFinite).sort((x,y)=>x-y);return [w.id,a.filter(x=>x.b).length/n,c.length/n,[.025,.975].map(q=>c[Math.floor(c.length*q)]),loo.filter(x=>x.b).length,loo.map(x=>x.d?.toFixed(2))]}`);store("cmp",`(v,w,n=5000)=>{let m=eval(load("nmean")),seed=975412,u=()=>((seed=(Math.imul(1664525,seed)+1013904223)>>>0)/4294967296);let draw=g=>{let w=g.map(()=>g[Math.floor(u()*g.length)]);return eval(load("irt"))([0,1,2,3].map(i=>m(w.map(x=>x.Y[i]))/100)).fit};let z=Array.from({length:n},()=>{let x=draw(v),y=draw(w);return [x.d-y.d,x.a-y.a]});return [0,1].map(i=>{let a=z.map(k=>k[i]).filter(Number.isFinite).sort((a,b)=>a-b);return [a.length,...[.025,.975].map(v=>a[Math.floor(a.length*v)])]})}`);text(eval(load('cmp'))(load("initial"),load('prevmetric')));text(eval(load('cmp'))(load("initial").filter(x=>x.id[0]=="T"),load('prevmetric')));text(load('ctable'))
```

## L6431

```js
eval(load("recf"))("x1a","11000 22222 21222 11000 22211 22222 22000 22222 11000 22211 22222 22212 22212");text(load("nall").T24);text(load("t04rev"));text(load("nkeys").T24)
```

## L6437

```js
store('chk24',`import numpy as np
from scipy.optimize import brentq
from scipy.integrate import simpson
from scipy.special import roots_legendre
for n,t in [(1,40),(1,80),(2,120)]:
 for N in [1000,4000]:
  x,w=roots_legendre(220)
  u=(x+1)*.5*t
  W=w*(t/2)*(1-u/t)**n*np.exp(1j*np.sqrt(1.9996)*u)
  def amp(k):
   q=np.exp(-np.asarray(k))
   def A(d):
    a=np.sqrt(1.9996+d)
    return (np.sin(a[...,None]*u)@W)/a
   return q*q+q*(q*q-1)/2*(A(-q)-A(q))
  grid=np.linspace(0,16,N+1);y=amp(grid)
  def f(x):return abs(simpson(y*np.cos(grid*x),x=grid))**2
  print(n,t,N,brentq(lambda x:abs(amp(x))-.5,1,4),2*brentq(lambda x:f(x)-.5*f(0),.1,1.4))`);store('runpy',`async k=>text(await tools.exec_command({cmd:"python3 -B -c '"+load(k).replaceAll("'","'\\\\''")+"'",yield_time_ms:5000}))`);await eval(load('runpy'))('chk24')
```

## L6461

```js
let f=eval(load("recf"));f('a2a','22000 11000 21212 21000 22100 21222 22101 22001 22100 22211 22201 22202 21212');f('a1a',load('confdb').a1a.map((v,i)=>i==8?'12000':v).join(" "));text(await tools.clock__curr_time({}))
```

## L6484

```js
eval(load("recf"))("x2a","21000 22222 21212 11000 22202 21222 22222 21102 22222 22211 22212 22202 22212");text(load('confirmids'));text(await tools.clock__curr_time({}))
```

## L6507

```js
eval(load('recf'))("a3a","21000 11000 21202 21000 22100 21222 22000 22001 22000 21000 12000 22202 21212");text(await tools.clock__curr_time({}));text(load('confirmids'))
```

## L6530

```js
eval(load('recf'))('l1a','11000 10000 00000 10000 11000 10000 10000 11000 10000 10000 10000 10000 11000');eval(load("nshow"))(eval(load("ctable"))())
```

## L6553

```js
eval(load('recf'))('x3a','22222 22222 21100 22000 21101 22222 22212 22122 22222 22211 22212 22202 22222');text(await tools.clock__curr_time({}))
```

## L6574

```js
eval(load("recf"))("s2a","21000 10000 00000 11000 11000 21000 10000 21000 21000 21000 11000 21100 22000");text(load("confirmids"))
```

## L6597

```js
eval(load("recf"))("x4a","22102 12211 21222 22202 22212 22222 22212 22202 21000 22211 22212 22222 22222");text(await tools.clock__curr_time({}));text(load('confirmids'));eval(load("nshow"))(eval(load("ctable"))())
```

## L6605

```js
store("chk13",`import numpy as np
from scipy.special import roots_legendre,spherical_jn
from scipy.optimize import minimize_scalar
for N in [150,400,800]:
 u,w=roots_legendre(N)
 y,v=roots_legendre(3*N)
 z=(y+1)/2
 def S(k,t):
  p=k*z
  q=np.r_[p,k+z/(1-z)]
  dq=np.r_[v*k,v/(1-z)**2]/2
  q2=q*q
  ti=((np.exp(-2*k*k*t)-np.exp(-2*q2*t))/(2*(q2-k*k)))
  angular= ((w*(1-u*u))@((k*k+q2[None,:]-2*k*u[:,None]*q[None,:])**(-2)))
  return np.dot(dq,ti*angular*8*k**2*q2**2*(spherical_jn(1,q)/q)**2*np.exp(-2e-4*q2))
 for t in [.01,1,.1]:
  ans=minimize_scalar(lambda k:-S(k,t),bounds=(.05,6),method="bounded")
  print(N,t,ans.x,-ans.fun)`);await eval(load('runpy'))("chk13")
```

## L6629

```js
eval(load("recf"))("l2a","10000 00000 00000 10000 00000 11000 00000 10000 10000 11001 11000 10000 11000");text(load("confirmids"));text(await tools.clock__curr_time({}))
```

## L6662

```js
let f=eval(load("recf"));f('x5a','22222 12201 21222 22212 22212 22222 22222 22202 11000 22211 22212 22222 22222');f('a4a','22000 11000 21202 21000 22100 21222 22000 22102 22100 21000 22202 22202 22212');text(load('confirmids'));text(await tools.clock__curr_time({}))
```

## L6668

```js
eval(load("nshow"))(eval(load("ctable"))());text(Object.keys(load("confdb")));text(load("n67")[34+31])
```

## L6701

```js
let f=eval(load("recf"));f("s3a","21000 10000 00000 10000 11000 21212 11000 21000 12000 11000 11000 21100 11000");f("l3a","00000 10000 00000 00000 10000 10000 00000 10000 01000 01001 10000 10000 00000");text(await tools.clock__curr_time({}));text(load('confirmids'))
```

## L6727

```js
eval(load("recf"))("l4a","11000 10000 00000 10000 11000 11000 10000 11000 00000 10000 10000 00000 11000");text(await tools.clock__curr_time({}));text(load("confirmids"));eval(load("nshow"))(eval(load("ctable"))())
```

## L6750

```js
eval(load("recf"))("s4a","21000 10000 00000 11000 22000 21000 11000 11000 21000 21000 11000 11100 22000");text(load('confirmids'));text(await tools.clock__curr_time({}));text(load("nca").length)
```

## L6766

```js
eval(load("recf"))("l5a","22000 11000 21000 21000 22000 22000 21000 21000 22000 21000 11000 21000 22000");text(await tools.clock__curr_time({}));text(load("confirmids"))
```

## L6782

```js
eval(load("recf"))("a5a","22000 11000 21202 22202 22000 22222 22000 22102 22222 22211 22202 22202 22212");eval(load("nshow"))(eval(load("ctable"))());text(await tools.clock__curr_time({}))
```

## L6788

```js
text(load('nstate'));text(load("confirmids"));text(load('confdb').s5a);text(load("prevmetric").length)
```

## L6809

```js
store("audit",`r=>{let m=eval(load('nmean')),fit=eval(load('newfit'));let pr=[];for(let i=0;i<4;i++){for(let j=0;j<5;j++){let c=r.Y.slice();c[i]=m(r.vals[i].filter((_,k)=>k!==j));pr.push(fit(c))}}return [r.id,pr.filter(x=>x.b).length, Math.min(...pr.map(x=>x.d)),Math.max(...pr.map(x=>x.d))]}`);text(await tools.clock__curr_time({}));text(load("confdb").s5a)
```

## L6825

```js
eval(load("recf"))("s5a","21000 10000 00000 11000 21100 21000 21000 21000 12000 21000 11000 22202 22100");let r=eval(load("ctable"))();store("confirmed",r);eval(load("nshow"))(r);text(r.map(eval(load("audit"))));text(r[1]);text(r.map(v=>eval(load("rob"))(v,3000)));eval(load('summaryMetrics'))(r);text(r.map(w=>w.vals.map(y=>y.length)).every(k=>k.every(n=>n===5)));await eval(load('release'))('confirmmem')
```
