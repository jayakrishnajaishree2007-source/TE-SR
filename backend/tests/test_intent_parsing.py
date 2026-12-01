"""Unit tests for parsing, extraction, classification and validation."""

import pytest

from backend.intent_engine.constraints import extract_constraints, normalize
from backend.intent_engine.parser import split_requests
from backend.intent_engine.topology import _parse_clab_text


def codes(a):
    return {i.code for i in a.validation.issues}


def one(parser, text):
    res = parser.parse(text)
    assert len(res) == 1, [r.text for r in res]
    return res[0]


# ----------------------------------------------------------------- topology
def test_topology_loaded_from_clab_file(topology):
    assert topology.routers == [f"R{i}" for i in range(1, 11)]
    assert len(topology.links) == 15
    assert topology.shortest_path("R1", "R7") == ["R1", "R2", "R3", "R6", "R7"]
    assert "R4" not in topology.shortest_path("R2", "R5", exclude=["R4"])


def test_clab_fallback_parser_without_yaml():
    text = open(_clab_path()).read()
    # Force the line parser by feeding text through it directly.
    import backend.intent_engine.topology as t
    import builtins
    real_import = builtins.__import__

    def no_yaml(name, *a, **k):
        if name == "yaml":
            raise ImportError
        return real_import(name, *a, **k)

    builtins.__import__ = no_yaml
    try:
        nodes, links = t._parse_clab_text(text)
    finally:
        builtins.__import__ = real_import
    # The enterprise lab file has 10 routers + 7 hosts, 15 router links + 7 host LAN links.
    assert len(nodes) == 17 and len(links) == 22
    assert ("R1", "R2") in links
    routers, router_links, hosts = t.split_routers_hosts(nodes, links)
    assert len(routers) == 10 and len(router_links) == 15
    assert hosts["br-b-users"] == "R10" and hosts["inet-host"] == "R1"


def _clab_path():
    from backend.intent_engine.topology import DEFAULT_CLAB_PATH
    return DEFAULT_CLAB_PATH


# ----------------------------------------------------------------- entities
@pytest.mark.parametrize("text,src,dst", [
    ("Route voice from R1 to R7", "R1", "R7"),
    ("from router 2 to router 10 please", "R2", "R10"),
    ("R3 -> R9 with low latency", "R3", "R9"),
    ("R3 → R9 with low latency", "R3", "R9"),
    ("traffic destined for R7 originating at R1", "R1", "R7"),
    ("between R4 and R10 keep latency low", "R4", "R10"),
    ("send it to R6 from R2", "R2", "R6"),
    ("source R5 destination R8", "R5", "R8"),
])
def test_source_destination_sentence_structures(parser, text, src, dst):
    a = one(parser, text)
    assert (a.entities.source, a.entities.destination) == (src, dst)


def test_waypoints_and_exclusions(parser):
    a = one(parser, "Send video from R1 to R7 via R8, avoiding R4 and R5")
    assert a.entities.waypoints == ["R8"]
    assert a.entities.excluded == ["R4", "R5"]


def test_roles_inferred_from_word_order_are_flagged(parser):
    a = one(parser, "R2 R7 bulk transfer")
    assert (a.entities.source, a.entities.destination) == ("R2", "R7")
    assert a.entities.role_inferred
    assert "ROLES_INFERRED" in codes(a)


@pytest.mark.parametrize("text,app,cls", [
    ("voip calls from R1 to R7", "VOICE", "REAL_TIME"),
    ("zoom meetings from R1 to R7", "VIDEO_CONFERENCING", "INTERACTIVE"),
    ("video conferencing from R1 to R7", "VIDEO_CONFERENCING", "INTERACTIVE"),
    ("IPTV streaming from R1 to R7", "VIDEO_STREAMING", "STREAMING"),
    ("nightly backups from R1 to R7", "BULK_DATA", "BULK"),
    ("trading transactions from R1 to R7", "TRANSACTIONAL", "TRANSACTIONAL"),
])
def test_application_and_traffic_type(parser, text, app, cls):
    a = one(parser, text)
    assert a.entities.application.key == app
    assert a.entities.application.traffic_class == cls


# -------------------------------------------------------------- constraints
@pytest.mark.parametrize("text,key,value", [
    ("latency under 20ms", "max_latency_ms", 20),
    ("delay no more than 0.05 seconds", "max_latency_ms", 50),
    ("latency below 500 microseconds", "max_latency_ms", 0.5),
    ("RTT <= 15 ms", "max_latency_ms", 15),
    ("at least 2 Gbps of bandwidth", "min_bandwidth_mbps", 2000),
    ("throughput of 750 Mbps or more", "min_bandwidth_mbps", 750),
    ("needs 50 MB/s", "min_bandwidth_mbps", 400),
    ("bandwidth >= 300 kbps", "min_bandwidth_mbps", 0.3),
    ("jitter less than 3 ms", "max_jitter_ms", 3),
    ("packet loss below 0.1%", "max_packet_loss_pct", 0.1),
    ("loss must not exceed 1 percent", "max_packet_loss_pct", 1),
    ("keep link utilization under 70%", "max_utilization_pct", 70),
    ("utilisation not above 75 percent", "max_utilization_pct", 75),
    ("ten milliseconds latency", "max_latency_ms", 10),
])
def test_constraint_extraction_and_units(text, key, value):
    n = normalize(extract_constraints(text).constraints)
    assert getattr(n, key) == pytest.approx(value)


def test_multiple_simultaneous_constraints():
    n = normalize(extract_constraints(
        "latency under 20 ms, jitter below 5 ms, packet loss below 0.5%, bandwidth at least 1 Gbps and utilization under 80%"
    ).constraints)
    assert n.model_dump() == {"max_latency_ms": 20, "min_bandwidth_mbps": 1000, "max_jitter_ms": 5,
                              "max_packet_loss_pct": 0.5, "max_utilization_pct": 80}


def test_range_produces_both_bounds():
    cons = extract_constraints("latency between 10 and 20 ms").constraints
    assert {(c.direction, c.value) for c in cons} == {("min", 10), ("max", 20)}


def test_direction_inferred_without_comparator():
    c = extract_constraints("latency of 15ms").constraints[0]
    assert c.direction == "max" and c.direction_inferred


def test_priority_numbers_are_not_constraints():
    assert extract_constraints("priority 2 traffic from R1 to R7").constraints == []


def test_unit_mismatch_reported():
    res = extract_constraints("latency under 100 Mbps")
    assert not res.constraints and res.mismatches


def test_ambiguous_percentage_reported():
    res = extract_constraints("keep it below 80%")
    assert not res.constraints and res.unresolved


def test_duplicate_constraints_keep_strictest(parser):
    a = one(parser, "from R1 to R7 latency under 50 ms and latency below 20 ms")
    assert a.normalized_constraints.max_latency_ms == 20
    assert "DUPLICATE_CONSTRAINT" in codes(a)


# ------------------------------------------------------------ classification
def test_existing_categories_used(parser):
    assert one(parser, "lowest latency from R1 to R7").classification.category == "LOW_LATENCY"
    assert one(parser, "maximize throughput from R1 to R7").classification.category == "HIGH_BANDWIDTH"
    assert one(parser, "zero packet loss from R1 to R7").classification.category == "LOW_PACKET_LOSS"
    assert one(parser, "avoid congestion from R1 to R7").classification.category == "AVOID_CONGESTION"


def test_confidence_is_evidence_share(parser):
    a = one(parser, "voice from R1 to R7 with latency under 20ms and jitter below 5 ms")
    c = a.classification
    # LOW_LATENCY: latency (1.0 constraint + 0.5 app) + jitter (1.0 + 0.5); LOW_PACKET_LOSS: 0.5 app
    assert c.category == "LOW_LATENCY"
    assert c.confidence == pytest.approx(3.0 / 3.5, abs=1e-3)
    assert c.evidence_basis == "direct"


def test_no_confidence_without_evidence(parser):
    a = one(parser, "from R1 to R7")
    assert a.classification.confidence is None
    assert a.classification.category == "BALANCED_QOS"
    assert "NO_OBJECTIVE" in codes(a)


def test_balanced_category_when_objectives_spread(parser):
    a = one(parser, "from R1 to R7 with lowest latency, maximize bandwidth and zero packet loss")
    assert a.classification.category == "BALANCED_QOS"
    assert a.classification.confidence is None
    assert len(a.classification.objectives) == 3


def test_negated_objective_ignored(parser):
    a = one(parser, "from R1 to R7, we don't care about low latency, maximize bandwidth")
    objs = [o.objective for o in a.classification.objectives]
    assert "MINIMIZE_LATENCY" not in objs and "MAXIMIZE_BANDWIDTH" in objs
    assert "NEGATED_OBJECTIVE" in codes(a)


def test_trade_off_detected(parser):
    a = one(parser, "from R1 to R7 minimize latency but load balance the traffic")
    types = {c.type for c in a.classification.conflicts}
    assert "TRADE_OFF" in types
    assert a.validation.is_valid


def test_maximize_bandwidth_with_cap_is_contradiction(parser):
    a = one(parser, "from R1 to R7 maximize bandwidth but limit bandwidth to 10 Mbps")
    assert "OBJECTIVE_CONTRADICTION" in codes(a)
    assert a.validation.status == "INVALID"


@pytest.mark.parametrize("text,level,rule", [
    ("critical traffic from R1 to R7", "CRITICAL", "EXPLICIT_KEYWORD"),
    ("voice from R1 to R7", "HIGH", "APPLICATION_CLASS"),
    ("backups from R1 to R7", "LOW", "APPLICATION_CLASS"),
    ("backups from R1 to R7 with latency under 5 ms", "HIGH", "STRICT_SLA"),
    ("from R1 to R7", "MEDIUM", "DEFAULT"),
    ("not urgent traffic from R1 to R7", "LOW", "EXPLICIT_KEYWORD"),
])
def test_priority_rules(parser, text, level, rule):
    p = one(parser, text).classification.priority
    assert (p.level, p.rule) == (level, rule)


def test_conflicting_priority_words(parser):
    a = one(parser, "critical but low priority backups from R1 to R7")
    assert a.classification.priority.level == "CRITICAL"
    assert "PRIORITY_CONFLICT" in codes(a)


# ---------------------------------------------------------------- validation
def test_valid_request(parser):
    a = one(parser, "Route voice from R1 to R7 with latency under 20 ms")
    assert a.validation.status == "VALID"
    assert a.validation.feasibility == "FEASIBLE"


def test_unknown_router_is_invalid_with_suggestion(parser):
    a = one(parser, "low latency from R1 to R15")
    assert a.validation.status == "INVALID"
    issue = next(i for i in a.validation.issues if i.code == "UNKNOWN_ROUTER")
    assert "R15" in issue.message


def test_unknown_router_suggests_closest(parser):
    a = one(parser, "from N1 to R7 low latency")
    issue = next(i for i in a.validation.issues if i.code == "UNKNOWN_ROUTER")
    assert "Did you mean R1" in issue.suggestion


def test_missing_fields(parser):
    a = one(parser, "low latency for voice please")
    assert {"MISSING_SOURCE", "MISSING_DESTINATION"} <= codes(a)
    assert a.validation.status == "INVALID"


def test_same_source_destination(parser):
    a = one(parser, "from R3 to R3 with low latency")
    assert "SAME_SOURCE_DESTINATION" in codes(a)


def test_contradictory_bounds(parser):
    a = one(parser, "from R1 to R7 latency below 10ms and latency above 20 ms")
    assert "CONTRADICTORY_BOUNDS" in codes(a)
    assert a.validation.status == "INVALID"


def test_excluded_endpoint_contradiction(parser):
    a = one(parser, "from R1 to R7 avoiding R7")
    assert "EXCLUDED_ENDPOINT" in codes(a)


def test_percentage_out_of_range(parser):
    a = one(parser, "from R1 to R7 packet loss below 150%")
    assert "PERCENT_OUT_OF_RANGE" in codes(a)


def test_unsupported_operation(parser):
    a = one(parser, "encrypt traffic from R1 to R7")
    assert "UNSUPPORTED_OPERATION" in codes(a)
    assert a.validation.status == "INVALID"


def test_not_a_network_request(parser):
    a = one(parser, "what's the weather like")
    assert "NOT_A_NETWORK_REQUEST" in codes(a)


def test_valid_but_infeasible_bandwidth(parser):
    a = one(parser, "Move 5 Gbps of replication traffic from R1 to R7")
    assert a.validation.is_valid
    assert a.validation.feasibility == "INFEASIBLE"
    assert "BANDWIDTH_EXCEEDS_CAPACITY" in codes(a)


def test_valid_but_infeasible_path(parser):
    a = one(parser, "from R1 to R7 avoiding R2")
    assert a.validation.is_valid
    assert a.validation.feasibility == "INFEASIBLE"
    assert "NO_PATH" in codes(a)


def test_at_risk_low_headroom(parser):
    a = one(parser, "from R1 to R7 with at least 900 Mbps")
    assert a.validation.feasibility == "AT_RISK"


def test_unit_assumed_warning(parser):
    a = one(parser, "from R1 to R7 latency under 20")
    assert a.normalized_constraints.max_latency_ms == 20
    assert "UNIT_ASSUMED" in codes(a)


# ------------------------------------------------------------- multi request
def test_split_multiple_requests_by_sentence():
    parts = split_requests("Send backups from R2 to R10 with 500 Mbps. Also stream video from R1 to R9 with low jitter.")
    assert len(parts) == 2
    assert parts[1].startswith("Stream video")


def test_split_two_flows_in_one_sentence():
    parts = split_requests("Route voice from R1 to R7 with low latency and send backups from R2 to R10 with 500 Mbps")
    assert len(parts) == 2
    assert "R10" in parts[1] and "R10" not in parts[0]


def test_follow_up_sentence_attaches_to_previous_request():
    parts = split_requests("Route voice from R1 to R7. Keep latency under 20 ms.")
    assert len(parts) == 1


def test_lines_and_list_markers():
    parts = split_requests("1. voice from R1 to R7\n2. backups from R2 to R10\n- video from R3 to R9")
    assert len(parts) == 3


def test_between_is_not_split():
    assert len(split_requests("video between R3 and R10 avoiding R8")) == 1


def test_multi_request_analyses(parser):
    res = parser.parse("voice from R1 to R7 with latency under 20 ms; backups from R2 to R10 with at least 500 Mbps")
    assert [(r.entities.source, r.entities.destination) for r in res] == [("R1", "R7"), ("R2", "R10")]
    assert res[0].normalized_constraints.max_latency_ms == 20
    assert res[1].normalized_constraints.min_bandwidth_mbps == 500
    assert res[0].normalized_constraints.min_bandwidth_mbps is None


# ------------------------------------------------------------------- review
def test_admin_review_corrects_fields(parser):
    review = {"destination": "R10", "priority": "CRITICAL", "constraints": {"max_latency_ms": 15},
              "objectives": ["MINIMIZE_LATENCY"]}
    a = parser.reanalyze("low latency from R1 to R15", review)
    assert a.entities.destination == "R10"
    assert a.validation.status == "VALID"
    assert a.classification.priority.rule == "ADMIN_OVERRIDE"
    assert a.normalized_constraints.max_latency_ms == 15
    assert a.classification.confidence is None and a.classification.source == "admin"


def test_admin_review_rejects_unknown_values(parser):
    with pytest.raises(ValueError):
        parser.reanalyze("from R1 to R7", {"objectives": ["MAKE_IT_FAST"]})
    with pytest.raises(ValueError):
        parser.reanalyze("from R1 to R7", {"category": "NOPE"})
