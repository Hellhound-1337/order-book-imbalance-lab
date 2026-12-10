"""Q01 offline synthetic replay of snapshot lag and touch/cost arithmetic."""
import argparse,collections,hashlib,html,json,random,re,statistics,sys
from fractions import Fraction as F
import q01

METHODS=("prior","last_move","touch","depth")
SCOPE="Fictional L2 accounting and probabilities only; no fill, order, signal deployment, account, market data or advice."

def synth(seed,shift):
    # Same as the original stream at shift=18, changing the synthetic holdout transition only.
    rng=random.Random(seed)
    for session in range(q01.SPLIT[2]):
        mid=1000+rng.randrange(-12,13);prior=0;latent=0.
        for t in range(q01.N):
            latent=.64*latent+rng.uniform(-.75,.75)
            pressure=max(-.96,min(.96,latent))
            b=[];a=[]
            for coupling in (.42,.94,1.0):
                v=max(-.88,min(.88,coupling*pressure+rng.uniform(-.35,.35)))
                total=rng.randrange(65,145)
                b.append(max(1,round(total*(1+v))));a.append(max(1,round(total*(1-v))))
            half=2 if rng.random()<(.27 if session>=shift else .14) else 1
            yield q01.Snapshot(session,t,tuple(mid-half-i for i in range(3)),tuple(mid+half+i for i in range(3)),tuple(b),tuple(a),prior)
            move=rng.random()<(.33+.17*abs(pressure))
            polarity=.78 if session<shift else -.48
            up=rng.random()<(.5+polarity*pressure*.47)
            prior=(1 if up else -1)*int(move);mid+=prior

def bucket(f,m):
    if m=="prior":return 0
    if m=="last_move":return f["prior_dir"]
    v=f["touch"] if m=="touch" else f["weighted_depth"]
    return sum(1 for bound in (-.5,-.25,0.,.25,.5) if bound<=v)

def independent_fit(rows,method):
    groups=collections.defaultdict(list)
    full=[]
    for row in rows:
        groups[bucket(row[2],method)].append(row[3]);full.append(row[3])
    def fractions(xs):return tuple(F(xs.count(v)+1,len(xs)+3) for v in (-1,0,1))
    return fractions(full),{k:fractions(xs) for k,xs in groups.items()}

def verify_prob(oracle,method,row):
    p,n=oracle
    return n.get(bucket(row[2],method),p)

def cost(text):
    if not re.fullmatch(r"[0-9](?:\.[0-9]{1,2})?",text):
        raise ValueError("Extra round-trip cost must be 0–9.99 ticks with up to two decimals.")
    return F(text)

def exact(x):return str(x) if x is not None else None

def accounting(annotations,costs):
    if not annotations:
        return {"count":0,"mean_gross_ticks":None,"mean_half_spreads_ticks":None,
           "net_ticks":{exact(c):None for c in costs},"positive_gross_erased_at_costs":[]}
    n=len(annotations)
    # Primary midpoint/spread arithmetic in exact twice-tick units.
    g=F(sum(x["gross_x2"] for x in annotations),2*n)
    s=F(sum(x["touch_x2"] for x in annotations),2*n)
    net={exact(c):exact(g-s-c) for c in costs}
    for c in costs:
        # Independent reconciliation on individual raw bid/ask quotes and explicit direction.
        oracle=F(sum(x["exit_bid"]-x["entry_ask"] if x["side"]==1 else x["entry_bid"]-x["exit_ask"] for x in annotations),n)-c
        if F(net[exact(c)])!=oracle:raise RuntimeError("quote arithmetic mismatch")
    return {"count":n,"mean_gross_ticks":exact(g),"mean_half_spreads_ticks":exact(s),"net_ticks":net,
        "positive_gross_erased_at_costs":[exact(c) for c in costs if g>0 and F(net[exact(c)])<=0]}

def probabilities(rows,method,fit,oracle):
    hits=correct=0;brier=F()
    for r in rows:
        x=verify_prob(oracle,method,r)
        p=q01.predict(fit,method,r[2])
        if tuple(float(z) for z in x)!=tuple(p):raise RuntimeError("class probability oracle mismatch")
        hits+=max(q01.CLASSES,key=lambda j:(x[j+1],j==0))==r[3]
        correct+=r[3]!=0 and x[2]!=x[0] and (x[2]>x[0])==(r[3]>0)
        brier+=sum((x[j+1]-int(r[3]==j))**2 for j in q01.CLASSES)
    nonflat=sum(r[3]!=0 for r in rows)
    return {"count":len(rows),"argmax_correct":hits,"nonflat":nonflat,"nonflat_direction_correct":correct,
      "mean_three_class_brier":float(brier/len(rows)) if rows else None}

def observed_quotes(books,r,lag,side):
    sess,t=r[:2]
    entry=books[sess*q01.N+t+lag]
    exit_=books[sess*q01.N+t+lag+1]
    assert entry.session==exit_.session==sess
    eb,ea,xb,xa=entry.bid[0],entry.ask[0],exit_.bid[0],exit_.ask[0]
    return dict(session=sess,event=t,lag=lag,entry_event=entry.event,exit_event=exit_.event,side=side,
      entry_bid=eb,entry_ask=ea,exit_bid=xb,exit_ask=xa,
      gross_x2=side*((xb+xa)-(eb+ea)),touch_x2=(ea-eb)+(xa-xb))

def run(a):
    if not 1<=len(a.seed)<=3 or len(a.seed)!=len(set(a.seed)) or any(not 0<=s<2**31 for s in a.seed):
        raise ValueError("Choose one to three distinct nonnegative 31-bit seeds.")
    if not 14<=a.shift_session<=22:raise ValueError("Reversal starts within the holdout (14–22; 22 means none).")
    if not 1<=len(a.lag)<=4 or len(a.lag)!=len(set(a.lag)) or any(not 0<=p<=12 for p in a.lag):
        raise ValueError("Choose one to four distinct lags from 0 through 12 snapshots.")
    if not 1<=len(a.cost)<=5 or len(a.cost)!=len(set(a.cost)):raise ValueError("Choose up to five distinct extra costs.")
    if not 14<=a.detail_session<=21 or not 0<=a.detail_start<a.detail_end<=240 or a.detail_end-a.detail_start>40:
        raise ValueError("Detail view is one holdout session (14–21) and up to 40 events.")
    a.lag=sorted(a.lag);a.cost=sorted(a.cost)
    cutoff=q01.N-1-max(a.lag)
    runs=[]
    for seed in a.seed:
        books=list(synth(seed,a.shift_session));rows=q01.targets(books)
        train=[r for r in rows if r[0]<10];cal=[r for r in rows if 10<=r[0]<14]
        hold=[r for r in rows if r[0]>=14]
        fitted={m:q01.fit(train,m) for m in METHODS}
        independent={m:independent_fit(train,m) for m in METHODS}
        gates={m:q01.choose_gate(cal,m,fitted[m]) for m in ("touch","depth")}
        groups={"ordinary":[r for r in hold if r[0]<a.shift_session],"reversal":[r for r in hold if r[0]>=a.shift_session]}
        result={"seed":seed,"train_count":len(train),"calibration_count":len(cal),"holdout_count":len(hold),"gates":gates,"groups":{},"detail":[]}
        for group,rs in groups.items():
            base={m:probabilities(rs,m,fitted[m],independent[m]) for m in METHODS}
            support=[r for r in rs if r[1]<cutoff]
            gate_rows={}
            for m in ("touch","depth"):
                g=gates[m]
                decisions=[]
                for r in support:
                    f=r[2]
                    # Side and eligibility are determined solely by the decision snapshot.
                    score=q01.signed(q01.predict(fitted[m],m,f))
                    if g is not None and f["spread"]<=q01.GATE_SPREAD and abs(score)>=g:
                        decisions.append((r,1 if score>0 else -1))
                gate_rows[m]={}
                for lag in a.lag:
                    records=[observed_quotes(books,r,lag,side) for r,side in decisions]
                    gate_rows[m][str(lag)]=accounting(records,a.cost)
                    result["detail"].extend({"method":m,**x} for x in records if x["session"]==a.detail_session and a.detail_start<=x["event"]<a.detail_end)
            result["groups"][group]={"holdout_scored_count":len(rs),"lag_common_support_count":len(support),
              "baseline_next_snapshot_probabilities":base,"touch_cost_diagnostics":gate_rows}
        runs.append(result)
    return {"schema":"q01-synthetic-operator-replay-v1","scope":SCOPE,
       "operator":{"seeds":a.seed,"shift_session":a.shift_session,"lag_snapshots":a.lag,"extra_round_trip_cost_ticks":[exact(x) for x in a.cost],
          "detail_slice":{"session":a.detail_session,"event_start":a.detail_start,"event_end_exclusive":a.detail_end}},
       "chronology":{"train":[0,10],"calibration":[10,14],"holdout":[14,22],"interval_end":"exclusive"},
       "methods":"All classification remains next-snapshot, using only features at decision time. Signed feature gates fit on calibration only. Each latency compares entry touch at t+lag to exit touch at t+lag+1; no eligibility lookahead, and no fills or latency model. All selected lags use common within-session event support. Costs and future quotes enter scoring only. Empty groups/annotations are not zeros.",
       "runs":runs}

def page(result):
    esc=lambda x:html.escape(str(x) if x is not None else "N/A",quote=True)
    rows=[]
    for s in result["runs"]:
        for regime,r in s["groups"].items():
            for m,bylag in r["touch_cost_diagnostics"].items():
                for lag,z in bylag.items():
                    for c,net in z["net_ticks"].items():
                        v=(s["seed"],regime,m,lag,c,z["count"],z["mean_gross_ticks"],z["mean_half_spreads_ticks"],net,"yes" if c in z["positive_gross_erased_at_costs"] else "no")
                        rows.append("<tr><th scope='row'>"+esc(v[0])+"</th>"+"".join("<td>"+esc(i)+"</td>" for i in v[1:])+"</tr>")
    cols=("Seed","Regime","Feature","Lag (snapshots)","Extra cost (ticks)","Annotations","Mean gross ticks","Mean half-spreads","Mean net ticks","Positive gross erased")
    return """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Q01 synthetic replay</title><style>body{font:16px/1.5 system-ui;max-width:72rem;margin:1.5rem auto;padding:0 1rem}.scroll{overflow:auto}th,td{padding:.4rem;text-align:left;border-bottom:1px solid #bbb}</style></head><body><main>"""+f'<h1>Q01 · Synthetic L2 accounting replay</h1><p>{esc(result["scope"])}</p><p>{esc(result["methods"])}</p><p>Train [0,10), calibration [10,14), holdout [14,22); reversal begins at session {result["operator"]["shift_session"]}.</p><div class="scroll" role="region" aria-label="Synthetic cost reconciliation" tabindex="0"><table><caption>Synthetic accounting only; exact fractions in ticks</caption><thead><tr>'+''.join('<th scope="col">'+esc(h)+'</th>' for h in cols)+'</tr></thead><tbody>'+''.join(rows)+'</tbody></table></div></main></body></html>\n'

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--seed",type=int,action="append");p.add_argument("--lag",type=int,action="append",help="entry delay in snapshots")
    p.add_argument("--cost",action="append",help="extra round-trip ticks");p.add_argument("--shift-session",type=int,default=18)
    p.add_argument("--detail-session",type=int,default=14);p.add_argument("--detail-start",type=int,default=0);p.add_argument("--detail-end",type=int,default=20)
    p.add_argument("--format",choices=("json","html"),default="json")
    a=p.parse_args()
    try:
        a.seed=a.seed if a.seed is not None else [7103]
        a.lag=a.lag if a.lag is not None else [0,1,3]
        a.cost=[cost(v) for v in (a.cost if a.cost is not None else ["0","0.25","1"])]
        d=run(a)
    except ValueError as e:p.exit(2,f"Q01: {e}\n")
    sys.stdout.write(page(d) if a.format=="html" else json.dumps(d,sort_keys=True,ensure_ascii=True,allow_nan=False,separators=(",",":"))+"\n")
if __name__=="__main__":main()
