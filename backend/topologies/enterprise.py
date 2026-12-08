"""Enterprise lab: 10 FRR routers (R1..R10, IS-IS L2) + 7 alpine hosts.

Single source of truth for the backend when TOPOLOGY=enterprise (the default).
Mirrors configs/gen_configs.py and topology.clab.yml - design: docs/enterprise-design.md.
Router names R1..R10 and links L1..L15 are unchanged (the ML models were trained on them).
"""

NAME = "enterprise"
TITLE = "Enterprise network (HQ, data center, WAN branches)"
CLAB_FILE = "topology.clab.yml"
CONTAINER_PREFIX = "clab-sr-project-"
ISIS_AREA = "49.0001"

ROUTER_ROLES = {
    "R1":  {"role": "internet-edge", "label": "Internet Edge",            "site": "hq-dmz",     "group": "internet-edge"},
    "R2":  {"role": "core-1",        "label": "Core-1 (HQ core)",         "site": "hq",         "group": "core"},
    "R3":  {"role": "hq-dist-a",     "label": "HQ Distribution A",        "site": "hq",         "group": "hq-distribution"},
    "R4":  {"role": "hq-dist-b",     "label": "HQ Distribution B",        "site": "hq",         "group": "hq-distribution"},
    "R5":  {"role": "dc-edge-b",     "label": "DC Edge B (server pod B)", "site": "datacenter", "group": "dc-edge"},
    "R6":  {"role": "dc-edge-a",     "label": "DC Edge A (server pod A)", "site": "datacenter", "group": "dc-edge"},
    "R7":  {"role": "core-2",        "label": "Core-2 (DC core)",         "site": "datacenter", "group": "core"},
    "R8":  {"role": "wan-agg",       "label": "WAN Aggregation",          "site": "hq",         "group": "wan"},
    "R9":  {"role": "branch-a",      "label": "Branch-A WAN Router",      "site": "branch-a",   "group": "wan"},
    "R10": {"role": "branch-b",      "label": "Branch-B WAN Router",      "site": "branch-b",   "group": "wan"},
}

ROUTER_IDS = [f"R{i}" for i in range(1, 11)]    # every node of the path graph
ISIS_ROUTERS = list(ROUTER_IDS)                  # nodes that run IS-IS (vtysh views)
BGP_ROUTERS = []                                 # nodes that run bgpd

LOOPBACKS = {r: f"10.0.0.{int(r[1:])}" for r in ROUTER_IDS}
ROUTER_SIDS = {r: 16000 + int(r[1:]) for r in ROUTER_IDS}
ROUTER_IPS = {  # containerlab management addresses
    "R1": "172.20.20.10", "R2": "172.20.20.5", "R3": "172.20.20.3", "R4": "172.20.20.9", "R5": "172.20.20.6",
    "R6": "172.20.20.7", "R7": "172.20.20.2", "R8": "172.20.20.4", "R9": "172.20.20.8", "R10": "172.20.20.11",
}
NODE_POS = {"R1": (80, 260), "R2": (230, 260), "R3": (230, 100), "R4": (420, 100), "R5": (600, 100),
            "R6": (420, 260), "R7": (860, 260), "R8": (380, 420), "R9": (600, 420), "R10": (740, 420)}

# L1..L15 in the original order; source = .0 end of 10.1.k.0/31
_L = [
    ("L1",  "R1",  "eth1", "R2",  "eth1", 10,  "edge-uplink",         "Internet edge to Core-1",            1000),
    ("L2",  "R2",  "eth2", "R3",  "eth1", 10,  "distribution-uplink", "Core-1 to HQ dist A",                1000),
    ("L3",  "R3",  "eth2", "R6",  "eth1", 20,  "dci",                 "HQ dist A to DC edge A (DCI)",       1000),
    ("L4",  "R6",  "eth2", "R7",  "eth1", 10,  "dc-uplink",           "DC edge A to Core-2",                1000),
    ("L5",  "R2",  "eth3", "R4",  "eth1", 10,  "distribution-uplink", "Core-1 to HQ dist B",                1000),
    ("L6",  "R4",  "eth2", "R5",  "eth1", 20,  "dci",                 "HQ dist B to DC edge B (DCI)",       1000),
    ("L7",  "R5",  "eth2", "R7",  "eth2", 10,  "dc-uplink",           "DC edge B to Core-2",                1000),
    ("L8",  "R2",  "eth4", "R8",  "eth1", 10,  "core-wan",            "Core-1 to WAN aggregation",          1000),
    ("L9",  "R8",  "eth2", "R9",  "eth1", 100, "wan-mpls",            "MPLS WAN circuit to Branch-A",       100),
    ("L10", "R9",  "eth2", "R7",  "eth3", 150, "wan-vpn",             "Internet-VPN backup Branch-A to DC", 50),
    ("L11", "R8",  "eth3", "R10", "eth1", 100, "wan-mpls",            "MPLS WAN circuit to Branch-B",       100),
    ("L12", "R10", "eth2", "R7",  "eth4", 150, "wan-vpn",             "Internet-VPN backup Branch-B to DC", 50),
    ("L13", "R3",  "eth3", "R4",  "eth3", 10,  "campus-cross",        "HQ dist A to B cross-link",          1000),
    ("L14", "R5",  "eth3", "R6",  "eth3", 10,  "dc-cross",            "DC edge A to B cross-link",          1000),
    ("L15", "R9",  "eth3", "R10", "eth3", 250, "branch-metro",        "Branch-A to Branch-B metro backup",  50),
]
LINKS = [
    {"id": i, "source": s, "src_intf": si, "target": t, "tgt_intf": ti, "metric": m, "type": ty, "meaning": me,
     "capacity_mbps": c, "subnet": f"10.1.{k}.0/31", "src_ip": f"10.1.{k}.0", "tgt_ip": f"10.1.{k}.1", "isis": True}
    for k, (i, s, si, t, ti, m, ty, me, c) in enumerate(_L, start=1)
]

HOSTS = [
    {"id": "inet-host",  "label": "Internet host",          "role": "internet",     "site": "internet",   "router": "R1",  "router_intf": "eth2", "subnet": "198.51.100.0/24", "ip": "198.51.100.10", "gateway": "198.51.100.1", "mgmt_ip": "172.20.20.21"},
    {"id": "hq-users-a", "label": "HQ users floor A",       "role": "hq-users",     "site": "hq",         "router": "R3",  "router_intf": "eth4", "subnet": "10.10.1.0/24",    "ip": "10.10.1.10",    "gateway": "10.10.1.1",    "mgmt_ip": "172.20.20.22"},
    {"id": "hq-users-b", "label": "HQ users floor B",       "role": "hq-users",     "site": "hq",         "router": "R4",  "router_intf": "eth4", "subnet": "10.10.2.0/24",    "ip": "10.10.2.10",    "gateway": "10.10.2.1",    "mgmt_ip": "172.20.20.23"},
    {"id": "dc-srv-a",   "label": "DC servers pod A (app)", "role": "dc-servers",   "site": "datacenter", "router": "R6",  "router_intf": "eth4", "subnet": "10.20.1.0/24",    "ip": "10.20.1.10",    "gateway": "10.20.1.1",    "mgmt_ip": "172.20.20.24"},
    {"id": "dc-srv-b",   "label": "DC servers pod B (db)",  "role": "dc-servers",   "site": "datacenter", "router": "R5",  "router_intf": "eth4", "subnet": "10.20.2.0/24",    "ip": "10.20.2.10",    "gateway": "10.20.2.1",    "mgmt_ip": "172.20.20.25"},
    {"id": "br-a-users", "label": "Branch-A users",         "role": "branch-users", "site": "branch-a",   "router": "R9",  "router_intf": "eth4", "subnet": "10.10.11.0/24",   "ip": "10.10.11.10",   "gateway": "10.10.11.1",   "mgmt_ip": "172.20.20.26"},
    {"id": "br-b-users", "label": "Branch-B users",         "role": "branch-users", "site": "branch-b",   "router": "R10", "router_intf": "eth4", "subnet": "10.10.12.0/24",   "ip": "10.10.12.10",   "gateway": "10.10.12.1",   "mgmt_ip": "172.20.20.27"},
]

DEFAULT_FLOW = ("R1", "R10")
INTERNET_PREFIX = "203.0.113.0/24"
DEFAULT_ROUTE_ORIGINS = ["R1"]           # routers that originate the IS-IS default route
LAN_ROUTE_PROTOCOLS = ("isis", "connected")

CONNECTIVITY_PRESETS = [
    {"source": "R1", "destination": "R7", "description": "Internet edge to Core-2"},
    {"source": "R1", "destination": "R10", "description": "Internet edge to Branch-B"},
    {"source": "R2", "destination": "R8", "description": "Core-1 to WAN aggregation"},
    {"source": "R3", "destination": "R6", "description": "HQ dist A to DC edge A (DCI)"},
    {"source": "R4", "destination": "R5", "description": "HQ dist B to DC edge B (DCI)"},
    {"source": "R8", "destination": "R10", "description": "WAN aggregation to Branch-B"},
    {"source": "R5", "destination": "R7", "description": "DC edge B to Core-2"},
    {"source": "R9", "destination": "R10", "description": "Branch to branch"},
]
CONNECTIVITY_HOST_PRESETS = [
    {"source": "br-b-users", "destination": "inet-host", "description": "Branch-B users to the internet"},
    {"source": "hq-users-a", "destination": "dc-srv-b", "description": "HQ users to DC DB pod (across the DCI)"},
    {"source": "br-a-users", "destination": "dc-srv-a", "description": "Branch-A users to DC app pod (MPLS WAN)"},
    {"source": "br-a-users", "destination": "br-b-users", "description": "Branch to branch (via WAN hub)"},
]

# Words for the intent parser (topology.py): site -> phrases, link type -> phrases,
# and which router role represents a site when a request names only the site.
SITE_WORDS = {
    "internet": ["internet", "the internet", "internet edge", "inet"],
    "hq": ["hq", "headquarters", "head office", "campus", "hq campus"],
    "datacenter": ["dc", "data center", "data centre", "datacenter", "datacentre"],
    "branch-a": ["branch-a", "branch a", "branch 1"],
    "branch-b": ["branch-b", "branch b", "branch 2"],
}
LINK_TYPE_WORDS = {
    "wan-vpn": ["vpn", "the vpn", "vpn links", "vpn backup", "internet-vpn", "internet vpn", "vpn tunnels?", "vpn circuits?"],
    "wan-mpls": ["mpls", "mpls wan", "mpls circuits?", "mpls links?"],
    "branch-metro": ["metro", "metro backup", "metro link", "branch metro"],
    "dci": ["dci", "data ?cent(?:er|re) interconnect"],
}
SITE_PREFER = {"internet": ["internet-edge"], "hq-dmz": ["internet-edge"], "hq": ["core-1"], "datacenter": ["core-2"],
               "branch-a": ["branch-a"], "branch-b": ["branch-b"]}
HOST_ALIAS_RULES = [  # (host id regex, alias pattern template using the regex groups)
    (r"(br)-([ab])-users$", r"branch[- ]?{1} (?:users?|clients?|lan|office)"),
    (r"hq-users-([ab])$", r"hq (?:users? )?(?:floor )?{0}"),
    (r"dc-srv-([ab])$", r"(?:(?:the )?dc )?(?:servers? )?(?:in )?pod {0}"),
    (r"dc-srv-([ab])$", r"(?:the )?dc servers? {0}"),
]
DEMO_INTENT = {"name": "Demo: branch-A → DC pod A avoiding R8",
               "text": "Route traffic from branch-A users to DC servers pod A avoiding R8"}


def isis_net(router: str) -> str:
    return f"{ISIS_AREA}.0000.0000.{int(router[1:]):04d}.00"
