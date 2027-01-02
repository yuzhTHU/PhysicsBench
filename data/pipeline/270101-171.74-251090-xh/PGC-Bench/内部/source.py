"""Read only local documents. Preserve the digest of the source as well as the extracted text."""
import re,subprocess,shutil,sys,os,tempfile
from pathlib import Path
from pgc import need,write,digest
SWIFT="""
import Foundation
import PDFKit
let url=URL(fileURLWithPath:CommandLine.arguments[1])
guard let doc=PDFDocument(url:url), !doc.isLocked else { exit(3) }
for i in 0..<doc.pageCount {
    print("PAGE "+String(i+1))
    print(doc.page(at:i)?.string ?? "")
}
"""
def text_from(path,cache=None):
    need(path.is_file() and not path.is_symlink(),'须为本地文件')
    if path.suffix.lower()=='.txt':return path.read_text(encoding='utf-8-sig')
    need(path.suffix.lower()=='.pdf','支持本地 PDF 或 txt 正文')
    path=path.resolve()
    if shutil.which('pdftotext'):
        raw=subprocess.check_output(['pdftotext','-enc','UTF-8',str(path),'-'],timeout=150)
        return raw.decode()
    if sys.platform=='darwin' and shutil.which('swift'):
        with tempfile.TemporaryDirectory() as folder:
            main=Path(folder)/'main.swift'
            main.write_text(SWIFT)
            args=['swift','-module-cache-path',str(cache or Path(folder)/'cache'),str(main),str(path)]
            return subprocess.check_output(args,timeout=180).decode()
    try:
        import pypdf
    except ImportError:raise RuntimeError('PDF 转文本需要 pdftotext、macOS Swift 或 pypdf，也可直接使用论文全文 txt。')
    return '\n'.join(f'PAGE {i+1}\n'+(p.extract_text() or '') for i,p in enumerate(pypdf.PdfReader(path).pages))
def register(path,files):
    with tempfile.TemporaryDirectory() as folder:
        ingest(path,files,Path(folder)/'cache')
def ingest(path,files,cache):
    need(len(files)==6,'一次必须六篇论文')
    tags={};sources={};meta={}
    need(not path.exists(),'工作目录已存在，断点续跑时只给工作目录')
    for n,f in enumerate(files,1):
        text=text_from(f,cache).replace('\x00',' ')
        tag=re.search(r'arxiv\s*:\s*(\d{4}\.\d{4,5}v[1-9]\d*)\b',text[:9000],re.I)
        need(tag and len(text)>2500,'无法从开头读出带版本的 arXiv 号，或正文过短 '+str(f))
        code=tag[1].split('v')[0]
        need(code not in sources,'同一篇论文重复')
        sources[code]=text
        k='Q%02d'%n
        tags[k]=tag[1]
        meta[k]=dict(version=tag[1],sha256=digest(f),kind=f.suffix.lower())
    path.mkdir(parents=True,exist_ok=False)
    (path/'original').mkdir()
    for code,text in sources.items():(path/'original'/(code+'.txt')).write_text(text)
    write(path/'题源.json',tags)
    write(path/'原文件摘要.json',meta)
