"""Retrospective archived book-anchor sensitivity, separate from legacy research."""
from fractions import Fraction
from hashlib import sha256
from statistics import median
import re

import forge_book as b

HORIZONS = (1, 2, 3)
EXPECTED_ID = ("crypto", "BINANCE-ARCHIVED", "BTCUSDT", "ANCHORS-TOP3")
EXPECTED_SHA = "e5eff6ab2ad65a7903564dc324fd57431c368e5510cc329a741c618ecf587b14"
DATASET = "https://doi.org/10.57967/hf/9645"
CUTOFF = "2026-08-30T07:48:20.841Z"
NS_HOUR=3_600_000_000_000
CAVEAT = ("Historical Binance BTC/USDT archive anchors only. Reported update IDs and capture times are retained "
          "in separate source evidence. Ordinals here mean next archived snapshot, not adjacent exchange events. "
          "No equities, order flow, position, execution, costs estimate, current conditions or financial advice.")


def boundaries(ts):
    for lo,hi,label in (("2026-06-01","2026-07-01","JUN-FIT"),("2026-07-01","2026-08-01","JUL-FIT"),
                        ("2026-08-01","2026-08-16","AUG-EARLY"),("2026-08-16","2026-09-01","AUG-LATE")):
        if lo<=ts[:10]<hi:return label
    return None


def load(path):
    if not path.is_file() or path.is_symlink():raise ValueError("Use the exact regular local normalized archive file.")
    with path.open("rb") as f:raw=f.read(b.MAX_BYTES+1)
    if sha256(raw).hexdigest()!=EXPECTED_SHA:raise ValueError("The reviewed archive fingerprint does not match; no results substituted.")
    validate(raw)
    return raw


def validate(raw):
    books=list(b.records(raw))
    if not books or any(r.identity!=EXPECTED_ID or len(r.bid)!=3 or boundaries(r.stamp)!=r.session for r in books):
        raise ValueError("Archive requires the separately reviewed crypto identity, calendar blocks, and three levels per side.")
    previous={}
    for r in books:
        if r.seq!=previous.get(r.session,-1)+1:
            raise ValueError("The archive ordinal must increase without replacing actual timestamp or update identity.")
        previous[r.session]=r.seq
    return books


def blocked_hours(sessions,h,low,high):
    admitted=[]; hours=[]; out=0
    for subset in sessions:
        for i in range(len(subset)-h):
            pair=subset[i:i+h+1]
            elapsed=Fraction(pair[-1].ns-pair[0].ns,NS_HOUR)
            if not low<=elapsed<=high:
                out+=1;continue
            row,_=b.make_examples([pair],h)
            if len(row)!=1:raise ValueError("Inconsistent archive anchor support.")
            admitted.append(row[0]);hours.append(elapsed)
    return admitted,hours,out


def calculate(raw, cutoff, fee, selected=""):
    records=validate(raw)
    cutoff_ns=b.timestamp(cutoff)
    visible=[x for x in records if x.ns<=cutoff_ns]
    windows={}
    for x in visible:windows.setdefault(x.session,[]).append(x)
    earlier=[x for x in windows if x.endswith("-FIT")]
    held=[x for x in windows if x.startswith("AUG-")]
    if len(earlier)!=2 or not held:raise ValueError("The archive cutoff must include June and July fit blocks and at least one August holdout pair.")
    if not re.fullmatch(b.FEES,fee) or not 0<=Fraction(fee)<=25:
        raise ValueError("Extra cost must be 0–25 ticks, with at most two decimals.")
    fee=Fraction(fee)
    horizon_data={}
    stats=lambda hs:dict(min=round(float(min(hs)),4),median=round(float(median(hs)),4),max=round(float(max(hs)),4)) if hs else None
    for h in HORIZONS:
        result=b.replay(raw,EXPECTED_ID,cutoff,len(earlier),h,selected,fee,
                        "Exact reviewed historical BTC/USDT sparse archive; separately scoped from authored or operator CSV")
        train,fit_hours,fit_lost=blocked_hours([windows[x] for x in earlier],h,0,72*h)
        test,test_hours,test_lost=blocked_hours([windows[x] for x in held],h,0,72*h)
        if len(train)<20 or not test:raise ValueError("Archive has too few eligible chronological anchor pairs for all three configured horizons.")
        if fit_lost or test_lost:raise ValueError("Archive includes an unexpected gap beyond the reviewed span; no inference was substituted.")
        by={}
        for block in held:
            sample,hours,_=blocked_hours([windows[block]],h,0,72*h)
            by[block]={"eligible_pairs":len(sample),"hours":stats(hours),
                       "brier":{k:b.compare(train,sample,k,(fee,))["mean_brier"] for k in b.MODELS} if sample else None}
        comparable_train,_,_=blocked_hours([windows[x] for x in earlier],h,36*h,60*h)
        comparable_held,subset_hours,_=blocked_hours([windows[x] for x in held],h,36*h,60*h)
        result["held_blocks"]=by
        result["timing"]={"fit_hours":stats(fit_hours),"holdout_hours":stats(test_hours),"hard_max_hours":72*h}
        result["matched_elapsed_sensitivity"]={"label":"36–60 hours per anchor step (whole forward span); longer and burst samples excluded",
            "fit_pairs":len(comparable_train),"holdout_pairs":len(comparable_held),"holdout_hours":stats(subset_hours),
            "brier":{k:b.compare(comparable_train,comparable_held,k,(fee,))["mean_brier"] for k in b.MODELS}
                    if len(comparable_train)>=10 and len(comparable_held)>=5 else None}
        horizon_data[str(h)]=result
    return dict(schema="q01-sparse-anchor-study-v1",source=DATASET,cadence="irregular independent published book anchors",
                fitted_ranges="June and July fit. August 1–15 and 16–31 separate holdout blocks. Labels do not cross block boundaries.",
                declared_identity=dict(zip(b.HEADER[:4],EXPECTED_ID)),scale="0.01 USDT price ticks; 0.00000001 BTC size units",
                normalized_sha256=sha256(raw).hexdigest(),boundaries=CAVEAT,horizons=horizon_data)
