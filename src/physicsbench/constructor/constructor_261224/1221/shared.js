// L2241
store("publishmem",`async (s)=>{let r=await tools.exec_command({cmd:"python3 -B -c '"+("import _posixshmem as shm,os,secrets\\nname=\\"/pb\\"+secrets.token_hex(9)\\ndata="+JSON.stringify(s)+".encode()\\nf=shm.shm_open(name,os.O_CREAT|os.O_EXCL|os.O_RDWR,0o600)\\ntry:\\n os.ftruncate(f,len(data))\\n import mmap\\n m=mmap.mmap(f,len(data))\\n m[:]=data\\n print(name,len(data),flush=True)\\n input()\\nfinally:\\n shm.shm_unlink(name)\\n os.close(f)").replaceAll("'","'\\\\''")+"'",tty:true,yield_time_ms:400});text(r);return r.session_id||0}`);

// L2255
store("publishmem",load("publishmem").replace("tty:true",`sandbox_permissions:"require_escalated",justification:"能否仅用临时共享内存向独立盲测会话分发相同的公开题面，完成后释放，不写工作区文件？",tty:true`));

// L2262
store("readmem",`python3 -B -c 'import _posixshmem as s,mmap;print(mmap.mmap(s.shm_open("NAME",0),0,access=mmap.ACCESS_READ)[:].decode())'`);

// L2270
store("release",`async k=>text(await tools.write_stdin({session_id:load(k),chars:"\\n"}))`);

// L2270
store("publishmem",load("publishmem").replace("f,len(data)","f,65536").replace("f,len(data)","f,65536").replace("m[:]=data","m[:len(data)]=data"));store("readmem",load("readmem").replace("),0,access","),65536,access").replace("[:].decode()",`[:].rstrip(b"\\\\x00").decode()`));

// L2279
store("readmem",load("readmem").replace('b"\\\\x00"','bytes(1)'));

// L5235
store('sendmemn',`async(k,s)=>{let h=load("publishmem").replace("text(r);return r.session_id||0","store(k+'name',r.output.split(' ')[0]);text(r);return r.session_id||0");store(k,await eval(h)(s))}`);
