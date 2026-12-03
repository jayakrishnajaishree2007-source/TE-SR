"""Synthetic, labelled admin intents for training and evaluating the objective model.

Each sentence states 0-2 goals. The label is the set of objectives the sentence
asks for. Every objective has two phrase banks: ``train`` phrasings are used to
train the model, ``unseen`` phrasings never appear in training and measure how
well the model copes with wording it has not seen. Distractors ("latency
doesn't matter") carry no label so the model learns that mentioning a metric is
not the same as asking for it.
"""

from __future__ import annotations

import random
from typing import Dict, List, Tuple

OBJECTIVES = ["MINIMIZE_LATENCY", "MAXIMIZE_BANDWIDTH", "MINIMIZE_PACKET_LOSS", "MINIMIZE_JITTER",
              "AVOID_CONGESTION", "LOAD_BALANCE"]

PHRASES: Dict[str, Dict[str, List[str]]] = {
    "MINIMIZE_LATENCY": {
        "train": ["with low latency", "with the lowest delay possible", "minimize latency", "on the fastest path",
                  "with the fewest hops", "with latency under {ms} ms", "keep delay below {ms} ms", "it is real-time",
                  "it should not have high latency", "with quick response times", "latency-sensitive",
                  "reduce the delay", "end-to-end delay at most {ms} ms"],
        "unseen": ["as quickly as possible", "with minimal lag", "it needs snappy responses",
                   "delay must stay under {ms} ms", "without long waits", "keep the round trip short",
                   "make it near-instant", "avoid any lag"],
    },
    "MAXIMIZE_BANDWIDTH": {
        "train": ["with high bandwidth", "maximize throughput", "with at least {mbps} Mbps", "on the widest pipe",
                  "with plenty of capacity", "with high throughput", "bandwidth must be above {mbps} Mbps",
                  "it must not get low bandwidth", "bandwidth-hungry", "needs more bandwidth"],
        "unseen": ["with lots of room for big transfers", "give it as much throughput as you can",
                   "it needs a fat link", "guarantee {gbps} Gbps", "don't starve it of bandwidth",
                   "large volumes need headroom", "push as many bits as possible"],
    },
    "MINIMIZE_PACKET_LOSS": {
        "train": ["with no packet loss", "lossless", "highly reliable", "with loss below {pct}%", "avoid drops",
                  "zero packet loss", "avoid high packet loss", "reliable delivery", "loss-sensitive"],
        "unseen": ["every packet must arrive", "don't drop anything", "make delivery dependable",
                   "keep the drop rate under {pct}%", "no packets lost", "rock-solid delivery",
                   "nothing may go missing"],
    },
    "MINIMIZE_JITTER": {
        "train": ["with low jitter", "with stable delay", "jitter under {ms} ms", "with consistent latency",
                  "for smooth playback", "minimize jitter", "jitter-sensitive", "reduce jitter"],
        "unseen": ["with steady timing", "with no delay variation", "keep the delay even",
                   "jitter must stay below {ms} ms", "avoid choppy audio", "with predictable timing"],
    },
    "AVOID_CONGESTION": {
        "train": ["avoid congestion", "avoid highly utilized links", "on the least loaded path",
                  "keep utilization below {pct}%", "stay off busy links", "on an uncongested path",
                  "avoid hot links", "bypass congested links", "away from congestion"],
        "unseen": ["steer away from crowded links", "use the quietest path", "don't send it over saturated links",
                   "keep link load under {pct}%", "skip overloaded routes", "pick idle links",
                   "keep it off jammed paths"],
    },
    "LOAD_BALANCE": {
        "train": ["load balance it", "spread the traffic", "distribute the load evenly", "balance across paths",
                  "load-balanced"],
        "unseen": ["share the load over several paths", "split traffic across links",
                   "don't put everything on one path", "use multiple paths evenly"],
    },
}

DISTRACTORS = {
    "train": ["latency doesn't matter", "don't care about bandwidth", "loss is not a concern",
              "regardless of jitter", "no special requirements", "best effort is fine", "congestion is not an issue",
              "I don't need low latency", "we don't care about high bandwidth", "no need for zero packet loss",
              "jitter is not important", "utilization doesn't matter"],
    "unseen": ["delay is irrelevant here", "throughput is not important", "ignore packet loss",
               "nothing special needed", "whatever path works"],
}

VERBS = ["Send", "Route", "Steer", "Move", "Carry", "Please route", "Forward", "I want", "Set up a path for", ""]
APPS = ["", "voice ", "video ", "backup ", "database ", "web ", "finance ", "IoT ", "management "]
FLOWS = ["traffic from {a} to {b}", "{a} -> {b} traffic", "traffic between {a} and {b}", "flows from {a} towards {b}",
         "packets from {a} to {b}"]
EXTRAS = ["", "", "", ", avoid {c}", " via {c}", ", it is critical", ", high priority", ", low priority",
          " that doesn't go through {c}"]
JOINS = [", ", " and ", " with ", ". ", ", also "]


def _fill(phrase: str, rng: random.Random) -> str:
    return phrase.format(ms=rng.choice([5, 10, 15, 20, 30, 50]), mbps=rng.choice([100, 200, 500, 800]),
                         gbps=rng.choice([1, 2]), pct=rng.choice([0.1, 1, 2, 60, 70, 80]))


def sentence(rng: random.Random, bank: str) -> Tuple[str, List[str]]:
    routers = rng.sample([f"R{i}" for i in range(1, 11)], 3)
    flow = rng.choice(FLOWS).format(a=routers[0], b=routers[1])
    verb = rng.choice(VERBS)
    head = f"{verb} {rng.choice(APPS)}{flow}".strip()
    k = rng.choices([0, 1, 2], weights=[1, 5, 3])[0]
    labels = rng.sample(OBJECTIVES, k)
    parts = [_fill(rng.choice(PHRASES[o][bank]), rng) for o in labels]
    if k == 0 or rng.random() < 0.2:
        parts.append(rng.choice(DISTRACTORS[bank]))
    rng.shuffle(parts)
    text = head
    for p in parts:
        text += rng.choice(JOINS) + p
    text += rng.choice(EXTRAS).format(c=routers[2])
    text = text[0].upper() + text[1:]
    return text, sorted(labels)


def generate(n: int, bank: str, seed: int) -> List[Tuple[str, List[str]]]:
    rng = random.Random(seed)
    return [sentence(rng, bank) for _ in range(n)]
