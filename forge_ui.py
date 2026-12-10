"""Q01 professional local browser front end, with exact table equivalents."""
from fractions import Fraction
from html import escape

DEFAULT={"source":"demo","csv":"","asset_class":"fictional","feed":"SYNTH-BOOK","symbol":"DEMO-A",
         "continuity":"V1","session":"","asof":"2023-05-22T23:59:59Z","train":"10","horizon":"1","fee":"0.25","seed":"7103"}
RULES={"prior":"Training class prior","touch":"Touch imbalance","depth":"Weighted depth imbalance"}
CSS="""
:root{color-scheme:dark;--page:#081522;--panel:#132a40;--ink:#edf6ff;--muted:#bcd1e2;--border:#496882;--accent:#83e8cd}
*{box-sizing:border-box}body{margin:0;background:var(--page);color:var(--ink);font:1rem/1.56 system-ui,sans-serif}
main,.head{max-width:78rem;margin:auto;padding:1.2rem}header{background:#10233a;border-bottom:1px solid var(--border)}
h1,h2,p{margin-top:0}h1{font-size:clamp(1.7rem,4.8vw,3.3rem);letter-spacing:-.055em;margin-bottom:.4rem}h2{font-size:1.38rem}
p,small,caption{color:var(--muted)}.over{letter-spacing:.13em;color:var(--accent);font-weight:800}a{color:var(--accent)}
.panel{border:1px solid var(--border);background:var(--panel);border-radius:.85rem;margin-bottom:1rem;padding:1.05rem;min-width:0;overflow-wrap:anywhere}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,12.4rem),1fr));gap:.75rem}
label,strong{font-weight:750}label,small{display:block}input,select,textarea,button{font:inherit;color:inherit;padding:.45rem;border:1px solid #728fa5;background:#091c2e;border-radius:.4rem}
input,select,textarea{width:100%;min-height:2.7rem}textarea{resize:vertical;font-family:monospace}
button{margin:.7rem .4rem .2rem 0;font-weight:750;cursor:pointer;border-color:var(--accent)}.primary{background:var(--accent);color:#09241f}
:focus-visible{outline:3px solid #ffdc82;outline-offset:3px}.error{color:#ffe0d7;background:#4a292d;border-left:4px solid #ff9980;padding:.6rem}
.scroll{overflow:auto;max-width:100%}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;text-align:right}
th,td{text-align:right;white-space:nowrap;border-bottom:1px solid var(--border);padding:.35rem .5rem}th:first-child,caption{text-align:left}
summary{font-weight:750;margin:.5rem 0;cursor:pointer}svg{width:100%;max-height:13rem;display:block}.accent{stroke:var(--accent)}.blue{stroke:#85b7ff}.yellow{stroke:#ffdc82}
.skip{position:absolute;transform:translateY(-150%)}.skip:focus{position:static;transform:none}
@media(max-width:36rem){main,.head{padding:.8rem}.panel{padding:.7rem}}
"""
def form(fields=None,result=None,error="",notice="",archive_available=False):
    f=fields or DEFAULT
    v={k:escape(x,quote=True) for k,x in f.items()}
    def select(k,label,opts):
        opts="".join(f'<option value="{key}"{" selected" if f[k]==key else ""}>{name}</option>' for key,name in opts)
        return f'<div><label for="{k}">{label}</label><select id="{k}" name="{k}">{opts}</select></div>'
    def field(k,label):
        return f'<div><label for="{k}">{label}</label><input id="{k}" name="{k}" value="{v[k]}" maxlength="36"></div>'
    inputs=[
        select("source","Data source",[("demo","Seeded fictional booked quotes"),("operator","Authorized snapshot CSV")]),
        select("asset_class","Imported asset class",[("fictional","Fictional"),("equity","Equity (operator-stated)"),("crypto","Crypto (operator-stated)")]),
        field("feed","Imported feed"),field("symbol","Imported symbol"),field("continuity","Imported continuity"),
        field("asof","UTC as-of"),field("session","Inspect session (optional)"),field("train","Training sessions"),
        field("horizon","Forward sequences"),field("fee","Extra round-trip ticks"),field("seed","Fictional seed")]
    alert=f'<p role="alert" class="error">{escape(error)}</p>' if error else ""
    body=render(result) if result else '<section class="panel"><h2>Ready for replay</h2><p>Run the fictional case or supply authorized normalized snapshots in the sample format.</p></section>'
    archive_link='<section class="panel"><h2>Historical sparse crypto research</h2><p><a href="/archive">Open the separately reviewed Binance archive</a>. This does not replace the fictional replay or represent equities.</p></section>' if archive_available else ""
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Order Book Research Workbench | Q01</title><script defer src="/local-book.js"></script><style>{CSS}</style></head><body>
<a class="skip" href="#main">Skip to controls</a><header><div class="head"><div class="over">Q01 · CAUSAL MICROSTRUCTURE RESEARCH</div>
<h1>Order Book Research Workbench</h1><p>Review dated book snapshots, exact queue arithmetic and chronological research baselines. No trade, order or live feed.</p>
<nav aria-label="Workspace"><a href="#controls">Replay controls</a> · <a href="#results">Evidence</a> · <a href="/sample.csv">Fictional file template</a> · <a href="/legacy">Original negative-result research</a></nav></div></header>
<main id="main" tabindex="-1">{archive_link}<section class="panel" id="controls"><h2>1 · Isolate a source and its replay</h2>{alert}{f'<p role="status">{escape(notice)}</p>' if notice else ""}
<form action="/run" method="post" autocomplete="off"><div class="grid">{''.join(inputs)}</div>
<details{' open' if f['source']=='operator' else ''}><summary>Open a local normalized snapshot CSV</summary>
<label for="file">Select authorized CSV</label><input type="file" id="file" accept=".csv,text/csv"><small id="load-state" role="status">Or paste exact sample-format CSV.</small>
<label for="csv">Snapshot CSV text</label><textarea id="csv" name="csv" rows="6" maxlength="360000">{v['csv']}</textarea></details>
<button class="primary">Run research replay</button><button formaction="/result.json">Export derived JSON</button>
<details id="portable"><summary>Save or reopen exact study</summary>
<p>Save settings and fingerprints, not CSV, quotes or results. To reopen imports, reselect the identical source CSV. Replaying locked settings verifies the receipt; this is not a signature, blinded holdout, or data entitlement.</p>
<button formaction="/study.json">Save study receipt</button>
<label for="study-file">Select a saved study receipt</label><input type="file" id="study-file" accept=".json,application/json">
<small id="study-file-state" role="status">Or paste saved JSON below.</small>
<label for="study">Study receipt JSON</label><textarea id="study" name="study" rows="3" maxlength="4000"></textarea>
<button formaction="/reopen">Reopen and verify study</button></details>
<p>Timestamps require UTC with a literal Z. Imported identities, per-symbol integer tick and quantity units, and continuity are asserted by the operator; only one exact identity per run.</p></form></section>
<div id="results">{body}</div></main></body></html>"""


def show(value):
    return "Unavailable" if value is None else value


def tbl(id,caption,headers,rows):
    heads="".join(f'<th scope="col">{escape(h)}</th>' for h in headers)
    body="".join(f'<tr><th scope="row">{escape(str(r[0]))}</th>'+''.join(f'<td>{escape(str(v))}</td>' for v in r[1:])+'</tr>' for r in rows)
    return f'<div class="scroll" tabindex="0" role="region" aria-labelledby="{id}"><table><caption id="{id}">{escape(caption)}</caption><thead><tr>{heads}</tr></thead><tbody>{body}</tbody></table></div>'


def chart(rows):
    parts=[]; width=552/max(1,len(rows)-1)
    properties=[("spread_ticks","blue"),("depth_imbalance","accent"),("microprice_offset_ticks","yellow")]
    for i,(key,klass) in enumerate(properties):
        raw=[float(Fraction(x[key])) for x in rows]
        high=max(1,max(abs(v) for v in raw));baseline=21+42*i
        parts.append(f'<path d="M26 {baseline}H588" stroke="#7892a6"/>')
        for j in range(1,len(rows)):
            if rows[j]["missing_sequences_before"]:continue
            x=27+(j-1)*width;t=27+j*width
            parts.append(f'<path d="M{x:.2f} {baseline-18*raw[j-1]/high:.2f}L{t:.2f} {baseline-18*raw[j]/high:.2f}" class="{klass}" stroke-width="2"/>')
    return f'<svg viewBox="0 0 600 126" role="img" aria-label="Three time-ordered chart tracks: spread, depth imbalance, microprice minus midpoint; exact values are in the table">{"".join(parts)}</svg>'


def render(r):
    prior=r["comparison"]["prior"]
    against=[]
    for k in ("touch","depth"):
        m=r["comparison"][k]
        diff=m["mean_brier"]-prior["mean_brier"]
        judgement="worse" if diff>1e-12 else "better" if diff<-1e-12 else "tied"
        against.append(f'{RULES[k]}: {judgement} on Brier ({diff:+.5f})')
    headline=escape("; ".join(against))
    t0,t1=(escape(r["train_sessions"][i]) for i in (0,-1))
    h0,h1=(escape(r["holdout_sessions"][i]) for i in (0,-1))
    metrics=[]
    sensitivity=[]
    legacy=r["schema"]=="q01-forge-book-replay-1"
    for rule,m in r["comparison"].items():
        metrics.append([RULES[rule],m["heldout_pairs"],f'{m["accuracy"]:.3%}',f'{m["mean_brier"]:.5f}',
                        m["observed_nonflat"],m["nonflat_direction_correct"],
                        m["retrospective_nonzero_direction_count"]]
                       + ([] if legacy else [m["three_way_abstentions"], f'{m["three_way_coverage"]:.3%}',
                          f'{m["three_way_accuracy_given_call"]:.3%}' if m["three_way_calls"] else "Unavailable"]))
        sensitivity.extend([RULES[rule],z["extra_ticks"], show(z["mean_net_ticks"])] for z in m["cost_sensitivity"])
    comparison=tbl("comparison","Same whole-session holdout for each rule",["Rule","Pairs","Three-way accuracy","Brier (lower better)","Observed nonflat","Directional correct","Nonzero retrospective decompositions"]+([] if legacy else ["Tied: no class call","Class-call coverage","Accuracy given class call"]),metrics)
    tie_scope=("Legacy receipt reproduced exactly: older classification resolved ties by class order or chose flat; retained for historical comparison only." if legacy else
               "Equal highest probabilities yield no three-way class call. Overall accuracy uses all pairs; accuracy given a call is unavailable without any calls. Brier still scores all probabilistic forecasts. Signed midpoint is a separate up-minus-down diagnostic.")
    costs=tbl("costs","Friction sensitivity · normalized ticks, hindsight only",["Rule","Extra round-trip ticks","Mean residual ticks (exact)"],sensitivity)
    recent=r["selected_recent_snapshots"]
    data=tbl("snapshot-table","Exact normalized ticks and fractions; sequence gaps are not filled",["UTC timestamp","Seq","Gap before","Spread","Mid","Touch imbalance","Depth imbalance","Touch microprice proxy"],
             [[x["timestamp_utc"],x["seq"],show(x["missing_sequences_before"]),x["spread_ticks"],x["mid_ticks"],x["touch_imbalance"],x["depth_imbalance"],x["microprice_proxy_ticks"]] for x in recent])
    labels=r["identity"]
    return f"""<section class="panel"><h2>2 · Inspect contemporaneous book values</h2>
<p>{escape(r["source"])} · {escape(labels["asset_class"])} / {escape(labels["feed"])} / {escape(labels["symbol"])} / {escape(labels["continuity"])} · as of {r["asof_utc"]}.</p>
<p>Session {escape(r["sessions_selected"])} · {r["selected_session_snapshots"]} visible snapshots · {r["depth_per_side"]} levels per side. Chart and table show at most the last 110 snapshots.</p>
{chart(recent)}<p>From top: spread (blue), depth imbalance (green), touch microprice minus mid (gold). Each track is scaled separately. Breaks represent sequence gaps.</p>
<details><summary>Table alternative: exact quoted-book measurements</summary>{data}</details></section>
<section class="panel"><h2>3 · Evaluate a later session block</h2>
<p>{r["train_pairs"]} earlier training pairs and {r["holdout_pairs"]} later pairs. Horizon {r["horizon_sequences"]} sequences. Visible holdout dropped {r["pair_loss_reasons"]["holdout"].get("sequence_gap",0)} anchor pairs at sequence gaps, {r["pair_loss_reasons"]["holdout"].get("same_capture_timestamp",0)} with the same endpoint capture clock, and {r["pair_loss_reasons"]["holdout"].get("session_end_or_asof",0)} at a session/as-of end.
Training excluded {r["pair_loss_reasons"]["train"].get("same_capture_timestamp",0)} same-clock pairs. Sequence distinguishes snapshots but does not establish elapsed capture time; this is not proof of exchange chronology or publication.</p>
<p><strong>Holdout vs training-class prior:</strong> {headline}.</p>
<p>Training sessions: {t0} to {t1}; later holdout sessions: {h0} to {h1}. The final visible session can be partial at the as-of cutoff.</p>
{comparison}<p>Labels are next-horizon midpoint direction, with flat distinct. Frequencies use training only; outcomes and future spreads never enter predictors. {tie_scope}</p></section>
<section class="panel"><h2>4 · Inspect hypothetical cost arithmetic</h2>
{costs}<p>These are retrospective signed midpoint differences less two endpoint half-spreads and an added assumption. They are not fills, executable prices, models of profitability, or recommendations.</p></section>
<section class="panel"><h2>Provenance and limitations</h2><p>{escape(r["boundaries"])}</p><p>Visible normalized snapshot SHA-256: <code>{r["visible_book_sha256"]}</code></p></section>"""


def archive_form(result=None,cutoff="2026-08-30T07:48:20.841Z",fee="1.00",session="",horizon="1",error=""):
    from archive_study import CAVEAT,DATASET
    from html import escape
    scores=[]
    if result:
        for h,q in result["horizons"].items():
            for m,span in q["held_blocks"].items():
                values=span["brier"] or {}
                scores.append([h,m,span["eligible_pairs"],*[f"{values[k]:.5f}" if values.get(k) is not None else "Unavailable" for k in RULES]])
    options="".join(f'<option{" selected" if h==horizon else ""}>{h}</option>' for h in ("1","2","3"))
    summary=tbl("hourly-sensitivity","Held-out Brier by calendar block and anchor horizon; lower is better",
                ["Anchors","Block","Pairs","Class prior","Touch","Weighted depth"],scores) if scores else ""
    status=f'<p class="error" role="alert">{escape(error)}</p>' if error else ""
    body=render(result["horizons"][horizon]) if result else ""
    if result:
        q=result["horizons"][horizon]; time=q["timing"]["holdout_hours"]; subset=q["matched_elapsed_sensitivity"]
        rows=[["All admitted",q["train_pairs"],q["holdout_pairs"],f'{time["min"]}–{time["max"]} h',
              *[f'{q["comparison"][k]["mean_brier"]:.5f}' for k in RULES]],
              ["Matched elapsed-span sensitivity",subset["fit_pairs"],subset["holdout_pairs"],
              "36–60 h per anchor step",
              *[f'{subset["brier"][k]:.5f}' if subset["brier"] else "Withheld" for k in RULES]]]
        summary+=tbl("elapsed-sensitivity","Selected horizon · observed duration and separate elapsed-span sensitivity",
            ["Profile","Training","Holdout","Elapsed","Class prior","Touch","Weighted depth"],rows)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Historical L2 archive | Q01</title><style>{CSS}</style></head><body><a class="skip" href="#main">Skip to controls</a>
<header><div class="head"><p class="over">Q01 · HISTORICAL ARCHIVE</p><h1>Binance BTC/USDT sparse book-anchor research</h1>
<p>{CAVEAT}</p><nav><a href="/">Back to independent fictional or authorized user CSV</a></nav></div></header>
<main id="main" tabindex="-1"><section class="panel"><h2>Isolate a clock and friction assumption</h2>{status}
<p>June and July fit. August 1–15 and August 16–31 are separate holdout blocks. At most 3 levels per side. One price tick is 0.01 USDT; quantities are in 10⁻⁸ BTC. The 1-, 2-, and 3-anchor forecasts are scored separately. No outcome or future spread enters an anchor’s fitted features.</p>
<form action="/archive" method="get"><div class="grid"><div><label for="cutoff">Inclusive UTC cutoff</label><input name="cutoff" id="cutoff" value="{escape(cutoff,quote=True)}"></div>
<div><label for="fee">Additional round-trip ticks</label><input name="fee" id="fee" value="{escape(fee,quote=True)}"></div>
<div><label for="session">Inspect block (optional)</label><input name="session" id="session" value="{escape(session,quote=True)}"></div>
<div><label for="horizon">Chart detail · later anchors</label><select name="horizon" id="horizon">{options}</select></div></div>
<button class="primary">Refresh historical comparison</button> <button formaction="/archive.json">Export research JSON</button></form></section>
<section class="panel"><h2>Held-out block sensitivity</h2>{summary}<p>Whole earlier days fit the class prior and bin frequencies. Each later block uses the same fitted frequencies. Report separations are not significance tests and no venue continuity is assumed.</p>
<p>Source: <a href="{DATASET}">Goooddy, archived BTCUSDT book anchors, MIT</a>; sample and normalization are Q01’s separately scoped derivative.</p></section>
{body}</main></body></html>"""
