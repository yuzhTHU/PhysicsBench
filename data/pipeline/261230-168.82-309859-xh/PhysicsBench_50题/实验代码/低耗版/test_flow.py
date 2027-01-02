"""Integration tests use temporary anonymous packets and archived marks only."""
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from flow import ARCHIVE, assess, empty, fit, hashes, marks, prepare, read, slots, solver_prompt, rater_prompt


class Tests(unittest.TestCase):
    def copy(self, q):
        orig=ARCHIVE/q
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        w=Path(tmp.name)/orig.parent.name
        (w/"inbox").mkdir(parents=True)
        p=w/orig.name
        p.mkdir()
        for n in ("frozen","public","no_submission"):
            if (orig/n).exists():
                shutil.copytree(orig/n,p/n)
        shutil.copyfile(orig/"frozen.json",p/"frozen.json")
        audit=read(orig.parent/"audit.json")
        self.log={}
        for i in range(4):
            k=f"Solve{i}{p.name}"
            shutil.copytree(orig.parent/"jobs"/k,w/"jobs"/k)
            self.log[k]=audit[k]
        if (orig.parent/"incidents.json").exists():
            shutil.copyfile(orig.parent/"incidents.json",w/"incidents.json")
        def refresh():
            (w/"audit.json").write_text(json.dumps(self.log))
        refresh()
        prepare(p)
        old=read(orig/"anon.json")
        new=read(p/"anon.json")
        self.calls=[]
        def dispatch(specs):
            self.calls.append([s[0] for s in specs])
            for k,d,prompt,model,effort in specs:
                item=new[k]
                source,=[n for n,y in old.items() if item["m"]==y["m"] and item["g"]==y["g"]]
                src=orig.parent/"jobs"/source
                job=w/"jobs"/k
                (job/"output").mkdir(parents=True)
                text=(src/"output/marks.tsv").read_text().split("\t",1)[1]
                (job/"output/marks.tsv").write_text(item["blind"]+"\t"+text)
                meta=read(src/"job.json")
                meta.update(initial=hashes(d),final={**hashes(d),**hashes(job/"output")})
                meta["cmd"][-1]=prompt
                (job/"job.json").write_text(json.dumps(meta))
                self.log[k]=audit[source]
        self.dispatch,self.refresh=dispatch,refresh
        return p

    def test_resume(self):
        p=self.copy("W50/A")
        first=assess(p,self.dispatch,self.refresh)
        self.assertNotIn("second",first["codes"])
        self.assertEqual(list(map(len,self.calls)),[4])
        final=assess(p,self.dispatch,self.refresh,"joint")
        self.assertEqual(list(map(len,self.calls)),[4,4])
        self.assertAlmostEqual(final["all"]["d"],read(ARCHIVE/"W50/A/results.json")["all"]["d"])
        self.assertEqual(final,assess(p,self.dispatch,self.refresh,"joint"))
        self.assertEqual(len(self.calls),2)
        k=final["jobs"][0]
        (p.parent/"jobs"/k/"output/marks.tsv").write_text("changed")
        with self.assertRaises(ValueError):
            marks(p,k)

    def test_edge_cases(self):
        for name,skip in [("W52/B",[0]),("W55/B",[0]),("W60/A",[]),("W73/A",[]),("W73/B",[])]:
            with self.subTest(name=name):
                p=self.copy(name)
                first=assess(p,self.dispatch,self.refresh)
                self.assertEqual(first["skipped"],skip)
                self.assertEqual(first["all"]["Y"],[v["a"] for v in read(ARCHIVE/name/"results.json")["rows"]])
                self.assertEqual(len(first["jobs"]),4-len(skip))
                if skip:
                    out=p.parent/"jobs"/f"Solve0{p.name}"/"output"
                    out.mkdir(exist_ok=True)
                    (out/"evidence.txt").write_text("evidence")
                    self.assertFalse(empty(p,0))
                    with self.assertRaises(ValueError):
                        slots(p)

    def test_perfect(self):
        p=self.copy("W52/B")
        a=assess(p,self.dispatch,self.refresh)
        b=assess(p,self.dispatch,self.refresh,check_perfect=True)
        self.assertEqual(a["all"],b["all"])
        self.assertEqual(list(map(len,self.calls)),[3,1])
        self.assertEqual(b["confirmed_full"],[3])
        self.assertEqual(len(assess(p,self.dispatch,self.refresh,"full")["jobs"]),8)
        self.assertEqual(sum(map(len,self.calls)),8)

    def test_optional_prompt(self):
        p=self.copy("W50/B")
        _,_,common=slots(p)
        sp=solver_prompt(p)
        rp=rater_prompt(p,common,True)
        self.assertIn((p/"public/question.txt").read_text(),sp)
        self.assertNotIn((p/"frozen/reference.md").read_text().strip(),sp)
        self.assertIn(common,rp)
        for k,info in read(p/"anon.json").items():
            self.assertNotIn(info["blind"],rp)
            self.assertNotIn(k,rp)
        self.assertEqual(len(assess(p,self.dispatch,self.refresh,"joint",True)["jobs"]),4)

    def test_invalid_fit(self):
        z,=fit([{"first":["0000000000"]*4}])
        self.assertFalse(z["init"]["valid"])
        self.assertTrue(z["review"]["joint"])

if __name__=="__main__":
    unittest.main()
