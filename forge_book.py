"""Replay normalized book snapshots, preserving exact sequence and scope."""
from collections import Counter, defaultdict
import csv
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from fractions import Fraction as F
import hashlib
import io
import json
from math import fsum
import re

import q01

HEADER=("asset_class","feed","symbol","continuity","session","timestamp_utc","sequence",
        "bid_ticks","ask_ticks","bid_sizes","ask_sizes")
SCOPE_CLASSES=("fictional","equity","crypto")
TOKEN=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,31}",re.ASCII)
STAMP=re.compile(r"([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2})(?:\.([0-9]{1,9}))?Z",re.ASCII)
INT=re.compile(r"[0-9]{1,13}",re.ASCII)
FEES=re.compile(r"[0-9]{1,2}(?:\.[0-9]{1,2})?",re.ASCII)
MAX_BYTES=360_000
MAX_ROWS=4200
WEIGHTS=tuple(F(1,i+1) for i in range(10))
MODELS=("prior","touch","depth")
BINS=(F(-1,2),F(-1,4),F(0),F(1,4),F(1,2))
CLASSES=(-1,0,1)


def integer(v,lo,hi,label):
    if not INT.fullmatch(v) or not lo<=int(v)<=hi:
        raise ValueError(f"{label} requires an integer from {lo} to {hi}.")
    return int(v)


def timestamp(value):
    m=STAMP.fullmatch(value)
    if not m:raise ValueError("Use explicit UTC timestamp YYYY-MM-DDTHH:MM:SS[.fraction]Z.")
    dt=datetime.fromisoformat(m.group(1)).replace(tzinfo=timezone.utc)
    if not 1990<=dt.year<=2099:raise ValueError("Timestamp must be in years 1990–2099.")
    return int(dt.timestamp())*10**9+int((m.group(2) or "").ljust(9,"0"))


def levels(v,kind):
    cells=v.split("|")
    if not 1<=len(cells)<=10:raise ValueError("Provide 1–10 pipe-separated levels per side.")
    return tuple(integer(x,1,10**12,kind) for x in cells)


@dataclass(frozen=True)
class Book:
    identity: tuple[str,...]
    session: str
    stamp: str
    ns: int
    seq: int
    bid: tuple[int,...]
    ask: tuple[int,...]
    bidq: tuple[int,...]
    askq: tuple[int,...]

    def mid(self):return F(self.bid[0]+self.ask[0],2)
    def spread(self):return self.ask[0]-self.bid[0]


def records(raw):
    if len(raw)>MAX_BYTES:raise ValueError("CSV exceeds the 360,000-byte limit.")
    try:
        csv_rows=csv.reader(io.StringIO(raw.decode("utf-8-sig"),newline=""),strict=True)
        if tuple(next(csv_rows,[]))!=HEADER:raise ValueError("Use exact normalized book-snapshot CSV headers.")
        previous={};seen=defaultdict(set);depth={}
        for n,fields in enumerate(csv_rows,2):
            if n>MAX_ROWS+1 or len(fields)!=len(HEADER) or any(len(v)>155 for v in fields):
                raise ValueError(f"Invalid row shape or size at CSV row {n}.")
            cls,feed,symbol,continuity,session,stamp,seq,*book=fields
            if cls not in SCOPE_CLASSES or any(not TOKEN.fullmatch(x) for x in (feed,symbol,continuity,session)):
                raise ValueError(f"Invalid identity/session at row {n}.")
            ns=timestamp(stamp);seq=integer(seq,0,10**12,"sequence")
            b,a,bq,aq=(levels(x,kind) for x,kind in zip(book,("bid tick","ask tick","bid size","ask size")))
            if not len(b)==len(a)==len(bq)==len(aq):
                raise ValueError(f"Unequal side depth at row {n}.")
            if b[0]>=a[0] or any(y>=x for x,y in zip(b,b[1:])) or any(y<=x for x,y in zip(a,a[1:])):
                raise ValueError(f"Crossed/locked or unordered book at row {n}.")
            identity=(cls,feed,symbol,continuity)
            if depth.setdefault(identity,len(b))!=len(b):
                raise ValueError("Depth changes within one identity; split into separate continuity series.")
            if identity in previous:
                o_session,o_time,o_seq=previous[identity]
                if session!=o_session:
                    if session in seen[identity] or ns<=o_time:
                        raise ValueError("Sessions must be chronological, nonoverlapping and nonrepeating per identity.")
                elif ns<o_time or seq<=o_seq:
                    raise ValueError("Timestamp reversal or duplicate/decreasing sequence within session.")
            seen[identity].add(session)
            previous[identity]=(session,ns,seq)
            yield Book(identity,session,stamp,ns,seq,b,a,bq,aq)
    except (UnicodeError,csv.Error):
        raise ValueError("Input must be bounded UTF-8 CSV.") from None


def fixture(seed):
    out=io.StringIO(newline="")
    w=csv.writer(out,lineterminator="\n")
    w.writerow(HEADER)
    start=datetime(2023,5,1,14,30,tzinfo=timezone.utc)
    for b in q01.synth(seed):
        if b.event>=80 or (b.session in (4,15,20) and b.event in (9,10,21)):continue
        ts=(start+timedelta(days=b.session,seconds=b.event)).strftime("%Y-%m-%dT%H:%M:%SZ")
        data=["|".join(map(str,z)) for z in (b.bid,b.ask,b.bid_size,b.ask_size)]
        w.writerow(("fictional","SYNTH-BOOK","DEMO-A","V1",f"D{b.session+1:02}",ts,b.event,*data))
    return out.getvalue().encode()


def values(b):
    total=b.bidq[0]+b.askq[0]
    touch=F(b.bidq[0]-b.askq[0],total)
    weighted_b,weighted_a=[sum(w*q for w,q in zip(WEIGHTS,side)) for side in (b.bidq,b.askq)]
    return {"touch":touch,"depth":(weighted_b-weighted_a)/(weighted_b+weighted_a),
            "mid":b.mid(),"micro":F(b.ask[0]*b.bidq[0]+b.bid[0]*b.askq[0],total)}


def make_examples(sessions,horizon):
    result=[];blocked=Counter()
    for batch in sessions:
        for i,start in enumerate(batch):
            stop=i+horizon
            if stop>=len(batch):
                blocked["session_end_or_asof"]+=1
                continue
            finish=batch[stop]
            if finish.seq-start.seq!=horizon:  # strictly increasing sequence means all steps must be contiguous
                blocked["sequence_gap"]+=1
                continue
            if finish.ns<=start.ns:
                # Sequence order alone does not supply positive elapsed capture time.
                blocked["same_capture_timestamp"]+=1
                continue
            f=values(start)
            delta=finish.mid()-start.mid()
            label=(delta>0)-(delta<0)
            cost=F(start.spread()+finish.spread(),2)
            result.append((f,label,delta,cost))
    return result,dict(blocked)


def group(features,rule):
    return 0 if rule=="prior" else sum(features[rule]>=x for x in BINS)


def fit(rows,rule):
    freq=defaultdict(Counter);overall=Counter()
    for f,y,*_ in rows:
        freq[group(f,rule)][y]+=1;overall[y]+=1
    def prob(freq):
        return tuple(F(freq[k]+1,sum(freq.values())+3) for k in CLASSES)
    return prob(overall),{k:prob(v) for k,v in freq.items()}


def compare(train,test,rule,fees,*,legacy=False):
    prior,groups=fit(train,rule)
    correct=0;ties=0;errors=[];side_hits=0;nonflat=0;annotations=[]
    for feat,actual,delta,cost in test:
        p=groups.get(group(feat,rule),prior)
        if legacy:
            est=max(CLASSES,key=lambda x:(p[x+1],x==0))
        else:
            top=[k for k,v in zip(CLASSES,p) if v==max(p)]
            est=top[0] if len(top)==1 else None
            ties+=est is None
        correct+=est==actual
        errors.append(sum(float(x-int(label==actual))**2 for x,label in zip(p,CLASSES)))
        gap=p[2]-p[0];side=(gap>0)-(gap<0)
        if actual:
            nonflat+=1
            side_hits+=side==actual
        if side:annotations.append((side*delta,cost))
    np=len(annotations)
    sensitivity=[{"extra_ticks":str(fee),"mean_net_ticks":str(sum(m-s-fee for m,s in annotations)/np) if np else None}
                 for fee in sorted(set(fees))]
    report={"heldout_pairs":len(test),"correct_three_way":correct,"accuracy":correct/len(test) if test else None,
            "mean_brier":fsum(errors)/len(test) if test else None,"observed_nonflat":nonflat,
            "nonflat_direction_correct":side_hits,"nonflat_directional_accuracy":side_hits/nonflat if nonflat else None,
            "retrospective_nonzero_direction_count":np,"mean_signed_mid_ticks":str(sum(m for m,s in annotations)/np) if np else None,
            "mean_half_spread_sum_ticks":str(sum(s for m,s in annotations)/np) if np else None,
            "cost_sensitivity":sensitivity}
    if not legacy:
        decided=len(test)-ties
        report.update(three_way_abstentions=ties,three_way_calls=decided,
                      three_way_coverage=decided/len(test) if test else None,
                      three_way_accuracy_given_call=correct/decided if decided else None)
    return report


def replay(raw,identity,asof,train_sessions,horizon,selected,fee,origin,*,legacy=False):
    cutoff=timestamp(asof)
    if identity[0] not in SCOPE_CLASSES or any(not TOKEN.fullmatch(x) for x in identity[1:]):
        raise ValueError("Select a valid asset class, feed, symbol and continuity identity.")
    batches={}
    for b in records(raw):
        if b.identity==identity and b.ns<=cutoff:
            batches.setdefault(b.session,[]).append(b)
    if len(batches)<=train_sessions:
        raise ValueError("The selected visible identity must contain at least one whole-session holdout after training.")
    if not selected:selected=next(reversed(batches))
    if selected not in batches:raise ValueError("Selected session is not visible for this identity and cutoff.")
    labels=list(batches)
    train,train_blocks=make_examples([batches[s] for s in labels[:train_sessions]],horizon)
    hold,test_blocks=make_examples([batches[s] for s in labels[train_sessions:]],horizon)
    if len(train)<20 or not hold:
        tied=train_blocks.get("same_capture_timestamp",0)+test_blocks.get("same_capture_timestamp",0)
        if tied:
            raise ValueError(f"Insufficient eligible temporal pairs. Excluded {tied} pair(s) whose endpoints share a capture timestamp; need 20 training and one holdout.")
        raise ValueError("Need at least 20 complete training pairs and one complete holdout pair.")
    snap=[]
    active=batches[selected]
    for i,b in enumerate(active):
        f=values(b)
        snap.append({"seq":b.seq,"timestamp_utc":b.stamp,"spread_ticks":b.spread(),"mid_ticks":str(f["mid"]),
                     "touch_imbalance":str(f["touch"]),"depth_imbalance":str(f["depth"]),
                     "microprice_proxy_ticks":str(f["micro"]),"microprice_offset_ticks":str(f["micro"]-f["mid"]),
                     "missing_sequences_before":None if i==0 else b.seq-active[i-1].seq-1})
    fingerprint=[[b.session,b.stamp,b.seq,b.bid,b.ask,b.bidq,b.askq] for batch in batches.values() for b in batch]
    return {"schema":"q01-forge-book-replay-1" if legacy else "q01-forge-book-replay-2","source":origin,"identity":dict(zip(HEADER[:4],identity)),
            "asof_utc":asof,"visible_book_sha256":hashlib.sha256(json.dumps(fingerprint,separators=(",",":")).encode()).hexdigest(),
            "visible_snapshots":len(fingerprint),"depth_per_side":len(active[0].bid),
            "train_sessions":labels[:train_sessions],"holdout_sessions":labels[train_sessions:],
            "train_pairs":len(train),"holdout_pairs":len(hold),"sessions_selected":selected,"horizon_sequences":horizon,
            "pair_loss_reasons":{"train":train_blocks,"holdout":test_blocks},
            "selected_session_snapshots":len(snap),"selected_recent_snapshots":snap[-110:],
            "class_counts":{"down":sum(y<0 for _,y,*_ in hold),"flat":sum(y==0 for _,y,*_ in hold),"up":sum(y>0 for _,y,*_ in hold)},
            "comparison":{rule:compare(train,hold,rule,(F(0),fee,fee*2),legacy=legacy) for rule in MODELS},
            "boundaries":"No book reconstruction from order messages; no fill, order, account, latency, venue coverage, signal deployment, or trading advice. Imported identity, units and source timing are operator assertions. Cost is hindsight arithmetic, not investable return."}


def checked(f,*,legacy=False):
    source=f["source"]
    if source not in ("demo","operator"):raise ValueError("Unknown input source.")
    if source=="demo" and f["csv"].strip():raise ValueError("Choose Authorized snapshot CSV to replay pasted data.")
    cost=f["fee"]
    if not FEES.fullmatch(cost) or not 0<=F(cost)<=25:
        raise ValueError("Extra round-trip cost must be 0–25 ticks, at most 2 decimals.")
    if source=="demo":
        raw=fixture(integer(f["seed"],1,9999,"Seed"));identity=("fictional","SYNTH-BOOK","DEMO-A","V1")
        origin="Seeded fictional snapshots; ordinary and direction-reversal segments"
    else:
        raw=f["csv"].encode("utf-8");identity=tuple(f[key] for key in HEADER[:4])
        origin="Operator-imported snapshot CSV, unverified venue/capture semantics"
    return replay(raw,identity,f["asof"],integer(f["train"],1,60,"Training sessions"),
                  integer(f["horizon"],1,12,"Prediction horizon"),f["session"],F(cost),origin,legacy=legacy)
