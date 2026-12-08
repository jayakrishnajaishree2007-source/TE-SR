"""ISP backbone lab - design: docs/isp-design.md.

22 ISP routers in AS 65000 (P1-P6 core, PE1-PE4, AGG1-AGG8 metro aggregation,
BR1-BR2 internet border, RR1-RR2 route reflectors), 4 external AS routers
(TRANSIT-A/B, CUST-A, PEER-A), an IXP peering fabric (Linux bridge node) and
11 hosts. IS-IS L2 + SR-MPLS underlay, iBGP via RR1/RR2, eBGP at the edge.

Single source of truth for the backend when TOPOLOGY=isp, and the input of
configs/isp/gen_isp.py (FRR configs + topology.isp.clab.yml).

Capacities are the real ones (``capacity``) and the lab values shaped with tc
at 1/100 scale (``capacity_mbps``), so iperf3 can congest links.
"""

import os as _os

NAME = "isp"
# SR_MPLS=1: SR-MPLS dataplane + L3VPN (needs a kernel with CONFIG_MPLS_ROUTING). Default: IP only, so the lab
# runs on the stock WSL kernel (SR config is generated commented out, VPN sites are plain BGP customer LANs).
SR_MPLS = _os.environ.get("SR_MPLS", "0") == "1"
TITLE = "ISP backbone (3 POPs, SR-MPLS core, iBGP RR, eBGP transit/peering/IXP)"
CLAB_FILE = "topology.isp.clab.yml"
CONTAINER_PREFIX = "clab-sr-project-"   # same lab name, so only one topology runs at a time
ISIS_AREA = "49.0001"
ASN = 65000
SRGB = (16000, 23999)
SRLB = (15000, 15999)
SCALE = 100                              # lab Mbps = real capacity / SCALE

# --------------------------------------------------------------------- nodes
# id: role, label, site (POP), group, loopback last octet (= SR node SID index)
_ISP = [
    ("P1", "core-p", "Core P1 (Central)", "cen", 1), ("P2", "core-p", "Core P2 (Central)", "cen", 2),
    ("P3", "core-p", "Core P3 (North)", "nor", 3), ("P4", "core-p", "Core P4 (North)", "nor", 4),
    ("P5", "core-p", "Core P5 (South)", "sou", 5), ("P6", "core-p", "Core P6 (South)", "sou", 6),
    ("PE1", "pe", "PE1 business edge (Central)", "cen", 11), ("PE2", "pe", "PE2 business edge (Central)", "cen", 12),
    ("PE3", "pe", "PE3 business edge (North)", "nor", 13), ("PE4", "pe", "PE4 business edge (South)", "sou", 14),
    ("AGG1", "metro-agg", "AGG1 metro aggregation (North)", "nor", 21),
    ("AGG2", "metro-agg", "AGG2 metro aggregation (North)", "nor", 22),
    ("AGG3", "metro-agg", "AGG3 metro aggregation (North)", "nor", 23),
    ("AGG4", "metro-agg", "AGG4 metro aggregation (Central)", "cen", 24),
    ("AGG5", "metro-agg", "AGG5 metro aggregation (Central)", "cen", 25),
    ("AGG6", "metro-agg", "AGG6 metro aggregation (South)", "sou", 26),
    ("AGG7", "metro-agg", "AGG7 metro aggregation (South)", "sou", 27),
    ("AGG8", "metro-agg", "AGG8 metro aggregation (South)", "sou", 28),
    ("BR1", "border", "BR1 internet border (North)", "nor", 31),
    ("BR2", "border", "BR2 internet border (South)", "sou", 32),
    ("RR1", "route-reflector", "RR1 route reflector", "cen", 41),
    ("RR2", "route-reflector", "RR2 route reflector", "cen", 42),
]
_GROUP = {"core-p": "core", "pe": "pe", "metro-agg": "agg", "border": "border", "route-reflector": "rr"}

ROUTER_ROLES = {i: {"role": role, "label": label, "site": pop, "group": _GROUP[role], "asn": ASN}
                for i, role, label, pop, _ in _ISP}
ISP_ROUTERS = [i for i, *_ in _ISP]
LOOPBACKS = {i: f"10.255.0.{o}" for i, _, _, _, o in _ISP}
ROUTER_SIDS = {i: SRGB[0] + o for i, role, _, _, o in _ISP if role != "route-reflector"}
RR = ["RR1", "RR2"]

EXTERNAL = {  # eBGP neighbours (FRR containers in their own AS)
    "TRANSIT-A": {"role": "transit", "label": "TRANSIT-A upstream (AS64501)", "asn": 64501, "loopback": "172.31.255.1"},
    "TRANSIT-B": {"role": "transit", "label": "TRANSIT-B upstream (AS64502)", "asn": 64502, "loopback": "172.31.255.2"},
    "CUST-A":    {"role": "customer", "label": "CUST-A business customer (AS64511)", "asn": 64511, "loopback": "172.31.255.11"},
    "PEER-A":    {"role": "peer", "label": "PEER-A content network (AS64512)", "asn": 64512, "loopback": "172.31.255.12"},
}
for _x, _v in EXTERNAL.items():
    ROUTER_ROLES[_x] = {"role": _v["role"], "label": _v["label"], "site": "external", "group": "external", "asn": _v["asn"]}
    LOOPBACKS[_x] = _v["loopback"]
ROUTER_ROLES["IXP"] = {"role": "ixp", "label": "IXP peering fabric (L2 bridge)", "site": "ixp", "group": "ixp", "asn": None}

ROUTER_IDS = ISP_ROUTERS + list(EXTERNAL) + ["IXP"]   # every node of the path graph
ISIS_ROUTERS = list(ISP_ROUTERS)                       # IS-IS / SR (vtysh views)
BGP_ROUTERS = ISP_ROUTERS + list(EXTERNAL)            # bgpd
FRR_NODES = ISP_ROUTERS + list(EXTERNAL)

ROUTER_IPS = {}
for _n, _i in enumerate(ISP_ROUTERS):
    ROUTER_IPS[_i] = f"172.20.20.{101 + _n}"
for _n, _i in enumerate(EXTERNAL):
    ROUTER_IPS[_i] = f"172.20.20.{140 + _n}"
ROUTER_IPS["IXP"] = "172.20.20.150"

NODE_POS = {
    "TRANSIT-A": (205, 40), "PEER-A": (510, 20), "TRANSIT-B": (815, 40), "IXP": (510, 105),
    "BR1": (205, 175), "RR1": (440, 185), "RR2": (580, 185), "BR2": (815, 175),
    "P3": (140, 290), "P4": (270, 290), "P1": (440, 290), "P2": (580, 290), "P5": (750, 290), "P6": (880, 290),
    "AGG1": (60, 420), "AGG2": (140, 420), "AGG3": (220, 420), "PE3": (300, 420),
    "AGG4": (400, 420), "AGG5": (470, 420), "PE1": (550, 420), "PE2": (620, 420),
    "AGG6": (720, 420), "AGG7": (800, 420), "AGG8": (880, 420), "PE4": (960, 420),
    "CUST-A": (420, 610),
}
POPS = {
    "nor": {"label": "North POP", "x": (20, 340)},
    "cen": {"label": "Central POP", "x": (360, 660)},
    "sou": {"label": "South POP", "x": (680, 1000)},
}

# --------------------------------------------------------------------- links
# (id, a, b, type, real capacity Gb/s, IS-IS metric or None for eBGP/IXP, meaning)
_INTERNAL = [
    ("C1", "P1", "P2", "core-intra", 100, 5, "Central intra-POP core"),
    ("C2", "P3", "P4", "core-intra", 100, 5, "North intra-POP core"),
    ("C3", "P5", "P6", "core-intra", 100, 5, "South intra-POP core"),
    ("C4", "P1", "P3", "core-inter", 100, 10, "Central to North"),
    ("C5", "P2", "P4", "core-inter", 100, 10, "Central to North"),
    ("C6", "P1", "P5", "core-inter", 100, 10, "Central to South"),
    ("C7", "P2", "P6", "core-inter", 100, 10, "Central to South"),
    ("C8", "P3", "P5", "long-haul", 40, 15, "North-South long-haul"),
    ("C9", "P4", "P6", "long-haul", 40, 15, "North-South long-haul"),
]
_n = 0
for _agg, (pa, pb) in [("AGG1", ("P3", "P4")), ("AGG2", ("P3", "P4")), ("AGG3", ("P3", "P4")),
                       ("AGG4", ("P1", "P2")), ("AGG5", ("P1", "P2")),
                       ("AGG6", ("P5", "P6")), ("AGG7", ("P5", "P6")), ("AGG8", ("P5", "P6"))]:
    for _p in (pa, pb):
        _n += 1
        _INTERNAL.append((f"A{_n}", _agg, _p, "agg-uplink", 10, 10, f"{_agg} metro uplink to {_p}"))
_n = 0
for _pe, (pa, pb) in [("PE1", ("P1", "P2")), ("PE2", ("P1", "P2")), ("PE3", ("P3", "P4")), ("PE4", ("P5", "P6"))]:
    for _p in (pa, pb):
        _n += 1
        _INTERNAL.append((f"E{_n}", _pe, _p, "pe-uplink", 40, 10, f"{_pe} uplink to {_p}"))
_n = 0
for _br, (pa, pb) in [("BR1", ("P3", "P4")), ("BR2", ("P5", "P6"))]:
    for _p in (pa, pb):
        _n += 1
        _INTERNAL.append((f"B{_n}", _br, _p, "border-uplink", 100, 5, f"{_br} uplink to {_p}"))
_INTERNAL += [
    ("RL1", "RR1", "P1", "rr-uplink", 1, 10, "RR1 control-plane uplink (IS-IS overload bit)"),
    ("RL2", "RR2", "P2", "rr-uplink", 1, 10, "RR2 control-plane uplink (IS-IS overload bit)"),
]
# External: path-graph metric mimics BGP preference (customer < peer < transit)
_EXT = [
    ("X1", "BR1", "TRANSIT-A", "ebgp-transit", 10, 100, "BR1 eBGP to TRANSIT-A"),
    ("X2", "BR2", "TRANSIT-B", "ebgp-transit", 10, 100, "BR2 eBGP to TRANSIT-B"),
    ("X3", "PE1", "CUST-A", "ebgp-customer", 1, 50, "CUST-A primary homing (PE1)"),
    ("X4", "PE3", "CUST-A", "ebgp-customer", 1, 60, "CUST-A backup homing (PE3, prepended)"),
    ("X5", "TRANSIT-A", "TRANSIT-B", "internet", 100, 100, "Transit-to-transit (rest of the internet)"),
    ("X6", "TRANSIT-B", "PEER-A", "internet", 10, 100, "PEER-A buys transit from TRANSIT-B"),
    ("I1", "BR1", "IXP", "ixp-port", 10, 25, "BR1 IXP port"),
    ("I2", "BR2", "IXP", "ixp-port", 10, 25, "BR2 IXP port"),
    ("I3", "PEER-A", "IXP", "ixp-port", 10, 25, "PEER-A IXP port"),
]
IXP_LAN = "198.18.100.0/24"
IXP_IPS = {"BR1": "198.18.100.1", "BR2": "198.18.100.2", "PEER-A": "198.18.100.12"}

_BLOCK = {"core-intra": 0, "core-inter": 0, "long-haul": 0, "agg-uplink": 1, "pe-uplink": 2, "border-uplink": 2,
          "rr-uplink": 2}
_ifcount = {}


def _next_if(node):
    _ifcount[node] = _ifcount.get(node, 0) + 1
    return f"eth{_ifcount[node]}"


def _gb(c):
    return f"{c}G"


LINKS = []
_blockidx = {0: 0, 1: 0, 2: 0}
for lid, a, b, ty, cap, metric, meaning in _INTERNAL:
    blk = _BLOCK[ty]
    k = _blockidx[blk]
    _blockidx[blk] += 1
    LINKS.append({"id": lid, "source": a, "target": b, "src_intf": _next_if(a), "tgt_intf": _next_if(b),
                  "subnet": f"10.0.{blk}.{2 * k}/31", "src_ip": f"10.0.{blk}.{2 * k}", "tgt_ip": f"10.0.{blk}.{2 * k + 1}",
                  "metric": metric, "type": ty, "meaning": meaning, "capacity": _gb(cap),
                  "capacity_mbps": cap * 1000 // SCALE, "isis": True})
_k = 0
for lid, a, b, ty, cap, metric, meaning in _EXT:
    if ty == "ixp-port":
        ip = IXP_IPS[a]
        LINKS.append({"id": lid, "source": a, "target": b, "src_intf": _next_if(a), "tgt_intf": _next_if(b),
                      "subnet": IXP_LAN, "src_ip": ip, "tgt_ip": None, "metric": metric, "type": ty,
                      "meaning": meaning, "capacity": _gb(cap), "capacity_mbps": cap * 1000 // SCALE, "isis": False})
        continue
    LINKS.append({"id": lid, "source": a, "target": b, "src_intf": _next_if(a), "tgt_intf": _next_if(b),
                  "subnet": f"172.31.0.{2 * _k}/31", "src_ip": f"172.31.0.{2 * _k}", "tgt_ip": f"172.31.0.{2 * _k + 1}",
                  "metric": metric, "type": ty, "meaning": meaning, "capacity": _gb(cap),
                  "capacity_mbps": cap * 1000 // SCALE, "isis": False})
    _k += 1

# --------------------------------------------------------------------- hosts
_H = [
    # id, label, role, site, router, subnet, vrf
    ("sub-n1", "North subscribers 1", "subscribers", "nor", "AGG1", "10.100.1.0/24", None),
    ("sub-n2", "North subscribers 2", "subscribers", "nor", "AGG3", "10.100.3.0/24", None),
    ("sub-c1", "Central subscribers", "subscribers", "cen", "AGG4", "10.100.4.0/24", None),
    ("sub-s1", "South subscribers 1", "subscribers", "sou", "AGG6", "10.100.6.0/24", None),
    ("sub-s2", "South subscribers 2", "subscribers", "sou", "AGG8", "10.100.8.0/24", None),
    ("ent-1", "Business VPN site 1", "vpn-site", "cen", "PE1", "10.200.1.0/24", "ENT"),
    ("ent-2", "Business VPN site 2", "vpn-site", "sou", "PE4", "10.200.2.0/24", "ENT"),
    ("cust-a-srv", "CUST-A servers", "customer", "external", "CUST-A", "172.16.10.0/24", None),
    ("inet-a", "Internet via TRANSIT-A", "internet", "external", "TRANSIT-A", "198.51.100.0/24", None),
    ("inet-b", "Internet via TRANSIT-B", "internet", "external", "TRANSIT-B", "192.0.2.0/24", None),
    ("cdn-a", "PEER-A CDN content", "content", "external", "PEER-A", "203.0.113.0/24", None),
]
HOSTS = []
for _n, (hid, label, role, site, router, subnet, vrf) in enumerate(_H):
    base = subnet.rsplit(".", 1)[0]
    HOSTS.append({"id": hid, "label": label, "role": role, "site": site, "router": router,
                  "router_intf": _next_if(router), "subnet": subnet, "ip": f"{base}.10", "gateway": f"{base}.1",
                  "mgmt_ip": f"172.20.20.{160 + _n}", "vrf": vrf if SR_MPLS else None})
_hx = {"sub-n1": (60, 515), "sub-n2": (220, 515), "sub-c1": (400, 515), "ent-1": (620, 600),
       "sub-s1": (720, 515), "sub-s2": (880, 515), "ent-2": (960, 600), "cust-a-srv": (420, 700),
       "inet-a": (70, 40), "inet-b": (950, 40), "cdn-a": (660, 20)}
for _h in HOSTS:
    _h["x"], _h["y"] = _hx[_h["id"]]

L3VPN = {"vrf": "ENT", "rd_rt": "65000:100", "table": 100, "pes": ["PE1", "PE4"]}

# --------------------------------------------------------------------- BGP
BGP_COMMUNITY = {"customer": "65000:100", "peer": "65000:200", "transit": "65000:300"}
BGP_LOCAL_PREF = {"customer": 200, "peer": 150, "transit": 100}
SUBSCRIBER_AGGREGATE = "10.100.0.0/16"

# --------------------------------------------------------------------- views
DEFAULT_FLOW = ("sub-n1", "cdn-a")
INTERNET_PREFIX = "198.51.100.0/24"
DEFAULT_ROUTE_ORIGINS = []               # default route comes from BGP (transit), not IS-IS
LAN_ROUTE_PROTOCOLS = ("bgp", "connected", "isis")

CONNECTIVITY_PRESETS = [
    {"source": "AGG1", "destination": "AGG8", "description": "North metro to South metro (long-haul)"},
    {"source": "PE1", "destination": "PE4", "description": "Central PE to South PE"},
    {"source": "BR1", "destination": "BR2", "description": "Border to border"},
    {"source": "AGG4", "destination": "BR1", "description": "Central metro to North border"},
    {"source": "P3", "destination": "P6", "description": "North core to South core"},
    {"source": "PE3", "destination": "AGG5", "description": "North PE to Central metro"},
]
CONNECTIVITY_HOST_PRESETS = [
    {"source": "sub-n1", "destination": "cdn-a", "description": "North subscribers to CDN (IXP peering)"},
    {"source": "sub-s1", "destination": "inet-a", "description": "South subscribers to the internet via TRANSIT-A"},
    {"source": "sub-c1", "destination": "cust-a-srv", "description": "Central subscribers to CUST-A"},
    {"source": "sub-n2", "destination": "sub-s2", "description": "North to South subscribers"},
]

SITE_WORDS = {
    "nor": ["north", "north pop", "northern pop", "the north"],
    "cen": ["central", "central pop", "the centre", "the center"],
    "sou": ["south", "south pop", "southern pop", "the south"],
    "ixp": ["ixp", "the ixp", "internet exchange", "peering fabric", "exchange point"],
}
LINK_TYPE_WORDS = {
    "long-haul": ["long[- ]?haul", "long[- ]?haul links?", "north[- ]south links?"],
    "ixp-port": ["ixp ports?", "ixp links?"],
    "ebgp-transit": ["transit links?", "upstream links?"],
    "core-inter": ["inter[- ]pop links?"],
    "core-intra": ["intra[- ]pop links?"],
}
SITE_PREFER = {"nor": ["border"], "sou": ["border"], "cen": ["core-p"], "ixp": ["ixp"]}
HOST_ALIAS_RULES = [
    (r"sub-n(\d)$", r"north(?:ern)? subscribers? {0}"),
    (r"sub-s(\d)$", r"south(?:ern)? subscribers? {0}"),
    (r"sub-c1$", r"central subscribers?"),
    (r"sub-n1$", r"north(?:ern)? subscribers?"),
    (r"sub-s1$", r"south(?:ern)? subscribers?"),
    (r"cdn-a$", r"(?:the )?cdn|content network|peer-a|peer a"),
    (r"inet-a$", r"transit-a|transit a|the internet"),
    (r"inet-b$", r"transit-b|transit b"),
    (r"cust-a-srv$", r"cust-a|customer a|cust a"),
    (r"ent-(\d)$", r"(?:business )?vpn site {0}"),
]
DEMO_INTENT = {"name": "Demo: North subscribers → CDN avoiding long-haul",
               "text": "Route traffic from North subscribers to the CDN avoiding long-haul links"}


def isis_net(router: str) -> str:
    o = int(LOOPBACKS[router].rsplit(".", 1)[1])
    return f"{ISIS_AREA}.0000.0000.{o:04d}.00"
