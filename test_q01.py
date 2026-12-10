from dataclasses import replace
import unittest
import q01
class TestQ01(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.r=q01.report()
    def test_microprice_identity(self):
        a=q01.Snapshot(0,0,(99,98,97),(101,102,103),(12,7,8),(4,3,9),0)
        f=q01.features(a)
        self.assertAlmostEqual(f['touch_weighted_quote'],100.5)
        self.assertEqual(f['touch_quote_delta'],f['spread']*f['touch']/2)
    def test_bad_book_and_strict_current_features(self):
        a=q01.Snapshot(0,0,(101,98,97),(101,102,103),(8,7,8),(4,3,9),0)
        with self.assertRaises(ValueError):q01.features(a)
        with self.assertRaises(TypeError):q01.features({'future_mid':9})
    def test_future_changes_only_label_for_current(self):
        rr=list(q01.synth(7349))[:2]
        x=q01.targets(rr)[0]
        b=rr[1]; moved=replace(b,bid=tuple(y+20 for y in b.bid),ask=tuple(y+20 for y in b.ask))
        y=q01.targets([rr[0],moved])[0]
        self.assertEqual(x[2],y[2])
        self.assertNotEqual(x[4],y[4])
    def test_no_cross_session_labels(self):
        rr=list(q01.synth(7349))
        self.assertEqual(len(q01.targets(rr)),q01.SPLIT[2]*(q01.N-1))
        self.assertEqual(q01.targets(rr[q01.N-1:q01.N+1]),[])
    def test_label_and_probabilities(self):
        rr=q01.targets(list(q01.synth(7349)))
        train=[r for r in rr if r[0]<10]
        self.assertEqual({a[3] for a in train},{-1,0,1})
        f=q01.fit(train,'depth');pt=q01.predict(f,'depth',rr[-1][2])
        self.assertAlmostEqual(sum(pt),1.0)
        self.assertTrue(all(0<p<1 for p in pt))
    def test_holdout_counts_and_adverse_sensitivity(self):
        s={(a['split'],a['method']):a for a in self.r['summary']}
        a=s['holdout_all','depth'];self.assertEqual(a['n'],11472)
        self.assertEqual(sum(a['class_counts'].values()),11472)
        self.assertGreater(s['holdout_ordinary','depth']['directional_on_nonflat'],.6)
        self.assertLess(s['holdout_reversal','depth']['directional_on_nonflat'],.5)
        self.assertLess(a['mean_signed_mid_minus_touches_and_cost']['0'],0)
        self.assertAlmostEqual(a['mean_signed_mid_minus_touches_and_cost']['0']-
                               a['mean_signed_mid_minus_touches_and_cost']['1.0'],1.)
    def test_cost_arithmetic_oracle(self):
        feat={'weighted_depth':.9,'touch':.9,'spread':2}
        fit=([.2,.3,.5],{})
        d=q01.diagnostics([(18,1,feat,1,1,4)],'depth',fit,.2)
        self.assertEqual(d['annotated_count'],1)
        self.assertEqual(d['mean_half_spread_sum'],3)
        self.assertEqual(d['cost_ticks_round_trip']['0.5'],-2.5)
    def test_render_semantics(self):
        text=q01.render(self.r)
        self.assertIn('Flat',text);self.assertIn('scope="col"',text);self.assertIn('No fills',text)
if __name__=='__main__':unittest.main()
