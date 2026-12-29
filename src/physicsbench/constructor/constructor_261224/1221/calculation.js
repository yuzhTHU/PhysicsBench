// L5473
store("np",`async (code,k='nnum',wait=9000)=>{let r=await tools.exec_command({cmd:"OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 python3 -B -c "+ "'"+("import numpy as np,math,scipy.linalg as la,scipy.optimize as opt\\nnp.set_printoptions(precision=7)\\n"+code).replaceAll("'","'\\\\''")+"'",max_output_tokens:4000,yield_time_ms:wait});store(k,r.output);store(k+"id",r.session_id||0);text(r.output.slice(0,2500));if(r.session_id)text(r.session_id)}`)

// L6437
store('runpy',`async k=>text(await tools.exec_command({cmd:"python3 -B -c '"+load(k).replaceAll("'","'\\\\''")+"'",yield_time_ms:5000}))`);
