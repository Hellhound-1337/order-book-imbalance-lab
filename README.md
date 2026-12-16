# Order-Book Imbalance Research Lab

**Did three levels of order-book depth improve a simple probability estimate?**

The simplest estimate won in the archived BTC/USDT comparison. At a two-anchor horizon its Brier loss was 0.43857. Using the best bid and ask raised the loss to 0.67613. Adding three levels of depth brought it down only to 0.67431. Lower is better.

The local replay uses fictional snapshots. Look for gaps between observations before comparing scores. A gap changes which outcomes can be evaluated, and a snapshot alone says nothing about whether an order would have filled.

## Run the example

Requires Python 3.10 or later and a local browser. No accounts, services, or
third-party packages are required.

    python3 -B forge_app.py --port 0

Open the printed loopback URL. Choose the bundled fictional snapshots, run the replay, and inspect the chronological split and gap handling. Earlier archived research did not beat its baseline; venue data is not supplied here.

Stop the local server with Ctrl+C.

## How the comparison works

The midpoint is halfway between the best bid and best ask. The baseline uses the historical frequency of the outcome. The first alternative measures the balance of quantities at the best prices. The second includes depth across three levels. June and July supplied the reference period for the archival study. August supplied the evaluation period. Neither alternative improved on the baseline across the overall horizons.

For a local check, export the replay as JSON. Trace a prediction to its timestamp and the later observation that supplies the outcome. Both observations must be in the same session. The replay works from snapshots and cannot reconstruct individual order messages.

## Check the calculations

From the repository root, run the local tests.

    python3 -B -m unittest discover

One archival test requires `evidence/report.json`, which is absent from this checkout. The full suite reports an error until the original report is supplied.
