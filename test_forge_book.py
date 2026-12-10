from fractions import Fraction as F
import csv,http.client,io,json,re,subprocess,sys,unittest
from urllib.parse import urlencode

from forge_book import HEADER,checked,fixture,records,make_examples,timestamp,values
from forge_ui import DEFAULT


def sample(combo=("equity","LOCAL-TAPE","TEST-X","V7"),future=False):
    out=io.StringIO(newline="")
    w=csv.writer(out,lineterminator="\n")
    w.writerow(HEADER)
    for session,ymd,n in (("FIRST","2024-01-02",32),("LATER","2024-01-03",8),("FUTURE","2024-01-04",5)):
        if session=="FUTURE" and not future:continue
        for j in range(n):
            if session=="LATER" and j==3:continue
            x=100+j
            w.writerow((*combo,session,ymd+f"T14:00:{j:02}Z",j,f"{x}|{x-1}",f"{x+2}|{x+3}","40|20","10|20"))
    return out.getvalue()


OPTS=DEFAULT | dict(source="operator", csv=sample(),asset_class="equity",feed="LOCAL-TAPE",symbol="TEST-X",
                    continuity="V7",train="1",horizon="2",asof="2024-01-03T14:00:07Z")


class BookResearch(unittest.TestCase):
    def test_exact_two_level_values_and_fx_horizon(self):
        r=list(records(sample().encode()))[0]
        f=values(r)
        self.assertEqual(f["mid"],F(101))
        self.assertEqual(f["touch"],F(3,5))
        self.assertEqual(f["depth"],F(3,7))
        self.assertEqual(f["micro"],F(508,5))
        report=checked(OPTS)
        self.assertEqual(report["train_pairs"],30)
        self.assertEqual(report["holdout_pairs"],3)
        self.assertEqual(report["pair_loss_reasons"]["holdout"],{"sequence_gap":2,"session_end_or_asof":2})
        self.assertEqual(report["class_counts"],{"down":0,"flat":0,"up":3})
        self.assertEqual(report["selected_recent_snapshots"][3]["missing_sequences_before"],1)
        self.assertEqual([x["mean_net_ticks"] for x in report["comparison"]["prior"]["cost_sensitivity"]],["0","-1/4","-1/2"])

    def test_cutoff_and_identity_do_not_admit_future_or_crypto(self):
        base=checked(OPTS)
        plus=sample(future=True)+ "\n".join(sample(("crypto","LOCAL-TAPE","TEST-X","V7")).splitlines()[1:])+"\n"
        self.assertEqual(base,checked(OPTS|{"csv":plus}))
        early=checked(OPTS|{"asof":"2024-01-03T14:00:05Z"})
        self.assertEqual(early["holdout_pairs"],1)
        self.assertEqual(early["comparison"]["prior"]["accuracy"],1)
        self.assertNotEqual(base["visible_book_sha256"],early["visible_book_sha256"])

    def test_nanosecond_clock_and_strict_validation(self):
        value="2024-01-02T14:00:00.000000009Z"
        self.assertEqual(timestamp(value)-timestamp("2024-01-02T14:00:00Z"),9)
        for malformed in (sample().replace("102|103","99|100",1),sample().replace("40|20","0|20",1),
                          sample().replace("14:00:01Z,1,","14:00:01Z,0,",1)):
            with self.assertRaises(ValueError):list(records(malformed.encode()))
        with self.assertRaises(ValueError):checked(OPTS|{"asset_class":"crypto"})

    def test_fixture_negative_findings_survive_new_workflow(self):
        d=checked(DEFAULT)
        self.assertEqual([d["train_pairs"],d["holdout_pairs"]],[785,938])
        self.assertEqual(d["class_counts"],{"down":184,"flat":575,"up":179})
        for m in d["comparison"].values():
            self.assertEqual(m["correct_three_way"],575)
            self.assertLess(F(m["cost_sensitivity"][0]["mean_net_ticks"]),0)
        cmp=d["comparison"]
        self.assertLess(cmp["prior"]["mean_brier"],cmp["depth"]["mean_brier"])


class BrowserHttp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p=subprocess.Popen([sys.executable,"-B","forge_app.py","--port","0"],text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        cls.port=int(re.search(r"127.0.0.1:(\d+)",cls.p.stdout.readline())[1])
    @classmethod
    def tearDownClass(cls):cls.p.terminate();cls.p.communicate(timeout=5)
    def call(self,path,data=None,headers=None):
        c=http.client.HTTPConnection("127.0.0.1",self.port,timeout=5)
        try:
            h={"Content-Type":"application/x-www-form-urlencoded","Origin":f"http://127.0.0.1:{self.port}"}
            c.request("GET" if data is None else "POST",path,None if data is None else urlencode(data),h|(headers or {}))
            a=c.getresponse();return a.status,dict(a.getheaders()),a.read()
        finally:c.close()
    def test_local_browser_model_comparison_and_export(self):
        self.assertIn(b"Order Book Research Workbench",self.call("/")[2])
        self.assertEqual(self.call("/sample.csv")[2],fixture(7103))
        status,_,body=self.call("/run",OPTS)
        self.assertEqual(status,200)
        self.assertIn(b"microprice",body);self.assertIn(b"LOCAL-TAPE",body)
        status,h,body=self.call("/result.json",OPTS)
        self.assertEqual(status,200);self.assertIn("attachment",h["Content-Disposition"])
        self.assertEqual(json.loads(body),checked(OPTS))
    def test_untrusted_form_and_no_actions(self):
        self.assertEqual(self.call("/orders",OPTS)[0],404)
        self.assertEqual(self.call("/run",OPTS,{"Origin":"null"})[0],403)
        self.assertEqual(self.call("/run",OPTS,{"Sec-Fetch-Site":"cross-site"})[0],403)
        marker="</textarea><span>text not HTML</span>"
        status,h,body=self.call("/result.json",OPTS|{"csv":marker})
        self.assertEqual(status,422);self.assertNotIn("Content-Disposition",h)
        self.assertNotIn(marker.encode(),body)
