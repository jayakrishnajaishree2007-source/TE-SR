"""Phrasings that the first parser version misread: negation, paraphrases, vague numbers and mixed goals."""

import pytest


def codes(a):
    return {i.code for i in a.validation.issues}


def one(parser, text):
    res = parser.parse(text)
    assert len(res) == 1, [r.text for r in res]
    return res[0]


@pytest.mark.parametrize("text", [
    "Fast route from R2 to R7 that doesn't go through R5",
    "Send traffic from R2 to R7, it must not use R5",
    "Traffic from R2 to R7 should never pass via R5",
    "Route R2 to R7 but do not go through R5",
])
def test_negated_waypoint_is_an_exclusion(parser, text):
    a = one(parser, text)
    assert (a.entities.source, a.entities.destination) == ("R2", "R7")
    assert a.entities.excluded == ["R5"] and a.entities.waypoints == []


def test_plain_waypoint_still_works(parser):
    a = one(parser, "Traffic from R1 to R7 through R4")
    assert a.entities.waypoints == ["R4"] and a.entities.excluded == []


@pytest.mark.parametrize("text,objective", [
    ("Video from R1 to R7 should not have high latency", "MINIMIZE_LATENCY"),
    ("Traffic from R1 to R7, avoid long delays", "MINIMIZE_LATENCY"),
    ("Traffic from R1 to R7 avoid high packet loss", "MINIMIZE_PACKET_LOSS"),
    ("Traffic from R1 to R7 with no high jitter", "MINIMIZE_JITTER"),
    ("Backups from R1 to R9 must not get low bandwidth", "MAXIMIZE_BANDWIDTH"),
])
def test_negated_bad_outcome_states_the_objective(parser, text, objective):
    a = one(parser, text)
    assert objective in {o.objective for o in a.classification.objectives if o.explicit}


def test_negated_latency_beats_video_default(parser):
    a = one(parser, "Video from R1 to R7 should not have high latency")
    assert a.classification.category == "LOW_LATENCY"


@pytest.mark.parametrize("text", [
    "Prioritize business-critical traffic from R1 to R7, avoid highly utilized links",
    "Traffic from R1 to R7, stay off heavily loaded paths",
    "Traffic from R1 to R7 avoiding high link utilization",
    "Traffic from R1 to R7 on the least busy path",
])
def test_utilisation_paraphrases_mean_avoid_congestion(parser, text):
    a = one(parser, text)
    assert a.classification.category == "AVOID_CONGESTION"
    assert "NO_OBJECTIVE" not in codes(a)


def test_business_critical_example_end_to_end(parser):
    a = one(parser, "Prioritize business-critical traffic from R1 to R7, avoid highly utilized links")
    assert a.entities.application.key == "BUSINESS_CRITICAL"
    assert a.classification.priority.level == "CRITICAL"
    assert a.validation.status == "VALID"


@pytest.mark.parametrize("text,app", [
    ("Move the finance app from R1 to R7", "TRANSACTIONAL"),
    ("Billing traffic from R1 to R7", "TRANSACTIONAL"),
    ("CRM traffic from R1 to R7", "BUSINESS_CRITICAL"),
])
def test_new_application_words(parser, text, app):
    assert one(parser, text).entities.application.key == app


def test_prioritize_without_level_means_high(parser):
    a = one(parser, "Prioritize traffic from R1 to R7")
    assert a.classification.priority.level == "HIGH"
    assert not a.classification.conflicts


def test_prioritize_does_not_override_stated_level(parser):
    a = one(parser, "Prioritize low priority backups from R1 to R9")
    assert a.classification.priority.level == "LOW"


def test_vague_limit_is_flagged_not_dropped(parser):
    a = one(parser, "From R1 to R7 keep it under 30")
    assert "AMBIGUOUS_VALUE" in codes(a)
    assert a.validation.status == "VALID_WITH_WARNINGS"
    assert not a.constraints


def test_router_numbers_are_not_vague_limits(parser):
    a = one(parser, "Traffic from R1 to R7 with latency below 20 ms")
    assert "AMBIGUOUS_VALUE" not in codes(a)


def test_equal_goals_use_balanced_category(parser):
    a = one(parser, "Traffic from R1 to R7 with low latency and high bandwidth")
    c = a.classification
    assert c.category == "BALANCED_QOS" and c.confidence is None
    assert set(c.secondary_categories) == {"LOW_LATENCY", "HIGH_BANDWIDTH"}
    assert "MIXED_OBJECTIVES" in codes(a)
    assert a.validation.status == "VALID"  # informational only


def test_unequal_goals_keep_the_stronger_one(parser):
    a = one(parser, "Voice from R1 to R7 with low latency and high bandwidth")
    assert a.classification.category == "LOW_LATENCY"
