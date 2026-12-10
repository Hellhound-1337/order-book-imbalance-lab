# Order-Book Imbalance Research Lab

I wanted a clean answer to one research question: does order-book imbalance add predictive information beyond a simple baseline?

## Demonstration

Requires Python 3.10 or later and a local browser. No accounts, services, or
third-party packages are required.

    python3 -B forge_app.py --port 0

Open the printed loopback URL. Choose the bundled fictional snapshots, run the replay, and inspect the chronological split and gap handling. Earlier archived research did not beat its baseline; venue data is not supplied here.

Stop the local server with Ctrl+C.

## Does a deeper order book justify the extra complexity?

**Data flow.** Timestamped snapshot → price/depth validation → completed same-session example → prior, touch, and depth probability estimates → held replay and derived JSON. There is no order-message reconstruction. A crossed or malformed book cannot stand in for a valid observation, and a time gap is not an extra bar.

**Decision and evidence.** The midpoint is the average of best bid and best ask. The feature compares imbalance at the touch with imbalance across three depth levels; the class-frequency prior deliberately ignores both. That baseline makes the cost of adding complexity visible. June–July sets the baseline; August supplies the held observations. At two anchors Brier loss was 0.43857 for the prior, versus 0.67613 and 0.67431 for the two feature variants. Lower is better. None beat the prior across the overall horizons.

**Sources, limits and next test.** Evidence sources: separately reviewed BTC/USDT snapshot archive; the download contains authored fictional snapshots instead. A sparse archive cannot establish fills, latency, or strategy returns. Next test: preregister the timestamp eligibility and collect a longer continuous observation panel before comparing feature stability.

**Reproduce the screened snapshot.** From the repository root on a Mac with Python and a browser, run `python3 -B forge_app.py --port 0`. Open the printed loopback URL, use bundled fictional snapshots, and compare replay horizons and session gaps. Export the JSON if desired; stop with Ctrl+C. No feed or broker credentials are needed. If an archival choice is unavailable, use the fictional input rather than sourcing unscreened data.

## Checkout map

- [forge_app.py](forge_app.py)

## Visual evidence

No screenshot is bundled with this review snapshot. The professional case study retains the existing labeled visual evidence.

[Professional case study](https://app.notion.com/p/43298b9d180981af84cde4c62372cf1b)

## Sources and redistribution

Private review snapshot; no public distribution license is granted here.
