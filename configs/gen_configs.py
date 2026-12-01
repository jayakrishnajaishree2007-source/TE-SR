#!/usr/bin/env python3
"""Generate FRR configs + containerlab topology for the TE-SR enterprise lab.
Design: docs/enterprise-design.md   Addressing: configs/ADDRESSING.md (generated)
Usage: python3 configs/gen_configs.py /home/jayakrishna/sr-project [--wan-shaping]
"""
import os, sys, yaml

root = sys.argv[1]
WAN_SHAPING = "--wan-shaping" in sys.argv   # optional tc shaping of WAN links (off by default)
N = 10

ROLES = {  # router: (role key, label, site, group, graph posX, posY)
    "R1":  ("internet-edge", "Internet Edge",          "hq-dmz",      "internet-edge",   500,  40),
    "R2":  ("core-1",        "Core-1 (HQ core)",       "hq",          "core",            500, 160),
    "R3":  ("hq-dist-a",     "HQ Distribution A",      "hq",          "hq-distribution", 300, 280),
    "R4":  ("hq-dist-b",     "HQ Distribution B",      "hq",          "hq-distribution", 500, 280),
    "R5":  ("dc-edge-b",     "DC Edge B (server pod B)", "datacenter", "dc-edge",         500, 420),
    "R6":  ("dc-edge-a",     "DC Edge A (server pod A)", "datacenter", "dc-edge",         300, 420),
    "R7":  ("core-2",        "Core-2 (DC core)",       "datacenter",  "core",            500, 540),
    "R8":  ("wan-agg",       "WAN Aggregation",        "hq",          "wan",             760, 280),
    "R9":  ("branch-a",      "Branch-A WAN Router",    "branch-a",    "wan",             680, 420),
    "R10": ("branch-b",      "Branch-B WAN Router",    "branch-b",    "wan",             860, 420),
}

# (a, a_intf, b, b_intf, metric, link type, meaning, capacity Mb/s)
GROUPS = [
    ("Internet edge / core", [
        ("R1", "eth1", "R2", "eth1", 10, "edge-uplink", "Internet edge to Core-1", 1000)]),
    ("HQ distribution uplinks + campus cross-link", [
        ("R2", "eth2", "R3", "eth1", 10, "distribution-uplink", "Core-1 to HQ dist A", 1000),
        ("R2", "eth3", "R4", "eth1", 10, "distribution-uplink", "Core-1 to HQ dist B", 1000)]),
    ("Data center interconnect (HQ <-> DC) and DC uplinks", [
        ("R3", "eth2", "R6", "eth1", 20, "dci", "HQ dist A to DC edge A (DCI)", 1000),
        ("R6", "eth2", "R7", "eth1", 10, "dc-uplink", "DC edge A to Core-2", 1000),
        ("R4", "eth2", "R5", "eth1", 20, "dci", "HQ dist B to DC edge B (DCI)", 1000),
        ("R5", "eth2", "R7", "eth2", 10, "dc-uplink", "DC edge B to Core-2", 1000)]),
    ("WAN: aggregation, MPLS circuits, internet-VPN backups", [
        ("R2", "eth4", "R8", "eth1", 10, "core-wan", "Core-1 to WAN aggregation", 1000),
        ("R8", "eth2", "R9", "eth1", 100, "wan-mpls", "MPLS WAN circuit to Branch-A", 100),
        ("R9", "eth2", "R7", "eth3", 150, "wan-vpn", "Internet-VPN backup Branch-A to DC", 50),
        ("R8", "eth3", "R10", "eth1", 100, "wan-mpls", "MPLS WAN circuit to Branch-B", 100),
        ("R10", "eth2", "R7", "eth4", 150, "wan-vpn", "Internet-VPN backup Branch-B to DC", 50)]),
    ("Redundancy cross links", [
        ("R3", "eth3", "R4", "eth3", 10, "campus-cross", "HQ dist A to B cross-link", 1000),
        ("R5", "eth3", "R6", "eth3", 10, "dc-cross", "DC edge A to B cross-link", 1000),
        ("R9", "eth3", "R10", "eth3", 250, "branch-metro", "Branch-A to Branch-B metro backup", 50)]),
]
# Link numbering L1..L15 is the ORIGINAL topology order (kept stable for backend/ML).
ORDER = [("R1","R2"),("R2","R3"),("R3","R6"),("R6","R7"),("R2","R4"),("R4","R5"),("R5","R7"),
         ("R2","R8"),("R8","R9"),("R9","R7"),("R8","R10"),("R10","R7"),("R3","R4"),("R5","R6"),("R9","R10")]
links = {}
for _, g in GROUPS:
    for l in g:
        links[(l[0], l[2])] = l
assert len(links) == 15
LINKNO = {pair: k for k, pair in enumerate(ORDER, start=1)}
assert set(LINKNO) == set(links)

MGMT = {"R1": "172.20.20.10", "R2": "172.20.20.5", "R3": "172.20.20.3", "R4": "172.20.20.9",
        "R5": "172.20.20.6", "R6": "172.20.20.7", "R7": "172.20.20.2", "R8": "172.20.20.4",
        "R9": "172.20.20.8", "R10": "172.20.20.11"}

# Hosts: name, router, router intf, subnet base, label, role, site, mgmt, posX, posY
HOSTS = [
    ("inet-host",  "R1",  "eth2", "198.51.100", "Internet host",         "internet",  "internet", "172.20.20.21", 500, -60),
    ("hq-users-a", "R3",  "eth4", "10.10.1",    "HQ users floor A",      "hq-users",  "hq",       "172.20.20.22", 160, 340),
    ("hq-users-b", "R4",  "eth4", "10.10.2",    "HQ users floor B",      "hq-users",  "hq",       "172.20.20.23", 640, 340),
    ("dc-srv-a",   "R6",  "eth4", "10.20.1",    "DC servers pod A (app)", "dc-servers", "datacenter", "172.20.20.24", 160, 480),
    ("dc-srv-b",   "R5",  "eth4", "10.20.2",    "DC servers pod B (db)",  "dc-servers", "datacenter", "172.20.20.25", 640, 480),
    ("br-a-users", "R9",  "eth4", "10.10.11",   "Branch-A users",        "branch-users", "branch-a", "172.20.20.26", 680, 560),
    ("br-b-users", "R10", "eth4", "10.10.12",   "Branch-B users",        "branch-users", "branch-b", "172.20.20.27", 860, 560),
]
INTERNET_PREFIX = "203.0.113.0/24"   # "the internet", behind inet-host
INTERNET_HOST_ADDR = "203.0.113.10"
HOST_LAB_ROUTES = ["10.0.0.0/8", "198.51.100.0/24", INTERNET_PREFIX]

ifaces = {f"R{n}": [] for n in range(1, N + 1)}
for (a, b), (_, ai, _, bi, metric, ltype, meaning, cap) in links.items():
    k = LINKNO[(a, b)]
    ifaces[a].append(dict(intf=ai, ip=f"10.1.{k}.0/31", peer=b, pintf=bi, k=k, metric=metric, ltype=ltype, meaning=meaning, cap=cap))
    ifaces[b].append(dict(intf=bi, ip=f"10.1.{k}.1/31", peer=a, pintf=ai, k=k, metric=metric, ltype=ltype, meaning=meaning, cap=cap))
lan_of = {h[1]: h for h in HOSTS}

DAEMONS = """# Managed by configs/gen_configs.py (TE-SR enterprise lab). zebra and staticd are always started.
zebra=yes
staticd=yes
isisd=yes
bfdd=no
bgpd=no
ospfd=no
ospf6d=no
ripd=no
ripngd=no
pimd=no
pim6d=no
ldpd=no
nhrpd=no
eigrpd=no
babeld=no
sharpd=no
pbrd=no
fabricd=no
vrrpd=no
pathd=no
vtysh_enable=yes
zebra_options="  -A 127.0.0.1 -s 90000000"
isisd_options="  -A 127.0.0.1"
staticd_options="-A 127.0.0.1"
bfdd_options="   -A 127.0.0.1"
"""

def isis_block(r, n):
    out = ["router isis CORE", " is-type level-2-only", f" net 49.0001.0000.0000.{n:04d}.00",
           " metric-style wide", " log-adjacency-changes"]
    if r == "R1":
        out += [" default-information originate ipv4 level-2 always",
                " redistribute ipv4 static level-2"]
    out += [" ! SR disabled: WSL2 kernel has no CONFIG_MPLS_ROUTING, labeled routes get rejected.",
            " ! Re-enable on a kernel with MPLS (modprobe mpls_router mpls_iptunnel):",
            " ! segment-routing on", " ! segment-routing global-block 16000 23999",
            " ! segment-routing node-msd 8", f" ! segment-routing prefix 10.0.0.{n}/32 index {n}",
            "exit", "!"]
    return out

for n in range(1, N + 1):
    r = f"R{n}"
    role, label, site = ROLES[r][0], ROLES[r][1], ROLES[r][2]
    d = os.path.join(root, "configs", r)
    os.makedirs(d, exist_ok=True)
    lines = [f"! {r} - {label} (site: {site}, role: {role})",
             "frr version 8.4_git", "frr defaults traditional", f"hostname {r}",
             "log stdout informational", "no ipv6 forwarding", "!"]
    # router isis FIRST: "metric-style wide" must be active before interface metrics > 63 are applied,
    # otherwise FRR's YANG validation rejects them when vtysh -b loads the file at boot.
    lines += isis_block(r, n)
    for i in sorted(ifaces[r], key=lambda x: int(x["intf"][3:])):
        lines += [f"interface {i['intf']}",
                  f" description L{i['k']} {i['ltype']}: {i['meaning']} (to {i['peer']}:{i['pintf']}, {i['cap']}M)",
                  f" ip address {i['ip']}", " ip router isis CORE", " isis circuit-type level-2-only",
                  " isis network point-to-point", f" isis metric {i['metric']}", "exit", "!"]
    if r in lan_of:
        h = lan_of[r]
        lines += [f"interface {h[2]}", f" description LAN {h[4]} ({h[0]}, {h[3]}.0/24)",
                  f" ip address {h[3]}.1/24", " ip router isis CORE", " isis passive", "exit", "!"]
    lines += ["interface lo", f" description Loopback {r} {label}", f" ip address 10.0.0.{n}/32",
              " ip router isis CORE", " isis passive", "exit", "!"]
    if r == "R1":
        lines += [f"ip route {INTERNET_PREFIX} 198.51.100.10", "!"]
    lines += ["line vty", "!", "end", ""]
    open(os.path.join(d, "frr.conf"), "w").write("\n".join(lines))
    open(os.path.join(d, "daemons"), "w").write(DAEMONS)
    open(os.path.join(d, "vtysh.conf"), "w").write("service integrated-vtysh-config\n")

# ---------------- ADDRESSING.md ----------------
md = ["# TE-SR enterprise lab addressing plan", "",
      "Generated by `configs/gen_configs.py`. Design rationale: `docs/enterprise-design.md`.", "",
      "## Routers", "",
      "| Router | Role | Site | Loopback | IS-IS NET | mgmt-ipv4 | LAN |",
      "|---|---|---|---|---|---|---|"]
for n in range(1, N + 1):
    r = f"R{n}"
    lan = f"{lan_of[r][3]}.1/24 ({lan_of[r][0]})" if r in lan_of else "-"
    md.append(f"| {r} | {ROLES[r][1]} | {ROLES[r][2]} | 10.0.0.{n}/32 | 49.0001.0000.0000.{n:04d}.00 | {MGMT[r]} | {lan} |")
md += ["", "## Router links (/31 per link: first endpoint = .0, second = .1)", "",
       "| Link | Endpoint A | IP A | Endpoint B | IP B | Type | Meaning | IS-IS metric | Capacity |",
       "|---|---|---|---|---|---|---|---|---|"]
for (a, b) in ORDER:
    l = links[(a, b)]; k = LINKNO[(a, b)]
    md.append(f"| L{k} | {a}:{l[1]} | 10.1.{k}.0 | {b}:{l[3]} | 10.1.{k}.1 | {l[5]} | {l[6]} | {l[4]} | {l[7]}M |")
md += ["", "## Hosts", "",
       "| Host | Role | Site | Attached to | Subnet | Host IP (eth1) | Gateway | mgmt-ipv4 |",
       "|---|---|---|---|---|---|---|---|"]
for h in HOSTS:
    md.append(f"| {h[0]} | {h[4]} | {h[6]} | {h[1]}:{h[2]} | {h[3]}.0/24 | {h[3]}.10 | {h[3]}.1 | {h[7]} |")
md += ["", "## Notes", "",
       "- IS-IS: one flat level-2 domain, area CORE (49.0001), metric-style wide, links point-to-point, LANs and loopbacks passive.",
       f"- R1 originates a default route (`default-information originate ipv4 level-2 always`) and redistributes the static `{INTERNET_PREFIX}` via inet-host (\"the internet\", {INTERNET_HOST_ADDR} on inet-host's loopback).",
       "- Every router also keeps the Docker management default route (kernel, eth0), which wins over the IS-IS default; hosts only route lab prefixes (10.0.0.0/8, 198.51.100.0/24, 203.0.113.0/24) over the lab, so lab traffic never uses the management network.",
       "- Segment routing is configured but commented out: the WSL2 kernel has no CONFIG_MPLS_ROUTING.",
       "- WAN shaping (tc) is optional: regenerate with `--wan-shaping` to rate-limit WAN links to their capacity (100M MPLS, 50M VPN/metro). Off by default.",
       ""]
open(os.path.join(root, "configs", "ADDRESSING.md"), "w").write("\n".join(md))

# ---------------- topology.clab.yml ----------------
IPERF = 'sh -c "for n in 1 2 3 4 5 6; do apk add --no-cache iperf3 >/dev/null 2>&1 && exit 0; sleep 5; done; echo iperf3-install-failed"'
def shaping_cmds(r):
    if not WAN_SHAPING:
        return []
    out = []
    for i in ifaces[r]:
        if i["cap"] < 1000:
            out.append(f'sh -c "tc qdisc replace dev {i["intf"]} root tbf rate {i["cap"]}mbit burst 256kb latency 50ms || true"')
    return out

out = ["# TE-SR enterprise lab - 10 FRR routers (IS-IS L2) + 7 alpine hosts.",
       "# Generated by configs/gen_configs.py - design: docs/enterprise-design.md, addressing: configs/ADDRESSING.md",
       "name: sr-project", "",
       "mgmt:", "  network: clab", "  ipv4-subnet: 172.20.20.0/24", "",
       "topology:", "  nodes:", ""]
for n in range(1, N + 1):
    r = f"R{n}"
    role, label, site, group, px, py = ROLES[r]
    out += [f"    {r}:", "      kind: linux", "      image: frrouting/frr:latest",
            f"      group: {group}", f"      mgmt-ipv4: {MGMT[r]}",
            "      labels:", f"        role: {role}", f'        role-label: "{label}"', f"        site: {site}",
            "        graph-icon: router", f'        graph-group: "{group}"',
            f'        graph-posX: "{px}"', f'        graph-posY: "{py}"',
            "      binds:",
            f"        - configs/{r}/daemons:/etc/frr/daemons",
            f"        - configs/{r}/frr.conf:/etc/frr/frr.conf",
            f"        - configs/{r}/vtysh.conf:/etc/frr/vtysh.conf",
            "      exec:", f"        - {IPERF}"] + [f"        - {c}" for c in shaping_cmds(r)] + [""]
for h in HOSTS:
    name, r, rintf, base, label, role, site, mgmt, px, py = h
    gw = f"{base}.1"
    execs = [IPERF, f"ip addr add {base}.10/24 dev eth1", "ip link set eth1 up"]
    if name == "inet-host":
        execs += [f"ip addr add {INTERNET_HOST_ADDR}/24 dev lo", f"ip route add 10.0.0.0/8 via {gw}"]
    else:
        execs += [f"ip route add {p} via {gw}" for p in HOST_LAB_ROUTES]
    out += [f"    {name}:", "      kind: linux", "      image: alpine:3.20", "      group: hosts",
            f"      mgmt-ipv4: {mgmt}",
            "      labels:", f"        role: {role}", f'        role-label: "{label}"', f"        site: {site}",
            f"        attached-to: {r}", "        graph-icon: host", '        graph-group: "hosts"',
            f'        graph-posX: "{px}"', f'        graph-posY: "{py}"',
            "      exec:"] + [f"        - {c}" for c in execs] + [""]
out += ["  links:", ""]
for title, g in GROUPS:
    out.append(f"    # {title}")
    for l in g:
        out.append(f'    - endpoints: ["{l[0]}:{l[1]}", "{l[2]}:{l[3]}"]   # L{LINKNO[(l[0], l[2])]} metric {l[4]} {l[5]}')
    out.append("")
out.append("    # Host LANs")
for h in HOSTS:
    out.append(f'    - endpoints: ["{h[1]}:{h[2]}", "{h[0]}:eth1"]   # {h[3]}.0/24')
out.append("")
text = "\n".join(out)
yaml.safe_load(text)
open(os.path.join(root, "topology.clab.yml"), "w").write(text)
print("generated OK", "(WAN shaping ON)" if WAN_SHAPING else "")
