"""Recheck the quoted answer numerals against reference and physically specified omissions.
Only the trusted project reference solver runs. No execution of submitted files.
"""
import json,csv,sys,re,types,collections,io,contextlib
from pathlib import Path
import numpy as np
root=Path(__file__).resolve().parent
labels='F+ F- D D0 G ReC+ ImC+ γ 新D 新G 新γ ΔD ΔG Δγ'.split()
def extended(w):
    
    # Replace only the q=1 test in add. Keep the isolated nu row, unlike drop_lower_single.
    src=(root/'design/fourier.py').read_text()
    old="if q==1 and mode=='drop_lower_single': continue"
    assert src.count(old)==1
    code=src.replace(old,"if q==1 and mode=='omit_far_q1': continue")
    # W82/A omits the vacuum termination factor a=1/(1-d*s) per extracted particle.
    anchor='        def terms(left,right):'
    assert code.count(anchor)==1
    code=code.replace(anchor,"""        if mode=='omit_end':
            for part,power_ in [(upper,3),(lower,2)]:
                for k,items in part.items():
                    part[k]=[(name,x*(1-d*s)**power_,r) for name,x,r in items]
"""+anchor)
    # W85/A equation 14 loses 1-t for t=v/s. Use the removable form at v=s.
    kink='    R = (-s*v)*(v-s)/(1-d*s+s*v)*(1-(s+v)/d)'
    assert code.count(kink)==1
    code=code.replace(kink,kink+"\n    if mode=='omit_kink':R=(-s*v)*(-s)/(1-d*s+s*v)*(1-(s+v)/d)")
    # W87/B triangle second difference, missing the translation X=v/s.
    code=code.replace(kink,kink+"\n    if mode in ('omit_shift','omit_shift_reverse'):R=R*s/v")
    # W87/B contracts forward indices on the bra in its effect matrix.
    sector="        q=q1 if new else q0"
    assert code.count(sector)==1
    code=code.replace(sector,sector+"\n        if mode=='omit_shift_reverse':q=-q")
    # W88/B uses 1-d*s in the double-fill term, and retains a subleading nu row.
    code=code.replace("    G = {}","    J.update({'20n':(2,0,(1,3))})\n    G = {}").replace("{'20t':['12'","{'20n':['21','02','11(1)','11(2)'],'20t':['12'")
    code=code.replace('        double=base.copy()',"""        double=base.copy()
        if mode in ('wrong_W','wrong_W_nu'):double*=(-d*s)/(1-d*s)""")
    code=code.replace('        def terms(left,right):',"""        if mode in ('nu','wrong_W_nu'):
            lower[N,].append(('20n',-1j*nu*wedge(0,4),(np.ones_like(v),)))
        def terms(left,right):""")
    # W89/A reverses the two columns in the deep B double capture and pulse.
    vterm="double+=phase*sig*"
    pterm="double+=sig*omega*"
    assert code.count(vterm)==code.count(pterm)==1
    code=code.replace(vterm,"double+=(-1 if mode=='reverse_B' and j==B else 1)*phase*sig*")
    code=code.replace(pterm,"double+=(-1 if mode=='reverse_B' and rev else 1)*sig*omega*")
    # W89/B: replace scattering by -1 and add the extra (1-X) in the kink kernel.
    code=code.replace(kink,kink+"\n    if mode in ('extra_diff','extra_diff_free'):R*=1-v/s")
    code=code.replace("if mode=='free_exchange':","if mode in ('free_exchange','extra_diff_free'):")
    m=types.ModuleType('sensitivity')
    exec(compile(code,'design/fourier.py','exec'),m.__dict__)
    m.CONFIG=json.loads((w/'config.json').read_text())
    outputs={}
    with contextlib.redirect_stdout(io.StringIO()):
        G=m.local()
        for mode in ['exact','omit_far_q1','omit_end','omit_kink','omit_shift','omit_shift_reverse','wrong_W','nu','wrong_W_nu','reverse_B','extra_diff','extra_diff_free']:
            outputs[mode]=m.solve(G,24,11,80,mode=mode)
    result={}
    for i,t in enumerate('AB'):
        test=json.loads((w/'删项改后.json').read_text())['result'][t]
        np.testing.assert_allclose(outputs['exact'][i],test['table'],rtol=2e-6,atol=4e-11)
        result[t]={k:np.array(d['value']) for k,d in test['tests'].items() if k!='coarse'}
        for mode in ['omit_far_q1','omit_end','omit_kink','omit_shift','omit_shift_reverse','wrong_W','nu','wrong_W_nu','reverse_B','extra_diff','extra_diff_free']:
            v=outputs[mode][i]
            result[t][mode]=np.r_[v[0],v[1,[2,4,7]],v[2,[2,4,7]]]
    return result
def main(root):
    rows=[];cache={}
    for q,text in json.loads((root/'强档摘录.json').read_text()).items():
        w,t=q.split('/')
        paper=(root/w/'jobs'/f'Solve3{t}'/'output/answer.txt').read_text()
        source=paper.replace('−','-').replace('–','-').replace('＋','+')
        source=re.sub(r'([+-])\s+(?=\d|\.)',r'\1',source)
        source=re.sub(r'\s*[×·]10\^\{?([+-]?\d+)\}?',r'e\1',source)
        source=re.sub(r'([×·])10([⁻⁺⁰¹²³⁴⁵⁶⁷⁸⁹]+)',lambda m:'e'+m[2].translate(str.maketrans('⁻⁺⁰¹²³⁴⁵⁶⁷⁸⁹','-+0123456789')),source)
        nums=list(map(float,re.findall(r'[+-]?(?:\d*\.\d+|\d+[eE][+-]?\d+)(?:[eE][+-]?\d+)?',source)))
        y=np.array([float(v) for v in text.split()])
        assert len(y)==14
        for v in y:
            assert any(np.isclose(v,x,rtol=1.e-12,atol=1.e-15) for x in nums),(q,v)
        if w not in cache:cache[w]=extended(root/w)
        ref=cache[w][t]
        checks={k:abs(y/b-1) for k,b in ref.items()}
        print(q,{k:int((e<=.005).sum()) for k,e in checks.items() if k=='exact' or (e<=.005).sum()>=5})
        for i,label in enumerate(labels):
            r=dict(题号=q,分量=label,强档卷面=y[i])
            for k,b in ref.items():
                r[k]=b[i]
                r[k+'_相对误差']=checks[k][i]
            rows.append(r)
    with (root/'强档物理复算.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
if __name__=='__main__':main(root)
