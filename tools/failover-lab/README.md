# Failover mini-lab

Four FRR routers in a square on plain Docker networks (no containerlab needed), used to measure how fast traffic
recovers **without the controller**. A–B–D is the IS-IS path, A–C–D the backup. Host H (10.77.0.10) sits behind A.

```bash
python3 gen.py fast   # or: plain (the lab's previous IS-IS config)
bash up.sh            # creates rA rB rC rD on networks ffo-ab/ac/bd/cd; wait ~30 s for IS-IS
bash fail.sh "label" [pings]   # silent B–D failure: B's port is detached from the link bridge, both ends stay UP
```

`policy2.sh guard|noguard` pins
H → D over A–C–D with the same `ip rule`/table entries the backend's policy-routing deployer installs, then fails
the C–D link with no controller running.

Results (Dec 9, 2026, FRR 8.4 in Docker; the lab uses 10.5.1):

| Scenario | Traffic lost |
|---|---|
| Silent link failure, plain IS-IS (hello 10 s × 3) | ~29.6 s |
| Silent link failure, BFD 100 ms × 3 + IETF SPF | 0.29–0.49 s (5 runs) |
| Pinned policy path, link fails, controller down, no loop guard | permanent loop (A ⇄ C) |
| Same, with the loop guard rule now installed on every hop | ~0.18 s |

Sub-50 ms needs TI-LFA, which needs SR-MPLS and a kernel with `CONFIG_MPLS_ROUTING`
(`SR_MPLS=1 python3 configs/isp/gen_isp.py` emits `isis fast-reroute ti-lfa` on every core/edge interface).

## TI-LFA on the ISP lab

`isp-ti-lfa.sh` runs against the full ISP lab (`topology.isp.clab.yml`, SR_MPLS=1, custom MPLS WSL kernel). It only
uses `docker exec`, so no sudo. 10 ms pings, link down at 3 s, back up at 10 s.

Results (Dec 13, 2026, FRR 10.5.1, BFD 300 ms × 3):

| Scenario | Traffic lost at the cut |
|---|---|
| C6 cut (P1–P5), IS-IS traffic PE1 → P5, TI-LFA off on the C6 ends | 200–250 ms (3 runs) |
| Same, TI-LFA on | 10–30 ms (6 runs), plus a 10–20 ms blip ~0.2 s later when IS-IS leaves the backup path |
| Controller-style pinned route (ip rule + table, one interface), first hop A8 cut at the far end | ~6 s: black-holed for the whole cut (2 runs) |
| Same, with `ignore_routes_with_linkdown=1` (now set on every router by `gen_isp.py`) | 10–20 ms (3 runs) |

`bash isp-ti-lfa.sh apply` sets the fail-open sysctl on a lab that is already running, so it takes effect without
a redeploy. The first-hop cut must be done at the far end: `ip link set down` on the head end itself deletes the
pinned route (fail-open by accident), while a real cut only drops carrier and leaves it in place.
