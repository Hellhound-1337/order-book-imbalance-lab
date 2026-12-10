"""Educational, exact synthetic order-book measurements. No execution or signals."""
import argparse
from collections import Counter
from dataclasses import replace
from fractions import Fraction as F
import hashlib
import json
import re
import sys

import operator_replay as existing
import q01

SCHEMA="q01-fictional-book-inspection/v1"
STRESSES=("none","thin-bid","thin-ask","widen")


def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def bounded_fee(text):
    if not re.fullmatch(r"[0-9](?:\.[0-9]{1,2})?",text):
        raise argparse.ArgumentTypeError("round-trip fee must be 0–9.99 ticks (up to two decimals)")
    return F(text)


def pack(book):
    return {k:list(getattr(book,k)) for k in ("bid","ask","bid_size","ask_size")}


def inspect(book):
    bs,az=book.bid_size,book.ask_size
    b,a=book.bid[0],book.ask[0]
    # Exact twentieths implement weights 1, 0.60, 0.35.
    wbid=sum(w*s for w,s in zip((20,12,7),bs))
    wask=sum(w*s for w,s in zip((20,12,7),az))
    values={"mid_ticks":F(b+a,2),"half_spread_ticks":F(a-b,2),
            "touch_imbalance":F(bs[0]-az[0],bs[0]+az[0]),
            "depth_imbalance":F(wbid-wask,wbid+wask),
            "weighted_bid_depth_units":F(wbid,20),"weighted_ask_depth_units":F(wask,20),
            "touch_microprice_proxy_ticks":F(a*bs[0]+b*az[0],bs[0]+az[0])}
    return {"book":pack(book),"touch_total_size":bs[0]+az[0],"all_level_total_size":sum(bs+az),
            **{k:str(v) for k,v in values.items()}}


def stress(book,kind):
    if kind=="thin-bid":
        return replace(book,bid_size=tuple(max(1,x//2) for x in book.bid_size))
    if kind=="thin-ask":
        return replace(book,ask_size=tuple(max(1,x//2) for x in book.ask_size))
    if kind=="widen":
        return replace(book,bid=tuple(x-1 for x in book.bid),ask=tuple(x+1 for x in book.ask))
    return book


def observed_pair(events,t,lag,end,fee):
    entry=t+lag
    exit_=entry+1
    if exit_>=end:
        return {"status":"abstain_outside_selected_interval"}
    if any(i not in events for i in range(t,exit_+1)):
        return {"status":"abstain_missing_snapshot_in_path"}
    first,last=events[entry],events[exit_]
    delta=F(last.bid[0]+last.ask[0]-first.bid[0]-first.ask[0],2)
    entry_half=F(first.ask[0]-first.bid[0],2)
    exit_half=F(last.ask[0]-last.bid[0],2)
    hurdle=entry_half+exit_half+fee
    return {"status":"observed","entry_event":entry,"exit_event":exit_,
            "signed_mid_change_ticks":str(delta),"absolute_mid_change_ticks":str(abs(delta)),
            "entry_half_spread_ticks":str(entry_half),"exit_half_spread_ticks":str(exit_half),
            "round_trip_fee_ticks":str(fee),"illustrative_total_hurdle_ticks":str(hurdle),
            "absolute_move_minus_hurdle_ticks":str(abs(delta)-hurdle)}


def run(a):
    if not 0<=a.seed<2**31 or not 14<=a.reversal_session<=22:
        raise ValueError("choose a 31-bit nonnegative seed and reversal session 14–22")
    if not 14<=a.session<=21 or not 0<=a.start<a.end<=q01.N or a.end-a.start>40:
        raise ValueError("choose one holdout session 14–21 and 1–40 events (end exclusive, max 240)")
    lags=a.lag if a.lag else [0,2]
    if not 1<=len(lags)<=3 or len(set(lags))!=len(lags) or any(not 0<=x<=12 for x in lags):
        raise ValueError("choose one to three distinct lags in 0–12")
    omitted=set(a.omit_event)
    if len(omitted)!=len(a.omit_event) or len(omitted)>8 or any(not a.start<=i<a.end for i in omitted):
        raise ValueError("specify up to eight unique missing events inside the selected interval")
    base={b.event:b for b in existing.synth(a.seed,a.reversal_session)
          if b.session==a.session and a.start<=b.event<a.end and b.event not in omitted}
    variant={t:stress(b,a.stress) for t,b in base.items()}
    rows=[];support=Counter()
    for t in range(a.start,a.end):
        if t in omitted:
            support["abstain_missing_anchor"]+=len(lags)
            rows.append({"event":t,"status":"missing_snapshot","base":None,"stress":None,
                         "lags":[{"lag":lag,"status":"abstain_missing_anchor"} for lag in sorted(lags)]})
            continue
        x=[]
        for lag in sorted(lags):
            left=observed_pair(base,t,lag,a.end,a.fee)
            right=observed_pair(variant,t,lag,a.end,a.fee)
            assert left["status"]==right["status"]
            support[left["status"]]+=1
            x.append({"lag":lag,"status":left["status"],"base":left if left["status"]=="observed" else None,
                      "stress":right if right["status"]=="observed" else None})
        rows.append({"event":t,"status":"observed_snapshot","base":inspect(base[t]),"stress":inspect(variant[t]),"lags":x})
    selected_regime="reversal" if a.session>=a.reversal_session else "ordinary"
    regimes={}
    for label in ("ordinary","reversal"):
        populated=label==selected_regime and bool(base)
        regimes[label]={"status":"observed_slice" if populated else "abstain_no_selected_snapshots",
                        "snapshots":len(base) if populated else 0,
                        "mean_abs_depth_imbalance":str(sum(abs(F(inspect(b)["depth_imbalance"])) for b in base.values())/len(base))
                        if populated else None}
    out={"schema":SCHEMA,
         "scope":"Synthetic order-book education only. No signal, trade, execution, recommendation, market feed or account.",
         "selection":{"seed":a.seed,"session":a.session,"reversal_session":a.reversal_session,
                      "start":a.start,"end_exclusive":a.end,"lag_snapshots":sorted(lags),"missing_events":sorted(omitted),
                      "stress":a.stress,"round_trip_fee_ticks":str(a.fee)},
         "selected_regime":selected_regime,"regimes":regimes,"lag_path_counts":dict(support),"snapshots":rows,
         "method":{"weights":["1","3/5","7/20"],"pair":"At anchor t, inspect the adjacent midpoint change from t+lag to t+lag+1; no gap or interval crossing.",
                   "hurdle":"Both endpoint half-spreads plus one declared additional round-trip fee. Absolute movement is a hindsight magnitude, not return, profitability, execution or signal.",
                   "microprice":"Opposite queue weighted touch quote only, not a full microprice model.",
                   "stress":"Synthetic book perturbation only; thin selected sizes by half rounded down to at least one, or widen all prices one tick per side."}}
    out["report_sha256"]=hashlib.sha256(canonical(out)).hexdigest()
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--seed",type=int,default=7103)
    p.add_argument("--session",type=int,required=True)
    p.add_argument("--reversal-session",type=int,default=18)
    p.add_argument("--start",type=int,required=True)
    p.add_argument("--end",type=int,required=True)
    p.add_argument("--lag",type=int,action="append")
    p.add_argument("--fee",type=bounded_fee,default=F(1,4))
    p.add_argument("--omit-event",type=int,action="append",default=[])
    p.add_argument("--stress",choices=STRESSES,default="none")
    a=p.parse_args()
    try:
        print(json.dumps(run(a),indent=2,sort_keys=True,allow_nan=False))
    except ValueError as e:
        p.exit(2,f"Q01 book lab refused: {e}\n")


if __name__=="__main__":
    main()
