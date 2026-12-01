# TE-SR lab as an ISP backbone: design and feasibility (draft)

Status: **design only**. Nothing here has been deployed. `topology.clab.yml`, `configs/`, `backend/` and `frontend/` are unchanged, and the running lab still runs the 10-router enterprise topology.
Date: 2026-12-01

## 1. Feasibility on this PC (measured, read-only)

| Check | Result | How it was checked |
|---|---|---|
| Kernel | `6.18.58.1-microsoft-standard-WSL2` (stock Microsoft WSL2 kernel) | `uname -r` |
| **MPLS forwarding** | **No.** `CONFIG_MPLS=y`, but `CONFIG_MPLS_ROUTING` and `CONFIG_MPLS_IPTUNNEL` are not set and there is no `mpls_router.ko`, only `mpls_gso.ko`. `/proc/sys/net/mpls` is missing, and `ip -f mpls route add` returns "Not supported". | `/proc/config.gz`, `/lib/modules`, a throwaway privileged container |
| **SRv6** | **No.** `CONFIG_LWTUNNEL` and `CONFIG_IPV6_SEG6_LWTUNNEL` are not set. Both `encap seg6local action End` and `encap seg6 mode encap` fail with "CONFIG_LWTUNNEL is not enabled in this kernel". | the same throwaway container (nothing left behind) |
| **VRF** | **Yes.** `CONFIG_NET_VRF=m`. `ip link add vt type vrf table 100` works, and the module loads on demand. | the same throwaway container |
| Policy routing | Yes (`IP_MULTIPLE_TABLES`, `IPV6_MULTIPLE_TABLES`). This is what the lab uses today. | config |
| Linux bridge (for the IXP) | Yes (`CONFIG_BRIDGE=m`), and containerlab `kind: bridge` / `kind: linux` works | config |
| FRR image in use | `frrouting/frr:latest` = **FRR 8.4** (`zebra version 8.4_git`), 230 MB on disk. It ships isisd, bgpd, pathd, ldpd and pbrd. | `docker images`, `zebra -v` |
| Newer FRR | `quay.io/frrouting/frr:10.5.1`, `10.4.1` and `10.3.1` are all available for amd64. Their compressed layers are 91 MB or more each (about 250–300 MB unpacked, estimated). Not pulled. | `docker manifest inspect` |
| Host | i5-1235U, 12 threads. The WSL VM has 7.6 GiB (no `.wslconfig`, so this is the default half of the 15.7 GB host). Windows had only 2.2 GB free at the time of the check. Disk has 949 GB free. | `free`, `nproc`, CIM |
| Current use | WSL uses 1.9 GiB, with 5.8 GiB available. FRR routers use 12.6–15.8 MiB each (about 13.5 MiB on average) and hosts use under 1.5 MiB. | `docker stats` |

**Conclusion:** without a custom kernel this lab can do IS-IS, BGP (iBGP with RRs, eBGP), VRFs and the IXP bridge. It **cannot forward MPLS or SRv6 packets**. SR-MPLS labels can be computed and advertised (IS-IS SR works in FRR's control plane), but they are not installed in the kernel. That is the same "SR labels computed, MPLS dataplane unavailable" state the lab is in today.

### FRR features by version (relevant to this design)

| Feature | FRR 8.4 (current) | FRR 10.x |
|---|---|---|
| IS-IS L2 with SR-MPLS (prefix and adjacency SIDs) | yes | yes, more fixes |
| TI-LFA (IS-IS) | yes | yes |
| SR-TE policies (pathd: explicit segment lists, BGP color steering) | yes, early | yes, more mature |
| BGP with route reflectors, communities, large communities | yes | yes |
| BGP L3VPN over MPLS (VRF, RD/RT) | yes (needs the MPLS dataplane) | yes |
| IS-IS SRv6 locators / End SIDs | no | yes (since about 9.x) |
| BGP SRv6 L3VPN (End.DT4/DT6) | partial | yes |

Version notes are approximate. Check them against the release notes of whichever image is chosen. **Recommendation:** move to `quay.io/frrouting/frr:10.5.1` as part of the rebuild either way.

### RAM / CPU estimate for the ISP lab

| Item | Count | Per node (estimate) | Total |
|---|---|---|---|
| ISP routers (P, PE, AGG, BR, RR) running zebra, isisd, bgpd, staticd and pathd | 22 | 25–35 MiB (13.5 measured without bgpd, plus bgpd with small tables) | 0.55–0.77 GiB |
| External AS routers (2 transit, 1 customer, 1 peer) | 4 | 20–25 MiB | 0.1 GiB |
| IXP bridge node | 1 | about 1 MiB | – |
| Hosts (alpine + iperf3) | 10 | 1–2 MiB idle, 5–10 MiB while running iperf3 | 0.1 GiB |
| **Total lab** | 37 nodes | | **about 0.8–1.0 GiB** |

This fits in the 5.8 GiB available in WSL. CPU is fine: IS-IS and BGP on 26 routers is idle work, and iperf3 traffic is the main load. The real limit is **Windows free RAM**: about 2.2 GB was free on the host when checked. That is a concern for option C (a VM), but not for the WSL options.

### Getting an MPLS / SRv6 dataplane: options, ranked

**A. Custom WSL2 kernel (recommended).** One kernel build gives both MPLS and SRv6.
- Source: `microsoft/WSL2-Linux-Kernel`, the tag matching `6.18.58.1` (or the latest 6.18 tag). Start from its `Microsoft/config-wsl` and enable these as built-in (`=y`), so no module VHD is needed:
  `CONFIG_MPLS_ROUTING`, `CONFIG_MPLS_IPTUNNEL`, `CONFIG_LWTUNNEL`, `CONFIG_LWTUNNEL_BPF` (optional), `CONFIG_IPV6_SEG6_LWTUNNEL`, `CONFIG_IPV6_SEG6_HMAC`, `CONFIG_NET_VRF`.
- Build inside WSL: `sudo apt install build-essential flex bison dwarves libssl-dev libelf-dev bc python3 cpio`, then `make KCONFIG_CONFIG=Microsoft/config-wsl olddefconfig && make -j12`. Expect about 20–40 minutes on this CPU. `sudo` needs the owner's password, because passwordless sudo is not set.
- Owner's Windows-side step: copy `arch/x86/boot/bzImage` to e.g. `C:\Users\jayak\wsl-kernel\bzImage`, create `C:\Users\jayak\.wslconfig` with
  ```
  [wsl2]
  kernel=C:\\Users\\jayak\\wsl-kernel\\bzImage
  ```
  then run `wsl --shutdown` and reopen WSL. To roll back, delete the `kernel=` line and shut down again.
- Risks: Docker Desktop's `docker-desktop` distro runs on the same WSL VM, so it gets the new kernel too (this normally works). Every WSL update needs a rebuild if the kernel should track Microsoft's version. Inside each router, set `sysctl net.mpls.platform_labels=1048575` and `net.mpls.conf.ethX.input=1`.
- Result: real SR-MPLS forwarding (FRR installs labels), TI-LFA, SR-TE policies via pathd, L3VPN over MPLS, and SRv6 as well if wanted later.

**B. Linux VM (Hyper-V or VirtualBox, Ubuntu 24.04).** The stock Ubuntu kernel has `mpls_router`, `mpls_iptunnel` and SRv6.
- No kernel build is needed, but the lab, backend and frontend move to (or are reached through) a VM. The VM needs 4+ GB, which competes with WSL on a host that had about 2.2 GB free. It also needs Hyper-V or VirtualBox setup with admin rights.
- This option is best if the WSL kernel cannot be changed.

**C. SRv6 with newer FRR, without a kernel change: not possible here.** SRv6 needs `CONFIG_LWTUNNEL` and `CONFIG_IPV6_SEG6_LWTUNNEL`, which this kernel lacks. Newer FRR alone does not help. SRv6 only becomes available through A or B.

**Fallback (works today):** keep SR as a control plane (IS-IS SR advertises SIDs, and the path engine computes segment lists) and deploy with Linux policy routing per hop, as the lab does now. Everything in this design except BGP-free core, L3VPN and label imposition works in this mode.

## 2. Topology

### POPs and roles

Three POPs plus the external networks:

- **NOR (North POP):** P3, P4, AGG1–AGG3, PE3, BR1
- **CEN (Central POP, also the control plane):** P1, P2, AGG4, AGG5, PE1, PE2, RR1, RR2
- **SOU (South POP):** P5, P6, AGG6–AGG8, PE4, BR2
- **External:** TRANSIT-A (AS 64501) behind BR1, TRANSIT-B (AS 64502) behind BR2, CUST-A (AS 64511, dual-homed to PE1 and PE3), PEER-A (AS 64512, a content network at the IXP), and the IXP peering fabric (L2 bridge) joined by BR1, BR2 and PEER-A

| Node | Role | POP | Loopback | SR node SID (index) |
|---|---|---|---|---|
| P1, P2 | Core P (provider) routers | CEN | 10.255.0.1–.2 | 16001–16002 (1–2) |
| P3, P4 | Core P | NOR | 10.255.0.3–.4 | 16003–16004 |
| P5, P6 | Core P | SOU | 10.255.0.5–.6 | 16005–16006 |
| PE1, PE2 | PE: business customers, L3VPN VRFs, CUST-A eBGP (PE1) | CEN | 10.255.0.11–.12 | 16011–16012 |
| PE3 | PE: CUST-A second homing, L3VPN | NOR | 10.255.0.13 | 16013 |
| PE4 | PE: L3VPN site 2 | SOU | 10.255.0.14 | 16014 |
| AGG1–AGG3 | Metro aggregation (residential subscribers) | NOR | 10.255.0.21–.23 | 16021–16023 |
| AGG4, AGG5 | Metro aggregation | CEN | 10.255.0.24–.25 | 16024–16025 |
| AGG6–AGG8 | Metro aggregation | SOU | 10.255.0.26–.28 | 16026–16028 |
| BR1 | Internet border: TRANSIT-A plus the IXP port | NOR | 10.255.0.31 | 16031 |
| BR2 | Internet border: TRANSIT-B plus the IXP port | SOU | 10.255.0.32 | 16032 |
| RR1, RR2 | BGP route reflectors. Control plane only: IS-IS **overload bit** set, no transit traffic, no SR policies. | CEN | 10.255.0.41–.42 | none |
| TRANSIT-A | Upstream transit AS 64501 | ext | 172.31.255.1 | – |
| TRANSIT-B | Upstream transit AS 64502 | ext | 172.31.255.2 | – |
| CUST-A | Business customer AS 64511 (BGP, dual-homed) | ext | 172.31.255.11 | – |
| PEER-A | Settlement-free peer / content AS 64512 at the IXP | ext | 172.31.255.12 | – |
| IXP | Shared L2 peering LAN (containerlab `kind: bridge`, or a Linux node with `br0`) | ext | – | – |

### Diagram

```
   TRANSIT-A AS64501                 PEER-A AS64512 (cdn-a)              TRANSIT-B AS64502
        |  eBGP                             |                                  |  eBGP
      [BR1] ------------------------ [ IXP L2 fabric ] ---------------------- [BR2]
       |  |                          198.18.100.0/24                          |  |
 NOR  [P3]=====[P4]                                                    [P5]=====[P6]  SOU
       |  \   /  |  .............. long-haul 40G, metric 20 ............. |  \   /  |
       |   AGG1-3                  P3-P5 and P4-P6                        |   AGG6-8
       |   PE3 --- CUST-A AS64511                                         |   PE4 --- ent-2
       |   (subs: sub-n1, sub-n2)          |                              |   (subs: sub-s1, sub-s2)
       |                                   |                              |
       +-- P3-P1, P4-P2 (100G, m10) --+    |    +-- P5-P1, P6-P2 (100G, m10) --+
                                      |    |    |
                                   [P1]=========[P2]   CEN
                                    |   \     /   |
                                    |  AGG4, AGG5  (sub-c1)
                                    |  PE1 --- CUST-A (2nd homing), ent-1
                                    |  PE2
                                  [RR1]         [RR2]   iBGP only, IS-IS overload bit

  ===  intra-POP P-P 100G, metric 5
  AGGs, PEs and BRs are each dual-homed to both P routers of their POP (drawn as "\ /")
```

Core P mesh: three POP pairs (P1=P2, P3=P4, P5=P6), each pair joined to the Central pair (P1–P3, P2–P4, P1–P5, P2–P6), plus a direct North–South long-haul pair (P3–P5, P4–P6). Every POP pair has at least two node-disjoint paths to every other POP. TE therefore has real choices, for example avoiding the long-haul links or avoiding a hot P router.

### Links

Capacities are the "real" values. In the lab they are shaped with `tc` at **1/100 scale** (100G → 1000 Mb/s, 40G → 400, 10G → 100, 1G → 10), so iperf3 can actually congest links and the ML features see real utilization. IS-IS wide metrics.

| # | Link | Type | Capacity (lab) | IS-IS metric |
|---|---|---|---|---|
| C1–C3 | P1–P2, P3–P4, P5–P6 | intra-POP core | 100G (1000M) | 5 |
| C4–C7 | P1–P3, P2–P4, P1–P5, P2–P6 | inter-POP core (via Central) | 100G (1000M) | 10 |
| C8–C9 | P3–P5, P4–P6 | long-haul North–South | 40G (400M) | 20 |
| A1–A16 | AGGn to both P routers of its POP (AGG1–3: P3/P4, AGG4–5: P1/P2, AGG6–8: P5/P6) | metro aggregation uplink | 10G (100M) | 10 |
| E1–E8 | PE1, PE2: P1/P2; PE3: P3/P4; PE4: P5/P6 | PE uplink | 40G (400M) | 10 |
| B1–B4 | BR1: P3/P4; BR2: P5/P6 | border uplink | 100G (1000M) | 5 |
| R1–R2 | RR1–P1, RR2–P2 | control plane only | 1G (10M) | 10, plus overload bit on the RR |
| X1, X2 | BR1–TRANSIT-A, BR2–TRANSIT-B | eBGP transit | 10G (100M) | passive (not in IS-IS) |
| X3, X4 | PE1–CUST-A, PE3–CUST-A | eBGP customer | 1G (10M) | passive |
| X5–X7 | BR1, BR2, PEER-A to the IXP bridge | IXP ports | 10G (100M) | passive |

That gives 39 internal links, 4 eBGP point-to-point links and 3 IXP ports, plus host access links.

## 3. Addressing plan

| Block | Use |
|---|---|
| 10.255.0.0/24 | ISP loopbacks (/32). Last octet = SR node SID index. |
| 10.0.0.0/24 | Core P–P links (/31) |
| 10.0.1.0/24 | AGG uplinks (/31) |
| 10.0.2.0/24 | PE, BR and RR uplinks (/31) |
| 172.31.0.0/24 | eBGP point-to-point links to TRANSIT and CUST (/31) |
| 172.31.255.0/24 | External AS router loopbacks |
| 198.18.100.0/24 | IXP peering LAN (BR1 .1, BR2 .2, PEER-A .12, and an optional route server .254) |
| 10.100.0.0/16 | ISP subscriber pools (one /24 per subscriber LAN), announced upstream as an aggregate (lab-only private space) |
| 10.200.0.0/16 | L3VPN customer "ENT" sites (VRF `ENT`, RD/RT 65000:100). Needs the MPLS dataplane. |
| 172.16.10.0/24 | CUST-A's own prefix (announced to the ISP by eBGP) |
| 198.51.100.0/24 | "Internet" behind TRANSIT-A |
| 192.0.2.0/24 | "Internet" behind TRANSIT-B |
| 203.0.113.0/24 | PEER-A content (CDN) prefix |
| 172.20.20.0/24 | containerlab management (unchanged) |

### Hosts (access layer)

| Host | Behind | Subnet / IP | Role |
|---|---|---|---|
| sub-n1 | AGG1 | 10.100.1.0/24, .10 | Residential subscribers, North |
| sub-n2 | AGG3 | 10.100.3.0/24, .10 | Residential subscribers, North |
| sub-c1 | AGG4 | 10.100.4.0/24, .10 | Residential subscribers, Central |
| sub-s1 | AGG6 | 10.100.6.0/24, .10 | Residential subscribers, South |
| sub-s2 | AGG8 | 10.100.8.0/24, .10 | Residential subscribers, South |
| ent-1 | PE1 (VRF ENT) | 10.200.1.0/24, .10 | Business VPN site 1 |
| ent-2 | PE4 (VRF ENT) | 10.200.2.0/24, .10 | Business VPN site 2 |
| cust-a-srv | CUST-A | 172.16.10.0/24, .10 | Customer AS server |
| inet-a | TRANSIT-A | 198.51.100.10 | Internet host via transit A |
| inet-b | TRANSIT-B | 192.0.2.10 | Internet host via transit B |
| cdn-a | PEER-A | 203.0.113.10 | Content reached over the IXP |

That is 11 hosts. AGG4/AGG5 can take more subscribers later.

## 4. Routing design

- **IS-IS L2 underlay** on all 22 ISP routers. Area 49.0001, wide metrics, point-to-point on every link, passive on loopbacks. External and host interfaces are not in IS-IS. RR1 and RR2 set the overload bit (`set-overload-bit`), so they are never used for transit.
- **iBGP:** a single AS 65000. RR1 and RR2 form one cluster (cluster-id 10.255.0.41). RR clients: PE1–PE4, BR1–BR2 and AGG1–AGG8 (14 clients, each peering with both RRs over loopbacks). Address families: ipv4 unicast, plus vpnv4 for PEs when MPLS is available. `next-hop-self` on BRs and PEs for eBGP-learned routes.
  - **With an MPLS dataplane:** the core is BGP-free. P1–P6 run only IS-IS and SR, and edge-to-edge traffic rides the SR label stack to the egress loopback.
  - **Without MPLS (fallback):** P routers must also learn external routes. Make P1–P6 RR clients too (20 clients), or carry only a default route plus subscriber aggregates in IS-IS.
- **eBGP:**
  - BR1 with TRANSIT-A and BR2 with TRANSIT-B: receive the full "internet" table (here only the lab prefixes plus a default route), and send only ISP aggregates and customer prefixes. Communities: 65000:100 = customer, 65000:200 = peer, 65000:300 = transit. Local-pref: customer 200 > peer 150 > transit 100.
  - BR1 and BR2 with PEER-A over the IXP LAN (bilateral sessions, with an optional route server at .254): exchange only own and customer routes.
  - PE1 and PE3 with CUST-A: CUST-A announces 172.16.10.0/24 and receives a default route or the full table. MED and AS-path prepend give primary and backup homing.
  - Subscriber pools: each AGG originates its subscriber /24 into iBGP (or redistributes connected routes with a route-map). BRs announce the aggregate 10.100.0.0/16 upstream.
- **SR-MPLS TE:**
  - SRGB 16000–23999 on every ISP router (same as today), SRLB 15000–15999. Node SIDs are 16000 + the loopback last octet, set as a prefix-SID index on the loopback.
  - Adjacency SIDs: dynamic from the SRLB (FRR allocates them per IS-IS adjacency). The backend reads them from `show isis segment-routing` / the LSDB so explicit segment lists can pin a specific link.
  - TI-LFA on all core and edge interfaces (link protection).
  - SR policies (pathd), with headends at AGG, PE and BR and endpoints at a PE, BR or AGG loopback:
    - color 100 = low latency (minimizes measured RTT)
    - color 200 = avoid long-haul (affinity "long-haul" on C8/C9)
    - color 300 = ML-chosen path (an explicit segment list from the backend, for example `16005, 16032`)
  - BGP routes get a color extended community, either by intent (from the backend) or by community-to-color mapping, so traffic to that destination steers onto the policy.
  - Without MPLS, the same segment list is expanded hop by hop and installed as policy routing (today's mechanism).

## 5. How the six-module workflow maps

| Module | Today (enterprise, 10 routers) | ISP version |
|---|---|---|
| 1. Intent translation | Endpoints are host and site names such as "branch-A users" or "DC pod A" | Endpoints are subscriber pools (`sub-n1`, "North subscribers"), customers (`CUST-A`), peers (`PEER-A`, "the IXP", "CDN"), transits (`TRANSIT-A`), and VPN sites (`ent-1`). New constraint words: "avoid long-haul", "exit via IXP / via transit B", "avoid P5", "low latency". |
| 2. Telemetry | Per-link counters, RTT and loss on 15 links | The same collector over 39 internal links (plus eBGP links as edge metadata). BGP session state is added. |
| 3. Dataset preparation | 20 features from the bottleneck link | Unchanged: per-link features, with capacity from the scaled `tc` value |
| 4. ML prediction | Scores each candidate path's bottleneck link | **Models still apply.** They work on per-link features (utilization, rates, drops, RTT and so on), not on node names. Retraining is optional, later, if the new capacity mix shifts the distributions. |
| 5. SR path computation | k-shortest paths with constraints, segment list from node SIDs | Same algorithm on a bigger graph, plus **egress choice** (BR1 vs BR2 vs IXP), affinities and RR exclusion (overload). The segment list is compressed to node SIDs, with adjacency SIDs where a specific link is needed. |
| 6. Deployment, assurance, re-evaluation | Policy routing per hop, traceroute check, assurance loop | With MPLS: one SR policy at the headend (pathd segment list plus BGP color), with verification by `traceroute --mpls` / label check. Without MPLS: policy routing per hop as today, with more entries per path. Assurance is unchanged, plus BGP session and egress checks. |

## 6. What changes (rough size)

| Area | Change | Rough size |
|---|---|---|
| `topology.clab.yml` | New file: 26 FRR routers, 11 hosts, IXP bridge, 46 links plus host links, `tc` shaping in `exec` | about 450 lines (generated) |
| `configs/` | 26 `frr.conf` + `daemons` files, generated from one YAML inventory by a small Python/Jinja script (IS-IS, SR, BGP, RR, communities, pathd) | generator about 300 lines; configs generated |
| `backend/intent_engine/topology.py` | Replace the ENTERPRISE_* tables (nodes, links, hosts, SIDs, POPs, roles, capacities) | about 300 lines, mostly data |
| `backend/main.py` | About 90 hard-coded `R1..R10` references (default flow, SIDs, link lists) must read from the topology module | about 400–600 lines touched |
| `backend/intent_engine/dataplane.py` | Add an SR-policy deploy mode (pathd via vtysh plus BGP color) alongside policy routing, with capability detection (`/proc/sys/net/mpls`) | about 250 lines new |
| lexicon / parser | ISP aliases (subscribers, transit, IXP, peer, customer, VPN site) and new constraints (egress, affinity) | about 150 lines |
| assurance | BGP session, egress and SR-policy checks | about 100 lines |
| frontend | New ISP map (POP swim lanes, as EnterpriseMap does today), topology data, labels | about 600 lines |
| ML | none required | – |

The total is roughly **2,000–3,000 lines**, much of it generated data. A reasonable plan is two to three working sessions: topology and configs first, then the backend, then the frontend.

## 7. Rollout (when approved)

1. Decide the dataplane: A (custom kernel, recommended), B (VM), or the policy-routing fallback.
2. Pull `quay.io/frrouting/frr:10.5.1` and test SR-MPLS on a 3-router sub-lab (with option A: check `show mpls table` and an `ip -f mpls route` entry).
3. Generate the configs and the clab file. Destroy the enterprise lab (back up the current `configs/` and `topology.clab.yml` as `*.bak-isp-<date>`) and deploy the ISP lab.
4. Backend: topology tables, main.py refactor, SR-policy deploy mode. Frontend: ISP map.
5. Re-run the demo intent against the new endpoints, for example "North subscribers to CDN via the IXP avoiding long-haul".

## 8. As built (branch isp-backbone)

- Topology definition: `backend/topologies/isp.py` (single source for the generator, backend and frontend). `TOPOLOGY=isp` selects it in the backend; `TOPOLOGY=enterprise` (default) keeps the original lab.
- Generator: `python3 configs/isp/gen_isp.py [--dataplane mpls|ip]` writes `configs/isp/<node>/` and `topology.isp.clab.yml` (FRR `quay.io/frrouting/frr:10.5.1`, IXP = alpine bridge node, tc shaping at 1/100 scale).
- Deviation from section 4: P1-P6 are RR clients too, so the policy-routing fallback works; with SR-MPLS the core still label-switches.
- Long-haul C8/C9 use IS-IS metric 15, so North-South traffic takes the long-haul by default and "avoid long-haul" is a real TE choice.
- Intent deployment with the MPLS kernel: the headend pushes the node-SID label stack for the intent's prefixes (ip rule + `encap mpls` route), an FRR pathd SR-TE policy (color 1000+, endpoint = egress loopback) is configured on the headend, and policy routing is used only outside the SR domain (eBGP/IXP hops). `net.mpls.ip_ttl_propagate=0` keeps the core out of traceroute; assurance follows the label stack through `ip -M route` on each router instead.
- Without the MPLS kernel the same intents deploy with per-hop policy routing (detected at runtime from `net.mpls.platform_labels`).
