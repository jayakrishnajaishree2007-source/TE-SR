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

Sub-50 ms needs TI-LFA backup paths pre-installed in the forwarding plane, which needs SR-MPLS and a kernel with
`CONFIG_MPLS_ROUTING` (`SR_MPLS=1 python3 configs/isp/gen_isp.py` already emits `isis fast-reroute ti-lfa`).
