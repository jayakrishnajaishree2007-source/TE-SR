# TE-SR lab as an enterprise network: design (draft)

Status: **design only**. Nothing here has been deployed. `topology.clab.yml`, `configs/` and `backend/main.py` are unchanged.
Date: 2026-12-01

## 1. Goal and constraints

- Turn the 10-router lab into a believable enterprise network: internet edge, two cores, HQ campus, data center, WAN and branches, plus end hosts.
- **Keep node names R1..R10 and the 15 existing links unchanged**, so the backend, the dashboards and the ML models (trained on R1..R10 flows) keep working.
- Make traffic jobs run **host-to-host over the lab links**. Today, iperf3 runs between router management IPs (172.20.20.x) over the Docker management bridge, so it never touches the IS-IS links.
- Keep `hostname Rn` on every router, and carry the role in a description and in containerlab labels.
- Stay within the box: 12 CPUs, 7.6 GiB RAM. The routers use about 13.5 MiB each today.

## 2. Roles from the real link graph

Degrees in the current graph: R2 = 4, R7 = 4, R1 = 1, everyone else = 3.
The graph has two hubs (R2, R7), a 4-node ladder between them (R3/R4 next to R2, R5/R6 next to R7), and a triangle (R8, R9, R10) hanging off R2, with R9 and R10 also wired to R7.

| Router | Enterprise role | Site | Why this node |
|---|---|---|---|
| R1 | Internet edge (ISP handoff, originates the default route) | HQ DMZ | Only one link (to R2), a natural stub edge |
| R2 | Core-1 (HQ core) | HQ | Degree 4, the hub of the HQ side, the WAN aggregation and the internet edge |
| R3 | HQ distribution A (campus access, users floor A) | HQ | Hangs off Core-1, paired with R4 |
| R4 | HQ distribution B (campus access, users floor B) | HQ | Hangs off Core-1, paired with R3 |
| R5 | DC edge B (server pod B) | Data center | Hangs off Core-2, paired with R6 |
| R6 | DC edge A (server pod A) | Data center | Hangs off Core-2, paired with R5 |
| R7 | Core-2 (DC core) | Data center | Degree 4, the hub of the DC side and of the branch backup circuits |
| R8 | WAN aggregation (MPLS WAN head-end) | HQ | Connects Core-1 to both branches |
| R9 | Branch-A WAN router | Branch A | Dual-homed: MPLS to R8, internet-VPN backup to R7 |
| R10 | Branch-B WAN router | Branch B | Dual-homed: MPLS to R8, internet-VPN backup to R7 |

The backend's default flow **R1 → R10** becomes "internet edge → Branch-B" (branch users reaching the internet). That still makes sense, so no rename is needed.

## 3. The 15 links: meaning and proposed IS-IS metrics

Interfaces and /31 addressing are unchanged (see `configs/ADDRESSING.md`). Only the metric changes; today every link has metric 10.

| Link | Endpoints | Enterprise meaning | Type | Proposed metric | Suggested capacity (metadata / optional tc shaping) |
|---|---|---|---|---|---|
| L1 | R1:eth1 – R2:eth1 | Internet edge to Core-1 | Edge uplink | 10 | 1000 Mb/s |
| L2 | R2:eth2 – R3:eth1 | Core-1 to HQ dist A | Distribution uplink | 10 | 1000 |
| L3 | R3:eth2 – R6:eth1 | HQ dist A to DC edge A | DC interconnect (DCI, dark fibre) | 20 | 1000 |
| L4 | R6:eth2 – R7:eth1 | DC edge A to Core-2 | DC uplink | 10 | 1000 |
| L5 | R2:eth3 – R4:eth1 | Core-1 to HQ dist B | Distribution uplink | 10 | 1000 |
| L6 | R4:eth2 – R5:eth1 | HQ dist B to DC edge B | DC interconnect (DCI) | 20 | 1000 |
| L7 | R5:eth2 – R7:eth2 | DC edge B to Core-2 | DC uplink | 10 | 1000 |
| L8 | R2:eth4 – R8:eth1 | Core-1 to WAN aggregation | Core to WAN edge | 10 | 1000 |
| L9 | R8:eth2 – R9:eth1 | MPLS WAN circuit to Branch-A | WAN (primary) | 100 | 100 |
| L10 | R9:eth2 – R7:eth3 | Internet-VPN circuit Branch-A to DC | WAN (backup) | 150 | 50 |
| L11 | R8:eth3 – R10:eth1 | MPLS WAN circuit to Branch-B | WAN (primary) | 100 | 100 |
| L12 | R10:eth2 – R7:eth4 | Internet-VPN circuit Branch-B to DC | WAN (backup) | 150 | 50 |
| L13 | R3:eth3 – R4:eth3 | HQ dist A to B cross-link | Campus redundancy | 10 | 1000 |
| L14 | R5:eth3 – R6:eth3 | DC edge A to B cross-link | DC redundancy | 10 | 1000 |
| L15 | R9:eth3 – R10:eth3 | Branch-A to Branch-B metro link | Inter-branch backup | 250 | 50 |

### Effect on paths (computed with these metrics)

| Flow | Today (all metric 10) | Enterprise metrics |
|---|---|---|
| R1 → R10 (default flow) | R1 > R2 > R8 > R10 (30) | **unchanged**: R1 > R2 > R8 > R10 (120) |
| R1 → R7 | 4-way ECMP, including through the WAN (R8 > R9/R10) | 2-way ECMP over the DCI only: R2 > R3 > R6 > R7 and R2 > R4 > R5 > R7 (50); the WAN is no longer used as transit |
| R9 → R10 (branch to branch) | direct L15 (10) | via the MPLS hub: R9 > R8 > R10 (200); L15 is backup only |
| R9 → R6 (branch to DC) | R9 > R7 > R6 (20) | primary MPLS through HQ: R9 > R8 > R2 > R3 > R6 (140) |
| R3 → R9 | 2-way ECMP | R3 > R2 > R8 > R9 (120) |

Failure behaviour:
- L11 (MPLS to Branch-B) down: R1 → R10 fails over to the DC core and the internet-VPN backup, R1 > R2 > {R3 > R6 | R4 > R5} > R7 > R10 (200).
- L8 (Core-1 to WAN aggregation) down: Branch-A reaches the DC over its backup, R9 > R7 > R6 (160).
- Both DCI links (L3, L6) down: HQ reaches the DC across the WAN, R1 > R2 > R8 > {R9 | R10} > R7 (270). This is a good demo of "congestion-aware reroute".

Note: the backend path engine (`find_shortest_path` / `find_candidate_paths`) is hop-count BFS on a hard-coded `ADJACENCY_MAP`. With different metrics, it would disagree with what IS-IS actually does unless it is switched to metric-weighted Dijkstra, or to the live path it already computes for `/isis/connectivity` (see §7).

## 4. IS-IS design

- **One flat Level-2 domain** (area 49.0001, `is-type level-2-only` everywhere), as today. With 10 routers and 15 links, a flat L2 domain is tiny for IS-IS, and every router keeps a specific route to every loopback and LAN.
- **L1/L2 at the branches: not recommended.** Making R9/R10 L1-only (with R8 and R7 as L1/L2) means the branches get only a default route from the ATT bit and lose the specific loopback and LAN routes. FRR 8.4 can't leak L2 routes into L1 (no route-leaking policy), so "every loopback reachable as a specific route" would break, and the backend's per-loopback checks would fail. It can be revisited as a later demo, with the checks changed to accept a default route.
- Metrics: `metric-style wide` (already set). Per-interface `isis metric <n>` from the table in §3.
- LAN interfaces toward hosts: `ip router isis CORE` plus `isis passive`, so the prefix is advertised but no adjacency forms.
- Default route: R1 has `default-information originate ipv4 level-2 always`.
- "Internet" prefixes: R1 has a static route `203.0.113.0/24 via 198.51.100.10` (the internet host) and `redistribute static level-2`, so every site sees the "internet" as one specific prefix. The default route is there for realism. Note that R1's own default points at the Docker management gateway, so traffic to arbitrary unknown destinations would leave by the management network. Hosts get only lab routes (see §5), so this doesn't matter for traffic jobs.
- Segment routing stays configured-but-disabled, as today (no MPLS in the WSL kernel).
- Optional extras, later: BFD on WAN links (`bfdd=yes`, `isis bfd`) for sub-second failover, and `spf-delay-ietf` tuning. The link-flap test showed about 30–60 s of SPF backoff before routes returned.

## 5. Hosts and LANs (new containerlab nodes)

Lightweight hosts: image `alpine:3.20` (about 8 MB). At start they run `apk add iperf3` (with the same retry loop as the routers), then add lab routes.
Each host keeps its eth0 management default route, so package installs work. Lab traffic goes out eth1 through static routes for `10.0.0.0/8`, `198.51.100.0/24` and `203.0.113.0/24` via the attached router.

| Host node | Role | Attached router (new interface) | Subnet | Gateway (router) | Host IP |
|---|---|---|---|---|---|
| inet-host | Internet services (public web/DNS simulator) | R1 eth2 | 198.51.100.0/24 (+ 203.0.113.0/24 behind it, as a loopback alias) | 198.51.100.1 | 198.51.100.10 |
| hq-users-a | HQ users, floor A | R3 eth4 | 10.10.1.0/24 | 10.10.1.1 | 10.10.1.10 |
| hq-users-b | HQ users, floor B | R4 eth4 | 10.10.2.0/24 | 10.10.2.1 | 10.10.2.10 |
| dc-srv-a | DC servers, pod A (app) | R6 eth4 | 10.20.1.0/24 | 10.20.1.1 | 10.20.1.10 |
| dc-srv-b | DC servers, pod B (db/storage) | R5 eth4 | 10.20.2.0/24 | 10.20.2.1 | 10.20.2.10 |
| br-a-users | Branch-A users | R9 eth4 | 10.10.11.0/24 | 10.10.11.1 | 10.10.11.10 |
| br-b-users | Branch-B users | R10 eth4 | 10.10.12.0/24 | 10.10.12.1 | 10.10.12.10 |

Address plan summary: `10.0.0.n/32` loopbacks (unchanged), `10.1.k.0/31` core/WAN links (unchanged), `10.10.x.0/24` users (HQ 1–9, branches 11–19), `10.20.x.0/24` servers, `198.51.100.0/24` internet edge LAN, `203.0.113.0/24` "internet".
Management IPs for hosts: 172.20.20.21–27, clear of the routers' .2–.11.

New links (7): `R1:eth2–inet-host:eth1`, `R3:eth4–hq-users-a:eth1`, `R4:eth4–hq-users-b:eth1`, `R6:eth4–dc-srv-a:eth1`, `R5:eth4–dc-srv-b:eth1`, `R9:eth4–br-a-users:eth1`, `R10:eth4–br-b-users:eth1`.
The 15 router-to-router links stay exactly as they are.

Example traffic jobs that would then use the real links:
- `br-b-users → inet-host`: internet browsing from Branch-B (the same path as today's R1 ↔ R10 flow, but real).
- `hq-users-a → dc-srv-b`: HQ users to the DB pod across the DCI.
- `br-a-users → dc-srv-a`: branch to DC over the 100 Mb/s MPLS circuit, which can be driven to congestion if shaped.

Optional realism: shape WAN links with `tc qdisc ... tbf rate 100mbit` (L9, L11) and `50mbit` (L10, L12, L15) in the router `exec`. Then congestion is real, the ML early-warning has something to predict, and the utilization numbers match capacity.

## 6. containerlab file changes (sketch)

```yaml
topology:
  nodes:
    R2:
      kind: linux
      image: frrouting/frr:latest
      group: core
      mgmt-ipv4: 172.20.20.5
      labels:
        role: core-1
        site: hq
        graph-icon: router
        graph-level: "2"
        graph-posX: "400"
        graph-posY: "200"
      binds: [...]            # unchanged
      exec: [...]             # unchanged (+ optional tc shaping)
    hq-users-a:
      kind: linux
      image: alpine:3.20
      group: hosts
      mgmt-ipv4: 172.20.20.22
      labels: {role: hq-users, site: hq, graph-icon: host, graph-level: "4"}
      exec:
        - sh -c "for n in 1 2 3 4 5 6; do apk add --no-cache iperf3 >/dev/null 2>&1 && break; sleep 5; done"
        - ip addr add 10.10.1.10/24 dev eth1
        - ip route add 10.0.0.0/8 via 10.10.1.1
        - ip route add 198.51.100.0/24 via 10.10.1.1
        - ip route add 203.0.113.0/24 via 10.10.1.1
  links:
    # ...15 existing links unchanged...
    - endpoints: ["R3:eth4", "hq-users-a:eth1"]
```

Groups: `internet-edge` (R1), `core` (R2, R7), `hq-distribution` (R3, R4), `dc-edge` (R5, R6), `wan` (R8, R9, R10), `hosts`.
Router `frr.conf` additions per router: a `description` on every interface naming the link type, `isis metric <n>`, and for R1/R3/R4/R5/R6/R9/R10 an `interface eth4` (R1: `eth2`) with the LAN gateway IP, `ip router isis CORE` and `isis passive`. R1 also gets `default-information originate` and the static/redistribute lines. Hostnames stay `Rn`.

## 7. Backend and frontend changes

| Area | Change | Size (rough) |
|---|---|---|
| backend `TOPOLOGY_METADATA` | New labels/roles (e.g. "R2 (Core-1 HQ)"), real metrics in `cost`, capacities per §3, host nodes with positions | ~40 lines |
| backend IS-IS section | `_TOPOLOGY_LINKS` gets metric/type per link; profiles get role/site; host LAN prefixes counted in status (expect 7 LAN routes per router) | ~40 lines |
| backend path engine | Replace hop-count BFS/`ADJACENCY_MAP` with metric-weighted Dijkstra over the same link list (or reuse the live next-hop walk); keep `find_candidate_paths` output shape | ~60 lines |
| backend traffic worker | Accept host endpoints (`hq-users-a`, `dc-srv-b`…, keeping Rn for compatibility, mapped to the host behind Rn). Run `iperf3 -s` on the destination host and `iperf3 -c <host lab IP>` on the source host, so traffic crosses the lab links | ~80 lines |
| backend telemetry sampler | Read `/proc/net/dev` counters of the actual lab interfaces on the flow's path (e.g. R2 eth4 for L8), not the sum of all R1 interfaces including eth0 | ~40 lines |
| ML impact | Model inputs stay the same (rate, utilization, latency, loss…), so no retraining is needed for names. If WAN links get 100/50 Mb/s capacity, utilization values move higher; that is in range for the congestion classes, but worth one sanity run of the evaluation scripts | 0 code; a test run |
| frontend `data/topologyData.js` | New labels/roles/positions; loopbacks from 10.255.0.n to 10.0.0.n (already stale today) | ~60 lines edited |
| frontend IS-IS Routing page | Replace the static 6-node mock (N1–N6) with live data: `/isis/topology` (graph + link state), `/isis/status` (convergence, adjacencies), `/isis/neighbors`, `/isis/routes?router=`, `/isis/ping` (SPF path) | ~250–300 lines (rewrite of a 203-line page) |
| traffic-generator | Source/destination pickers list hosts grouped by site, with the path preview from the backend | ~60–100 lines |
| Sidebar/labels | Role badges | ~10 lines |

Total: about 350 backend lines and 400 frontend lines, plus the topology and 10 router configs (generator script update, ~60 lines).

## 8. Resource impact

- Today: 10 FRR routers at about 13.5 MiB each, about 135 MiB in total; the system uses 1.5 GiB of 7.6 GiB.
- Adding 7 alpine hosts: about 1–3 MiB each when idle (≈ 15–20 MiB), plus a few MiB per active iperf3. The `alpine:3.20` image is about 8 MB on disk.
- Net impact: **under 50 MiB of RAM**, negligible CPU when idle. iperf3 at full rate uses about one CPU core per stream; shaping WAN links lowers that.

## 9. Diagram

```
                                 ( Internet )
                            [inet-host 198.51.100.10]
                                       |
                              +--------+--------+
                              | R1 INTERNET-EDGE|
                              +--------+--------+
                                       | L1 (10)
                              +--------+--------+
        +---------------------+   R2  CORE-1    +----------------------+
        | L2 (10)             +--------+--------+                      | L8 (10)
        |                              | L5 (10)                       |
 +------+-------+   L13 (10)   +-------+------+               +--------+-------+
 | R3 HQ-DIST-A +--------------+ R4 HQ-DIST-B |               |  R8 WAN-AGG    |
 +--+--------+--+              +--+--------+--+               +---+--------+---+
    |   [hq-users-a]              |   [hq-users-b]       L9 (100) |        | L11 (100)
    |   10.10.1.0/24              |   10.10.2.0/24         MPLS   |        |  MPLS
    | L3 (20) DCI                 | L6 (20) DCI                   |        |
 +--+-----------+   L14 (10)   +--+-----------+     +-------------+-+ L15 +-+-------------+
 | R6 DC-EDGE-A +--------------+ R5 DC-EDGE-B |     | R9 BRANCH-A   +-----+ R10 BRANCH-B  |
 +--+--------+--+              +--+--------+--+     +--+---------+--+(250)+--+---------+--+
    |   [dc-srv-a]                |   [dc-srv-b]       |  [br-a-users]       |  [br-b-users]
    |   10.20.1.0/24              |   10.20.2.0/24     |  10.10.11.0/24      |  10.10.12.0/24
    | L4 (10)                     | L7 (10)            | L10 (150)           | L12 (150)
    |                     +-------+-------+            |   Internet-VPN      |   Internet-VPN
    +---------------------+   R7  CORE-2  +------------+---------------------+
                          +---------------+
```

## 10. Rollout steps (when approved)

1. Update `gen_configs.py`: per-link metrics/descriptions, LAN interfaces, R1 default/static, labels/groups, host nodes. Regenerate `configs/` and `topology.clab.yml` (back up both first).
2. Owner runs `sudo containerlab deploy -t topology.clab.yml --reconfigure` (about 2 min; pulls `alpine:3.20` once).
3. Verify: 30 adjacencies, 10 loopbacks + 7 LANs + default on every router, host-to-host pings, paths per §3.
4. Backend changes (§7), restart the backend; verify `/isis/*` and a host-to-host traffic job, with the counters moving on the expected lab interfaces.
5. Frontend changes (IS-IS page live, traffic-generator host pickers, labels).
