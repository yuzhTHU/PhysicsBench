// L925
store('pdfcmd',`ids=>\`python3 -B -c 'import subprocess,concurrent.futures
def fetch(id):
 p=subprocess.run(["curl","-fsSL","--retry","3","--retry-all-errors","--max-time","35","https://arxiv.org/pdf/"+id],stdout=subprocess.PIPE)
 if p.returncode:return id+" unavailable"
 return id+"\\\\n"+subprocess.check_output(["/Users/harvey/.cache/codex-runtimes/codex-primary-runtime/dependencies/native/poppler/poppler/bin/pdftotext","-","-"],input=p.stdout).decode()
with concurrent.futures.ThreadPoolExecutor(4) as pool:
 for val in pool.map(fetch,\${JSON.stringify(ids)}):print("___PAPER___"+val,flush=True)'\``)

// L1808
store("p20",`async (code,k,timeout=500,max=100000)=>{let r=await tools.exec_command({cmd:"python3 -B -c "+ "'"+code.replaceAll("'","'\\\\''")+"'",sandbox_permissions:"require_escalated",justification:"能否在内存读取 arXiv 公开论文目录和正文，用于这批跨学科选题和核验？不会写入文件。",max_output_tokens:max,yield_time_ms:timeout});store(k,r.output);store(k+"id",r.session_id||0);text([k,r.session_id,r.output.length,r.output.slice(0,150)])}`)

// L4763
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

// L4772
store('drainnew',`async(k,t=1000)=>{let id=load(k+'id');if(id){let r=await tools.write_stdin({session_id:id,chars:'',yield_time_ms:t,max_output_tokens:1800000});store(k,load(k)+r.output);store(k+'id',r.session_id||0)}text([k,load(k).length,load(k+'id'),load(k).slice(0,270)])}`);

// L4797
store("listn", load('fetchlists').replace('"/recent"','"/new"').replace('list-title mathjax">','list-title[^>]*>').replace('pool.map(get,','[j.result() for j in concurrent.futures.as_completed([pool.submit(get,cat) for cat in ').replace("DA']):","DA']])]:").replace('for s in [j.result() for j in','for j in').replace(']])]:print(s',']]):print(j.result()').replace('"18"','"10"'));

// L4819
store('pullnew',`async (ix,k)=>{let ids=ix.map(i=>load("n67")[i-1].slice(0,10));let cmd=eval(load("pdfcmd"))(ids).replace('"35"','"20"').replace('p.stdout).decode()','p.stdout).decode(errors="replace")').replace('val,flush=True','val+"__ENDDOC__",flush=True');let r=await tools.exec_command({cmd,sandbox_permissions:"require_escalated",justification:"能否在内存中读取本轮全新论文全文，核实研究目标、数据和复算条件，不保存文件？",max_output_tokens:1800000,yield_time_ms:500});store(k,r.output);store(k+'id',r.session_id||0);text([k,r.session_id,r.output.length])}`);

// L4857
store("indexn",`(k='batchn')=>{let v=load(k).split('___PAPER___').slice(1);let bad=[];for(let raw of v){if(!raw.includes('__ENDDOC__'))continue;let j=1+load("n67").findIndex(t=>t.slice(0,10)===raw.slice(0,10));let t=raw.split('__ENDDOC__')[0].slice(11).replace(/curl: \\(\\d+\\).*?\\n|Syntax Warning: .*?\\n/g,'').replace(/\\s+/g,' ');if(t.length<300)bad.push(j);else store('DOC'+j,t)}text([v.length,bad])}`);

// L4893
store('peekd',`(a,b,n=420)=>{for(let i=a;i<=b;i++){let v=load("DOC"+i);if(!v)continue;let p=v.search(/abstract\\b/i);if(p<0||p>2700)p=240;text(i+' '+v.slice(p,p+n)+'\\n')}}`);

// L4944
store("nget",`async(urls,k,wait=500)=>{let code=\`import subprocess,concurrent.futures
def get(u):
 p=subprocess.run(["curl","-fsSL","--max-time","16","--retry","3","--retry-all-errors",u],capture_output=True)
 b=p.stdout
 if b.startswith(b"%PDF"):
  b=subprocess.run(["/Users/harvey/.cache/codex-runtimes/codex-primary-runtime/dependencies/native/poppler/poppler/bin/pdftotext","-","-"],input=b,capture_output=True).stdout
 return "___PAGE"+str(urls.index(u))+"__"+b.decode(errors="replace")[:6000000]+"___ENDPAGE"
urls=\${JSON.stringify(urls)}
with concurrent.futures.ThreadPoolExecutor(4) as p:
 for q in p.map(get,urls): print(q,flush=True)\`;await eval(load('p20'))(code,k,wait,1750000);while(load(k+'id'))await eval(load('drainnew'))(k,20000);for(let m of load(k).matchAll(/___PAGE(\\d+)__([\\s\\S]*?)___ENDPAGE/g))store(k+m[1],m[2]);text(urls.map((u,i)=>load(k+i)?.length))}`);

// L5010
store("sn",`(i,r,n=2,m=300)=>{let s=load("DOC"+i);text([i,[...s.matchAll(new RegExp(r,'ig'))].slice(0,n).map(x=>s.slice(Math.max(x.index-55,0),x.index+m))])}`);

// L5059
store('esearch',`async (pairs)=>{await Promise.all(pairs.map(async ([id,q])=>{let w=await tools.web__run({search_query:[{q}],response_length:'medium'});store("w"+id,w);text([id,w.split("\\n").filter(v=>v.includes("(http")).slice(0,3).map(x=>x.slice(-170))])}))}`);
