#!/usr/bin/env python3
"""Fault-injection campaign on the running Containerlab lab: records telemetry for the link forecaster.

The lab's links never fail on their own, so to learn what comes *before* trouble the campaign makes trouble
happen, the way it happens on real networks, while the backend's own telemetry collector records every
link every few seconds:

  degrade_then_fail   loss creeps up (dirty optic / failing line card), a short flap or two, then the
                      link dies for 15-40 s
  sudden_fail         the link dies with no warning (fibre cut) - unpredictable on purpose, keeps the
                      model honest about what it cannot see
  congestion_ramp     real iperf3 traffic over the link climbs 30% -> 120% of its shaped capacity (tbf),
                      so queues build, RTT grows and packets drop
  microburst          a 4-6 s burst over capacity, then quiet (should not be predicted as lasting trouble)
  transient_loss      1-4% loss for a few seconds that clears up (a false alarm the model must learn)
  flap_recover        one 2 s flap, then the link is fine

Background traffic (random links, 5-45% of capacity) runs throughout so utilisation is never flat.

Loss is injected with iptables (``-m statistic --mode random``) inside the router containers, failures
with ``ip link set down``, congestion with iperf3 between the two ends of the link. Everything is undone
on exit (also on Ctrl-C).

    TOPOLOGY=isp python3 -m tools.chaos.campaign --minutes 60 --out backend/data/forecast/run-$(date +%Y%m%d-%H%M)
    python3 -m backend.intent_engine.forecast_train backend/data/forecast/run-*     # retrain the model

Output: ``telemetry.jsonl`` (one snapshot per line, the same fields the live controller sees) and
``events.jsonl`` (ground truth of every injection, for the evaluation report only; labels come from
observed telemetry).
"""

from __future__ import annotations

import argparse
import json
import os
import random
import signal
import sys
import threading
import time
from typing import Any, Dict, Optional

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
os.environ.setdefault("TOPOLOGY", "isp")

from backend.intent_engine.dataplane import LabModel  # noqa: E402
from backend.intent_engine.faults import LabFaults  # noqa: E402
from backend.intent_engine.telemetry import LabTelemetry  # noqa: E402
from backend.topologies import ACTIVE as T  # noqa: E402

def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--minutes", type=float, default=30)
    ap.add_argument("--out", required=True)
    ap.add_argument("--sample-sec", type=float, default=3.0)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--links", default="", help="comma-separated link ids to target (default: all IS-IS links)")
    args = ap.parse_args()
    rng = random.Random(args.seed)
    os.makedirs(args.out, exist_ok=True)

    lab = LabModel.from_backend(T.LINKS, T.HOSTS, T.LOOPBACKS,
                                l2_nodes=[r for r in T.ROUTER_IDS if T.ROUTER_ROLES[r].get("group") == "ixp"],
                                container_prefix=T.CONTAINER_PREFIX)
    targets = [l for l in lab.links if l.get("src_ip") and l.get("tgt_ip") and l["source"] in T.ISIS_ROUTERS
               and l["target"] in T.ISIS_ROUTERS]
    if args.links:
        want = set(args.links.split(","))
        targets = [l for l in targets if l["id"] in want]
    L = LabFaults(lab)
    import backend.intent_engine.telemetry as _tel
    _tel.PING_COUNT = max(_tel.PING_COUNT, 20)   # finer loss resolution while collecting training data
    tel = LabTelemetry(lab, [r for r in T.ROUTER_IDS])
    tel.record_path = os.path.join(args.out, "telemetry.jsonl")
    ev_fh = open(os.path.join(args.out, "events.jsonl"), "a")
    stop = threading.Event()

    def event(what: str, link: Optional[Dict[str, Any]], **kw) -> None:
        row = {"t": time.time(), "event": what, "link": link["id"] if link else None, **kw}
        ev_fh.write(json.dumps(row) + "\n")
        ev_fh.flush()
        print(time.strftime("%H:%M:%S"), what, row["link"] or "", kw or "", flush=True)

    def sampler() -> None:
        while not stop.is_set():
            t0 = time.time()
            try:
                tel.sample()
            except Exception as exc:  # pragma: no cover
                print("sample failed:", exc, flush=True)
            stop.wait(max(0.2, args.sample_sec - (time.time() - t0)))

    def background() -> None:
        while not stop.is_set():
            for l in rng.sample(targets, k=min(len(targets), rng.randint(3, 8))):
                L.flow(l, l["capacity_mbps"] * rng.uniform(0.05, 0.45), rng.uniform(20, 60), background=True)
            stop.wait(rng.uniform(20, 45))

    def hold(sec: float) -> bool:
        return not stop.wait(sec)

    def episode(kind: str, l: Dict[str, Any]) -> None:
        cap = float(l["capacity_mbps"])
        event("start", l, kind=kind)
        if kind == "degrade_then_fail":
            for pct in sorted(rng.sample([0.5, 1, 2, 3, 5, 8, 12], k=rng.randint(3, 5))):
                L.set_loss(l, pct)
                event("loss", l, pct=pct)
                if not hold(rng.uniform(6, 12)):
                    return
                if rng.random() < 0.35:
                    L.set_link(l, False)
                    event("flap_down", l)
                    hold(rng.uniform(1.5, 3))
                    L.set_link(l, True)
                    event("flap_up", l)
            L.set_link(l, False)
            event("down", l)
            hold(rng.uniform(15, 40))
            L.set_loss(l, 0)
            L.set_link(l, True)
        elif kind == "sudden_fail":
            L.set_link(l, False)
            event("down", l)
            hold(rng.uniform(15, 40))
            L.set_link(l, True)
        elif kind == "congestion_ramp":
            levels = [0.3, 0.55, 0.75, 0.9, 1.05, 1.2][: rng.randint(4, 6)]
            for frac in levels:
                step = rng.uniform(8, 12)
                L.flow(l, cap * frac, step)
                event("load", l, frac=frac)
                if not hold(step):
                    return
            hold_s = rng.uniform(10, 25)
            L.flow(l, cap * levels[-1], hold_s)
            hold(hold_s)
        elif kind == "microburst":
            L.flow(l, cap * rng.uniform(1.05, 1.4), rng.uniform(4, 6))
            event("load", l, frac="burst")
            hold(8)
        elif kind == "transient_loss":
            pct = rng.uniform(1, 4)
            L.set_loss(l, pct)
            event("loss", l, pct=round(pct, 2))
            hold(rng.uniform(6, 15))
            L.set_loss(l, 0)
        elif kind == "flap_recover":
            L.set_link(l, False)
            event("flap_down", l)
            hold(rng.uniform(1.5, 2.5))
            L.set_link(l, True)
        event("end", l, kind=kind)

    def on_signal(*_):
        stop.set()
    signal.signal(signal.SIGINT, on_signal)
    signal.signal(signal.SIGTERM, on_signal)

    L.ensure_servers(targets)
    threads = [threading.Thread(target=sampler, daemon=True), threading.Thread(target=background, daemon=True)]
    for th in threads:
        th.start()
    kinds = ["degrade_then_fail"] * 25 + ["sudden_fail"] * 12 + ["congestion_ramp"] * 28 + ["microburst"] * 10 + \
            ["transient_loss"] * 15 + ["flap_recover"] * 10
    end = time.time() + args.minutes * 60
    event("campaign_start", None, minutes=args.minutes, links=len(targets), seed=args.seed)
    try:
        hold(30)   # a clean baseline first
        while time.time() < end and not stop.is_set():
            # one to three episodes at once, on different links
            batch = rng.sample(targets, k=rng.choice([1, 1, 2, 2, 3]))
            ths = [threading.Thread(target=episode, args=(rng.choice(kinds), l)) for l in batch]
            for th in ths:
                th.start()
            for th in ths:
                th.join()
            hold(rng.uniform(15, 45))
    finally:
        stop.set()
        event("campaign_end", None)
        L.cleanup(targets)
        ev_fh.close()


if __name__ == "__main__":
    main()
