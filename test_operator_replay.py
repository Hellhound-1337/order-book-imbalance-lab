import json,math,pathlib,subprocess,sys,unittest
from fractions import Fraction as F
import q01
import operator_replay as op
ROOT=pathlib.Path(__file__).resolve().parent
def cli(*args):
 return subprocess.run([sys.executable,"-B","operator_replay.py",*args],cwd=ROOT,capture_output=True,timeout=7)
class Replay(unittest.TestCase):
 def test_generator_and_unchanged_train_calibration_prefix(self):
    for seed in q01.SEEDS:
      x=list(q01.synth(seed));self.assertEqual(x,list(op.synth(seed,18)))
      for shift in (14,22):
       self.assertEqual(x[:14*q01.N],list(op.synth(seed,shift))[:14*q01.N])
 def test_frozen_class_baselines_and_cost_overlap_at_zero_lag(self):
    v=cli("--lag","0","--cost","0");self.assertEqual(v.returncode,0,v.stderr)
    got=json.loads(v.stdout)["runs"][0]
    ref=json.loads((ROOT/"evidence/report.json").read_bytes())["individual_trials"]
    for group,g in got["groups"].items():
      for method,x in g["baseline_next_snapshot_probabilities"].items():
       row=next(r for r in ref if r["seed"]==7103 and r["split"]=="holdout_"+group and r["method"]==method)
       self.assertEqual(x["count"],row["total"]);self.assertEqual(x["nonflat"],row["nonflat"])
       self.assertTrue(math.isclose(x["mean_three_class_brier"],row["mean_multiclass_brier"],abs_tol=1e-14))
       if method in ("touch","depth"):
        a=g["touch_cost_diagnostics"][method]["0"]
        self.assertEqual(a["count"],row["diagnostics"]["annotated_count"])
        self.assertTrue(math.isclose(float(F(a["net_ticks"]["0"])),row["diagnostics"]["cost_ticks_round_trip"]["0"]))
 def test_costs_erase_positive_raw_fixture_and_same_lag_support(self):
    r=cli("--lag","0","--lag","2","--cost","0","--cost","0.25","--detail-end","40")
    self.assertEqual(r.returncode,0,r.stderr)
    run=json.loads(r.stdout)["runs"][0];x=run["groups"]["ordinary"]
    self.assertEqual(x["lag_common_support_count"],948)
    v=x["touch_cost_diagnostics"]["depth"]
    self.assertEqual([(a["count"],a["mean_gross_ticks"],a["net_ticks"]["0"],a["net_ticks"]["1/4"]) for a in v.values()],
      [(173,"36/173","-332/173","-1501/692"),(173,"29/173","-358/173","-1605/692")])
    self.assertTrue(run["detail"])
    for a in run["detail"]:
      self.assertEqual(a["entry_event"]-a["event"],a["lag"])
      self.assertEqual(a["exit_event"]-a["entry_event"],1)
      net=(a["exit_bid"]-a["entry_ask"] if a["side"]==1 else a["entry_bid"]-a["exit_ask"])
      self.assertEqual(F(a["gross_x2"]-a["touch_x2"],2),net)
 def test_independent_known_touch_arithmetic_buy_and_sell(self):
    rows=[dict(gross_x2=6,touch_x2=4,side=1,entry_bid=99,entry_ask=101,exit_bid=102,exit_ask=104),
          dict(gross_x2=2,touch_x2=4,side=-1,entry_bid=99,entry_ask=101,exit_bid=98,exit_ask=100)]
    r=op.accounting(rows,[F(0),F(1,4)])
    self.assertEqual((r["mean_gross_ticks"],r["mean_half_spreads_ticks"],r["net_ticks"],r["positive_gross_erased_at_costs"]),
       ("2","2",{"0":"0","1/4":"-1/4"},["0","1/4"]))
 def test_control_options_and_repeatable_exports(self):
    for args in (("--shift-session","13"),("--lag","13"),("--cost","NaN"),("--detail-end","41"),("--seed","1","--seed","1")):
      r=cli(*args);self.assertEqual(r.returncode,2);self.assertFalse(r.stdout)
    for fmt in ("json","html"):
      a=cli("--shift-session","22","--format",fmt);b=cli("--shift-session","22","--format",fmt)
      self.assertEqual(a.returncode,0,a.stderr);self.assertEqual(a.stdout,b.stdout)
      if fmt=="json":self.assertEqual(json.loads(a.stdout)["runs"][0]["groups"]["reversal"]["holdout_scored_count"],0)
if __name__=="__main__":unittest.main()
