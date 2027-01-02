"""Offline necessary conditions for the unmodified four-anchor fit.
Usage: python3 engine/difficulty_screen.py [--codes ten-digits ten-digits ten-digits ten-digits]
Only hypothetical work should be given to constructors. Never used by raters.
"""
from decimal import Decimal as D,localcontext,ROUND_CEILING
from pathlib import Path
import argparse,csv,json,re
root=Path(__file__).resolve().parent.parent
def strict_bound():
 # P_i decreases with d. At d=170 it decreases with slope for i=0..2 and increases for i=3.
 with localcontext() as c:
  c.prec=32
  def upper(a,h):
   return sum(D(100)/(1+((170-x)*a).exp()) for x in (157,164,169))+(D(100) if h is None else D(100)/(1+(-5*h).exp()))
  largest=upper(D('0.5'),None)
  for j in range(1500,5000):
   largest=max(largest,upper(D(j)/10000,D(j+1)/10000))
  return (largest+D('1e-23')).quantize(D('0.01'),rounding=ROUND_CEILING)
def code(s):
 if not re.fullmatch('[012]{10}',s):raise argparse.ArgumentTypeError('十位档码只允许 0、1、2')
 return D(sum(int(t)*[15,25,20,25,15][i//2] for i,t in enumerate(s)))/4
def limits(y,cap):
 return [sum(y),y[3]-y[2],'排除' if sum(y)>=200 else '未排除','排除' if sum(y)>cap or y[3]-y[2]<15 else '未排除']
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--codes',type=code,nargs=4);args=p.parse_args()
 cap=strict_bound()
 print('斜率至少 0.15 且 EDI 至少 170 时，四档原始分合计上界',cap)
 if args.codes:
  print('假设情形',*args.codes,'合计/高端差/单题超过170/原四项',*limits(args.codes,cap));return
 data=json.loads((root/'summary.json').read_text(),parse_float=D,parse_int=D)
 with (root/'得分合计检查.csv').open('w',encoding='utf-8-sig') as f:
  w=csv.writer(f);w.writerow('题目 Luna Sol Astra 6.3Astra 合计 高端差 超170必要条件 原四项必要条件'.split())
  for k,v in data['result']['total']['rated']['individuals'].items():
   vals=limits(v['Y'],cap)
   assert not (v['joint'] and vals[-1]=='排除')
   assert not (v['valid'] and v['d']>170 and vals[-2]=='排除')
   w.writerow([k,*v['Y'],*vals])
if __name__=='__main__':main()
