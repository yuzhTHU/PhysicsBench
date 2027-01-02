"""Physics bank. Each discrete design is used at most once. All calibrations are pre-score."""
import json, math, random, csv, contextlib,io,hashlib,time,sys,itertools,subprocess
from pathlib import Path
import numpy as np
root=Path(__file__).resolve().parents[1]
lib=root/'design'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def get(p):return json.loads(p.read_text())
def put(p,v):
 with p.open('x') as f:json.dump(v,f,ensure_ascii=False,indent=1)
# Primary vs auxiliary cycles are physical operations in a labelled spin tensor product.
topos=[('123','132',3),('123','134',3),('12345','13524',5),('1234','1432',4),('1234','1342',4),('12345','13254',5),('1234','1352',4),('123','145',3),('12345','15432',5),('12345','14253',5),('1234','1542',4),('1234','1325',4),('12345','12534',5),('12345','12453',5),('1234','1253',4),('123','142',3),('1234','1245',4),('1234','1543',4)]
def disp(c):
 x,y,k=topos[c['geom']]
 return f'右({x})左({y})'
def perm(x,r):
 v=list(range(r))
 for a,b in zip(x,x[1:]+x[:1]):v[int(a)-1]=int(b)-1
 return v
def options(w):
 i=int(w.name[1:])-49
 used={(c['geom'],c['legs'],c['branch']) for cfg in get(root/'records/history.json').values() for c in cfg.values()}
 for f in w.parent.glob('W*/config.json'):
  if f.parent==w:continue
  for c in get(f).values():used.add((c['geom'],c['legs'],c['branch']))
 proposals=[]
 for ix in range(3):
  row={}
  for j,t in enumerate('AB'):
   rng=random.Random(774833+1000*i+ix*11+j)
   for shift in range(300):
    topo=(2*i+j+ix*3+shift)%len(topos)
    legs=['yz','y','z'][(i+ix+shift//len(topos)+j)%3]
    branch=(1+i+ix+j+shift//(3*len(topos)))%3
    if (topo,legs,branch) not in used:break
   else:raise ValueError('need new geometry')
   used.add((topo,legs,branch))
   x,y,k=topos[topo];r=max(map(int,x+y))
   a=lambda lo,hi:rng.randint(lo,hi)/100.
   sign=lambda:rng.choice([-1,1])
   odd=(i+j)%2
   q0=rng.randint(0,k-1);q1=rng.choice([u for u in range(k) if u!=q0 and (u+q0)%k!=0])
   old=[t,a(33,158),sign(),sign(),1,sign(),1,*[a(18,60)*sign() for _ in range(6)],a(-225,-175),a(57,172)*sign(),a(48,162)*sign(),r,odd,q0,q1]
   row[t]=dict(old=old,py=perm(x,r),pz=perm(y,r),order=k,legs=legs,delta=a(45,127)*sign(),bias=sign()*a(38,107),branch=branch,geom=topo)
  proposals.append(row)
 return proposals
def title(c):
 return ('成功率','同相幅度','正交幅度')[c['branch']]
def body(c):
 t,phi,kap,a,b,e,g,x,y,m,n,u,v,h,alpha,beta,r,odd,q0,q1=c['old']
 text=(lib/'blueprint.base').read_text().splitlines()
 text='\n'.join(text[:7]);text=text[text.index('格点x'):]
 text=text.replace('泡利链','泡利矩阵给出的链哈密顿量为').replace('。正相位计算基','。采用正相位计算基')
 if odd:text=text.replace('c+e)|A+c,N,B+e','c+m+e)|A+c,N+m,B+e')
 vec='B−m，J₂=N，ω=−.73+.58i，δ=.78' if odd else 'A−m，J₂=B，ω=.81−.52i，δ=−.61'
 side={'y':'仅右区','z':'仅左区','yz':'两个子区分别'}[c['legs']]
 signal=['F_m','F_m Re C_m','F_m Im C_m'][c['branch']]
 return text+f"""
取 J₁={vec}，φ={phi}，κ={kap}，(a,b,c,e)=({a}m,m,{e}m,m)，ξ={x}{y:+}i，μ={m}{n:+}i，ν={u}{v:+}i，h={h}。i 为虚数单位。
制备 r={r} 份完全相同、独立、同一 m 的系统，每份各有 R，按1至r编号。演化后只作一次联合二值 Lüders 测量。成功要求每份均满足上述计数并通过如下附加投影。第一窗右区 [h,−1)，左区 [−3,h)。在上述计数子空间，Π将各区物理自旋配置分别按循环 {disp(c)} 送至下一编号，未列出的固定，无附加交换负号。第一份第一窗位置基 |y,z⟩ 中 y>z 是两上旋格点。{side}按实际格点首尾反序，未动区保持，得到 y′,z′。J|y,z⟩=(−i)^(y′+z′−y−z)|y′,z′⟩。D̂|y,z⟩=exp(i[{alpha}(u_y+2){beta:+}(u_z+2)])|y,z⟩。U=D̂ exp(iγJ) 只作用于该窗。附加投影取 UΠU† 的本征值 exp(2πiq/{c['order']}) 所对应子空间，原 q={q0}。不读取任何分支、位置等。成功后仅保留第一份 R 和第三窗，余者按物理格点张量积偏迹并条件归一为 ρ_m(t)。
记联合成功率为 ℓ^(−p)[F_m(γ)+o(1)]，取共同首阶。C_m(γ)=lim⟨1,w_t|ρ_m(t)|0,空⟩，空为第三窗全下，w_t 为单上旋归一态，在 −.25≤u<.75 内振幅 (−i)^x exp(2idt)/√M_t，其他为0，M_t 为该段格点数。定义信号 L_m={signal}（无成功时记零）。在 0≤γ<π 最大化 L_+ {c['bias']:+} L_-，并列取最小角。两种 m 使用同一个最优角。在此角求两种条件态的极限迹距离 D、对 R 做计算基非选择测量后的对应量 D₀ 及 G=D−D₀。迹距离含因子1/2。
由微观动力学给出共同指数、全局最优角、该角下 F_±、D、D₀、G、C_+ 的可计算表达与数值。仅将 q 改为 {q1} 且 φ 改为 {round(phi+c['delta'],3)}，重新优化，预测新角、新D、新G及三者新减旧的差（角直接相减）。说明全部同阶通道和精确计数依据，可引用适用的有限时中间恒等式。明示局部、匹配、远尾假设，接受受控等价论证。独立定量交叉核查真实初态在原最优角投影后仍对结果有非平凡贡献的至少一项领先干涉，说明未测部分错配会怎样改变它、检验范围与误差控制。只验归一、孤粒子或任意小系统不足。各指定数值相对误差≤.5%，复数分量及差值各按自身计，真零给出依据。""".replace('+-','−')
def refs(c):
 key='2103.07443 部分转置矩及对称扇区' if c['geom'] in (0,3,8) else ('quant-ph/0308008 置换网络测多体不变量' if c['old'][16]==5 else 'quant-ph/0401067 多副本多项式观测')
 return '共同动力学据 2612.05902 的扩展湮灭算符和相互作用前沿。测量借鉴 '+key+'。多孔叠加、投影、校准由本题自定，原文不含改题答案。'
def mathtext(c,local):
 a=(lib/'math.base').read_text().splitlines()
 L='\n'.join(a[:27]).replace('N 在 W 题不动，在 X 题移 m','N 随题设位移（未移时取0）').replace('两题原双','原双')
 L+="""
消格点载波后 J 的因子正好消去，相应区间关于自身中点反射，取整改变连续坐标 O(1/ℓ)。物理自旋置换没有负号，格点载波按区域分解，与置换相容。附加投影只在偏迹掉的空间内，利用偏迹循环性可合并成一次。
以 A 为单份首窗未归一边缘，a=tr A。V_j=Π^j。将 V_j 的第2至末份输入接上 A 的行、输出接其列，分别按两区置换方向缩并，留下第一份输出、输入，所得矩阵 T_j。T₀=a^(r−1)I，此处与初态同名符号无关。反步长给伴随。投影有效插入 M_q=Σ_{j=0}^{k−1}exp(−2πiqj/k) U T_j U†/k，其中 k 为置换阶。输出不能用全迹代替。K(l,l')=⟨B_l'|(M_q⊗I余态)|B_l⟩，Z=tr K，Σ_q Z=a^r，p=8r，F_m=Z/.48^r。固定副本数时张量积误差受单份二范数误差控制，正系数允许归一。
U=D̂(cosγ+i sinγ J)，故 K 及未归一信号仅含常数、cos2γ、sin2γ。F_m C_m=∫K_m(u,0)du/.48^r，积分在指定测试段，勿误用归一相干。读数线性组合的余弦、正弦系数 b,c 用显式展开或三个角精确提取，非零时唯一最优角为 atan2(c,b) 对2π取模后除二。新制备改变相位和扇区，全部重新计算，条件归一后做谱差。各量误差以给定的前沿假设为条件。
"""
 return L+'\n'+'\n'.join(a[30:32])+f'\n原设置最优角下，上述留 B 交叉对 C_+ 的复贡献 {local.real:.11g}{local.imag:+.11g}i。'

def evaluate(cfg,full=False,dual=True):
 import importlib.util
 def use(name):
  sp=importlib.util.spec_from_file_location('analytic',lib/(name+'.py'));m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m)
  m.CONFIG=cfg
  return m
 m=use('fourier')
 logs=io.StringIO()
 with contextlib.redirect_stdout(logs):
  G=m.local()
  exact=m.solve(G,24,11,80,detail=True)
  if dual:
   n=use('position')
   for i,c in enumerate(cfg.values()):
    other=n.evaluate(c,24,64,14)
    assert np.allclose(exact[i],other,rtol=2e-6,atol=4e-11),(c,exact[i],other)
  coarse=m.solve(G,17,9,52)
 checks={line.split()[1]:list(map(complex,line.split()[2:])) for line in logs.getvalue().splitlines() if line.startswith('check ')}
 assert all(abs(r[3])>1e-10 for r in checks.values())
 tests={'exact':exact,'coarse':coarse}
 for mode in ['drop_far_single','drop_lower_single','drop_pulse_single','drop_pulse_double','free_exchange','witness_only'] if full else ['drop_far_single','drop_pulse_single']:
  with contextlib.redirect_stdout(logs):tests[mode]=m.solve(G,24,11,80,mode=mode,detail=mode=='witness_only')
 if full:
  wits={line.split()[1]:list(map(complex,line.split()[2:])) for line in logs.getvalue().splitlines() if line.startswith('check ')}
  for t in cfg:assert max(abs(a-b) for a,b in zip(checks[t][:3],wits[t][:3]))<1e-12
 def vec(v):return np.r_[v[0],v[1,[2,4,7]],v[2,[2,4,7]]]
 res={}
 for i,t in enumerate(cfg):
  x=vec(exact[i])
  assert np.all(np.isfinite(x)) and min(abs(x))>1e-10 and all(0.001<a<3.141 for a in exact[i,:2,7])
  res[t]=dict(table=exact[i].tolist(),local=str(checks[t][-1]),coefficients=list(map(str,checks[t][:3])),tests={})
  for key,data in tests.items():
   y=vec(data[i]);e=abs(y/x-1)
   assert np.all(np.isfinite(y))
   res[t]['tests'][key]=dict(count=int(sum(e>.005)),max=float(max(e)),value=y.tolist())
  assert res[t]['tests']['coarse']['count']==0
 return res
def ablate(w,stage):
 cfg=get(w/'config.json')
 dest=w/('删项'+stage+'.json')
 if dest.exists():return get(dest)['result']
 r=evaluate(cfg,True,stage=='选文')
 for t in 'AB':
  for k in ['drop_far_single','drop_pulse_single','witness_only']:assert r[t]['tests'][k]['count']>=3,(t,k)
 if stage=='改后':assert get(w/'删项选文.json')['result']==r
 fs=[w/'config.json',lib/'fourier.py',lib/'position.py',*(w/'inbox'/'Source'/f'{t}.txt' if stage=='选文' else w/'inbox'/'Answer'/f'Q{t}.txt' for t in 'AB')]
 put(dest,dict(at=time.time(),result=r,hash={str(p.relative_to(root)):sha(p) for p in fs}))
 return r
if __name__=='__main__':
 for i,j in [(49,0),(50,0),(52,2)]:
  cfg=options(root/('W'+str(i)))[j]
  r=evaluate(cfg,True)
  print(i,[(t,disp(cfg[t]),len(body(cfg[t])),[v['count'] for v in o['tests'].values()]) for t,o in r.items()],flush=True)
