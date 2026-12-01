"""API, persistence, policy versioning and SR integration tests."""

import importlib
import os

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.intent_engine.api import create_intent_router
from backend.intent_engine.repository import IntentRepository
from backend.intent_engine.service import IntentService, PathEngineAdapter

from .conftest import CATEGORIES


def _stub_engine(apply_status="FAILED"):
    calls = {"apply": []}

    def candidates(src, dst, max_paths=5):
        from backend.intent_engine.topology import load_topology
        topo = load_topology()
        # two simple candidates: shortest, and a detour via R8 when possible
        paths = [topo.shortest_path(src, dst)]
        alt = topo.path_via(src, dst, ["R8"]) if "R8" not in (src, dst) else []
        if alt and alt != paths[0]:
            paths.append(alt)
        return paths

    def evaluate(cands, src, dst, util, rate, cur, pred, intent):
        out = []
        for i, p in enumerate(cands):
            hops = len(p) - 1
            out.append({"id": f"candidate-{i + 1}", "candidate_index": i + 1, "path": p, "path_str": " -> ".join(p),
                        "hops": hops, "latency_ms": hops * 2.0, "bandwidth_mbps": 1000.0, "utilization_pct": 10.0,
                        "jitter_ms": 0.2, "packet_loss_pct": 0.0, "score": hops * 10.0, "is_selected": i == 0})
        return {"candidate_paths": out, "selected_path": cands[0] if cands else [], "early_warning_active": False,
                "reroute_reason": "stub"}

    def apply(src, dst, path, intent):
        calls["apply"].append((src, dst, path, intent))
        if apply_status == "FORWARDING_VERIFIED":
            return {"status": "FORWARDING_VERIFIED", "status_label": "OK", "verification_details": "via 172.20.20.5"}
        return {"status": "FAILED", "status_label": "SR POLICY APPLICATION FAILED", "error_message": "docker unavailable"}

    engine = PathEngineAdapter(candidate_paths=candidates, evaluate=evaluate,
                               live_context=lambda: {"is_live": False, "prediction_available": False}, apply=apply)
    return engine, calls


def _client(topology, apply_status="FAILED"):
    engine, calls = _stub_engine(apply_status)
    service = IntentService(IntentRepository(":memory:"), topology, CATEGORIES, engine)
    app = FastAPI()
    app.include_router(create_intent_router(service))
    return TestClient(app), calls


@pytest.fixture
def client(topology):
    c, _ = _client(topology)
    return c


def submit(client, text, **kw):
    r = client.post("/api/intents", json={"text": text, **kw})
    assert r.status_code == 201, r.text
    return r.json()


# ------------------------------------------------------------------- parse
def test_parse_does_not_persist(client):
    r = client.post("/api/intents/parse", json={"text": "voice from R1 to R7 with latency under 20 ms"})
    assert r.status_code == 200
    body = r.json()
    assert body["request_count"] == 1
    assert body["requests"][0]["normalized_constraints"]["max_latency_ms"] == 20
    assert client.get("/api/intents").json()["total"] == 0


def test_parse_accepts_legacy_prompt_field(client):
    r = client.post("/api/intents/parse", json={"prompt": "from R1 to R7 low latency"})
    assert r.status_code == 200 and r.json()["requests"][0]["entities"]["source"] == "R1"


def test_parse_rejects_empty(client):
    assert client.post("/api/intents/parse", json={"text": "   "}).status_code == 422


# ------------------------------------------------------------------ submit
def test_submit_multiple_requests_creates_intents_and_policies(client):
    body = submit(client, "Voice from R1 to R7 with latency under 20 ms. Backups from R2 to R10 with at least 500 Mbps. "
                          "Low latency from R1 to R15.")
    assert body["request_count"] == 3
    statuses = [i["status"] for i in body["intents"]]
    assert statuses == ["VALIDATED", "VALIDATED", "INVALID"]
    assert len({i["batch_id"] for i in body["intents"]}) == 1
    assert all(i["policy_id"] and i["policy_version"] == 1 for i in body["intents"])


def test_submit_rejects_blank(client):
    assert client.post("/api/intents", json={"text": "  "}).status_code == 422


def test_list_search_filter_and_stats(client):
    submit(client, "voice from R1 to R7 with latency under 20 ms")
    submit(client, "critical trading from R2 to R9 with packet loss below 0.1%")
    submit(client, "low latency from R1 to R15")
    assert client.get("/api/intents").json()["total"] == 3
    assert client.get("/api/intents", params={"status": "INVALID"}).json()["total"] == 1
    assert client.get("/api/intents", params={"priority": "CRITICAL"}).json()["total"] == 1
    assert client.get("/api/intents", params={"search": "R9"}).json()["total"] == 1
    assert client.get("/api/intents", params={"category": "LOW_LATENCY"}).json()["total"] == 2
    items = client.get("/api/intents", params={"sort": "priority"}).json()["items"]
    assert items[0]["priority"] == "CRITICAL"
    stats = client.get("/api/intents/stats").json()
    assert stats["total_intents"] == 3 and stats["submissions"] == 3
    assert stats["by_status"]["INVALID"] == 1
    assert stats["policies"] == 3
    assert 0 < stats["average_confidence"] <= 1


def test_get_unknown_intent_404(client):
    assert client.get("/api/intents/int-nope").status_code == 404
    assert client.delete("/api/intents/int-nope").status_code == 404


# ------------------------------------------------------------ edit / delete
def test_edit_creates_revision_and_new_policy_version(client):
    iid = submit(client, "low latency from R1 to R15")["intents"][0]["id"]
    r = client.put(f"/api/intents/{iid}", json={"text": "low latency from R1 to R10"})
    assert r.status_code == 200
    rec = r.json()
    assert rec["revision"] == 2 and rec["status"] == "VALIDATED" and rec["policy_version"] == 2
    versions = client.get(f"/api/intents/{iid}/policy/versions").json()["versions"]
    assert [v["version"] for v in versions] == [2, 1]
    assert versions[1]["validation_status"] == "INVALID" and versions[0]["validation_status"] == "VALID"
    old = client.get(f"/api/intents/{iid}/policy", params={"version": 1}).json()
    assert old["destination"]["router"] == "R15" and old["enforceable"] is False


def test_rename_only(client):
    iid = submit(client, "from R1 to R7 low latency")["intents"][0]["id"]
    rec = client.put(f"/api/intents/{iid}", json={"name": "Voice core"}).json()
    assert rec["name"] == "Voice core" and rec["revision"] == 1


def test_delete_intent_and_policies(client):
    body = submit(client, "from R1 to R7 low latency")
    iid, pid = body["intents"][0]["id"], body["intents"][0]["policy_id"]
    assert client.delete(f"/api/intents/{iid}").status_code == 204
    assert client.get(f"/api/intents/{iid}").status_code == 404
    assert client.get(f"/api/policies/{pid}").status_code == 404
    events = client.get("/api/intents/events").json()["events"]
    assert events[0]["event"] == "DELETED"


# ------------------------------------------------------------------ review
def test_admin_review_and_approval(client):
    iid = submit(client, "R2 R7 bulk data")["intents"][0]["id"]
    rec = client.get(f"/api/intents/{iid}").json()
    assert rec["status"] == "NEEDS_REVIEW"
    r = client.patch(f"/api/intents/{iid}/review", json={
        "source": "R2", "destination": "R7", "priority": "HIGH", "reviewer": "noc-admin",
        "constraints": {"min_bandwidth_mbps": 400}, "approve": True})
    assert r.status_code == 200, r.text
    rec = r.json()
    assert rec["status"] == "VALIDATED"
    assert rec["review"]["reviewer"] == "noc-admin" and rec["review"]["approved"]
    assert rec["analysis"]["classification"]["priority"]["level"] == "HIGH"
    assert rec["analysis"]["normalized_constraints"]["min_bandwidth_mbps"] == 400
    policy = client.get(f"/api/intents/{iid}/policy").json()
    assert policy["review"]["reviewed"] and policy["priority"]["rule"] == "ADMIN_OVERRIDE"
    assert policy["version"] == 2


def test_review_can_fix_invalid_router(client):
    iid = submit(client, "low latency from R1 to R15")["intents"][0]["id"]
    rec = client.patch(f"/api/intents/{iid}/review", json={"destination": "R10"}).json()
    assert rec["status"] == "VALIDATED" and rec["analysis"]["entities"]["destination"] == "R10"


def test_review_rejects_unknown_objective(client):
    iid = submit(client, "from R1 to R7")["intents"][0]["id"]
    r = client.patch(f"/api/intents/{iid}/review", json={"objectives": ["GO_FAST"]})
    assert r.status_code == 422


def test_review_clear_constraint(client):
    iid = submit(client, "from R1 to R7 latency under 20 ms and jitter below 2 ms")["intents"][0]["id"]
    rec = client.patch(f"/api/intents/{iid}/review", json={"clear_constraints": ["max_jitter_ms"]}).json()
    assert rec["analysis"]["normalized_constraints"]["max_jitter_ms"] is None
    assert rec["analysis"]["normalized_constraints"]["max_latency_ms"] == 20


# ---------------------------------------------------------------- policies
def test_policy_document_structure(client):
    iid = submit(client, "voice from R1 to R7 via R8 avoiding R4 with latency under 20 ms")["intents"][0]["id"]
    p = client.get(f"/api/intents/{iid}/policy").json()
    for key in ("policy_id", "version", "created_at", "version_created_at", "source", "destination", "objectives",
                "constraints", "priority", "validation", "sr_policy", "deployment", "content_hash"):
        assert key in p
    assert p["source"] == {"router": "R1", "node_sid": 16001, "in_topology": True}
    assert p["path_constraints"]["waypoints"][0]["router"] == "R8"
    assert p["path_constraints"]["exclude_nodes"] == ["R4"]
    assert p["constraints"] == {"max_latency_ms": 20.0}
    assert p["validation"]["status"] == "VALID" and p["enforceable"]
    assert p["deployment"]["status"] == "NOT_DEPLOYED"
    assert p["sr_policy"]["path_computation_status"] == "NOT_COMPUTED"


def test_regenerate_without_changes_keeps_version(client):
    iid = submit(client, "voice from R1 to R7")["intents"][0]["id"]
    p = client.post(f"/api/intents/{iid}/policy").json()
    assert p["version"] == 1


def test_export_has_attachment_header(client):
    body = submit(client, "voice from R1 to R7")
    pid = body["intents"][0]["policy_id"]
    r = client.get(f"/api/policies/{pid}/export")
    assert r.status_code == 200
    assert f'filename="{pid}-v1.json"' in r.headers["content-disposition"]
    assert r.json()["policy_id"] == pid
    assert client.get("/api/policies").json()["policies"][0]["policy_id"] == pid


# ---------------------------------------------------- SR path / deployment
def test_compute_path_checks_constraints(client):
    iid = submit(client, "voice from R1 to R7 with latency under 9 ms")["intents"][0]["id"]
    rec = client.post(f"/api/intents/{iid}/compute-path").json()
    pc = rec["path_computation"]
    assert rec["status"] == "PATH_COMPUTED"
    assert pc["status"] == "COMPLIANT_PATH_FOUND"
    assert pc["selected"]["path"] == ["R1", "R2", "R3", "R6", "R7"]
    assert pc["selected"]["segment_list"] == [16001, 16002, 16003, 16006, 16007]
    assert any("not measurements" in n for n in pc["notes"])
    policy = client.get(f"/api/intents/{iid}/policy").json()
    assert policy["sr_policy"]["segment_list"] == [16001, 16002, 16003, 16006, 16007]
    assert policy["version"] == 2


def test_compute_path_reports_no_compliant_candidate(client):
    iid = submit(client, "voice from R1 to R7 with latency under 2 ms")["intents"][0]["id"]
    rec = client.post(f"/api/intents/{iid}/compute-path").json()
    assert rec["path_computation"]["status"] == "NO_COMPLIANT_PATH"
    assert rec["status"] != "PATH_COMPUTED"
    assert all(not c["constraint_check"]["passed"] for c in rec["path_computation"]["candidates"])


def test_compute_path_respects_exclusions(client):
    iid = submit(client, "from R1 to R7 avoiding R3 with low latency")["intents"][0]["id"]
    pc = client.post(f"/api/intents/{iid}/compute-path").json()["path_computation"]
    assert all("R3" not in c["path"] for c in pc["candidates"])


def test_compute_path_refused_for_invalid_intent(client):
    iid = submit(client, "low latency from R1 to R15")["intents"][0]["id"]
    assert client.post(f"/api/intents/{iid}/compute-path").status_code == 409


def test_deploy_requires_path(client):
    iid = submit(client, "voice from R1 to R7")["intents"][0]["id"]
    assert client.post(f"/api/intents/{iid}/deploy").status_code == 409


def test_failed_deployment_is_not_reported_as_deployed(topology):
    client, calls = _client(topology, apply_status="FAILED")
    iid = submit(client, "voice from R1 to R7")["intents"][0]["id"]
    client.post(f"/api/intents/{iid}/compute-path")
    rec = client.post(f"/api/intents/{iid}/deploy").json()
    assert rec["status"] == "DEPLOY_FAILED"
    assert rec["deployment"]["status"] == "FAILED" and rec["deployment"]["error"]
    assert client.get(f"/api/intents/{iid}/policy").json()["deployment"]["status"] == "FAILED"
    assert calls["apply"][0][2] == ["R1", "R2", "R3", "R6", "R7"]


def test_verified_deployment(topology):
    client, _ = _client(topology, apply_status="FORWARDING_VERIFIED")
    iid = submit(client, "voice from R1 to R7")["intents"][0]["id"]
    client.post(f"/api/intents/{iid}/compute-path")
    rec = client.post(f"/api/intents/{iid}/deploy").json()
    assert rec["status"] == "DEPLOYED"
    assert rec["deployment"]["verification"] == "via 172.20.20.5"
    assert "does not program" in rec["deployment"]["mechanism_note"]


def test_history_events(client):
    iid = submit(client, "voice from R1 to R7")["intents"][0]["id"]
    client.post(f"/api/intents/{iid}/compute-path")
    events = [e["event"] for e in client.get(f"/api/intents/{iid}/events").json()["events"]]
    assert events[0] == "POLICY_VERSION" and "PATH_COMPUTED" in events and "SUBMITTED" in events


def test_persistence_across_service_instances(topology, tmp_path):
    db = str(tmp_path / "intents.db")
    s1 = IntentService(IntentRepository(db), topology, CATEGORIES)
    iid = s1.submit("voice from R1 to R7")["intents"][0].id
    s2 = IntentService(IntentRepository(db), topology, CATEGORIES)
    assert s2.get(iid).analysis.entities.source == "R1"
    assert s2.policy_versions(iid)["versions"][0]["version"] == 1


# ------------------------------------------------- real backend integration
@pytest.fixture(scope="module")
def main_client():
    os.environ["INTENT_DB_PATH"] = ":memory:"
    try:
        main = importlib.import_module("backend.main")
    except Exception as exc:  # ML dependencies missing
        pytest.skip(f"backend.main could not be imported: {exc}")
    return TestClient(main.app), main


def test_backend_main_wiring(main_client):
    client, main = main_client
    cat = client.get("/api/intents/catalog").json()
    assert [c["intent_id"] for c in cat["categories"]] == [i["intent_id"] for i in main.INTENTS]
    assert cat["topology"]["routers"] == [n["id"] for n in main.TOPOLOGY_METADATA["nodes"]]
    # existing endpoints still work
    assert client.get("/intents").status_code == 200
    assert client.get("/topology").status_code == 200


def test_backend_main_path_engine_and_honest_deploy(main_client):
    client, main = main_client
    iid = client.post("/api/intents", json={"text": "voice from R1 to R10 with latency under 20 ms"}).json()["intents"][0]["id"]
    rec = client.post(f"/api/intents/{iid}/compute-path").json()
    pc = rec["path_computation"]
    assert pc["engine"] == "backend.main.evaluate_candidate_paths"
    assert pc["status"] == "COMPLIANT_PATH_FOUND"
    assert pc["selected"]["path"][0] == "R1" and pc["selected"]["path"][-1] == "R10"
    assert pc["selected"]["segment_list"] == [main.ROUTER_SIDS[r] for r in pc["selected"]["path"]]
    rec = client.post(f"/api/intents/{iid}/deploy").json()
    if rec["deployment"]["engine_status"] != "FORWARDING_VERIFIED":
        # No Containerlab here: the existing engine cannot reach the routers and the intent must say so.
        assert rec["status"] == "DEPLOY_FAILED"
        assert rec["deployment"]["status"] == "FAILED"
