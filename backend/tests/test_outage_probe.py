from backend.intent_engine.faults import outage_from_ping


def test_longest_gap_is_the_failover_outage():
    seqs = [i for i in range(100) if not (30 <= i < 55) and i != 80]
    text = "\n".join(f"64 bytes from 10.100.6.10: seq={i} ttl=60 time=0.2 ms" for i in seqs)
    text += "\n100 packets transmitted, 74 packets received, 26% packet loss"
    r = outage_from_ping(text, 10)
    assert r["longest_gap_ms"] == 250 and r["lost"] == 26 and r["ok"]


def test_no_replies_at_all():
    r = outage_from_ping("50 packets transmitted, 0 packets received, 100% packet loss", 10)
    assert not r["ok"] and r["lost"] == 50
