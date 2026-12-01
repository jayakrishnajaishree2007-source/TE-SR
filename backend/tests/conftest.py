import os
import sys

import pytest

# Never touch the live lab from the test suite: no policy-routing deployer, no assurance loop.
os.environ["INTENT_DATAPLANE"] = "0"
os.environ["ASSURANCE_ENABLED"] = "0"
os.environ.setdefault("POLICY_DEPLOY_STATE", ":memory:")

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from backend.intent_engine.parser import IntentParser  # noqa: E402
from backend.intent_engine.topology import load_topology  # noqa: E402

# Same capacities and SIDs as TOPOLOGY_METADATA / ROUTER_SIDS in backend/main.py.
LINKS = [("R1", "R2"), ("R2", "R3"), ("R3", "R6"), ("R6", "R7"), ("R2", "R4"), ("R4", "R5"), ("R5", "R7"),
         ("R2", "R8"), ("R8", "R9"), ("R7", "R9"), ("R8", "R10"), ("R7", "R10"), ("R3", "R4"), ("R5", "R6"),
         ("R9", "R10")]
SIDS = {f"R{i}": 16000 + i for i in range(1, 11)}
CATEGORIES = [
    {"intent_id": "AVOID_CONGESTION", "name": "Proactive Congestion Avoidance"},
    {"intent_id": "LOW_LATENCY", "name": "Minimize Latency & Hops"},
    {"intent_id": "HIGH_BANDWIDTH", "name": "Maximize Available Bandwidth"},
    {"intent_id": "LOW_PACKET_LOSS", "name": "Zero Packet Loss & High Reliability"},
    {"intent_id": "BALANCED_QOS", "name": "Balanced QoS Optimization"},
]


@pytest.fixture(scope="session")
def topology():
    return load_topology(link_capacity_mbps={l: 1000.0 for l in LINKS}, node_sids=SIDS)


@pytest.fixture(scope="session")
def parser(topology):
    return IntentParser(topology, CATEGORIES)


def issue_codes(analysis):
    return {i.code for i in analysis.validation.issues}
