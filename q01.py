"""Read-only synthetic L2 imbalance research. No market or order interfaces."""
import argparse
from collections import Counter
from dataclasses import dataclass
from html import escape
import json,math,random,statistics
from pathlib import Path
SPLIT=(10,14,22)
N=240
CLASSES=(-1,0,1)
WEIGHTS=(1.,.6,.35)
BINS=(-.5,-.25,0.,.25,.5)
THRESHOLDS=(.05,.10,.20,.30)
GATE_SPREAD=2
COST_SWEEP=(0,.25,.50,1.)
SEEDS=(7103,7109,7121,7127,7129,7151)

@dataclass(frozen=True)
class Snapshot:
    session:int
    event:int
    bid:tuple
    ask:tuple
    bid_size:tuple
    ask_size:tuple
    prior_change:int

def features(book):
    if type(book) is not Snapshot:raise TypeError('only current completed snapshot')
    b,a,bs,az=book.bid,book.ask,book.bid_size,book.ask_size
    if not len(b)==len(a)==len(bs)==len(az)==3 or any(type(x) is not int for x in b+a+bs+az):
        raise ValueError("expected three integer levels per side")
    if not b[0]>b[1]>b[2] or not a[0]<a[1]<a[2] or b[0]>=a[0] or min(bs+az)<=0:
        raise ValueError("crossed touch, unordered levels, or missing sizes")
    bid=sum(w*x for w,x in zip(WEIGHTS,bs));ask=sum(w*x for w,x in zip(WEIGHTS,az))
    mid=(a[0]+b[0])/2; touch=(bs[0]-az[0])/(bs[0]+az[0])
    # Opposite-queue-weighted quote proxy, not an implementation of Stoikov's full estimator.
    weighted_quote=(a[0]*bs[0]+b[0]*az[0])/(bs[0]+az[0])
    return dict(mid=mid,spread=a[0]-b[0],touch=touch,weighted_depth=(bid-ask)/(bid+ask),
                touch_weighted_quote=weighted_quote,touch_quote_delta=weighted_quote-mid,
                prior_dir=(book.prior_change>0)-(book.prior_change<0))

def synth(seed):
    rng=random.Random(seed)
    for session in range(SPLIT[2]):
        mid=1000+rng.randrange(-12,13);prior=0;latent=0.
        for t in range(N):
            latent=.64*latent+rng.uniform(-.75,.75)
            movement_pressure=max(-.96,min(.96,latent))
            bs=[];az=[]
            for coupling in (.42,.94,1.0):
                v=max(-.88,min(.88,coupling*movement_pressure+rng.uniform(-.35,.35)))
                total=rng.randrange(65,145)
                bs.append(max(1,round(total*(1+v))));az.append(max(1,round(total*(1-v))))
            half=2 if rng.random()<(.27 if session>=18 else .14) else 1
            book=Snapshot(session,t,tuple(mid-half-i for i in range(3)),tuple(mid+half+i for i in range(3)),tuple(bs),tuple(az),prior)
            yield book
            move=rng.random()<(.33+.17*abs(movement_pressure))
            polarity=.78 if session<18 else -.48
            up=rng.random()<(.5+polarity*movement_pressure*.47)
            prior=(1 if up else -1)*int(move)
            mid+=prior

def targets(books):
    """Feature row uses t only; target signed change uses next snapshot in same session."""
    out=[]
    for a,b in zip(books,books[1:]):
        if a.session!=b.session:continue
        if a.event+1!=b.event:raise ValueError("nonconsecutive events")
        f=features(a); future_mid=(b.ask[0]+b.bid[0])/2
        delta=future_mid-f["mid"];y=(delta>0)-(delta<0)
        out.append((a.session,a.event,f,y,delta,b.ask[0]-b.bid[0]))
    return out

def bucket(x):
    return sum(x>=q for q in BINS)

def token(model,f):
    if model=='prior':return 0
    if model=='last_move':return f['prior_dir']
    return bucket(f['touch'] if model=='touch' else f['weighted_depth'])

def fit(rows,model):
    freq={}
    for _,_,f,y,*_ in rows:
        freq.setdefault(token(model,f),Counter())[y]+=1
    prior=dist(Counter(r[3] for r in rows))
    return prior,{k:dist(v) for k,v in freq.items()}

def dist(counts):
    n=sum(counts.values())+3
    return [(counts[k]+1)/n for k in CLASSES]

def predict(fitted,model,f):
    prior,table=fitted
    return table.get(token(model,f),prior)

def signed(p):
    return p[2]-p[0]

def score(rows,model,fit_m):
    count=Counter();brier=[]
    for _,_,f,y,*_ in rows:
        p=predict(fit_m,model,f)
        est=max(CLASSES,key=lambda c:(p[c+1],c==0))
        count["total"]+=1;count["accuracy_count"]+=est==y
        count[f"actual_{y}"]+=1;count[f"correct_{y}"]+=est==y
        brier.append(sum((p[c+1]-(y==c))**2 for c in CLASSES))
        if y:
            count["nonflat"]+=1
            s=signed(p);count["nonflat_direction_correct"]+=(s>0 and y>0) or (s<0 and y<0)
    return dict(**count,accuracy=count["accuracy_count"]/count["total"],mean_multiclass_brier=statistics.mean(brier),
                balanced_accuracy=statistics.mean(count[f"correct_{y}"]/count[f"actual_{y}"] for y in CLASSES),
                direction_accuracy_on_nonflat=count["nonflat_direction_correct"]/count["nonflat"])

def choose_gate(cal,model,table):
    choices=[]
    for gate in THRESHOLDS:
        eligible=[(signed(predict(table,model,r[2])),r[3]) for r in cal if r[2]['spread']<=GATE_SPREAD]
        # Fit the diagnostic-only annotation on calibration data: correct signed nonflat signal; neutral outcome is not a correct annotation.
        selected=[(s,y) for s,y in eligible if abs(s)>=gate]
        if len(selected)<30:continue
        choices.append((sum((s>0 and y>0) or (s<0 and y<0) for s,y in selected)/len(selected),len(selected),gate))
    if not choices:return None
    return max(choices,key=lambda x:(x[0],x[1],-x[2]))[2]

def diagnostics(rows,model,table,gate):
    results=[];by_strength={x:[0,0,0] for x in ("<.1",".1–.2",">=.2")}
    for _,_,f,y,delta,exit_spread in rows:
        s=signed(predict(table,model,f))
        k="<.1" if abs(s)<.1 else ".1–.2" if abs(s)<.2 else ">=.2"
        v=by_strength[k];v[0]+=1;v[1]+=y!=0;v[2]+=((s>0 and y>0) or (s<0 and y<0))
        if gate is not None and abs(s)>=gate and f["spread"]<=GATE_SPREAD:
            results.append(((1 if s>0 else -1)*delta,(f["spread"]+exit_spread)/2))
    return dict(strength_counts={k:dict(all=x[0],nonflat=x[1],correct_signed=x[2]) for k,x in by_strength.items()},
                annotated_count=len(results),gate=gate,mean_signed_mid=None if not results else statistics.mean(a for a,b in results),
                mean_half_spread_sum=None if not results else statistics.mean(b for a,b in results),
                cost_ticks_round_trip={str(f):None if not results else statistics.mean(a-b-f for a,b in results) for f in COST_SWEEP})

def report():
    cases=[]
    models=('prior','last_move','touch','depth')
    for seed in SEEDS:
        book=list(synth(seed));r=targets(book)
        train=[x for x in r if x[0]<SPLIT[0]];cal=[x for x in r if SPLIT[0]<=x[0]<SPLIT[1]]
        hold=[x for x in r if x[0]>=SPLIT[1]]
        for kind,ss in (('holdout_all',hold),('holdout_ordinary',[x for x in hold if x[0]<18]),('holdout_reversal',[x for x in hold if x[0]>=18])):
            for name in models:
                model=fit(train,name);gate=choose_gate(cal,name,model) if name in ('touch','depth') else None
                cases.append(dict(seed=seed,split=kind,method=name,train_n=len(train),calibration_n=len(cal),
                                  **score(ss,name,model),diagnostics=diagnostics(ss,name,model,gate)))
    summary=[]
    for split in ('holdout_all','holdout_ordinary','holdout_reversal'):
        for method in models:
            rr=[x for x in cases if x['split']==split and x['method']==method]
            total=sum(x['total'] for x in rr);count=sum(x['diagnostics']['annotated_count'] for x in rr)
            def diag(k,value=lambda d,k:d[k]):
                return (sum(value(x['diagnostics'],k)*x['diagnostics']['annotated_count'] for x in rr if x['diagnostics']['annotated_count'])/count
                        if count else None)
            summary.append(dict(split=split,method=method,n=total,class_counts={str(k):sum(x[f'actual_{k}'] for x in rr) for k in CLASSES},
                                accuracy=sum(x['accuracy_count'] for x in rr)/total,
                                balanced_accuracy=statistics.mean(sum(x[f'correct_{k}'] for x in rr)/sum(x[f'actual_{k}'] for x in rr) for k in CLASSES),
                                directional_on_nonflat=sum(x['nonflat_direction_correct'] for x in rr)/sum(x['nonflat'] for x in rr),
                                multiclass_brier=sum(x['mean_multiclass_brier']*x['total'] for x in rr)/total,
                                fictional_annotation_count=count,mean_signed_mid=diag('mean_signed_mid'),mean_half_spreads=diag('mean_half_spread_sum'),
                                mean_signed_mid_minus_touches_and_cost={str(c):diag(str(c),lambda d,k:d['cost_ticks_round_trip'][k]) for c in COST_SWEEP}))
    return {"scope":"Synthetic research only, not liquidity or trading evidence, a strategy, advice, or an execution system.",
            "label":"Next event mid-price direction within session: -1 down, 0 unchanged, +1 up.",
            "data":"Completed synthetic L2 snapshots. Current depth and prior mid direction are features. Next mid and spread are future labels or accounting only.",
            "chronology":{"train_sessions":[0,9],"calibration_sessions":[10,13],"holdout":[14,21],"reversal_regime":[18,21]},
            "cost_scope":"Fictional signed next mid move less entry and next half-spreads and hypothetical round-trip cost in ticks, for annotated mathematical examples only. No fills, trades, latency, or real prices.",
            "strength_rule":"Current score is P(up)-P(down); tune only threshold on calibration, disallow wide-current-spread annotations; no adaptation on holdout.",
            "summary":summary,"individual_trials":cases}

def render(result):
    def p(x):return "Not applicable" if x is None else f'{x:.4f}' if isinstance(x,float) else str(x)
    def table(cap,cols,rows):
        return '<table><caption>'+escape(cap)+'</caption><thead><tr>'+''.join('<th scope="col">'+escape(x)+'</th>' for x in cols)+'</tr></thead><tbody>'+''.join(
         '<tr><th scope="row">'+escape(p(v[0]))+'</th>'+''.join('<td>'+escape(p(x))+'</td>' for x in v[1:])+'</tr>' for v in rows)+'</tbody></table>'
    main=table('Chronological held-out synthetic metrics',('Split','Method','N','Down','Flat','Up','Accuracy','Balanced accuracy','Directional on nonflat','Brier'),[
      (x['split'],x['method'],x['n'],x['class_counts']['-1'],x['class_counts']['0'],x['class_counts']['1'],x['accuracy'],x['balanced_accuracy'],x['directional_on_nonflat'],x['multiclass_brier'])
      for x in result['summary']])
    c=table('Fictional touch/cost accounting (tick units)',('Split','Method','Annotations','Signed mid move','Half-spreads','Net +0 cost','Net +.25 cost','Net +.5 cost','Net +1 cost'),[
      (x['split'],x['method'],x['fictional_annotation_count'],x['mean_signed_mid'],x['mean_half_spreads'],*x['mean_signed_mid_minus_touches_and_cost'].values())
      for x in result['summary'] if x['method'] in ('depth','touch')])
    return ("""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Q01 Synthetic Order Book</title>
<style>body{font:16px/1.55 system-ui;color:#172033;margin:auto;max-width:80rem;padding:1rem}th,td{padding:.45rem;text-align:left;border-bottom:1px solid #64748b}
caption{font-weight:700;text-align:left}section{overflow:auto}section:focus-visible{outline:3px solid #1d4ed8}</style><main><h1>Q01 · Synthetic order-book imbalance</h1>"""+'<p>'+escape(result['scope'])+'</p><p>'+escape(result['label'])+'</p>'+
      '<section tabindex="0" aria-label="Holdout performance">'+main+'</section><p>'+escape(result['cost_scope'])+'</p>'+
      '<section tabindex="0" aria-label="Fictional cost arithmetic">'+c+'</section><p><a href="report.json">Detailed signal-strength bins and per-seed results</a></p></main></html>\n')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    r=report();a.output.mkdir(parents=True,exist_ok=False)
    (a.output/'report.json').write_text(json.dumps(r,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    (a.output/'report.html').write_text(render(r),encoding='utf-8')
if __name__=="__main__":main()
