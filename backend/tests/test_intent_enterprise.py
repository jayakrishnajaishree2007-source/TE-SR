"""Intent engine against the enterprise topology defined in backend/main.py."""

import importlib
import os

import pytest

from backend.intent_engine.parser import IntentParser
from backend.intent_engine.topology import load_enterprise_topology


@pytest.fixture(scope="module")
def main():
    os.environ.setdefault("INTENT_DB_PATH", ":memory:")
    try:
        return importlib.import_module("backend.main")
    except Exception as exc:  # ML dependencies missing
        pytest.skip(f"backend.main could not be imported: {exc}")


@pytest.fixture(scope="module")
def ent(main):
    return load_enterprise_topology(main.TOPOLOGY_METADATA["nodes"], main.ENTERPRISE_LINKS, main.ENTERPRISE_HOSTS,
                                    main.ROUTER_SIDS)


@pytest.fixture(scope="module")
def eparser(ent, main):
    return IntentParser(ent, main.INTENTS)


def codes(a):
    return {i.code for i in a.validation.issues}


def test_main_uses_enterprise_topology(main):
    t = main.intent_topology
    assert t.metric_weighted and len(t.routers) == 10 and len(t.links) == 15
    assert t.hosts["br-b-users"]["router"] == "R10"
    assert t.node_info["R7"]["loopback"] == "10.0.0.7"


@pytest.mark.parametrize("pair", [("R1", "R7"), ("R10", "R1"), ("R9", "R6"), ("R1", "R10"), ("R3", "R5")])
def test_shortest_path_matches_backend_isis_dijkstra(ent, main, pair):
    assert ent.shortest_path(*pair) == main.find_shortest_path(*pair)


def test_aliases_resolve_to_routers(ent):
    assert ent.canonical("br-b-users") == "R10"
    assert ent.canonical("core-2") == "R7"
    assert ent.canonical("10.0.0.8") == "R8"
    assert ent.canonical("internet") == "R1"


def test_branch_b_to_internet_avoiding_vpn(eparser, ent):
    a = eparser.parse("send branch-B users to the internet with low latency avoiding the VPN")[0]
    assert (a.entities.source, a.entities.destination) == ("R10", "R1")
    assert set(a.entities.excluded_links) == {"L10", "L12"}
    assert a.classification.category == "LOW_LATENCY"
    assert "UNSUPPORTED_OPERATION" not in codes(a)
    assert a.validation.is_valid
    path = ent.shortest_path("R10", "R1", exclude_links=a.entities.excluded_links)
    assert path == ["R10", "R8", "R2", "R1"] and not ent.uses_links(path, ["L10", "L12"])


def test_hosts_named_directly(eparser):
    a = eparser.parse("reserve 200 Mbps from hq-users-a to dc-srv-b")[0]
    assert (a.entities.source, a.entities.destination) == ("R3", "R5")
    kinds = {m.entity_kind for m in a.entities.routers}
    assert kinds == {"host"}


def test_host_label_with_site_word_is_one_endpoint(eparser, ent):
    a = eparser.parse("Route traffic from branch-A users to DC servers pod A avoiding R8")[0]
    assert (a.entities.source, a.entities.destination, a.entities.excluded) == ("R9", "R6", ["R8"])
    assert "UNUSED_ROUTER" not in codes(a)
    assert "R8" not in ent.shortest_path("R9", "R6", exclude=["R8"])


def test_dc_traffic_off_r8_names_source_and_exclusion(eparser):
    a = eparser.parse("keep DC traffic off R8")[0]
    assert a.entities.source == "R7" and a.entities.excluded == ["R8"]
    assert "MISSING_DESTINATION" in codes(a)  # no destination given: honest error


def test_unknown_router_still_rejected(eparser):
    a = eparser.parse("route voice from R42 to branch-a users")[0]
    assert "UNKNOWN_ROUTER" in codes(a) and not a.validation.is_valid


def test_creating_a_vpn_is_still_unsupported(eparser):
    a = eparser.parse("create a new VPN from R1 to R7")[0]
    assert "UNSUPPORTED_OPERATION" in codes(a)


def test_compute_path_reports_igp_path(main):
    from fastapi.testclient import TestClient
    client = TestClient(main.app)
    iid = client.post("/api/intents", json={"text": "send branch-B users to the internet with low latency avoiding the VPN"}).json()["intents"][0]["id"]
    pc = client.post(f"/api/intents/{iid}/compute-path").json()["path_computation"]
    assert pc["igp_path"]["path"] == main.find_shortest_path("R10", "R1")
    assert pc["excluded_links"] == ["L10", "L12"]
    for c in pc["candidates"]:
        assert not set(c["links"]) & {"L10", "L12"}
